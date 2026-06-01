from __future__ import annotations

import os
from pathlib import Path


def asgard_home() -> Path:
    return Path(os.environ.get("ASGARD_HOME", "~/.asgard")).expanduser()


def config_path() -> Path:
    return asgard_home() / "config.toml"


def accounts_dir() -> Path:
    return asgard_home() / "accounts"


def repo_asgard_dir(repo: Path | None = None) -> Path:
    base = repo or Path.cwd()
    return base / ".asgard"


def runs_dir(repo: Path | None = None) -> Path:
    return repo_asgard_dir(repo) / "runs"


def ensure_base_dirs(repo: Path | None = None) -> None:
    asgard_home().mkdir(parents=True, exist_ok=True)
    accounts_dir().mkdir(parents=True, exist_ok=True)
    runs_dir(repo).mkdir(parents=True, exist_ok=True)
