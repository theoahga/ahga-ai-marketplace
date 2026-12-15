# Ahga AI Plugin

A tool-agnostic collection of agents and skills, written as plain Markdown. It also ships as a Claude Code plugin marketplace (`ahga`).

## Contents

### `ahga-ai-plugin`

General development work, usable in any project.

| Component | Type | Purpose |
| --- | --- | --- |
| `ahga-agent` | Agent | Main agent that routes each request to the matching `ahga-*` skill or agent |
| `ahga-specbook` | Agent | Write, organize or review capability specifications in `spec/` |
| `ahga-commit-message` | Skill | Write a commit message from staged changes |
| `ahga-branch` | Skill | Create a branch named `<story>/<type>-<description>` |
| `ahga-pull-request` | Skill | Write a pull request title and description from branch changes |
| `ahga-add-component` | Skill | Add a new `ahga-*` agent or skill to this repository |
| `ahga-bump-plugin-version` | Skill | Increment the version of each changed plugin once per pull request |
| `ahga-detect-patterns` | Skill | Detect repeated actions across sessions and propose skills, agents or context files to capture them |

### `ahga-platform-plugin`

Building and operating the ahga platform: a private portal made of microservices and public sites, self-hosted on one Kubernetes cluster and one domain.

| Component | Type | Purpose |
| --- | --- | --- |
| `ahga-platform-architect` | Agent | Guard the platform architecture and route platform work |
| `ahga-platform-architecture` | Skill | Architecture rules: portal and public sites, services, authentication, data, domains |
| `ahga-platform-new-service` | Skill | Create a microservice with contract, tests, image and manifests |
| `ahga-platform-kubernetes` | Skill | Hardened Kubernetes manifests, with templates |
| `ahga-platform-gitops` | Skill | Deployment with Flux and secrets encrypted with SOPS |
| `ahga-platform-security-review` | Skill | Security review of a service, a change or the manifests |

Every component is named `ahga-<name>`.

## Structure

```text
AGENTS.md                           Conventions for any AI assistant
plugins/
  <plugin>/                         ahga-ai-plugin, ahga-platform-plugin
    agents/ahga-<name>.md           Agents (name + description frontmatter)
    skills/ahga-<name>/SKILL.md     Skills (name + description frontmatter)
    skills/ahga-<name>/scripts/     Optional scripts; one that reads a specific tool's data names it
    .claude-plugin/plugin.json      Claude Code adapter
.claude-plugin/marketplace.json     Claude Code adapter
```

The agent and skill files use only `name` and `description` in their frontmatter and do not reference any specific assistant, so they can be reused as they are.

## Use with any tool

Copy or link the files from `plugins/<plugin>/agents/` and `plugins/<plugin>/skills/` into the location your tool reads agents or skills from. Check your tool's documentation for that location and for the frontmatter fields it accepts.

## Use with Claude Code

```text
/plugin marketplace add theoahga/ahga-ai-marketplace
/plugin install ahga-ai-plugin@ahga-ai-marketplace
/plugin install ahga-platform-plugin@ahga-ai-marketplace
```

To try it from a local clone, replace `theoahga/ahga-ai-marketplace` with the folder path. Components are then invoked as `<plugin>:ahga-<name>`.

To use `ahga-agent` as the main agent of a session:

```bash
claude --agent ahga-ai-plugin:ahga-agent
```

To make it the default for a project, set `"agent": "ahga-ai-plugin:ahga-agent"` in `.claude/settings.json`.

## Adding a component

Follow `plugins/ahga-ai-plugin/skills/ahga-add-component/SKILL.md`, or ask your assistant to use the `ahga-add-component` skill.

To validate the Claude Code adapter:

```bash
claude plugin validate .
```

Bump `version` in `plugins/<plugin>/.claude-plugin/plugin.json` for every plugin a pull request changes, following `plugins/ahga-ai-plugin/skills/ahga-bump-plugin-version/SKILL.md`: users only receive an update when the version changes.
