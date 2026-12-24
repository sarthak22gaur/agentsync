# agentsync

One source-of-truth `agents/` directory → fanned out to every AI coding tool, with no per-tool config drift.

`agentsync` is a skill for Claude Code, Codex and OpenCode that **scaffolds and maintains a per-project AI agent system**. You run it inside a project; it generates a single `agents/` source-of-truth directory and sync scripts that fan your agent, skill, and rule definitions out to `.claude/` (Claude Code), `.codex/` (Codex), `.opencode/` (OpenCode), and optionally `.github/` (GitHub Copilot) — plus a shared `.agents/skills/` location.

## The problem

If you use more than one AI coding tool, you end up maintaining the same agent, skill, and rule definitions several times, in several formats, and they drift. agentsync makes one directory the source of truth and treats `.claude/`, `.codex/`, `.opencode/`, and `.github/agents/` as **generated artifacts** that you never hand-edit. Each agent is written **once**, in `agents/roles/<name>.md`, and generated into every tool's native format.

## Three modes

**Bootstrap** (fresh project) scaffolds the `agents/` source-of-truth tree: four single-source role agents (architect, code-reviewer, engineer, librarian), five shared hard rules (no AI attribution, plan before code, scope discipline and a defect bar for reviews, verify with the CLI rather than the editor, and durable references that keep private planning paths out of code and commits), a set of workflow skills, and the sync scripts. It then **analyzes your codebase** to generate a project-specific `<project>-ground-truth` skill, so agents start with real orientation.

