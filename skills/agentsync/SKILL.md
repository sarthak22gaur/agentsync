---
name: agentsync
description: Bootstrap OR reconcile a multi-surface agent/skill system in any project. On a fresh project, scaffolds a source-of-truth agents/ directory with single-source role files (architect, code-reviewer, engineer, librarian) generated for Claude Code, Codex, OpenCode, and GitHub Copilot, shared hard rules, the grill-plan / grill-converge / orchestrate / diagnosing-bugs / cleanup-loop / handoff skills (plus opt-in swarm and port), and sync scripts, then analyzes the codebase to generate a project ground-truth skill. On a project that already has a setup, audits it for gaps, sync drift, stale ground-truth, and version upgrades, then updates it in place without clobbering customizations. Can also find every agentsync project on the machine and update them all in one run. Use when starting a new project, onboarding agents into an existing one, refreshing an existing agent setup, or updating all agentsync projects at once.
argument-hint: "[project-name | all] — project-name defaults to basename of cwd; all updates every agentsync project"
---

# agentsync

Bootstrap an agent/skill system in any project from a single source-of-truth `agents/` directory plus sync scripts that fan it out to `.claude/`, `.codex/`, `.opencode/`, `.github/`, the shared `.agents/skills/`, and the root `AGENTS.md`.

Resolve `templates/` beside this SKILL.md in every client. For a Claude plugin the directory is `${CLAUDE_PLUGIN_ROOT}/skills/agentsync/templates/`. Use the installed skill's real directory when symlinked. Do not edit the plugin cache.

