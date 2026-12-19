# agentsync

One source-of-truth `agents/` directory → fanned out to every AI coding tool, with no per-tool config drift.

`agentsync` is a skill for Claude Code, Codex and OpenCode that **scaffolds and maintains a per-project AI agent system**. You run it inside a project; it generates a single `agents/` source-of-truth directory and sync scripts that fan your agent, skill, and rule definitions out to `.claude/` (Claude Code), `.codex/` (Codex), `.opencode/` (OpenCode), and optionally `.github/` (GitHub Copilot) — plus a shared `.agents/skills/` location.

## The problem

If you use more than one AI coding tool, you end up maintaining the same agent, skill, and rule definitions several times, in several formats, and they drift. agentsync makes one directory the source of truth and treats `.claude/`, `.codex/`, `.opencode/`, and `.github/agents/` as **generated artifacts** that you never hand-edit. Each agent is written **once**, in `agents/roles/<name>.md`, and generated into every tool's native format.

## Two modes

**Bootstrap** (fresh project) scaffolds the `agents/` source-of-truth tree: four single-source role agents (architect, code-reviewer, engineer, librarian), five shared hard rules (no AI attribution, plan before code, scope discipline and a defect bar for reviews, verify with the CLI rather than the editor, and durable references that keep private planning paths out of code and commits), a set of workflow skills, and the sync scripts. It then **analyzes your codebase** to generate a project-specific `<project>-ground-truth` skill, so agents start with real orientation.

**Reconcile** (existing setup) — audits an existing `agents/` setup for: structural gaps (missing agents, surfaces, or rules), sync drift (a tool's generated files were hand-edited or never re-synced), stale ground-truth (documented paths or stack that no longer match the code), and version upgrades or template improvements you haven't picked up, including migrating a pre-0.3.0 per-surface layout to single-source roles. It reports findings first, then applies only what you approve — it never clobbers your customizations.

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

A role file has canonical frontmatter (`name`, `description`, `effort` for reasoning effort, `maxTurns` for the turn cap, `access` for read-only vs write, `surfaces`, `skills`) plus optional per-surface blocks for keys only one tool understands, such as Claude hooks, Codex nicknames, or Copilot handoffs. The project model profile controls generated roles. Your main session keeps its selected model.

The sync scripts use only paths derived from their own location, so the generated `agents/` tree is fully portable — there are no machine-specific paths baked in.

The sync is **merge-safe**: each output dir (`.claude/skills/`, `.agents/skills/`, the agent dirs, …) carries a hidden `.agentsync-manifest` of the entries agentsync owns. Re-syncing prunes only agentsync's own stale entries and leaves anything else — skills or agents another tool or you put there — untouched. agentsync can share a directory with another generator instead of clobbering it.

## Install

### Claude Code plugin

```
/plugin marketplace add sarthak22gaur/agentsync
/plugin install agentsync@agentsync
```

Then, inside any project you want to set up:

```
/agentsync:agentsync
```

### Standalone installation for Codex, OpenCode or Claude Code

From a checkout you intend to keep, choose one or more clients. No marketplace or Claude installation is required.

```bash
bash install.sh codex opencode
# Optional standalone Claude installation if you do not use the plugin
bash install.sh claude
```

The installer links the complete skill to each selected directory. Pulling changes in the checkout updates the links' contents. Avoid installing the same skill twice in a client. OpenCode also discovers shared Codex skills and Claude skills on some configurations.

| Client | Skill directory | Start a new session in the target project and enter |
|---|---|---|
| Codex | `~/.agents/skills/agentsync` | `Use the agentsync skill to set up this project for Codex only` |
| OpenCode | `$XDG_CONFIG_HOME/opencode/skills/agentsync` (defaults under `~/.config`) | `Use the agentsync skill to reconcile this project for OpenCode` |
| Claude Code | `~/.claude/skills/agentsync` | `/agentsync` |

Installation selects where you can invoke the skill. Select project outputs separately during setup. To unlink before moving the checkout, run `bash install.sh --remove codex opencode` with the same clients. Existing files and links from other installations are protected.

## Quickstart

1. `cd` into the project (or multi-repo workspace root) you want to set up.
2. Invoke AgentSync using the instructions for your client above.
3. Answer a few inputs — project name, one-line description, languages (inferred from manifests), base branch (defaults to `main`), and which tool surfaces you want. Sensible defaults are offered for all of them.
4. agentsync scaffolds `agents/`, generates a `<project>-ground-truth` skill from your codebase, and runs the first sync.
5. Review `agents/roles/*.md` and the generated ground-truth skill, tweak anything, and re-run `bash agents/scripts/sync_agents.sh`.

From then on: **edit `agents/`, run the sync, and commit** `agents/` plus whatever generated output `OUTPUT_TRACKING` tells git to track.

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
- **Reasoning effort and turn caps** are set per role (`effort`, `maxTurns`): `high` effort for architect, reviewer, and engineer, and `medium` for the librarian. A role that omits them gets `high` and 150 turns (60 if read-only).
- **Optional skills**: `swarm` and `port` are opt-in; `diagnosing-bugs`, `cleanup-loop`, and `handoff` are on by default. Declined ones are recorded in `SKILLS_DECLINED` so reconcile doesn't keep offering them.
- **Base branch** defaults to `main` (`develop` if a `develop` branch already exists).
- **Rules** are opinionated and meant to be edited or dropped if they don't fit your workflow.
- **Surfaces**: Claude, Codex, and OpenCode are on by default. Drop any you don't use, or add GitHub Copilot (opt-in).
- **Hand-written agents for one tool** can sit in `agents/<surface>/agents/`. They're copied verbatim.

## Configuration

`agents/agentsync.conf` (sourced by the sync scripts; bootstrap writes it):

```sh
AGENTSYNC_VERSION="0.5.0"          # stamped by agentsync; drives version-aware reconcile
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

In OpenCode try “Plan using the Codex architect” or “Review using both.” The latter requests parallel independent `code-reviewer-fable` and `code-reviewer-astra` runs. Check both results before relying on the verdict. These are instructions, not a guarantee that the model will delegate. Reviewer permission prompts are not a process sandbox.

## Verification

Run `python3 tests/smoke.py` with Python 3.11+, then `claude plugin validate .`. Test project discovery in a trusted workspace with `codex debug prompt-input`, `opencode debug agents` and `opencode api skill.list --param "location[directory]=$PWD"`. A role mentioned in AGENTS.md does not prove that Codex exposes named dispatch. Check the active delegation interface.

## Warnings and disclaimers

- **Reconcile mode is new and lightly tested.** Always review the findings report before applying anything, apply changes incrementally, and keep your `agents/` directory under version control so you can diff and revert. Bootstrap mode is the more exercised path.
- **Works for me — no support guarantees.** This is a personal project shared as-is under the MIT license. No warranty, no commitment to respond to issues or PRs, no promise of backward compatibility across versions. Read the code before running it against a repo you care about.

## License

MIT — see [LICENSE](LICENSE).
