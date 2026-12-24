# Contributing

This is a personal project shared as-is. Issues and PRs are welcome but not guaranteed a response.

## Layout

- `skills/agentsync/SKILL.md` — the driver logic (bootstrap, reconcile and fleet modes).
- `skills/agentsync/templates/` — the canonical scaffold copied into a target project's `agents/` directory.
- `skills/agentsync/scripts/fleet.sh` — read-only project discovery and drift check for fleet mode. Not copied into projects.
- `.claude-plugin/` — plugin and marketplace manifests.
- `package.json`, `.opencode-plugin/` — OpenCode plugin entrypoint.

## Editing templates

The templates under `skills/agentsync/templates/` are the source of truth for what a scaffolded project gets. Placeholders use `{{PROJECT_NAME}}`, `{{PROJECT_DESCRIPTION}}`, `{{BASE_BRANCH}}`, `{{LANGUAGES}}`, `{{REPO_SHAPE}}` and are substituted at scaffold time.

## Before opening a PR

- For a release, bump the version in both `.claude-plugin/` manifests, `package.json` and `SKILL.md`. Raise "Last version with project changes" in `SKILL.md` only if projects need to change. The smoke test checks that they match.
- Run `bash -n` on any shell script you touch.
- Run `claude plugin validate .` to confirm the manifests still parse.
- Run `python3 tests/smoke.py` for bootstrap, re-sync, role overrides, profile migration and collision checks.
- Smoke-test a bootstrap into a throwaway temp dir and confirm `.claude/`, `.codex/`, `.opencode/`, and `.agents/skills/` populate. Do not commit the throwaway.
- No AI attribution in commit messages.
