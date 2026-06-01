from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from asgard.config import (
    add_agent,
    add_subscription_profile,
    add_token_profile,
    init_config,
    load_config,
    set_workflow_role,
)
from asgard.paths import config_path, ensure_base_dirs, runs_dir
from asgard.runlog import list_runs
from asgard.workflows import WorkflowError, run_full, run_role


DEFAULT_ROLES = ("planner", "coder", "reviewer", "fixer")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, RuntimeError, WorkflowError) as exc:
        print(f"error: {exc}")
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="asgard")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.set_defaults(func=cmd_init)

    setup = sub.add_parser(
        "setup",
        help="Create a profile, create an agent, and assign all workflow roles.",
    )
    setup.add_argument("provider")
    setup.add_argument("--model", required=True)
    setup.add_argument("--profile-name")
    setup.add_argument("--agent-name")
    setup.add_argument("--workflow", default="full")
    setup.add_argument("--home")
    setup.add_argument("--token-env")
    setup.add_argument("--base-url")
    setup.add_argument("--api-style", choices=["openai_chat", "anthropic_messages"])
    setup.add_argument("--command")
    setup.set_defaults(func=cmd_setup)

    profile = sub.add_parser("profile")
    profile_sub = profile.add_subparsers(dest="profile_command", required=True)

    profile_login = profile_sub.add_parser("login")
    profile_login.add_argument("provider")
    profile_login.add_argument("name")
    profile_login.add_argument("--home")
    profile_login.set_defaults(func=cmd_profile_login)

    profile_token = profile_sub.add_parser("token")
    profile_token.add_argument("provider")
    profile_token.add_argument("name")
    profile_token.add_argument("--token-env")
    profile_token.add_argument("--base-url")
    profile_token.add_argument("--api-style", choices=["openai_chat", "anthropic_messages"])
    profile_token.set_defaults(func=cmd_profile_token)

    profile_list = profile_sub.add_parser("list")
    profile_list.set_defaults(func=cmd_profile_list)

    agent = sub.add_parser("agent")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)

    agent_add = agent_sub.add_parser("add")
    agent_add.add_argument("name")
    agent_add.add_argument("--profile", required=True)
    agent_add.add_argument("--model", required=True)
    agent_add.add_argument("--instructions", default="")
    agent_add.add_argument("--instructions-file")
    agent_add.add_argument("--command")
    agent_add.set_defaults(func=cmd_agent_add)

    agent_list = agent_sub.add_parser("list")
    agent_list.set_defaults(func=cmd_agent_list)

    workflow = sub.add_parser("workflow")
    workflow_sub = workflow.add_subparsers(dest="workflow_command", required=True)

    workflow_set = workflow_sub.add_parser("set")
    workflow_set.add_argument("workflow")
    workflow_set.add_argument("role")
    workflow_set.add_argument("agent")
    workflow_set.set_defaults(func=cmd_workflow_set)

    workflow_show = workflow_sub.add_parser("show")
    workflow_show.add_argument("workflow")
    workflow_show.set_defaults(func=cmd_workflow_show)

    for name, role in (("plan", "planner"), ("code", "coder"), ("review", "reviewer")):
        command = sub.add_parser(name)
        command.add_argument("task")
        command.add_argument("--workflow", default="full")
        command.add_argument("--allow-dirty", action="store_true")
        command.set_defaults(func=cmd_role, role=role)

    full = sub.add_parser("full")
    full.add_argument("task")
    full.add_argument("--workflow", default="full")
    full.add_argument("--allow-dirty", action="store_true")
    full.set_defaults(func=cmd_full)

    runs = sub.add_parser("runs")
    runs_sub = runs.add_subparsers(dest="runs_command", required=True)

    runs_list = runs_sub.add_parser("list")
    runs_list.set_defaults(func=cmd_runs_list)

    runs_show = runs_sub.add_parser("show")
    runs_show.add_argument("run_id")
    runs_show.set_defaults(func=cmd_runs_show)

    return parser


def cmd_init(args: argparse.Namespace) -> int:
    ensure_base_dirs()
    path = init_config()
    print(f"initialized {path}")
    return 0


