# Asgard PRD

## Overview

Asgard is a local orchestration tool that lets multiple AI models work together as one agent team.

The user should be able to use:

```text
multiple AI providers
multiple models
multiple subscription accounts
multiple API-token accounts
both subscription and API-token access for the same company
```

Asgard should not replace Claude Code, Codex, DeepSeek, or any other model tool.

It should coordinate them through explicit agents, profiles, roles, and workflows.

## Product Goal

The main goal is:

```text
Use many AI models from many providers in one agentic workflow.
```

The user should run one command and let Asgard handle the handoff between agents.

The user should not need to manually copy text between tools, accounts, models, or providers.

## Problem

Working with different AI tools manually is slow.

Current manual flow:

```text
Open one AI tool
Ask for a plan
Copy the plan
Open another AI tool
Ask it to code
Copy the result
Open another model
Ask for review
Go back to the coding model
Ask for fixes
```

This creates repeated manual handoff work.

Asgard should remove that handoff.

## Core Concepts

Asgard has five main concepts.

```text
Provider = company or model source
Example: OpenAI, Anthropic, DeepSeek

Profile = access method for a provider
Example: OpenAI subscription account 1
Example: OpenAI subscription account 2
Example: OpenAI API token
Example: DeepSeek API token

Agent = one usable model setup
Example: provider + profile + model + default instructions

Role = job inside a workflow
Example: planner, coder, reviewer, fixer

Workflow = role-to-agent mapping
Example: planner -> claude-agent
Example: coder -> openai-agent
Example: reviewer -> deepseek-agent
```

Important rule:

```text
Roles are changeable.
Agents are reusable.
Workflows decide which agent does which job.
```

## Provider And Profile Requirements

The user may have many providers.

For each provider, the user may have:

```text
multiple subscription accounts
multiple API-token accounts
both subscription and API-token access
```

Each configured access method is a profile.

Examples:

```text
OpenAI subscription account 1
OpenAI subscription account 2
OpenAI API token
Anthropic subscription account
Anthropic API token
DeepSeek API token
```

Profiles must be explicit.

Asgard must not silently rotate profiles to dodge usage limits.

## Agent Requirements

Each usable model can become an agent.

An agent is:

```text
provider + profile + model + default instructions
```

Example agents:

```text
anthropic-claude-main
openai-gpt-main
openai-gpt-second
openai-token-main
deepseek-main
```

Each profile can create one or more agents.

Each agent can be assigned to one or more workflow roles.

The same agent can be used for different roles in different workflows.

## Role And Workflow Requirements

Roles are jobs inside a workflow.

Initial roles:

```text
planner
coder
reviewer
fixer
```

The user can change which agent has which role at any time.

Role assignments must be saved in config.

Role assignments must not be hard-coded.

Example:

```text
Workflow A:
  claude-agent -> planner
  openai-main-agent -> coder
  deepseek-agent -> reviewer
  openai-second-agent -> fixer

Workflow B:
  deepseek-agent -> planner
  openai-token-agent -> reviewer
  claude-agent -> coder
```

## Access Requirements

Asgard must support subscription-based access.

Examples:

```text
Codex logged in with a ChatGPT subscription account
Claude Code logged in with an Anthropic subscription account
```

Asgard must support API-token-based access.

Examples:

```text
DeepSeek API token
OpenAI API token
Anthropic API token
```

API usage must be explicit because it may cost money.

The user must be able to see which profile and access method is used in a run.

## Main Workflow

The first full workflow:

```text
1. User runs `asgard full "task"`
2. Asgard creates a new run
3. Asgard saves the task
4. The planner agent reads the task and repo context
5. The planner agent writes a plan
6. The coder agent reads the task and plan
7. The coder agent edits the repo
8. Asgard captures the diff
9. The reviewer agent reviews the diff
10. The fixer agent fixes review issues
11. Asgard shows a final summary
```

## Run Logging Requirements

Each run must be saved.

Each handoff must be visible.

Nothing important should be hidden.

Each run should save:

```text
task
plan
code output
diff
review
fix output
final summary
metadata
```

## User Commands

Initial commands:

```bash
asgard init
asgard profile login <provider> <profile-name>
asgard profile token <provider> <profile-name>
asgard profile list
asgard agent add <agent-name> --profile <profile-name> --model <model>
asgard agent list
asgard workflow set <workflow> <role> <agent>
asgard workflow show <workflow>
asgard plan "task"
asgard code "task"
asgard review
asgard full "task"
```

Optional later commands:

```bash
asgard runs list
asgard runs show <run-id>
asgard retry <run-id>
asgard fix <run-id>
```

## MVP Scope

The MVP should include:

```text
local CLI
profile config
agent config
workflow role assignment
one subscription profile
one API-token profile
two or more model agents
run folder logging
basic diff capture
clear final summary
```

The MVP should not include:

```text
web UI
database
team accounts
background workers
cloud sync
complex scheduling
hidden account rotation
hidden token usage
```

## Safety Requirements

Asgard should be careful with code changes.

Rules:

```text
Do not run destructive git commands automatically
Do not auto-commit unless the user asks
Do not push unless the user asks
Do not hide model output
Do not hide account usage
Do not hide token usage
Stop if the repo has unexpected changes
Store logs for every run
```

Good:

```text
Use agent A for planning
Use agent B for review
Use agent C for coding
```

Bad:

```text
Keep switching agents when one hits a usage limit
```

## Definition Of Success

The first version is successful when this works:

```bash
asgard full "make a small code change"
```

And Asgard produces:

```text
task
plan
code output
diff
review
fix output
final summary
metadata
```

The user should not need to manually copy text between models, providers, accounts, or token-based tools.