**This skill is agentsync `0.6.0`.** (Release chore: bump this string with every version.) Bootstrap stamps it into `agents/agentsync.conf` as `AGENTSYNC_VERSION`. On reconcile, compare the project's stamped version with this one. If this one is newer, apply the intervening versions' enhancements (see [Upgrades by version](#upgrades-by-version)) and re-stamp.

**Last version with project changes: `0.6.0`.** (Release chore: raise this only when the release's ledger entry asks projects to change something.) A project stamped with this version or later is up to date. Don't touch it just to move the stamp.

## How the source of truth is shaped

- `roles/<name>.md`: **one file per agent.** Canonical frontmatter (`name`, `description`, `effort`, `maxTurns`, `surfaces`, `skills`) plus optional per-surface blocks (`claude:`, `codex:`, `opencode:`, `github:`) holding keys only that tool understands. `scripts/gen_agents.sh` derives each tool's native file from it. This replaces the pre-0.3.0 layout of four hand-kept copies per agent, which drifted apart.
- `rules/*.md`: shared hard rules. They go to `.claude/rules/` and are injected into the root `AGENTS.md`, which Codex, OpenCode, and Copilot read. Claude-only rules can live in `claude/rules/`.
- `skills/<name>/SKILL.md` (plus any files beside it, such as `scripts/`): shared skills, fanned out to `.claude/skills/`, `.agents/skills/`, and `.github/skills/` (frontmatter trimmed to portable keys for the non-Claude targets).
- `claude/agents/`, `codex/agents/`, `opencode/agents/`, `github/agents/` (all optional): hand-written, verbatim, single-surface agents. A verbatim file wins over a generated one with the same name.

### Permissions

Roles are personas with full permissions. Generated agents carry no tool, sandbox or permission limits: Claude and Copilot agents get every tool, Codex agents inherit the session's sandbox, and OpenCode agents allow every action. What a role does and doesn't do (the reviewer reports, the architect designs) lives in its prose. Don't add restrictions unless the user asks. If they do, use the native key in that role's surface block.

### Model policy

New projects default to `MODEL_PROFILE="subscriptions"`. Check enabled clients and their available models with Claude Code /model, `codex debug models` and `opencode models`. Model choices belong in agentsync.conf. Claude uses sonnet, opus and fable. Codex uses gpt-6.2-sol and gpt-6.3-astra. OpenCode uses claude-agent and openai with those accounts. Copilot keeps its own selection. Do not log tokens, change accounts or substitute a billing provider. If required models are unavailable, explain the gap and offer `inherit` or configured alternatives.

Omitted profiles retain inheritance. Keep explicit per-surface role models and verbatim files. A surface model override suppresses automatic variants for that role. Preserve effort, maxTurns and skills. Always check which variants the active client actually exposes.

---

## Preflight — Choose Mode

Run bootstrap and reconcile in the current client. Use its own file, shell and question tools or ask in chat. No other client is required. Honor explicit output selections, including Codex alone or OpenCode alone. Skip questions, hooks, model probes and verification for disabled clients. If a selected client is unavailable, verify its files and report live discovery as untested.

0. **All projects at once?** Go to **Mode C: Fleet** if the user asks for all/every project (`all`, "update all my repos"). Also go there if they named no project and cwd is only a folder of projects: no `.git/`, no source-of-truth dir of its own, and two or more projects below it that have one. In that case pass cwd as the search root.
1. Confirm cwd is the target project root (or the workspace root for a multi-repo workspace).
2. **Detect mode by checking for an existing setup.** The source-of-truth dir is usually `agents/`, but users sometimes rename it (e.g. `<project>-agents/`, kept as its own repo inside a multi-repo workspace). Treat any immediate subdir holding `agentsync.conf` or `scripts/sync_agents.sh` as the source of truth, and use its real name wherever this skill says `agents/`.
   - Found → **Mode B: Reconcile** (jump to the Reconcile section).
   - Native roles exist in `.codex/agents/`, `.opencode/agents/`, `.claude/agents/` or `.github/agents/` without a source tree, with no source-of-truth dir → the project was set up by hand. Tell the user, and offer to adopt it into the source-of-truth model via Reconcile (use the existing native definitions as seeds and ask about conflicts). Get explicit approval before moving anything.
   - Neither exists → **Mode A: Bootstrap** (continue below).
3. Detect repo shape:
   - cwd has `.git/` → **single-repo** layout (templates land in `./agents/`)
   - cwd has no `.git/` but immediate subdirs do → **multi-repo workspace** (templates land in `./agents/` at the workspace root, beside the sub-repos)
   - Neither → ask the user.

---

# Mode A: Bootstrap (fresh project)

## Step 1 — Gather inputs

Ask the user for the following. Offer defaults, and batch the questions unless one is genuinely ambiguous.

| Input | Default | Notes |
|---|---|---|
| `project_name` | basename of cwd, kebab-cased | Used in the `<project>-ground-truth` skill name and in READMEs |
| `project_description` | (ask) | One sentence: what the project is |
| `primary_languages` | inferred from manifest files | e.g. `python`, `typescript`, `go`, `rust` |
| `base_branch` | `main` | `develop` if a `develop` branch already exists. In a multi-repo workspace, check each repo: they can differ, and then the ground-truth should list them per repo |
| `surfaces` | `claude codex opencode` | Any of `claude codex opencode github`. `github` (Copilot) is opt-in |
| `claude_md_target` | `.claude/CLAUDE.md` | Offer root `CLAUDE.md` as the alternative |
| `repo_shape` | detected | `single` or `multi` |
| `skills` | `diagnosing-bugs cleanup-loop handoff` on; `swarm` and `port` off | Opt-in: `swarm` (parallel lane sessions in git worktrees, worth it only for large lane-structured plans) and `port` (porting behavior from another system or language). `grill-plan`, `grill-converge`, and `orchestrate` are always installed |

Use the model policy above unless the user requests other models.

Detect, don't ask:
- **Environment loader.** If the project root or any sub-repo has an `.envrc` (direnv/Nix), set `CODEX_EXEC_PREFIX="direnv exec ."` in `agentsync.conf`. Codex shells don't load it, so without the prefix agents conclude tools are "not installed". Also add a short **Environment** section to `agents/AGENTS.md`: tools come from the direnv environment; for one-shot commands use `cd <repo> && direnv exec . <cmd>`; retry through the prefix before concluding a tool is missing.
- **TypeScript project references.** If a root `tsconfig.json` has `"files": []` plus `references`, the `verify-with-cli` rule's `tsc -b` caveat applies. Make sure the ground-truth names `tsc -b` (or the build script) as the type-check command, never `tsc --noEmit`.

Language inference: `pyproject.toml`/`requirements.txt` → python; `package.json` → typescript (with `tsconfig.json`) or javascript; `Cargo.toml` → rust; `go.mod` → go; `Gemfile` → ruby; several → list all.

---

## Step 2 — Copy and render templates

Copy the agentsync templates directory into `<workspace-root>/agents/`, renaming `AGENTS.md.tmpl` → `AGENTS.md` and `README.md.tmpl` → `README.md`. Substitute placeholders in every text file:

| Placeholder | Replacement |
|---|---|
| `{{PROJECT_NAME}}` | `project_name` |
| `{{PROJECT_DESCRIPTION}}` | `project_description` |
| `{{BASE_BRANCH}}` | `base_branch` |
| `{{LANGUAGES}}` | comma-joined `primary_languages` |
| `{{REPO_SHAPE}}` | `single` or `multi` |
| `{{SURFACES}}` | space-joined `surfaces` |
| `{{AGENTSYNC_VERSION}}` | this skill's version (see top) |

Then:
- Delete `agents/codex/` if `codex` isn't a selected surface, and `agents/claude/` if `claude` isn't. Leave the role files alone: `SURFACES` decides what gets generated.
- Delete `agents/skills/<name>/` for each optional skill the user didn't select, and its line from the **Skills** list in `agents/AGENTS.md`. Record declined opt-in skills in `SKILLS_DECLINED` in `agentsync.conf`, so reconcile doesn't offer them again.
- Some skills carry `<fill in: …>` markers for project specifics (verification commands, test isolation, the idiom map). After Step 3, fill each one you can ground in the ground-truth skill, a manifest, or the code. Leave the rest as markers and list them in the report. Never invent a value.
- In `agents/agentsync.conf`, set `CLAUDE_MD_TARGET`, `OUTPUT_TRACKING` (default `root-docs`), and `CODEX_EXEC_PREFIX` if Step 1 detected an environment loader.
- In a **multi-repo workspace**, keep the `base.toml` note that `codex` must be launched from the workspace root. Codex treats the nearest `.git` as the project root, so launching inside a sub-repo skips workspace-level config.
- `chmod +x agents/scripts/*.sh`. The scripts also call each other via `bash`, so a lost exec bit doesn't break the sync.

**Optional: post-edit type-check reminder (Claude).** When the project has a CLI type-check, you may add a deterministic hook to the engineer role's `claude:` block so every edit to a matching source file reminds the agent to run it. It must be a `command` hook, filtered by path, that exits 0. A `prompt` (LLM-judged) hook with no path filter fires on every edit and can stop the agent mid-task. PostToolUse **plain stdout never reaches the model**, so emit the reminder as `additionalContext` JSON:

```yaml
claude:
  hooks:
    PostToolUse:
      - matcher: "Edit|Write"
        hooks:
          - type: command
            command: |
              jq -r '.tool_input.file_path // empty' | grep -qE '\.tsx?$' && printf '%s' '{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"Reminder: run `npx tsc -b` in the edited package before reporting done."}}' || true
```

Adjust the path regex and command per project (`jq` required). Offer this; don't add it silently.

---

## Step 3 — Generate the project ground-truth skill

This is the load-bearing step. Don't skip it, and don't bloat it.

Read, in this order:
- `README.md` at the project root (if it exists)
- Top-level manifest files (`pyproject.toml`, `package.json`, etc.)
- For multi-repo: each sub-repo's README and manifest
- The top-level directory tree (`ls` at the root, no recursion)
- The `docs/` directory listing, if it exists

Synthesize a single skill file at `agents/skills/{{project_name}}-ground-truth/SKILL.md`. Use this exact template:

```markdown
---
name: {{project_name}}-ground-truth
description: Architecture, repo layout, stack, commands, and conventions for {{project_name}}. Use for orientation before any non-trivial work in this project.
---

# {{Project Name}} Ground Truth

{{one-paragraph project description — what it is, who uses it, the core capability}}

## Repos / Layout

{{For single-repo: top-level directory roles. For multi-repo: each sub-repo's purpose and its default branch. One line each, no fluff.}}

## Primary Stack

- **{{language/framework}}**: {{1-line role}}
- ...

## Commands

{{The authoritative CLI commands per repo/package: install, type-check, lint, test, build. Verify each exists in the manifest. These are what agents run to verify work.}}

## Entry Points

{{Key files an engineer touches first when implementing a feature. Cite `path:line` where possible.}}

## Conventions

{{Project-specific norms detected from code/README: base branch, lockfile policy, test runner, formatter. Skip if unknown.}}

## What This Skill Is Not

Live code behaviour, current bug list, or in-flight work. For those, read the code or the relevant plan/issue.
```

**Anti-bloat rules** (agents read this skill constantly, so keep it dense):
- No marketing prose.
- Every line carries information. If a section has nothing concrete, omit it.
- No invention. If you can't ground a claim in the README, a manifest, or the directory tree, leave it out.
- Cap it at ~80 lines unless the project genuinely has more than 5 sub-repos.
- Lead the `description` with what the skill covers and when to use it. Runtimes truncate skill listings, and the start of the description is what survives.

If the project has clearly distinct domains (e.g. `frontend/` + `backend/`), you MAY generate up to 2 additional `agents/skills/<area>-patterns/SKILL.md` files with the same discipline, covering only conventions specific to that area. Stop at 1 ground-truth plus up to 2 patterns.

If the project has distinct areas with their own engineer/reviewer needs, you MAY suggest splitting a role (e.g. `backend-engineer` / `frontend-engineer`) by copying its role file. `orchestrate` routes phases by area. Only do it if the user agrees.

---

## Step 4 — First sync

Before syncing, scan the surface output dirs (`.claude/skills/`, `.agents/skills/`, `.opencode/skills/`, `.github/skills/`, the agent dirs, and `.claude/settings.json`) for content agentsync didn't generate, especially files carrying another tool's "generated by … / do not edit" banner or a foreign manifest. The sync is merge-safe and preserves them, but if another generator co-owns a dir, report it (see "Shared output directories" in Hard Rules).

```
cd <workspace-root>
bash agents/scripts/sync_agents.sh
```

Verify root AGENTS.md and each enabled output. For Codex check `.codex/agents/*.toml` and `.agents/skills/`. For OpenCode check `.opencode/agents/*.md` and `.opencode/skills/`. For Claude check `.claude/agents/`, `.claude/skills/`, `.claude/rules/` and the CLAUDE.md target. For Copilot check `.github/agents/` and `.github/skills/`. If the sync printed `skipped .claude/settings.json`, the user already had one: show them the `attribution` block from `agents/claude/settings.json` and offer to merge it in by hand.

---

## Step 5 — Report

Adapt this report to the enabled clients and actual generated files. Omit disabled clients and unavailable commands.

```
## Agents bootstrapped for {{project_name}}

### Source of truth
- agents/  (agentsync {{AGENTSYNC_VERSION}} — stamped in agents/agentsync.conf)
- roles/ → generated for: <surfaces>

### Agents (4)
- architect, code-reviewer, engineer, librarian

### Skills
- grill-plan, grill-converge, orchestrate
- diagnosing-bugs, cleanup-loop, handoff (unless declined); swarm, port (if selected)
- Unfilled `<fill in: …>` markers: <skill: section, …>   # if any
- {{project_name}}-ground-truth (generated)
- <area>-patterns (if generated)

### Rules (AGENTS.md and enabled client outputs)
- durable-references, no-commit-attribution, plan-before-code, scope-discipline, verify-with-cli

### Models
- Report the active profile, model mappings and unavailable roles. Reasoning effort per role: architect/code-reviewer/engineer high, librarian medium.
- Codex commands run through `<CODEX_EXEC_PREFIX>`   # if set

### Next steps
1. Review agents/roles/*.md and tailor role bodies to {{project_name}}.
2. Review agents/skills/{{project_name}}-ground-truth/SKILL.md, especially the Commands section.
3. Re-run `bash agents/scripts/sync_agents.sh` after every edit under agents/.
4. In a fresh session, verify skill and agent discovery. Check whether named delegation is available before requesting a role by name.
```

---

# Mode B: Reconcile (existing setup)

Goal: bring an existing `agents/` setup back to full health — close gaps, fix sync drift, refresh stale ground-truth — **without clobbering the user's customizations.** The template is the *baseline*, not the *override*. A user-edited agent file is the source of truth for its role description; you only add what's missing and fix what's demonstrably wrong.

This is an **audit → report → approve → apply** loop, not a re-scaffold. Never blind-copy templates over existing files.

## R1 — Inventory the existing setup

Read what's there:
- `agents/agentsync.conf`: the `AGENTSYNC_VERSION` stamp — the agentsync version that last generated/reconciled this project. Absent (or no conf) → treat as pre-`0.2.3`, the earliest. Compare it to this skill's version (top of file): if this skill is newer, every intervening version's [Upgrades by version](#upgrades-by-version) entry is in scope.
- `agents/` tree: which roles (`roles/`) or legacy per-surface agents (`claude/agents/`, `codex/agents/`, …), skills, rules (`rules/`, `claude/rules/`), surfaces (`SURFACES` in the conf), and scripts exist.
- `agents/skills/*-ground-truth/SKILL.md`: the current ground-truth.
- The synced targets: `.claude/`, `.codex/`, `.opencode/`, `.github/`, `.agents/skills/`, root `AGENTS.md`.

## R2 — Audit against six gap classes

Compare and collect findings. Do NOT fix yet.

**1. Structural gaps** — diff the live `agents/` tree against the template baseline in the agentsync templates directory:
- Missing role agents (e.g. template has `engineer`, project lacks it).
- Missing surfaces (e.g. project has `claude/` + `codex/` but not `opencode/`, and the user wants all three). `github/` is opt-in — only flag it as missing if the user uses Copilot.
- Read `agents/agentsync.conf` if present: a root-`CLAUDE.md` layout (`CLAUDE_MD_TARGET="CLAUDE.md"`) is intentional, not sync drift. Under `OUTPUT_TRACKING=none`/`root-docs`, a gitignored output dir (`.claude/` etc.) being absent or untracked is expected — never flag it as a missing surface.
- `.gitignore` agentsync block drifts from `OUTPUT_TRACKING` → propose re-applying the policy (the re-sync fixes it).
- Missing shared rules (`durable-references`, `no-commit-attribution`, `plan-before-code`, `scope-discipline`, `verify-with-cli`), in `rules/` (or, pre-0.3.0, `claude/rules/`).
- Missing template skills: each `templates/skills/<name>/` absent from `agents/skills/`. Skip any listed in `SKILLS_DECLINED`. Before calling one missing, check whether the project has its own version under another name (a `<project>-port` skill, a `debug` skill with the same phases): treat that as a customization and offer only the sections it lacks, never a second copy. Offer `diagnosing-bugs`, `cleanup-loop`, and `handoff` as recommended, and `swarm` and `port` as opt-in.
- Unfilled `<fill in: …>` markers in installed skills: offer to fill the ones the code or ground-truth can ground.
- Legacy per-surface agents with no `roles/` → propose the 0.3.0 migration to single-source roles (see the ledger).
- Missing or outdated sync scripts (compare script bodies; flag if the template script has fixes the local one lacks).
- A role present in one surface but not another (legacy layout), or per-surface copies of one agent whose directives have drifted apart. This is the main argument for migrating to `roles/`.

**2. Sync drift** — does each target match its source?
- Run the sync into a scratch copy of the project, or diff the generated output against the current targets. A generated file that differs from what the sync would write means someone edited the target directly (anti-pattern) or forgot to sync. A common case is a model or effort bumped by hand in `.claude/agents/*.md`.
- Flag direct-target edits explicitly — those edits will be lost on next sync and must be back-ported into `agents/` first.

**3. Stale generated content** — re-analyze the codebase (same reads as Mode A Step 3) and diff reality against generated content.

*Ground-truth skill:*
- Documented paths/modules/dirs that no longer exist → stale, propose removal.
- New top-level dirs, sub-repos, or stack components not documented → gap, propose addition.
- Stack/version/base-branch changes (manifest diff) → propose update.
- Entry points cited with `path:line` that have moved → re-anchor.

*`agents/AGENTS.md` and `agents/claude/CLAUDE.md` — derived fields only:* re-derive the generated fields (project description, `Languages:`, base branch, agent roster table) and diff against what each file currently holds. Propose refreshing only the fields that drifted. This is a surgical field refresh — preserve all hand-written prose, never rewrite the file.

**4. Version upgrades & content drift** — the templates improve across versions:
- **Version-gated:** if the project's `AGENTSYNC_VERSION` (R1) is older than this skill, walk the [Upgrades by version](#upgrades-by-version) ledger and collect every entry newer than the stamp — new directives, effort/model changes, etc. These are concrete, known enhancements to apply.
- **Ad-hoc drift:** also catch directives present in the current template roles, rules, and skills that the project lacks but that aren't tied to a version bump.
- In both cases the action is **merge** the addition in, preserving the user's project-specific role prose — never wholesale overwrite.

**5. Foreign artifacts** — things that look agentsync-installed but are not in the template set:
- Git hooks, scripts, or config stamped with "agentsync" attribution that no agentsync version ships (e.g. a `.git/hooks/pre-commit` calling a nonexistent `check_sync.sh`). Check untracked locations like `.git/hooks/` — they survive `git restore` and outlive prior runs.
- **Report these, do not adopt or repair them.** Never invent the missing file an orphaned artifact references. See the Artifact guardrail in Hard Rules.

**6. Co-owned surface dirs** — another generator writing into a dir agentsync also writes:
- Skills/agents in `.claude/skills/`, `.agents/skills/`, `.opencode/skills/`, `.github/skills/`, etc. that carry another tool's "generated by … / do not edit" banner, or a foreign manifest the other tool maintains. The sync preserves them (merge-safe), but the other tool may delete agentsync's skills on its next run.
- **Report the co-ownership and the reciprocal-clobber risk** so the user decides. See "Shared output directories" in Hard Rules.

## R3 — Report

Present a single findings table before touching anything:

```markdown
## Reconcile findings for {{project_name}}

### Structural gaps
- [ ] <missing item> → <proposed action>

### Sync drift
- [ ] <target> diverges from <source> — <direct edit? / unsynced?> → <action>

### Stale generated content
- [ ] <ground-truth claim, or AGENTS.md/CLAUDE.md derived field> no longer matches code → <propose edit>

### Version upgrades (AGENTSYNC_VERSION <stamp> → <this version>)
- [ ] <version>: <enhancement from the ledger> → <propose merge>

### Content drift (template improvements)
- [ ] <agent/skill> missing <directive> → <propose merge>

### Foreign artifacts (report only — do not adopt)
- [ ] <artifact> looks agentsync-installed but ships in no version → flag for the user to remove

### Co-owned surface dirs (report only)
- [ ] <dir> also written by <other generator> → merge-safe sync preserves it, but their tool may delete agentsync's skills; user decides

### Nothing to do
- <list what's already healthy>
```

Ask the user which findings to apply. Default recommendation: apply all structural gaps and sync-drift back-ports; apply stale-ground-truth and content-drift edits only with the diff shown.

## R4 — Apply (only approved findings)

- **Structural gaps**: copy the missing template file into `agents/`, render placeholders. A new skill gets its whole directory (`scripts/` included), a line in the `agents/AGENTS.md` **Skills** list, and its `<fill in: …>` markers filled where grounded. A skill the user declines goes into `SKILLS_DECLINED`. Never copy over an existing skill directory: an existing skill with the template's name is a customization, so merge in only missing sections, with the diff shown. For a new surface, add it to `SURFACES` (plus `codex/configs/` for Codex).
- **Sync drift from direct-target edits**: back-port the target's edit into the `agents/` source first, then re-sync (so the edit survives). Confirm with the user which version wins if both diverged.
- **Stale ground-truth**: edit the ground-truth skill surgically. Same anti-bloat discipline as Mode A — remove dead claims, add only grounded new ones, cap length. Never pad.
- **Stale AGENTS.md/CLAUDE.md fields**: edit the source (`agents/AGENTS.md`, `agents/claude/CLAUDE.md`) — only the drifted derived fields — then re-sync. Leave hand-written prose untouched.
- **Version upgrades & content drift**: merge each approved enhancement into the existing role (or legacy agent) file. Keep the user's role prose, insert the missing directive, and apply the effort change. Show the diff.
- **Migration to `roles/`** (0.3.0): for each agent, write `roles/<name>.md` whose body starts from the most complete existing variant (usually the Claude one), folding in any directive only another surface's copy had. Carry each surface's native-only keys into its block: Claude `color`/`maxTurns`/`hooks`, Codex `nickname_candidates`, OpenCode `temperature`/`steps`/`color`, Copilot `handoffs`/`argument-hint`. Map `effort`/`model_reasoning_effort` to `effort` (and a shared `maxTurns`/`steps` to `maxTurns`). Drop tool, sandbox and permission restrictions (see Permissions). Remove the migrated per-surface files only after a scratch sync shows equivalent output, and show the user the before/after for one agent first. Agents that exist on one surface only can stay as verbatim per-surface files.
- **Re-stamp**: once the approved version upgrades are applied, set `AGENTSYNC_VERSION` in `agents/agentsync.conf` to this skill's version (create the conf if the project lacked one). If the user declined some upgrades, do **not** advance the stamp past them — leave it at the newest version whose upgrades are fully applied, so the rest resurface next run.
- **Never** overwrite a customized agent's role description wholesale. When a template stub and a customized file conflict, the customization wins for prose; the template wins only for newly-added hard rules, and only with user sign-off.

## R5 — Re-sync and report

```
bash agents/scripts/sync_agents.sh
```

Then report what changed (including the `AGENTSYNC_VERSION` stamp before → after), what was intentionally left alone, and any findings the user declined.

---

# Mode C: Fleet (every project in one run)

Goal: one request, one confirmation, then every project updated without opening a session in each. Each project gets the same reconcile as Mode B, run by its own worker, with the decisions that would need a conversation deferred instead of guessed.

`scripts/fleet.sh` sits beside this SKILL.md. It only reads projects. Call it by absolute path.

## F1 — Discover

Run `bash <skill-dir>/scripts/fleet.sh list`, adding any roots the user named. It can take a minute over a home directory. Pass on any warning it prints about unreadable directories: projects there are missing from the list.

| Status | Meaning | Default |
|---|---|---|
| `ready` | older stamp, clean, reconcilable | update |
| `current` | has every project change released so far | skip |
| `dirty` | uncommitted changes in files agentsync would touch | skip until committed |
| `legacy` | pre-0.3.0 per-surface layout | skip; needs Mode B on its own, because the roles migration requires a before/after review |
| `newer` | stamped by a newer agentsync than this skill | skip; this skill is outdated, so tell the user to update it |
| `worktree` | linked worktree of another checkout | skip; it gets the update by merging |
| `duplicate` | another clone of a listed project | skip |
| `nested`, `unversioned` | a copy inside another repo, or not in git | skip |

The user can add a `duplicate` or `nested` project by naming it. Never run on `dirty`, `newer`, `legacy`, `worktree` or `unversioned` in this mode.

## F2 — Confirm once

Show the `ready` projects (path, version, branch) and the skipped ones with reasons. Collapse `nested` and `unversioned` to a count. Point out projects on a non-default branch, since the changes land in that branch's working tree. Then ask everything in one go:

1. Which projects to update (default: all `ready`).
2. For projects whose profile is `inherit`: keep it (default) or adopt the `subscriptions` model profile.
3. If any selected project is stamped older than 0.6.0, say that the update removes every role's tool, sandbox and permission limits, custom ones included, and that OpenCode agents then act without asking, `git push` included. Let the user exclude projects from that change; an exclusion counts as a deferred ledger change.
4. Recommended template skills a project lacks and hasn't declined: leave out (default) or add.

Skip a question that applies to no project, and one the user's request already answered. If the user said not to ask, use the defaults. This confirmation replaces R3's per-project approval, for the F3 scope only. To always ignore a directory or limit the search, offer to write `skip <dir>` or `root <dir>` lines to `~/.config/agentsync/fleet.conf` (under `$XDG_CONFIG_HOME` if set). It is the only file outside the projects this mode may write.

## F3 — One worker per project

Spawn one write-capable subagent per project, in parallel up to the client's limit. Without subagents, do the projects one after another yourself. If the client blocks access outside cwd, report which projects were blocked and suggest starting the session from their common parent directory. Don't work around the block.

Give each worker the absolute paths of this SKILL.md, `scripts/fleet.sh`, the project root and its source dir, the F2 answers, and these instructions:

1. **Drift gate.** Run `fleet.sh drift <source_dir>` before changing anything. Exit 3 means live generated files differ from what the sync would write. The sync would overwrite them, and they are often gitignored, so the edit could not be recovered. Stop without changes and return the diff as `blocked`. Any other failure is `blocked` too.
2. **Audit** with Mode B, R1 and R2.
3. **Apply without asking** only:
   - Ledger entries newer than the stamp, and content drift, where the change is additive or replaces text the project never customized. Merge into customized files and keep the project's prose.
   - `scripts/` and `opencode-routing.md` from the templates. If a script's difference isn't explained by the version gap (check the project's git history for local edits), port that edit onto the new script instead of dropping it.
   - Missing shared rules, conf keys at their defaults, and dead paths or renamed commands in the ground-truth skill that the code proves wrong.
   - The F2 choices.
4. **Defer** everything else, and list it: conflicts between a customization and a template change, removals of project text that no ledger entry calls for, a rule, role or skill the project appears to have left out on purpose (such as a project with no roles), foreign artifacts, co-owned dirs. Never guess an answer the user would have been asked for.
5. **Sync and verify.** Run the project's `sync_agents.sh` twice. Both must succeed and `fleet.sh drift` must then report no drift. Review `git diff` for lost customizations and for changes outside the paths in Hard Rules. On a failure you can't fix, restore the files you changed, and only those, re-sync, and return `failed`.
6. **Re-stamp** under R4's rule: a deferred ledger change holds the stamp back. Optional offers (skills, model profile) don't.
7. **Never commit, stage, stash, push, or switch branches.** Leave the diff in the working tree.
8. Return: status (`updated`, `partial`, `blocked`, `failed`), stamp before → after, what changed, and what was deferred with the reason.

One project's failure doesn't stop the others.

## F4 — Report

Check each result yourself before reporting: read the stamp, and run `git status --short` in the project. A worker with no final report counts as `failed`, not `updated`.

```markdown
| Project | Result | Version | Branch | Deferred |
|---|---|---|---|---|
```

Below the table, list the deferred decisions and blocked diffs per project, so the user can answer them in one reply. Then list the skipped projects. Say that nothing was committed, and offer to commit per project. Commit only if the user asks, following each project's own rules.

---

# Upgrades by version

Reconcile uses this ledger to bring a project generated by an older agentsync up to the running version. For each version newer than the project's `AGENTSYNC_VERSION` stamp, apply its entry below — **merging** into customized files, preserving the user's prose — then advance the stamp (R4). A missing stamp means the project predates this mechanism: treat it as pre-`0.2.3` and apply everything.

**Every release adds an entry here** describing what an existing project should pick up. Keep entries concrete and action-oriented — reconcile follows them literally.

- **0.2.3** — Code-reviewer agents gain a **"Reviewing architect plans"** directive (review plans thoroughly; validate and scrutinize every decision against the actual code, cite `path:line`, no rubber-stamping) and **extra-high reasoning effort**: Claude `effort: xhigh`, Codex `model_reasoning_effort = "xhigh"`. Merge the directive into each surface's code-reviewer (claude / codex / opencode / github), preserving any customized review prose. Codex `base.toml` no longer pins a model — if the project hardcodes a Codex `model` the user didn't deliberately choose, comment it out so Codex uses its own default.
- **0.2.4** — New **orchestrate** skill (`templates/skills/orchestrate/`): drives an approved plan to clean, verified implementation by looping `engineer` → `code-reviewer` → `engineer`, phase by phase, from the main session. Copy it into `agents/skills/orchestrate/` if absent, then re-sync.
- **0.2.5** — **orchestrate is multi-surface.** It shipped in 0.2.4 mistakenly marked Claude-only (a `context:` frontmatter line that trips `is_delegator_skill`), on the wrong assumption that only Claude spawns subagents — Codex and OpenCode do too. Its body is already surface-agnostic ("delegate to the `engineer` / `code-reviewer`"). If `agents/skills/orchestrate/SKILL.md` has a `context:` line, **remove it** and re-sync so the skill fans out to `.agents/skills/` (Codex/OpenCode) and `.github/skills/` (if GitHub is enabled), not just `.claude/`.
- **0.2.6** — **Codex agents are now registered as spawnable roles.** *(Superseded by 0.3.0: current Codex auto-discovers `.codex/agents/*.toml`, so registration is now opt-in via `CODEX_REGISTER_ROLES`. When upgrading from ≤0.2.5 straight to 0.3.0, skip this entry and apply 0.3.0.)* Earlier versions wrote standalone `codex/agents/*.toml` and a comment-only `base.toml`, expecting Codex to auto-discover them. It does not: Codex (≥ 0.137) only spawns a role declared in `.codex/config.toml` under `[agents.<name>]` with a `config_file`, and only in a trusted project — so `spawn_agent` returned `unknown agent_type` and the agents were unusable. Fix: (1) replace `agents/scripts/sync_codex.sh` with the current template — it now rebuilds `.codex/config.toml` from the config fragments **and appends an `[agents.<name>]` registration per agent** (extracting `name`/`description`, `config_file = "agents/<name>.toml"`), and is `compgen`-free for portability; (2) update `agents/codex/configs/base.toml` to the current template — it adds a global `[agents]` block (`max_threads`/`max_depth`), `[features] multi_agent = true`, and header comments explaining the trust requirement and that there's no agent picker (invoke by asking Codex to delegate); (3) re-sync, then confirm `.codex/config.toml` carries an `[agents.<name>]` block for each role. Tell the user to trust the project in Codex if they haven't. Preserve any custom Codex config the user added to `base.toml`. Also add the Codex usage notes to the rendered `AGENTS.md` if absent: a line under **Agents** (no agent picker — invoke by delegating; roles load only when trusted) and one under **Skills** (no per-skill `/` entry — list with `/skills`, invoke by name; trust-gated). Skills themselves need no structural change — they are already auto-discovered under `.agents/skills/`; if `orchestrate` is missing from the AGENTS.md skills list, add it.
- **0.3.0** — **Single-source roles, inherited models, shared rules, and current CLI formats.** Walk these as separate, individually approvable findings:
  1. **Scripts.** Replace `agents/scripts/` with the current templates (adds `gen_agents.sh`; `_lib.sh` gains `stage_agents`, `sync_owned_file`, an allowlist `normalize_skill`, and `sync_skills_normalized`; scripts call each other via `bash`; `apply_gitignore.sh` no longer passes a multi-line value through `awk -v`, which BSD awk rejects). The new scripts still sync a legacy layout unchanged, so this step is safe on its own.
  2. **Conf.** Add `SURFACES` (the surfaces the project uses today), `CODEX_EXEC_PREFIX` (`"direnv exec ."` if the project has an `.envrc`, else empty), and `CODEX_REGISTER_ROLES="no"`. Codex now auto-discovers `.codex/agents/*.toml` — the 0.2.6 claim that it doesn't is outdated — so registrations are opt-in for older Codex releases only.
  3. **Models → inherit.** Remove `model:` lines that match an old template default (Claude `opus`/`sonnet` from ≤0.2.6, an OpenCode model written at bootstrap, any Codex slug) so every surface inherits the session model. If the user deliberately upgraded a model by hand (e.g. a reviewer bumped to the top tier), ask whether to keep that pin or inherit. Keep hand-set `effort`/`maxTurns`.
  4. **Roles migration.** Migrate per-surface agents into `roles/` (see R4 "Migration to `roles/`"). Copilot agents are now generated too; any hand-written `github/agents/*.agent.md` without a role stays verbatim.
  5. **Rules.** Move `claude/rules/no-commit-attribution.md` and `plan-before-code.md` to `rules/` (they now reach every surface through `AGENTS.md`), and add `scope-discipline.md` and `verify-with-cli.md`. Merge, don't overwrite, where the project has its own versions.
  6. **AGENTS.md / CLAUDE.md.** Add the `<!-- agentsync:roles -->` marker under **Agents** (replacing a hand-kept roster table) and `<!-- agentsync:rules -->` under a **Rules** heading. Replace any "Codex: roles are registered" wording with the delegate-by-name note from the template, and list `grill-converge`. In `claude/CLAUDE.md`, drop the agent/skill rosters (the runtime surfaces both; checked-in copies go stale) and keep only orientation, the rule headlines, and the source-of-truth note. Keep all hand-written project prose, such as environment sections.
  7. **Claude settings.** Add `claude/settings.json` with `attribution.commit` / `attribution.pr` set to `""` (the empty string hides them; the settings schema accepts only strings, so `false` is a schema error). If the project already has `.claude/settings.json`, merge the `attribution` block into its source by hand. The sync never overwrites a settings file it doesn't own. `includeCoAuthoredBy` and any `gitCommit`/`pullRequest` keys are deprecated or undocumented: replace them.
  8. **Codex base.toml.** Drop model-slug examples and the `[features] multi_agent` / `[agents] max_threads`/`max_depth` block (multi-agent is on by default, and `max_threads` is now a legacy alias). Keep any custom config the user added.
  9. **Skills.** Replace `orchestrate` and `grill-plan` with the current templates, merging project-specific additions (area routing, test policy, push-after-commit, etc.). Add `grill-converge`. If the project already has its own `grill-converge`, offer the template's shape (a native loop, then one independent peer gate at the end, instead of two engines every round) as a merge.
  10. Re-sync, then confirm: each surface has its agents, `.claude/settings.json` exists (or was reported as skipped), the root `AGENTS.md` contains the roles table and rules, and stale `.codex/AGENTS.md` / `.opencode/AGENTS.md` copies are gone.
- **0.3.1** — **Fix the attribution values.** 0.3.0 shipped `claude/settings.json` with `"commit": false` / `"pr": false`, which the Claude Code settings schema rejects (both keys are strings; an empty string hides the attribution). In `agents/claude/settings.json` (or wherever the project's `attribution` block lives), change any `false` under `attribution.commit` / `attribution.pr` to `""`. In `agents/rules/no-commit-attribution.md`, change the mention of `false` to `""`. Then re-sync.

- **0.4.0** — **New skills, the code-quality ladder, durable references, and per-role effort and turn caps.** Walk these as separate, individually approvable findings:
  1. **New skills.** Offer `diagnosing-bugs` (with `scripts/hitl-loop.template.sh`), `cleanup-loop`, and `handoff` as recommended, and `swarm` and `port` as opt-in, per R2's "Missing template skills" (skip `SKILLS_DECLINED`; merge into a project's own variant instead of adding a second copy). Add `SKILLS_DECLINED=""` to `agentsync.conf`, and record whatever the user declines there.
  2. **Roles.** Merge the engineer's **Code quality** section (the ladder: reuse the codebase, then the stdlib or framework, then an existing dependency, then the minimum code; it governs how, never cuts scope) into every engineer role, adapting rung 2 to the project's stack if the user wants. Merge the reviewer's **Code quality ladder** check, its "concrete failure case / `no concrete case`" sentence, and "grep every caller" into every reviewer role. Keep the user's prose.
  3. **Scripts.** Replace `agents/scripts/gen_agents.sh` with the current template. It reads `effort` (falling back to `tier`) and a top-level `maxTurns`, and defaults to `high` and 150 (60 read-only). A role that already sets `tier` and per-surface `maxTurns` / `steps` generates identical output (per-surface keys still win). A role that set neither now gets the defaults: list those roles for the user before re-syncing. Optionally rename `tier:` to `effort:` and hoist a `maxTurns` shared by the Claude and OpenCode blocks to the top level.
  4. **Rules.** Add `rules/durable-references.md` and remove the "Plans stay private" section from `rules/plan-before-code.md` (it moved and broadened). In `rules/scope-discipline.md`, merge the two new defect-bar paragraphs (security framing isn't a trigger; engine severity is only a suggestion) and "commit reviewed, verified work before escalating". Merge, don't overwrite.
  5. **Skills.** In `orchestrate`, replace "Size the work, then the model" with "Size the work" plus the **Subagent model policy** (Claude subagents inherit one model and their role's effort, never overridden per spawn; tier models only for a client whose spawns take a model, such as Codex, with reviewers and the architect always on the strongest), add the `swarm` pointer, and add the multi-repo peer-gate note. In `grill-converge`, merge the one-subagent-per-round grill, "demand the report", the monotonic 3-round cap, and the multi-repo peer-gate note. In `grill-plan`, merge the "manufacturing a MAJOR" line and the `scope increase` field. Keep project-specific routing and commands.
  6. Re-sync, then confirm the new skills reached `.claude/skills/` and `.agents/skills/` (with `diagnosing-bugs/scripts/`), and the root `AGENTS.md` lists them and carries the `durable-references` rule.
- **0.4.1** — **swarm: how lanes run.** If `agents/skills/swarm/SKILL.md` exists, merge in what it lacks: the "Lanes are sessions, never subagents" paragraph; the `Lane prompt` row in the defaults table; setup steps 5 (**Prompt**) and 6 (**Launch**: a background `claude --bg --name … --permission-mode …` session from the workspace root, with the Codex fallback of user-opened sessions and the ledger as the channel; session IDs recorded in the ledger); the watch/stop line under **Messaging** (`claude agents`, `logs`, `stop`, `attach`); and stopping lane sessions at **Cleanup**. Keep any project-pinned model, effort, or permission mode. Then re-sync.

- **0.5.0** — Refresh the generator, sync scripts and `opencode-routing.md` together. Keep projects without a profile on inheritance unless they opt in. Offer the subscriptions block from the current agentsync.conf. Merge updated peer gates and role guidance, preserving custom prompts. Check for collisions in .opencode/skills and all variant names before syncing. Validate discovery in each installed client and report skipped entries. An explicit dual review requires two distinct successful child results.
- **0.6.0** — **Every role gets full permissions.** Roles are personas now, not sandboxes.
  1. **Scripts.** Refresh `gen_agents.sh` and `sync_agents.sh`, plus `opencode-routing.md`. The new generator ignores `access` and writes no tool, sandbox or permission limits.
  2. **Roles.** In every `roles/*.md`, project-specific roles included, remove `access`, and from the surface blocks remove `tools`, `disallowedTools`, `permissionMode`, `sandbox_mode`, `permission` and `permissions` with their nested lines. Do the same in verbatim `<surface>/agents/` files; an OpenCode one then needs `permissions` allowing `*` on `*`, as the generator writes. These keys still win over the generator, so a leftover one keeps that role restricted. List any restriction that wasn't a template default in the report, so the user can put it back. Keep hooks, colors, models, and the prose about what each role does.
  3. **Wording.** Where the reviewer role says it is read-only, say it reports findings and never edits. Remove `access` from `agents/README.md`.
  4. Re-sync, then confirm no generated agent has a restriction key. The sync overwrites `.claude/settings.json` only if agentsync owns it, and this change needs no edit there.

---

# Hard Rules (all modes)

- Never write outside `agents/`, `.claude/`, `.codex/`, `.opencode/`, `.github/`, `.agents/`, the project's root `AGENTS.md`/`CLAUDE.md` (when `CLAUDE_MD_TARGET` points there)/README, or the agentsync block in the root `.gitignore`. Never edit source code.
- Agents are generated from `roles/` for every enabled surface, Copilot included. Hand-written per-surface files (`claude/agents/`, `codex/agents/`, `opencode/agents/`, `github/agents/`) are copied verbatim and win on a name clash. Don't hand-maintain a per-surface copy of a role that exists in `roles/`.
- Follow the model profile. Never replace project overrides during an upgrade.
- `.claude/settings.json` is written only when agentsync owns it or it doesn't exist. Never overwrite a user's settings file.
- **Bootstrap** never overwrites an existing `.claude/agents/` etc. — if found, switch to Reconcile.
- **Reconcile** never blind-copies templates over customized files. Audit → report → approve → apply. In Mode C the F2 confirmation is the approval, limited to the F3 scope. Customizations win over template prose; templates contribute only missing structure and newly-added hard rules, with sign-off.
- Templates in the agentsync templates directory are read-only at runtime. To evolve them, the user edits there directly.
- No AI attribution in any generated file.
- When in doubt during ground-truth generation or refresh, write less. Stub sections the user can fill in are fine; invented prose is not.

## Artifact guardrail (all modes)

The driver may create **only** these artifacts. Anything else is out of bounds.

**Allowed:**
- Files copied/rendered from the agentsync template set (`templates/**`): the sync scripts, agent/skill/rule templates, `agentsync.conf`, `README`, `AGENTS.md`, and the agentsync block in the root `.gitignore`.
- The generated `<project>-ground-truth` skill and up to two `<area>-patterns` skills (the sanctioned generation step in Step 3 / R3).

**Never:**
- Install git hooks, write anything under `.git/`, or modify git configuration (`core.hooksPath`, etc.).
- Create scripts, config, or tooling that is not in the template set.
- Stamp "agentsync" / "Auto-installed by agentsync" — or any tool attribution — on anything the tool does not actually ship. (The only sanctioned attribution is the "Generated with agentsync" line in the rendered `agents/README.md`.)

**Pre-existing non-template artifacts (reconcile / adoption):**
- If the target project contains an artifact that references a missing agentsync file (e.g. an orphaned `.git/hooks/pre-commit` calling a nonexistent `check_sync.sh`), do **NOT** silently satisfy it by inventing the file. **Report it as a finding and ask.**
- Leftover artifacts from prior runs — especially in untracked locations like `.git/hooks/` that survive `git restore` — must be **surfaced**, not perpetuated. Treat "looks agentsync-installed but isn't in the template set" as a red flag to report, not adopt.
- If a hook (or similar) is genuinely wanted, it belongs in a future template version (tracked, consented, distributed via `core.hooksPath` to a tracked dir) — never improvised at run time.

## Shared output directories (all modes)

agentsync's surface output dirs (`.claude/skills/`, `.claude/agents/`, `.claude/rules/`, `.codex/agents/`, `.agents/skills/`, `.opencode/agents/`, `.opencode/skills/`, `.github/agents/`, `.github/skills/`) and `.claude/settings.json` are not assumed to be exclusively owned by agentsync. Another generator or the user may keep files there too.

- **The sync is merge-safe.** Each managed dir carries a hidden `.agentsync-manifest` listing the entries agentsync owns. On every sync the scripts prune **only** previously-owned entries that left the source, and **never** touch entries they don't own. A skill or agent another tool wrote into a shared dir survives every sync untouched. Do not reintroduce blanket `rm -rf <dir>/*` into any sync script.
- **But agentsync cannot control the other tool.** If another generator owns the same dir (e.g. a product's own `sync-skills` that stamps `generated by … do not edit` banners and deletes anything it didn't write), *its* next run may delete agentsync's skills. agentsync coexisting does not make the other tool coexist.
- **So detect and report co-ownership.** Before the first sync (bootstrap) or during audit (reconcile), scan the surface dirs for content agentsync didn't generate — especially files carrying another tool's "generated by …" / "do not edit" banner, or a foreign manifest/lockfile. If found, report it: name the dir, the other owner, and the reciprocal-clobber risk. Let the user decide; do not silently proceed to share a dir an aggressive cleaner owns.
