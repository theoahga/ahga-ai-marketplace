---
name: ahga-bump-plugin-version
description: Increments the version of each plugin changed by a pull request, once per branch, choosing major, minor or patch from the changes. Use when the user wants to bump, increment or update a plugin version, or when a pull request is about to be created or updated in this repository.
---

# Bump plugin versions for a pull request

The version of a plugin lives in `plugins/<plugin>/.claude-plugin/plugin.json`. Users only receive an update when that version changes, so every pull request MUST bump it exactly once for each plugin it changes.

## Steps

1. **Find the changed plugins.** Find the main branch (`main` unless the repository says otherwise). List the changes with `git diff --name-only main...HEAD`, and add the uncommitted and untracked files. A plugin is changed when a file under `plugins/<plugin>/` changed. If no plugin changed, report it and stop.
2. **Handle each changed plugin** with the steps below.
3. **Read the current version.** Read the `version` field of its `plugin.json`. It MUST follow `MAJOR.MINOR.PATCH` (digits only, for example `0.1.0`). If it does not, stop and ask the user.
4. **Check whether this branch already set the version.** Read the same field from the main branch with `git show main:plugins/<plugin>/.claude-plugin/plugin.json`.
   - If the file does not exist there, the plugin is new. Keep its initial version.
   - If the value differs from the current one, the branch has already bumped it. Do not bump again.
   - If the value is the same, continue.
5. **Choose the increment from the changes to this plugin.** Read the commit subjects and bodies that touch it (`git log main..HEAD -- plugins/<plugin>`), and its uncommitted changes. Use the highest level that applies:
   - **major**: a breaking change, marked by `!` after the type (for example `feat!:`) or by a `BREAKING CHANGE:` footer. Reset minor and patch to `0`.
   - **minor**: a new agent or skill, or a `feat:` commit. Reset patch to `0`.
   - **patch**: anything else, such as fixes, documentation or refactoring.
   If the changes do not make the level clear, use patch and say so in the report.
6. **Write the new version.** Change only the `version` value in `plugin.json`, keeping the file's formatting. Do not change `marketplace.json`, which has no version field.
7. **Check the file.** Confirm that the file is still valid JSON and that `version` holds the new value.
8. **Report.** For each plugin, give the old and new versions, the increment chosen and why. Remind the user that the change must be part of the pull request's commit. Do not commit or push unless the user asks.

Write everything in English, except the report, which follows the user's language.
