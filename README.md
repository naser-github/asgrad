# Asgard

Asgard is a local AI agent orchestrator.

It lets you configure:

```text
providers -> profiles -> agents -> workflow roles
```

A profile is an access method, such as a subscription CLI login or an API token.

An agent is a model using a profile.

A workflow maps roles like planner, coder, reviewer, and fixer to agents.

## Quick Start

Full run guide:

```text
doc/RUNNING_ASGARD.md
```

Initialize Asgard:

```bash
python3 asgard.py init
```

Add profiles:

```bash
python3 asgard.py profile login openai openai-main
python3 asgard.py profile token deepseek deepseek-main --token-env DEEPSEEK_API_KEY
```

Add agents:

```bash
python3 asgard.py agent add openai-agent --profile openai-main --model gpt-5
python3 asgard.py agent add deepseek-agent --profile deepseek-main --model deepseek-reasoner
```

Assign workflow roles:

```bash
python3 asgard.py workflow set full planner openai-agent
python3 asgard.py workflow set full coder openai-agent
python3 asgard.py workflow set full reviewer deepseek-agent
python3 asgard.py workflow set full fixer openai-agent
```

Run:

```bash
python3 asgard.py full "make a small code change"
```

## Commands

```bash
python3 asgard.py profile list
python3 asgard.py agent list
python3 asgard.py workflow show full
python3 asgard.py runs list
python3 asgard.py runs show <run-id>
```

## Config

Global config is stored at:

```text
~/.asgard/config.toml
```

Run logs are stored inside the current repo:

```text
.asgard/runs/
```

## Tests

```bash
python3 -m unittest discover -s tests
```
# asgrad
