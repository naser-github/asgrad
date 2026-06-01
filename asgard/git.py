from __future__ import annotations

import subprocess
from pathlib import Path


def is_git_repo(repo: Path) -> bool:
    result = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=repo,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def working_status(repo: Path) -> str:
    if not is_git_repo(repo):
        return ""
    result = subprocess.run(
        ["git", "status", "--short", "--untracked-files=no"],
        cwd=repo,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    tracked = result.stdout.splitlines()

    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=repo,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    untracked_lines = [f"?? {line}" for line in untracked.stdout.splitlines()]
    lines = [line for line in tracked + untracked_lines if not _is_asgard_status(line)]
    return "\n".join(lines).strip()


def ensure_clean_tracked_tree(repo: Path, allow_dirty: bool = False) -> None:
    status = working_status(repo)
    if status and not allow_dirty:
        raise RuntimeError(
            "git files have existing changes; rerun with --allow-dirty if this is expected"
        )


def capture_diff(repo: Path) -> str:
    if not is_git_repo(repo):
        return "Not a git repository; diff unavailable.\n"

    tracked = subprocess.run(
        ["git", "diff", "--", "."],
        cwd=repo,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if tracked.returncode != 0:
        return f"git diff failed:\n{tracked.stderr}"

    parts = [tracked.stdout] if tracked.stdout else []
    parts.extend(capture_untracked_diffs(repo))
    return "\n".join(part for part in parts if part).strip() + "\n" if parts else "No diff.\n"


def capture_untracked_diffs(repo: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=repo,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return [f"git ls-files failed:\n{result.stderr}"]

    diffs: list[str] = []
    for rel_path in result.stdout.splitlines():
        if rel_path == ".asgard" or rel_path.startswith(".asgard/"):
            continue
        path = repo / rel_path
        diff = subprocess.run(
            ["git", "diff", "--no-index", "--", "/dev/null", str(path)],
            cwd=repo,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if diff.stdout:
            diffs.append(diff.stdout)
    return diffs


def _is_asgard_status(line: str) -> bool:
    path = line[3:] if len(line) > 3 else line
    return path == ".asgard" or path.startswith(".asgard/")
