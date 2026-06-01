from __future__ import annotations

import json
import os
import shlex
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class AgentResult:
    text: str
    raw: str
    exit_code: int
    adapter: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0


class AgentRunner:
    def run(
        self,
        agent_name: str,
        agent: dict[str, Any],
        profile: dict[str, Any],
        prompt: str,
        repo: Path,
    ) -> AgentResult:
        if profile.get("access") == "subscription":
            return CliAdapter().run(agent_name, agent, profile, prompt, repo)
        if profile.get("access") == "api_token":
            return ApiTokenAdapter().run(agent_name, agent, profile, prompt, repo)
        raise ValueError(f"unsupported profile access: {profile.get('access')}")


class CliAdapter:
    def run(
        self,
        agent_name: str,
        agent: dict[str, Any],
        profile: dict[str, Any],
        prompt: str,
        repo: Path,
    ) -> AgentResult:
        command = agent.get("command") or default_command(profile.get("provider", ""))
        if not command:
            return AgentResult(
                text=f"No CLI command configured for agent {agent_name}.\n",
                raw="",
                exit_code=2,
                adapter="cli",
            )

        try:
            args = build_command(command, prompt)
        except ValueError as exc:
            return AgentResult(
                text=f"Invalid CLI command for agent {agent_name}: {exc}\n",
                raw=str(exc),
                exit_code=2,
                adapter="cli",
            )
        env = os.environ.copy()
        home = profile.get("home")
        provider = profile.get("provider", "")
        if home:
            expanded_home = str(Path(home).expanduser())
            if provider == "anthropic":
                env["CLAUDE_CONFIG_DIR"] = expanded_home
            elif provider == "openai":
                env["CODEX_HOME"] = expanded_home
            else:
                env["ASGARD_PROFILE_HOME"] = expanded_home

        try:
            result = subprocess.run(
                args,
                cwd=repo,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                check=False,
            )
        except FileNotFoundError:
            return AgentResult(
                text=f"CLI command not found for agent {agent_name}: {args[0]}\n",
                raw="",
                exit_code=127,
                adapter="cli",
            )
        raw = result.stdout
        if result.stderr:
            raw += "\n[stderr]\n" + result.stderr
        return AgentResult(
            text=result.stdout.strip() + ("\n" if result.stdout.strip() else ""),
            raw=raw,
            exit_code=result.returncode,
            adapter="cli",
        )


class ApiTokenAdapter:
    def run(
        self,
        agent_name: str,
        agent: dict[str, Any],
        profile: dict[str, Any],
        prompt: str,
        repo: Path,
    ) -> AgentResult:
        token_env = profile.get("token_env")
        token = os.environ.get(token_env or "")
        if not token:
            return AgentResult(
                text=f"Missing API token env var for agent {agent_name}: {token_env}\n",
                raw="",
                exit_code=2,
                adapter="api_token",
            )

        provider = profile.get("provider", "")
        api_style = profile.get("api_style") or default_api_style(provider)
        try:
            if api_style == "anthropic_messages":
                return self._run_anthropic(agent, profile, prompt, token)
            return self._run_openai_chat(agent, profile, prompt, token, provider)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return AgentResult(
                text=f"API request failed with HTTP {exc.code}.\n{body}\n",
                raw=body,
                exit_code=1,
                adapter="api_token",
            )
        except urllib.error.URLError as exc:
            return AgentResult(
                text=f"API request failed: {exc.reason}\n",
                raw=str(exc.reason),
                exit_code=1,
                adapter="api_token",
            )

    def _run_openai_chat(
        self,
        agent: dict[str, Any],
        profile: dict[str, Any],
        prompt: str,
        token: str,
        provider: str,
    ) -> AgentResult:
        base_url = profile.get("base_url") or default_openai_chat_url(provider)
        payload = {
            "model": agent["model"],
            "messages": [
                {"role": "system", "content": agent.get("instructions", "")},
                {"role": "user", "content": prompt},
            ],
        }
        data = post_json(
            base_url,
            payload,
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        return AgentResult(
            text=text + ("\n" if text else ""),
            raw=json.dumps(data, indent=2),
            exit_code=0,
            adapter="api_token",
        )

    def _run_anthropic(
        self,
        agent: dict[str, Any],
        profile: dict[str, Any],
        prompt: str,
        token: str,
    ) -> AgentResult:
        base_url = profile.get("base_url") or "https://api.anthropic.com/v1/messages"
        payload = {
            "model": agent["model"],
            "max_tokens": 4096,
            "system": agent.get("instructions", ""),
            "messages": [{"role": "user", "content": prompt}],
        }
        data = post_json(
            base_url,
            payload,
            {
                "x-api-key": token,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
        )
        parts = data.get("content", [])
        text = "\n".join(part.get("text", "") for part in parts if part.get("type") == "text")
        text = text.strip()
        return AgentResult(
            text=text + ("\n" if text else ""),
            raw=json.dumps(data, indent=2),
            exit_code=0,
            adapter="api_token",
        )


def default_command(provider: str) -> str | None:
    if provider == "anthropic":
        return "claude -p {prompt}"
    if provider == "openai":
        return "codex exec {prompt}"
    return None


def default_api_style(provider: str) -> str:
    if provider == "anthropic":
        return "anthropic_messages"
    return "openai_chat"


def default_openai_chat_url(provider: str) -> str:
    if provider == "deepseek":
        return "https://api.deepseek.com/chat/completions"
    return "https://api.openai.com/v1/chat/completions"


def build_command(command: str, prompt: str) -> list[str]:
    args = shlex.split(command)
    if "{prompt}" in args:
        return [prompt if arg == "{prompt}" else arg for arg in args]
    return args + [prompt]


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))
