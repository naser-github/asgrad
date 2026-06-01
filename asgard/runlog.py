from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from asgard.paths import runs_dir


@dataclass
class RunMeta:
    run_id: str
    task: str
    workflow: str
    roles: dict[str, str]
    created_at: str
    agents: dict[str, dict[str, str]] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)


def create_run(
    task: str,
    workflow: str,
    roles: dict[str, str],
    repo: Path,
    agents: dict[str, dict[str, str]] | None = None,
) -> tuple[Path, RunMeta]:
    run_id = make_run_id(task)
    path = runs_dir(repo) / run_id
    path.mkdir(parents=True, exist_ok=True)
    meta = RunMeta(
        run_id=run_id,
        task=task,
        workflow=workflow,
        roles=roles,
        agents=agents or {},
        created_at=datetime.now(tz=ZoneInfo("UTC")).isoformat(),
    )
    write_file(path, meta, "task.md", task + "\n")
    return path, meta


def make_run_id(task: str) -> str:
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in task).strip("-")
    slug = "-".join(part for part in slug.split("-") if part)[:48] or "run"
    return f"{stamp}-{slug}"


def write_file(run_dir: Path, meta: RunMeta, name: str, content: str) -> None:
    path = run_dir / name
    path.write_text(content, encoding="utf-8")
    meta.files[name] = str(path)
    write_meta(run_dir, meta)


def write_meta(run_dir: Path, meta: RunMeta) -> None:
    (run_dir / "meta.json").write_text(
        json.dumps(asdict(meta), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def list_runs(repo: Path) -> list[Path]:
    base = runs_dir(repo)
    if not base.exists():
        return []
    return sorted((path for path in base.iterdir() if path.is_dir()), reverse=True)
