from __future__ import annotations

from pathlib import Path
from typing import Any

from asgard.adapters import AgentRunner, AgentResult
from asgard.config import Config
from asgard.git import capture_diff, ensure_clean_tracked_tree
from asgard.runlog import RunMeta, create_run, write_file


ROLE_OUTPUTS = {
    "planner": "plan.md",
    "coder": "code.md",
    "reviewer": "review.md",
    "fixer": "fix.md",
}


class WorkflowError(RuntimeError):
    pass


def run_role(
    config: Config,
    workflow: str,
    role: str,
    task: str,
    repo: Path,
    allow_dirty: bool = False,
) -> Path:
    roles = resolve_roles(config, workflow)
    if role not in roles:
        raise WorkflowError(f"workflow {workflow} has no {role} role")

    if role in ("coder", "fixer"):
        ensure_clean_tracked_tree(repo, allow_dirty=allow_dirty)

    role_agents = {role: roles[role]}
    run_dir, meta = create_run(
        task,
        workflow,
        role_agents,
        repo,
        describe_agents(config, role_agents),
    )
    diff_or_review = capture_diff(repo) if role == "reviewer" else ""
    result = execute_role(config, roles[role], role, task, "", diff_or_review, repo)
    write_result(run_dir, meta, ROLE_OUTPUTS[role], result)
    if role in ("coder", "fixer"):
        write_file(run_dir, meta, "diff.patch", capture_diff(repo))
    stop_if_failed(result, role, run_dir, meta)
    write_summary(run_dir, meta)
    return run_dir


def run_full(
    config: Config,
    workflow: str,
    task: str,
    repo: Path,
    allow_dirty: bool = False,
) -> Path:
    roles = resolve_roles(config, workflow)
    for required in ("planner", "coder", "reviewer", "fixer"):
        if required not in roles:
            raise WorkflowError(f"workflow {workflow} has no {required} role")

    ensure_clean_tracked_tree(repo, allow_dirty=allow_dirty)
    run_dir, meta = create_run(task, workflow, roles, repo, describe_agents(config, roles))

    plan = execute_role(config, roles["planner"], "planner", task, "", "", repo)
    write_result(run_dir, meta, "plan.md", plan)
    stop_if_failed(plan, "planner", run_dir, meta)

    code = execute_role(config, roles["coder"], "coder", task, plan.text, "", repo)
    write_result(run_dir, meta, "code.md", code)

    diff_after_code = capture_diff(repo)
    write_file(run_dir, meta, "diff.patch", diff_after_code)
    stop_if_failed(code, "coder", run_dir, meta)

    review = execute_role(config, roles["reviewer"], "reviewer", task, plan.text, diff_after_code, repo)
    write_result(run_dir, meta, "review.md", review)
    stop_if_failed(review, "reviewer", run_dir, meta)

    fix = execute_role(config, roles["fixer"], "fixer", task, plan.text, review.text, repo)
    write_result(run_dir, meta, "fix.md", fix)

    final_diff = capture_diff(repo)
    write_file(run_dir, meta, "final.diff.patch", final_diff)
    stop_if_failed(fix, "fixer", run_dir, meta)
    write_summary(run_dir, meta)
    return run_dir


def resolve_roles(config: Config, workflow: str) -> dict[str, str]:
    workflows = config.get("workflows", {})
    workflow_config = workflows.get(workflow)
    if not workflow_config:
        raise WorkflowError(f"unknown workflow: {workflow}")
    return dict(workflow_config.get("roles", {}))


def describe_agents(config: Config, roles: dict[str, str]) -> dict[str, dict[str, str]]:
    details: dict[str, dict[str, str]] = {}
    for role, agent_name in roles.items():
        agent = config.get("agents", {}).get(agent_name, {})
        profile_name = agent.get("profile", "")
        profile = config.get("profiles", {}).get(profile_name, {})
        details[role] = {
            "agent": agent_name,
            "profile": profile_name,
            "provider": profile.get("provider", ""),
            "access": profile.get("access", ""),
            "model": agent.get("model", ""),
        }
    return details


def execute_role(
    config: Config,
    agent_name: str,
    role: str,
    task: str,
    previous_text: str,
    diff_or_review: str,
    repo: Path,
) -> AgentResult:
    agent = config["agents"].get(agent_name)
    if not agent:
        raise WorkflowError(f"unknown agent: {agent_name}")
    profile_name = agent["profile"]
    profile = config["profiles"].get(profile_name)
    if not profile:
        raise WorkflowError(f"unknown profile for agent {agent_name}: {profile_name}")

    prompt = build_prompt(role, task, previous_text, diff_or_review)
    return AgentRunner().run(agent_name, agent, profile, prompt, repo)


def build_prompt(role: str, task: str, previous_text: str, diff_or_review: str) -> str:
    if role == "planner":
        return (
            "You are the planner agent.\n"
            "Create a clear implementation plan for this task.\n\n"
            f"Task:\n{task}\n"
        )
    if role == "coder":
        return (
            "You are the coder agent.\n"
            "Implement the task in the current repository when your tool supports editing files.\n"
            "If you cannot edit files directly, return the exact changes needed.\n\n"
            f"Task:\n{task}\n\nPlan:\n{previous_text}\n"
        )
    if role == "reviewer":
        return (
            "You are the reviewer agent.\n"
            "Review the diff for bugs, regressions, and missing tests.\n\n"
            f"Task:\n{task}\n\nPlan:\n{previous_text}\n\nDiff:\n{diff_or_review}\n"
        )
    if role == "fixer":
        return (
            "You are the fixer agent.\n"
            "Fix the review issues in the current repository when your tool supports editing files.\n"
            "If you cannot edit files directly, return the exact fixes needed.\n\n"
            f"Task:\n{task}\n\nPlan:\n{previous_text}\n\nReview:\n{diff_or_review}\n"
        )
    return f"Task:\n{task}\n"


def write_result(run_dir: Path, meta: RunMeta, filename: str, result: AgentResult) -> None:
    content = (
        f"adapter: {result.adapter}\n"
        f"exit_code: {result.exit_code}\n\n"
        f"{result.text}"
    )
    write_file(run_dir, meta, filename, content)
    raw_name = filename.replace(".md", ".raw.txt")
    write_file(run_dir, meta, raw_name, result.raw)


def write_summary(run_dir: Path, meta: RunMeta) -> None:
    lines = [
        "# Asgard Run Summary",
        "",
        f"Run: {meta.run_id}",
        f"Workflow: {meta.workflow}",
        "",
        "Roles:",
    ]
    for role, agent in sorted(meta.roles.items()):
        details = meta.agents.get(role, {})
        profile = details.get("profile", "")
        provider = details.get("provider", "")
        access = details.get("access", "")
        model = details.get("model", "")
        lines.append(
            f"- {role}: {agent}"
            f" (profile={profile}, provider={provider}, access={access}, model={model})"
        )
    lines.extend(["", "Files:"])
    for name in sorted(meta.files):
        lines.append(f"- {name}")
    lines.append("")
    write_file(run_dir, meta, "final.md", "\n".join(lines))


def stop_if_failed(result: AgentResult, role: str, run_dir: Path, meta: RunMeta) -> None:
    if result.ok:
        return

    write_summary(run_dir, meta)
    raise WorkflowError(
        f"{role} agent failed with exit code {result.exit_code}; run saved to {run_dir}"
    )
