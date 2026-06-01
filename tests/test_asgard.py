from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from asgard.adapters import AgentRunner, build_command
from asgard.cli import cmd_setup
from asgard.config import (
    add_agent,
    add_subscription_profile,
    add_token_profile,
    init_config,
    load_config,
    set_workflow_role,
)
from asgard.git import capture_diff, ensure_clean_tracked_tree
from asgard.workflows import WorkflowError, run_full


class AsgardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.home = tempfile.TemporaryDirectory()
        self.repo = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("ASGARD_HOME")
        os.environ["ASGARD_HOME"] = self.home.name

    def tearDown(self) -> None:
        if self.old_home is None:
            os.environ.pop("ASGARD_HOME", None)
        else:
            os.environ["ASGARD_HOME"] = self.old_home
        self.home.cleanup()
        self.repo.cleanup()

    def test_config_roundtrip(self) -> None:
        init_config()
        add_subscription_profile("openai", "openai-main")
        add_token_profile("deepseek", "deepseek-main", "DEEPSEEK_API_KEY")
        add_agent("openai-agent", "openai-main", "gpt-5", "code")
        set_workflow_role("full", "coder", "openai-agent")

        config = load_config()

        self.assertEqual(config["profiles"]["openai-main"]["provider"], "openai")
        self.assertEqual(config["profiles"]["deepseek-main"]["access"], "api_token")
        self.assertEqual(config["agents"]["openai-agent"]["profile"], "openai-main")
        self.assertEqual(config["workflows"]["full"]["roles"]["coder"], "openai-agent")

    def test_build_command_replaces_prompt(self) -> None:
        self.assertEqual(build_command("echo {prompt}", "hello"), ["echo", "hello"])
        self.assertEqual(build_command("echo", "hello"), ["echo", "hello"])

    def test_setup_creates_profile_agent_and_workflow_roles(self) -> None:
        args = SimpleNamespace(
            provider="openai",
            model="gpt-5.4",
            profile_name=None,
            agent_name=None,
            workflow="full",
            home=None,
            token_env=None,
            base_url=None,
            api_style=None,
            command=None,
        )

        exit_code = cmd_setup(args)
        config = load_config()

        self.assertEqual(exit_code, 0)
        self.assertEqual(config["profiles"]["openai-main"]["provider"], "openai")
        self.assertEqual(config["agents"]["openai-agent"]["profile"], "openai-main")
        self.assertEqual(config["agents"]["openai-agent"]["model"], "gpt-5.4")
        for role in ("planner", "coder", "reviewer", "fixer"):
            self.assertEqual(config["workflows"]["full"]["roles"][role], "openai-agent")

    def test_setup_supports_api_token_profiles(self) -> None:
        args = SimpleNamespace(
            provider="deepseek",
            model="deepseek-reasoner",
            profile_name=None,
            agent_name=None,
            workflow="full",
            home=None,
            token_env="DEEPSEEK_API_KEY",
            base_url=None,
            api_style=None,
            command=None,
        )

        exit_code = cmd_setup(args)
        config = load_config()

        self.assertEqual(exit_code, 0)
        self.assertEqual(config["profiles"]["deepseek-main"]["access"], "api_token")
        self.assertEqual(config["profiles"]["deepseek-main"]["token_env"], "DEEPSEEK_API_KEY")

    def test_full_workflow_writes_run_files(self) -> None:
        init_config()
        add_subscription_profile("local", "local-main")
        add_agent(
            "echo-agent",
            "local-main",
            "echo",
            command="printf agent-output",
        )
        for role in ("planner", "coder", "reviewer", "fixer"):
            set_workflow_role("full", role, "echo-agent")

        config = load_config()
        run_dir = run_full(config, "full", "test task", Path(self.repo.name))

        self.assertTrue((run_dir / "task.md").exists())
        self.assertTrue((run_dir / "plan.md").exists())
        self.assertTrue((run_dir / "code.md").exists())
        self.assertTrue((run_dir / "diff.patch").exists())
        self.assertTrue((run_dir / "review.md").exists())
        self.assertTrue((run_dir / "fix.md").exists())
        self.assertTrue((run_dir / "final.md").exists())
        meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["agents"]["coder"]["profile"], "local-main")
        self.assertEqual(meta["agents"]["coder"]["access"], "subscription")
        self.assertIn("profile=local-main", (run_dir / "final.md").read_text(encoding="utf-8"))

    def test_missing_cli_returns_agent_failure(self) -> None:
        result = AgentRunner().run(
            "missing-agent",
            {"model": "missing", "command": "missing-asgard-command"},
            {"provider": "local", "access": "subscription"},
            "task",
            Path(self.repo.name),
        )

        self.assertEqual(result.exit_code, 127)
        self.assertIn("CLI command not found", result.text)

    def test_full_workflow_stops_after_failed_role(self) -> None:
        init_config()
        add_subscription_profile("local", "local-main")
        add_agent(
            "failing-agent",
            "local-main",
            "fail",
            command="sh -c 'exit 7'",
        )
        for role in ("planner", "coder", "reviewer", "fixer"):
            set_workflow_role("full", role, "failing-agent")

        config = load_config()
        with self.assertRaises(WorkflowError):
            run_full(config, "full", "test task", Path(self.repo.name))

        runs = list((Path(self.repo.name) / ".asgard" / "runs").iterdir())
        self.assertEqual(len(runs), 1)
        self.assertTrue((runs[0] / "plan.md").exists())
        self.assertTrue((runs[0] / "final.md").exists())
        self.assertFalse((runs[0] / "code.md").exists())

    def test_git_safety_ignores_asgard_logs_but_catches_untracked_files(self) -> None:
        repo = Path(self.repo.name)
        subprocess.run(
            ["git", "init"],
            cwd=repo,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        asgard_log = repo / ".asgard" / "runs" / "run-id"
        asgard_log.mkdir(parents=True)
        (asgard_log / "task.md").write_text("task\n", encoding="utf-8")
        ensure_clean_tracked_tree(repo)

        (repo / "new_file.py").write_text("print('hello from new file')\n", encoding="utf-8")

        with self.assertRaises(RuntimeError):
            ensure_clean_tracked_tree(repo)

        diff = capture_diff(repo)
        self.assertIn("hello from new file", diff)


if __name__ == "__main__":
    unittest.main()
