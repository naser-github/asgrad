# Asgard Implementation Plan

## Build Order

Build Asgard in small layers.

```text
1. Create basic CLI
2. Add config paths
3. Add profile config
4. Add agent config
5. Add workflow role assignment
6. Add run folder creation
7. Add one subscription CLI adapter
8. Add one API-token adapter
9. Add git diff capture
10. Add full workflow engine
11. Add safety checks
12. Test with one subscription profile and one token profile
13. Add multiple profiles for the same provider
```

## Phase 1: CLI Shell

Create the basic command entry point.

Commands:

```text
asgard init
asgard profile list
asgard agent list
asgard workflow show <name>
asgard full "task"
```

Files:

```text
asgard.py
asgard/
  cli.py
  config.py
  paths.py
```

Goal:

```text
The CLI runs.
The config folder is created.
Commands can read and write config.
```

## Phase 2: Config Model

Create config for providers, profiles, agents, and workflows.

Example:

```toml
[profiles.openai-main]
provider = "openai"
access = "subscription"
home = "~/.asgard/accounts/openai-main"

[profiles.deepseek-main]
provider = "deepseek"
access = "api_token"
token_env = "DEEPSEEK_API_KEY"

[agents.openai-coder]
profile = "openai-main"
model = "gpt-5"
instructions = "You are the coder."

[agents.deepseek-reviewer]
profile = "deepseek-main"
model = "deepseek-reasoner"
instructions = "You are the reviewer."

[workflows.full.roles]
planner = "claude-planner"
coder = "openai-coder"
reviewer = "deepseek-reviewer"
fixer = "openai-coder"
```

Goal:

```text
Profiles are separate from agents.
Agents are separate from roles.
Roles can be changed without changing profiles.
```

## Phase 3: Profile Isolation

Subscription profiles need isolated config.

Example account folders:

```text
~/.asgard/
  accounts/
    anthropic-subscription-main/
    openai-subscription-main/
    openai-subscription-second/
    deepseek-token-main/
    openai-token-main/
  config.toml
```

Possible CLI isolation:

```bash
CLAUDE_CONFIG_DIR=~/.asgard/accounts/anthropic-subscription-main claude -p "make a plan"
CODEX_HOME=~/.asgard/accounts/openai-subscription-main codex exec "implement the plan"
```

If tool-specific config dirs are not enough, test isolated `HOME` per profile.

API-token profiles should use explicit token config.

Preferred first version:

```text
token_env = "DEEPSEEK_API_KEY"
```

Do not store raw tokens in run logs.

## Phase 4: Run Folder

Every run gets its own folder.

Example:

```text
.asgard/runs/<run-id>/
  task.md
  plan.md
  code.md
  diff.patch
  review.md
  fix.md
  final.md
  meta.json
```

Goal:

```text
Nothing is hidden.
Every handoff is saved.
```

## Phase 5: Provider Adapters

Add one adapter interface.

```text
AgentRunner.run(agent, prompt, run_context) -> AgentResult
```

Add two first adapter types:

```text
CLI adapter
API-token adapter
```

CLI adapter examples:

```bash
claude -p "task"
codex exec "task"
```

API adapter examples:

```text
DeepSeek API
OpenAI API
Anthropic API
```

Goal:

```text
Asgard does not care if an agent uses a subscription CLI or an API token.
It only calls the right adapter.
```

## Phase 6: Workflow Engine

Implement the first workflow.

```text
planner agent -> writes plan.md
coder agent -> edits repo
git diff -> writes diff.patch
reviewer agent -> writes review.md
fixer agent -> edits repo
final summary -> writes final.md
```

Goal:

```text
asgard full "task" runs one full agent process.
```

## Phase 7: Safety

Add safety checks.

```text
Stop on unexpected dirty git state
Do not auto-commit
Do not auto-push
Show which agent is running
Show whether API-token access is being used
Save raw model output
Never log raw tokens
```

Goal:

```text
The user always knows what changed, which agent ran, and which access method was used.
```

## Phase 8: Role Editing

Add commands to change role assignments.

```bash
asgard workflow set full planner deepseek-agent
asgard workflow set full coder openai-main-agent
asgard workflow set full reviewer claude-agent
asgard workflow show full
```

Goal:

```text
The user can change which model agent does which role at any time.
```

## Phase 9: Multi-Account Support

Add more profiles for the same provider.

Example:

```text
openai-main subscription profile
openai-second subscription profile
openai-token API profile
```

Goal:

```text
Multiple accounts from the same company work side by side.
Each one is explicit.
No hidden rotation.
```

## Main Risks

The main unknowns:

```text
Codex profile isolation
Claude profile isolation
safe token storage
provider API differences
how to pass repo context cleanly
how to prevent hidden account rotation
```

These must be tested before advanced features.
