from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from asgard.paths import accounts_dir, config_path, ensure_base_dirs


Config = dict[str, Any]


def default_config() -> Config:
    return {
        "profiles": {},
        "agents": {},
        "workflows": {
            "full": {
                "roles": {},
            },
        },
    }


def load_config(path: Path | None = None) -> Config:
    path = path or config_path()
    if not path.exists():
        return default_config()

    with path.open("rb") as fh:
        data = tomllib.load(fh)

    config = default_config()
    config["profiles"].update(data.get("profiles", {}))
    config["agents"].update(data.get("agents", {}))
    config["workflows"].update(data.get("workflows", {}))
    return config


def save_config(config: Config, path: Path | None = None) -> None:
    ensure_base_dirs()
    path = path or config_path()
    path.write_text(to_toml(config), encoding="utf-8")


def init_config() -> Path:
    ensure_base_dirs()
    path = config_path()
    if not path.exists():
        save_config(default_config(), path)
    return path


def add_subscription_profile(
    provider: str,
    name: str,
    home: str | None = None,
    config: Config | None = None,
) -> Config:
    config = config or load_config()
    profile_home = home or str(accounts_dir() / name)
    Path(profile_home).expanduser().mkdir(parents=True, exist_ok=True)
    config["profiles"][name] = {
        "provider": provider,
        "access": "subscription",
        "home": profile_home,
    }
    save_config(config)
    return config


def add_token_profile(
    provider: str,
    name: str,
    token_env: str,
    base_url: str | None = None,
    api_style: str | None = None,
    config: Config | None = None,
) -> Config:
    config = config or load_config()
    profile = {
        "provider": provider,
        "access": "api_token",
        "token_env": token_env,
    }
    if base_url:
        profile["base_url"] = base_url
    if api_style:
        profile["api_style"] = api_style
    config["profiles"][name] = profile
    save_config(config)
    return config


def add_agent(
    name: str,
    profile: str,
    model: str,
    instructions: str = "",
    command: str | None = None,
    config: Config | None = None,
) -> Config:
    config = config or load_config()
    if profile not in config["profiles"]:
        raise ValueError(f"unknown profile: {profile}")

    agent = {
        "profile": profile,
        "model": model,
        "instructions": instructions,
    }
    if command:
        agent["command"] = command
    config["agents"][name] = agent
    save_config(config)
    return config


def set_workflow_role(
    workflow: str,
    role: str,
    agent: str,
    config: Config | None = None,
) -> Config:
    config = config or load_config()
    if agent not in config["agents"]:
        raise ValueError(f"unknown agent: {agent}")

    workflows = config.setdefault("workflows", {})
    workflow_config = workflows.setdefault(workflow, {})
    roles = workflow_config.setdefault("roles", {})
    roles[role] = agent
    save_config(config)
    return config


def to_toml(config: Config) -> str:
    lines: list[str] = []

    for name, profile in sorted(config.get("profiles", {}).items()):
        lines.append(f"[profiles.{_quote_key(name)}]")
        _append_values(lines, profile)
        lines.append("")

    for name, agent in sorted(config.get("agents", {}).items()):
        lines.append(f"[agents.{_quote_key(name)}]")
        _append_values(lines, agent)
        lines.append("")

    for name, workflow in sorted(config.get("workflows", {}).items()):
        roles = workflow.get("roles", {})
        lines.append(f"[workflows.{_quote_key(name)}.roles]")
        _append_values(lines, roles)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _append_values(lines: list[str], data: dict[str, Any]) -> None:
    for key, value in sorted(data.items()):
        if isinstance(value, dict):
            continue
        lines.append(f"{_quote_key(key)} = {_format_value(value)}")


def _quote_key(key: str) -> str:
    if key.replace("_", "-").replace("-", "").isalnum():
        return key
    return _format_value(key)


def _format_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    text = str(value)
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'
