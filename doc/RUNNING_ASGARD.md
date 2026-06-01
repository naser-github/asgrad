# Running Asgard

## Requirements

Use Python 3.11 or newer.

Check:

```bash
python3 --version
```

Asgard currently uses only Python standard library packages.

No install step is required.

## Run From Project Root

```bash
cd /home/naser/Adventure/pet-projects/asgard
```

Show help:

```bash
python3 asgard.py --help
```

Run tests:

```bash
python3 -m unittest discover -s tests
```

## Initialize Asgard

```bash
python3 asgard.py init
```

This creates:

```text
~/.asgard/config.toml
~/.asgard/accounts/
```

Run logs are created inside the repo where you run Asgard:

```text
.asgard/runs/
```

## Fast Setup

Use this when you want the shortest path.

One command creates:

- the profile
- the agent
- all `full` workflow role mappings

OpenAI subscription CLI example:

```bash
python3 asgard.py setup openai --model gpt-5.4
```

Then run:

```bash
python3 asgard.py full "make a small code change"
```

DeepSeek API token example:

```bash
export DEEPSEEK_API_KEY="your-token"
python3 asgard.py setup deepseek --model deepseek-reasoner --token-env DEEPSEEK_API_KEY
```

Optional custom names:

```bash
python3 asgard.py setup openai \
  --model gpt-5.4 \
  --profile-name openai-main \
  --agent-name openai-agent
```

## Smoke Test Without Real AI Accounts

Use this to check the workflow works before connecting real models.

```bash
python3 asgard.py profile login local local-main
```

```bash
python3 asgard.py agent add echo-agent \
  --profile local-main \
  --model echo \
  --command "printf agent-output"
```

```bash
python3 asgard.py workflow set full planner echo-agent
python3 asgard.py workflow set full coder echo-agent
python3 asgard.py workflow set full reviewer echo-agent
python3 asgard.py workflow set full fixer echo-agent
```

Run:

```bash
python3 asgard.py full "smoke test"
```

Check run logs:

```bash
python3 asgard.py runs list
```

Show one run:

```bash
python3 asgard.py runs show <run-id>
```

## Using A Subscription CLI Profile

Example OpenAI/Codex profile:

```bash
python3 asgard.py profile login openai openai-main
```

Add an agent:

```bash
python3 asgard.py agent add openai-agent \
  --profile openai-main \
  --model gpt-5
```

By default, OpenAI subscription profiles run:

```bash
codex exec <prompt>
```

Example Anthropic/Claude profile:

```bash
python3 asgard.py profile login anthropic anthropic-main
```

Add an agent:

```bash
python3 asgard.py agent add claude-agent \
  --profile anthropic-main \
  --model claude
```

By default, Anthropic subscription profiles run:

```bash
claude -p <prompt>
```

## Using An API Token Profile

Example DeepSeek:

```bash
export DEEPSEEK_API_KEY="your-token"
```

```bash
python3 asgard.py profile token deepseek deepseek-main --token-env DEEPSEEK_API_KEY
```

```bash
python3 asgard.py agent add deepseek-agent \
  --profile deepseek-main \
  --model deepseek-reasoner
```

Example OpenAI API token:

```bash
export OPENAI_API_KEY="your-token"
```

```bash
python3 asgard.py profile token openai openai-token --token-env OPENAI_API_KEY
```

```bash
python3 asgard.py agent add openai-token-agent \
  --profile openai-token \
  --model gpt-5
```

## Assign Agents To Workflow Roles

```bash
python3 asgard.py workflow set full planner claude-agent
python3 asgard.py workflow set full coder openai-agent
python3 asgard.py workflow set full reviewer deepseek-agent
python3 asgard.py workflow set full fixer openai-agent
```

View workflow:

```bash
python3 asgard.py workflow show full
```

## Run Full Workflow

```bash
python3 asgard.py full "make a small code change"
```

Asgard creates files like:

```text
.asgard/runs/<run-id>/
  task.md
  plan.md
  code.md
  diff.patch
  review.md
  fix.md
  final.diff.patch
  final.md
  meta.json
```

## Useful Commands

```bash
python3 asgard.py profile list
python3 asgard.py agent list
python3 asgard.py workflow show full
python3 asgard.py runs list
python3 asgard.py runs show <run-id>
```

## Safety Notes

Asgard does not auto-commit.

Asgard does not auto-push.

Asgard stops if tracked or untracked git files already changed.

If you want to allow existing changes:

```bash
python3 asgard.py full "task" --allow-dirty
```

API tokens are read from environment variables.

Raw token values should not be written to run logs.