**Reconcile** (existing setup) — audits an existing `agents/` setup for: structural gaps (missing agents, surfaces, or rules), sync drift (a tool's generated files were hand-edited or never re-synced), stale ground-truth (documented paths or stack that no longer match the code), and version upgrades or template improvements you haven't picked up, including migrating a pre-0.3.0 per-surface layout to single-source roles. It reports findings first, then applies only what you approve — it never clobbers your customizations.

**Fleet** (every project at once) finds all the agentsync projects on your machine, asks for one confirmation, and reconciles each of them in parallel. See [Update every project at once](#update-every-project-at-once).

### Skills

| Skill | What it does | Installed |
|---|---|---|
| `grill-plan` | Stress-test a plan, interactively or as an adversarial pass | always |
| `grill-converge` | Harden a high-stakes plan: grill rounds against architect amendments, then one independent peer gate | always |
| `orchestrate` | Drive an approved plan through engineer → code-reviewer, phase by phase, committing as it goes | always |
| `diagnosing-bugs` | Build a red-capable feedback loop, then reproduce, minimise, hypothesise, instrument, and fix with a regression test (ships a human-in-the-loop script template) | by default |
| `cleanup-loop` | Audit → triage → fix → verify against concrete criteria until clean | by default |
| `handoff` | Write a compact handoff document before a context reset or compaction | by default |
| `swarm` | Run a lane-structured plan as a coordinator plus parallel lane sessions in git worktrees, with a merge protocol, interface change requests, and a ledger | opt-in |
| `port` | Port behavior from a source system into this codebase: tests first, an idiom map, a semantic-traps checklist, and a port log | opt-in |
| `<project>-ground-truth` | Project orientation, generated from your codebase | always |

Skills with project-specific parts (verification commands, test isolation, the idiom map) carry `<fill in: …>` markers. agentsync fills the ones it can ground in your code and lists the rest.

## How it works

```
agents/                      # ← you edit here (source of truth)
  AGENTS.md                  # workspace guide → root AGENTS.md (roles table + rules injected)
  agentsync.conf             # surfaces, CLAUDE.md location, tracking policy, Codex options
  roles/    { architect.md, code-reviewer.md, engineer.md, librarian.md }   # one file per agent
  rules/    { *.md }         # shared hard rules
  skills/   { grill-plan/, orchestrate/, diagnosing-bugs/, …, <project>-ground-truth/ }
  claude/   { CLAUDE.md, settings.json }
  codex/    { configs/ }
  scripts/  { gen_agents.sh, sync_*.sh }

bash agents/scripts/sync_agents.sh
        │
        ├── .claude/      (Claude Code: agents, skills, rules, CLAUDE.md, settings.json)
        ├── .codex/       (Codex: agents/*.toml, config.toml)
        ├── .opencode/    (OpenCode: agents)
        ├── .github/      (GitHub Copilot: agents, skills) — if enabled
        ├── .agents/skills/  (shared skills: Codex, OpenCode, Copilot)
        └── AGENTS.md     (read by Codex, OpenCode, Copilot)
```

A role file has canonical frontmatter (`name`, `description`, `effort` for reasoning effort, `maxTurns` for the turn cap, `surfaces`, `skills`) plus optional per-surface blocks for keys only one tool understands, such as Claude hooks, Codex nicknames, or Copilot handoffs. The project model profile controls generated roles. Your main session keeps its selected model.

The sync scripts use only paths derived from their own location, so the generated `agents/` tree is fully portable — there are no machine-specific paths baked in.

The sync is **merge-safe**: each output dir (`.claude/skills/`, `.agents/skills/`, the agent dirs, …) carries a hidden `.agentsync-manifest` of the entries agentsync owns. Re-syncing prunes only agentsync's own stale entries and leaves anything else — skills or agents another tool or you put there — untouched. agentsync can share a directory with another generator instead of clobbering it.

## Install

Install AgentSync once per machine in each client you want to use to run it. **Bootstrap each project once**, from any one of those clients. You choose which project configurations to generate during bootstrap.

If you use Claude Code and Codex today, follow the first two sections and skip to [Quickstart](#quickstart). You can [add OpenCode later](#add-opencode-later).

### Claude Code

Run these commands one at a time inside Claude Code:

```text
/plugin marketplace add sarthak22gaur/agentsync
/plugin install agentsync@agentsync
```

Start a fresh Claude Code session in the target project and run `/agentsync:agentsync`. When prompted, specify the clients you want to configure.

### Codex

Run in a terminal:

```bash
codex plugin marketplace add sarthak22gaur/agentsync
codex plugin add agentsync@agentsync
```

Open the project in a new Codex session. Select AgentSync from the `$` skill picker or use the [example prompt](#quickstart). Both marketplace installs use the repository's default branch, `main`.

### OpenCode

Run in a terminal:

```bash
opencode plugin add github:sarthak22gaur/agentsync#main
```

This adds AgentSync to your global OpenCode configuration. Because it follows the `main` branch, OpenCode keeps it up to date. Remove it with `opencode plugin remove github:sarthak22gaur/agentsync#main`.

OpenCode also discovers skills in `~/.config/opencode/skills`, `~/.agents/skills` and `~/.claude/skills`. If AgentSync already appears in your skill list, remove that copy first so you don't keep two versions.

Start a new OpenCode session in the **target project** and ask:

> Use the agentsync skill to bootstrap this project for OpenCode only. Analyze the codebase and verify the generated agents and skills.

### Standalone installation and updates

Instead of a plugin, you can link the skill from a permanent checkout:

```bash
mkdir -p ~/.local/share/agentsync
git clone https://github.com/sarthak22gaur/agentsync.git ~/.local/share/agentsync/main
cd ~/.local/share/agentsync/main
```

Choose one installation method per client to avoid duplicates. From the checkout, run any of the following:

```bash
bash install.sh opencode       # ~/.config/opencode/skills/agentsync
bash install.sh codex          # ~/.agents/skills/agentsync
bash install.sh claude         # ~/.claude/skills/agentsync
bash install.sh codex opencode claude  # all three together
```

Invoke the standalone Claude skill with `/agentsync`. Codex and OpenCode use the same prompts as above. Run `git pull --ff-only` in the checkout to update linked skills. Before moving the checkout, run `bash install.sh --remove codex opencode claude` with just the clients you linked. The installer refuses to replace unrelated files or links.

## Quickstart

Open the project root (or the workspace root for multiple repositories) in one client. For a new project using Claude Code and Codex, invoke AgentSync as described above and give it this request:

> Use the agentsync skill to bootstrap this project for Claude Code and Codex only. Use the subscriptions model profile, analyze the codebase, generate the project ground-truth skill, and verify the first sync.

The default selection includes OpenCode, so specify **Claude Code and Codex only** if you want to leave it out. Confirm the project description, languages, base branch and optional skills. The resulting `agents/agentsync.conf` should contain `SURFACES="claude codex"`.

Review `agents/roles/` and `agents/skills/<project>-ground-truth/SKILL.md`. The first sync writes `.claude/`, `.codex/`, shared skills in `.agents/skills/` and root `AGENTS.md`. Open fresh sessions in both clients to check discovery.

For subsequent edits, change the source files under `agents/` and run this from the project root:

```bash
bash agents/scripts/sync_agents.sh
```

Review the diff and commit `agents/` plus the generated outputs selected by `OUTPUT_TRACKING`.

### Add OpenCode later

To invoke AgentSync in OpenCode itself, follow the [OpenCode installation steps](#opencode). In any client with AgentSync installed, open the existing project and ask:

> Use agentsync to reconcile this project. Keep Claude Code and Codex enabled, add OpenCode, preserve my customizations, and show me the proposed changes before applying them.

After approval and sync, check `SURFACES="claude codex opencode"` in `agents/agentsync.conf` and verify that OpenCode discovers the roles and skills under `.opencode/`. Use reconcile whenever you want to bring an existing project up to date after upgrading AgentSync.

### Update every project at once

After upgrading AgentSync, start one session from the folder that holds your projects and run `/agentsync:agentsync all` in Claude Code, or ask in any client:

> Use agentsync to update all my projects.

It lists the projects it found, asks once which to update, then runs one worker per project. Each worker merges the new version into that project, keeps your customizations, re-syncs and checks the result. Anything that needs your judgment is deferred and listed at the end. Nothing is committed, so you can review each project's diff.

It skips projects with uncommitted changes in agent files, pre-0.3.0 layouts, linked worktrees, extra clones, and copies that aren't in git. A project whose generated files were edited by hand is left untouched and reported, because a sync would overwrite the edit.

To see the list without updating anything, run this from a checkout:

```bash
bash skills/agentsync/scripts/fleet.sh list            # searches your home directory
bash skills/agentsync/scripts/fleet.sh list ~/projects # or only these folders
```

To change the default search, create `~/.config/agentsync/fleet.conf`:

```text
root ~/projects
skip ~/projects/archive
```

## Example: a generated `agents/` tree

Bootstrapping a project named `acme-api` produces:

```
agents/
├── AGENTS.md
├── README.md
├── agentsync.conf
├── roles/
│   ├── architect.md
│   ├── code-reviewer.md
│   ├── engineer.md
│   └── librarian.md
├── rules/
│   ├── no-commit-attribution.md
│   ├── durable-references.md
│   ├── plan-before-code.md
│   ├── scope-discipline.md
│   └── verify-with-cli.md
├── skills/
│   ├── grill-plan/SKILL.md
│   ├── grill-converge/SKILL.md     # ← harden a plan: grill rounds + one independent peer gate
│   ├── orchestrate/SKILL.md        # ← drive a plan: engineer → reviewer per phase
│   ├── diagnosing-bugs/            # ← SKILL.md + scripts/hitl-loop.template.sh
│   ├── cleanup-loop/SKILL.md
│   ├── handoff/SKILL.md
│   └── acme-api-ground-truth/      # ← generated by analyzing the codebase
│       └── SKILL.md
├── claude/
│   ├── CLAUDE.md
│   └── settings.json               # ← turns off Claude Code's commit/PR attribution
├── codex/
│   └── configs/base.toml
└── scripts/
    ├── _lib.sh
    ├── apply_gitignore.sh
    ├── gen_agents.sh
    ├── sync_agents.sh
    ├── sync_claude.sh
    ├── sync_codex.sh
    ├── sync_github.sh
    └── sync_opencode.sh
```

Running `sync_agents.sh` then produces `.claude/`, `.codex/`, `.opencode/`, `.agents/skills/`, a root `AGENTS.md`, and `.github/` if the GitHub surface is enabled.

## Defaults are defaults, not requirements

agentsync ships opinions, but they're all overridable:

- **Four role agents** (architect / code-reviewer / engineer / librarian) are a starting taxonomy. Add, remove, rename, or split them (e.g. backend/frontend engineers). Each is one file under `agents/roles/`.
- **Models** follow the subscription profile for new projects. Existing projects can opt in by copying the model settings from the current template.
- **Reasoning effort and turn caps** are set per role (`effort`, `maxTurns`): `high` effort for architect, reviewer, and engineer, and `medium` for the librarian. A role that omits them gets `high` and 150 turns.
- **Permissions**: every role has full permissions. A role is a persona, so "the reviewer doesn't edit" is an instruction, not an enforced limit. Claude and Copilot agents get every tool, Codex agents inherit the session's sandbox, and OpenCode agents allow every action, including `git push`, without asking. To restrict one role, set `tools` / `disallowedTools`, `sandbox_mode` or `permissions` in that surface's block.
- **Optional skills**: `swarm` and `port` are opt-in; `diagnosing-bugs`, `cleanup-loop`, and `handoff` are on by default. Declined ones are recorded in `SKILLS_DECLINED` so reconcile doesn't keep offering them.
- **Base branch** defaults to `main` (`develop` if a `develop` branch already exists).
- **Rules** are opinionated and meant to be edited or dropped if they don't fit your workflow.
- **Surfaces**: Claude, Codex, and OpenCode are on by default. Drop any you don't use, or add GitHub Copilot (opt-in).
- **Hand-written agents for one tool** can sit in `agents/<surface>/agents/`. They're copied verbatim.

## Configuration

`agents/agentsync.conf` (sourced by the sync scripts; bootstrap writes it):

```sh
AGENTSYNC_VERSION="0.6.0"          # stamped by agentsync; drives version-aware reconcile
SURFACES="claude codex opencode"   # any of: claude codex opencode github
CLAUDE_MD_TARGET=".claude/CLAUDE.md"   # or "CLAUDE.md" for the repo root
OUTPUT_TRACKING="root-docs"        # all | root-docs | none
CODEX_EXEC_PREFIX=""               # e.g. "direnv exec ." — set at bootstrap when an .envrc exists
SKILLS_DECLINED=""                 # optional skills reconcile shouldn't offer again, e.g. "swarm port"
CODEX_REGISTER_ROLES="no"          # "yes" only for older Codex that doesn't auto-discover .codex/agents/
```

`OUTPUT_TRACKING` decides which generated output git tracks. agentsync keeps a delimited block in your `.gitignore` to match and leaves the rest of the file alone. `all` commits everything. `root-docs` (the default) commits the entrypoint docs (`CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`) and gitignores the bulky regenerable dirs (`.claude/`, `.codex/`, `.opencode/`, `.github/agents/`, `.github/skills/`, `.agents/`). `none` gitignores all generated output, so only `agents/` is tracked.

`CODEX_EXEC_PREFIX` exists because Codex's shells don't load a project's direnv/Nix environment, so tools look missing. When it's set, generated Codex agents route commands through the prefix.

## Prior art and how this differs

The multi-harness fan-out idea is not new. [**wshobson/agents**](https://github.com/wshobson/agents) is a mature project with the same core architecture — "one source-of-truth, five harnesses" — authoring agents/skills once in Markdown and compiling them to harness-native config via `make generate HARNESS=<tool>`. If you want a large, curated **catalog of ready-made agents** portable across Claude Code, Codex, Cursor, Gemini, and Copilot, use that.

agentsync is a different tool for a different job. It is a **project generator and maintainer**, not an agent library:

- It does **not** ship a fixed catalog of agents to drop in.
- It **scaffolds a per-project agent system** and generates a ground-truth skill by analyzing *your* codebase, so the agents are oriented to your repo from the start.
- It has a **reconcile mode** that keeps an existing setup honest over time — auditing for gaps, sync drift, and stale ground-truth — which is a maintenance loop, not a one-shot generation.

In short: wshobson/agents distributes agents; agentsync bootstraps and maintains *your project's* agent system.

## Subscription routing

Set `MODEL_PROFILE="subscriptions"` in `agents/agentsync.conf` and run `bash agents/scripts/sync_agents.sh`. Check access first using Claude Code’s `/model`, `codex debug models` and `opencode models`. Connect Claude Agent and OpenAI with ChatGPT sign-in in OpenCode. The generator never changes credentials.

| Work | Claude Code | Codex | OpenCode |
|---|---|---|---|
| Mechanical edits | Sonnet | GPT-6.2 Sol | Claude Agent Sonnet |
| Everyday engineering | Opus | GPT-6.2 Sol | Claude Agent Opus |
| Complex engineering, architecture, review | Fable | GPT-6.3 Astra | Claude Agent Fable or OpenAI GPT-6.3 Astra |
| Librarian | Sonnet | GPT-6.2 Sol | Claude Agent Sonnet |

The Claude aliases follow the signed-in account. Change `CLAUDE_FAST`, `CLAUDE_STANDARD`, `CLAUDE_STRONG`, `CODEX_STANDARD` and `CODEX_STRONG` centrally. The old default and `MODEL_PROFILE="inherit"` omit automatic pins and variants. Explicit role model blocks take precedence and disable automatic variants for that role on that surface. Copilot keeps its model picker.

In OpenCode try “Plan using the Codex architect” or “Review using both.” The latter requests parallel independent `code-reviewer-fable` and `code-reviewer-astra` runs. Check both results before relying on the verdict. These are instructions, not a guarantee that the model will delegate. Reviewers have full permissions and are told not to edit.

## Verification

Run `python3 tests/smoke.py` with Python 3.11+, then `claude plugin validate .`. Test project discovery in a trusted workspace with `codex debug prompt-input`, `opencode debug agents` and `opencode api skill.list --param "location[directory]=$PWD"`. A role mentioned in AGENTS.md does not prove that Codex exposes named dispatch. Check the active delegation interface.

## Warnings and disclaimers

- **Reconcile mode is new and lightly tested.** Always review the findings report before applying anything, apply changes incrementally, and keep your `agents/` directory under version control so you can diff and revert. Bootstrap mode is the more exercised path.
- **Works for me — no support guarantees.** This is a personal project shared as-is under the MIT license. No warranty, no commitment to respond to issues or PRs, no promise of backward compatibility across versions. Read the code before running it against a repo you care about.

## License

MIT — see [LICENSE](LICENSE).
