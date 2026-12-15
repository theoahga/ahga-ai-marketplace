# AGENTS.md

Tool-agnostic instructions for any AI coding assistant working in this repository.

## What this repository is

A collection of reusable agents and skills. The content is plain Markdown and does not depend on a specific tool. The `.claude-plugin/` manifests are only an adapter for Claude Code's plugin marketplace.

## Layout

```text
plugins/<plugin>/
  agents/ahga-<name>.md           Agent: Markdown with name + description frontmatter
  skills/ahga-<name>/SKILL.md     Skill: Markdown with name + description frontmatter
  skills/ahga-<name>/templates/   Optional files that the skill copies or reads
  skills/ahga-<name>/scripts/     Optional scripts that the skill runs
  .claude-plugin/plugin.json      Claude Code adapter (ignore for other tools)
.claude-plugin/marketplace.json   Claude Code adapter (ignore for other tools)
```

| Plugin | Scope |
| --- | --- |
| `ahga-ai-plugin` | General development work, usable in any project |
| `ahga-platform-plugin` | Building and operating the ahga platform (private portal and public sites); names start with `ahga-platform-` |

## Conventions

- Every agent and every skill is named `ahga-<name>` (lowercase kebab-case). The `name` in the frontmatter equals the file name (agent) or folder name (skill). Names are unique across plugins.
- This repository is public. Do not add secrets, personal data or domain names that are not registered yet.
- Frontmatter uses only `name` and `description`. Do not add tool-specific fields (for example tool allowlists, model selection or hooks) to the shared files.
- Instructions describe goals and steps in plain language. Do not reference a specific assistant, its tool names or its slash commands in the body of an agent or a skill.
- A script that reads data of a specific tool (for example its session history) is an adapter: name the tool in its file name and header, keep it next to the skill in `scripts/`, and let the skill pick the script without naming the tool. Scripts use only the standard library of their language and send nothing over the network.
- Write every file in this repository in English. A skill may tell the assistant to write its output in another language, such as the language of the project where it runs (for example, commit messages).
- Do not commit or push unless asked.

## Adding a component

Follow `plugins/ahga-ai-plugin/skills/ahga-add-component/SKILL.md`.