def cmd_setup(args: argparse.Namespace) -> int:
    init_config()
    provider = args.provider
    profile_name = args.profile_name or f"{provider}-main"
    agent_name = args.agent_name or f"{provider}-agent"

    if args.token_env or args.base_url or args.api_style:
        token_env = args.token_env or f"{provider.upper()}_API_KEY"
        add_token_profile(
            provider,
            profile_name,
            token_env=token_env,
            base_url=args.base_url,
            api_style=args.api_style,
        )
        access = f"api token via {token_env}"
    else:
        add_subscription_profile(provider, profile_name, home=args.home)
        access = "subscription CLI"

    add_agent(
        agent_name,
        profile=profile_name,
        model=args.model,
        command=args.command,
    )
    for role in DEFAULT_ROLES:
        set_workflow_role(args.workflow, role, agent_name)

    print(f"setup complete for workflow {args.workflow}")
    print(f"profile: {profile_name} ({access})")
    print(f"agent: {agent_name} model={args.model}")
    print("roles: planner, coder, reviewer, fixer")
    print('next: python3 asgard.py full "your task here"')
    return 0


def cmd_profile_login(args: argparse.Namespace) -> int:
    init_config()
    add_subscription_profile(args.provider, args.name, home=args.home)
    print(f"added subscription profile {args.name}")
    return 0


def cmd_profile_token(args: argparse.Namespace) -> int:
    init_config()
    token_env = args.token_env or f"{args.provider.upper()}_API_KEY"
    add_token_profile(
        args.provider,
        args.name,
        token_env=token_env,
        base_url=args.base_url,
        api_style=args.api_style,
    )
    print(f"added token profile {args.name} using env {token_env}")
    return 0


def cmd_profile_list(args: argparse.Namespace) -> int:
    config = load_config()
    for name, profile in sorted(config["profiles"].items()):
        access = profile.get("access", "")
        provider = profile.get("provider", "")
        token = ""
        if access == "api_token":
            token = f" token_env={profile.get('token_env')}"
        print(f"{name}: provider={provider} access={access}{token}")
    return 0


def cmd_agent_add(args: argparse.Namespace) -> int:
    init_config()
    instructions = args.instructions
    if args.instructions_file:
        instructions = Path(args.instructions_file).read_text(encoding="utf-8")
    add_agent(
        args.name,
        profile=args.profile,
        model=args.model,
        instructions=instructions,
        command=args.command,
    )
    print(f"added agent {args.name}")
    return 0


def cmd_agent_list(args: argparse.Namespace) -> int:
    config = load_config()
    for name, agent in sorted(config["agents"].items()):
        print(f"{name}: profile={agent.get('profile')} model={agent.get('model')}")
    return 0


def cmd_workflow_set(args: argparse.Namespace) -> int:
    init_config()
    set_workflow_role(args.workflow, args.role, args.agent)
    print(f"set workflow {args.workflow} role {args.role} -> {args.agent}")
    return 0


def cmd_workflow_show(args: argparse.Namespace) -> int:
    config = load_config()
    workflow = config.get("workflows", {}).get(args.workflow)
    if not workflow:
        print(f"workflow not found: {args.workflow}")
        return 1
    roles = workflow.get("roles", {})
    for role, agent in sorted(roles.items()):
        print(f"{role}: {agent}")
    return 0


def cmd_role(args: argparse.Namespace) -> int:
    config = load_config()
    run_dir = run_role(
        config,
        workflow=args.workflow,
        role=args.role,
        task=args.task,
        repo=Path.cwd(),
        allow_dirty=args.allow_dirty,
    )
    print(f"run saved to {run_dir}")
    return 0


def cmd_full(args: argparse.Namespace) -> int:
    config = load_config()
    run_dir = run_full(
        config,
        workflow=args.workflow,
        task=args.task,
        repo=Path.cwd(),
        allow_dirty=args.allow_dirty,
    )
    print(f"run saved to {run_dir}")
    return 0


def cmd_runs_list(args: argparse.Namespace) -> int:
    for path in list_runs(Path.cwd()):
        print(path.name)
    return 0


def cmd_runs_show(args: argparse.Namespace) -> int:
    path = runs_dir(Path.cwd()) / args.run_id
    meta = path / "meta.json"
    if not meta.exists():
        print(f"run not found: {args.run_id}")
        return 1
    print(json.dumps(json.loads(meta.read_text(encoding="utf-8")), indent=2))
    return 0
