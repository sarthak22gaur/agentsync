#!/bin/bash
# Find every agentsync project on this machine and check it before an update.
# Never changes a project. Bash 3.2 and BSD tools.
#
#   fleet.sh list [root ...]     one TSV row per setup (see SKILL.md, Mode C)
#   fleet.sh drift <source_dir>  generated files that differ from what the
#                                project's own sync would write (exit 3 if any)
#
# Without roots, `list` reads ${XDG_CONFIG_HOME:-~/.config}/agentsync/fleet.conf:
#   root <dir>    search here (repeatable; default: your home directory)
#   skip <dir>    ignore this directory and everything below it
set -euo pipefail
export GIT_OPTIONAL_LOCKS=0   # git status must not rewrite a project's index

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/agentsync/fleet.conf"

usage() { echo "Usage: fleet.sh list [root ...] | drift <source_dir>" >&2; exit 2; }

# Read a setting without sourcing the project's conf: listing runs no project code.
conf_get() {
    [[ -f "$1/agentsync.conf" ]] || return 0
    sed -n "s/^$2=[\"']\{0,1\}\([^\"'#]*\).*/\1/p" "$1/agentsync.conf" | tail -1 | sed 's/[[:space:]]*$//'
}

# Prints -1, 0 or 1 for <a> older than, equal to or newer than <b>.
version_cmp() {
    awk -v a="$1" -v b="$2" 'BEGIN {
        split(a, x, "."); split(b, y, ".")
        for (i = 1; i <= 3; i++) if (x[i] + 0 != y[i] + 0) { print (x[i] + 0 < y[i] + 0) ? -1 : 1; exit }
        print 0
    }'
}

# Physical path of a directory, expanding a leading ~ from fleet.conf.
real_dir() {
    local p="$1"
    case "$p" in "~") p="$HOME" ;; "~/"*) p="$HOME/${p#??}" ;; esac
    (cd "$p" 2>/dev/null && pwd -P)
}

# Prints "<status>\t<note>" for one source dir.
classify() {
    local src="$1" version="$2" root top cmp
    root="$(dirname "$src")"
    top="$(git -C "$src" rev-parse --show-toplevel 2>/dev/null || true)"
    if [[ -z "$top" ]]; then
        printf 'unversioned\tnot in a git repository, so changes could not be reverted\n'; return
    fi
    # The source dir belongs to the project's repo, or is its own repo inside a
    # multi-repo workspace. Anything deeper is a fixture or a staged copy.
    if [[ "$top" != "$root" && "$top" != "$src" ]]; then
        printf 'nested\tinside %s\n' "$top"; return
    fi
    if [[ "$(cd "$src" && cd "$(git rev-parse --git-dir)" && pwd -P)" != \
          "$(cd "$src" && cd "$(git rev-parse --git-common-dir)" && pwd -P)" ]]; then
        printf 'worktree\tlinked worktree; picks the update up from its main checkout\n'; return
    fi
    cmp="$(version_cmp "${version:-0}" "$SKILL_VERSION")"
    if [[ "$cmp" == 1 ]]; then
        printf 'newer\tstamped by a newer agentsync than %s; update the skill first\n' "$SKILL_VERSION"; return
    fi
    # Releases that change only the skill itself leave projects up to date.
    if [[ "$(version_cmp "${version:-0}" "$PROJECT_VERSION")" != -1 ]]; then printf 'current\t-\n'; return; fi
    local dirty
    dirty="$(git -C "$src" status --porcelain -- . 2>/dev/null)"
    if [[ "$top" == "$root" ]]; then
        dirty="$dirty$(git -C "$root" status --porcelain -- .gitignore AGENTS.md CLAUDE.md \
            .claude .codex .opencode .agents .github/agents .github/skills 2>/dev/null)"
    fi
    if [[ -n "$dirty" ]]; then
        printf 'dirty\tuncommitted changes in files agentsync would touch\n'; return
    fi
    # A newer project without roles/ chose to have none; only old stamps need migrating.
    if [[ ! -d "$src/roles" && "$(version_cmp "${version:-0}" 0.3.0)" == -1 ]]; then
        printf 'legacy\tpre-0.3.0 layout; the roles migration needs its own reconcile\n'; return
    fi
    printf 'ready\t-\n'
}

list() {
    local -a roots=() skips=()
    local kind path dir src
    if [[ -f "$CONFIG" ]]; then
        while read -r kind path || [[ -n "$kind" ]]; do
            case "$kind" in
                ""|"#"*) continue ;;
                root|skip) ;;
                *) echo "Unknown entry in $CONFIG: $kind" >&2; exit 2 ;;
            esac
            if ! dir="$(real_dir "$path")"; then
                echo "  ! $CONFIG: no such directory: $path" >&2; continue
            fi
            if [[ "$kind" == skip ]]; then skips+=("$dir")
            elif [[ $# -eq 0 ]]; then roots+=("$dir"); fi
        done < "$CONFIG"
        # Never widen the search to all of $HOME because the configured roots are gone.
        if [[ $# -eq 0 && ${#roots[@]} -eq 0 ]] && grep -q '^[[:space:]]*root[[:space:]]' "$CONFIG"; then
            echo "None of the roots in $CONFIG exist" >&2; exit 1
        fi
    fi
    for path in "$@"; do
        dir="$(real_dir "$path")" || { echo "No such directory: $path" >&2; exit 1; }
        roots+=("$dir")
    done
    [[ ${#roots[@]} -gt 0 ]] || roots=("$(real_dir "$HOME")")

    WORK="$(mktemp -d "${TMPDIR:-/tmp}/agentsync-fleet.XXXXXX")"
    trap 'rm -rf "$WORK"' EXIT
    # Hidden directories hold plugin caches and generated output, never a source tree.
    find "${roots[@]}" -mindepth 1 \
        \( -type d \( -name '.*' -o -name node_modules -o -name Library \) -prune \) -o \
        -type f \( -name agentsync.conf -o -path '*/scripts/sync_agents.sh' \) -print \
        > "$WORK/found" 2> "$WORK/errors" || true
    if [[ -s "$WORK/errors" ]]; then
        echo "  ! $(wc -l < "$WORK/errors" | tr -d ' ') directories could not be read, so projects there are missing. First: $(head -1 "$WORK/errors")" >&2
    fi

    sed -e 's|/scripts/sync_agents\.sh$||' -e 's|/agentsync\.conf$||' "$WORK/found" | sort -u |
    while IFS= read -r src; do
        [[ -f "$src/scripts/sync_agents.sh" ]] || continue
        for dir in ${skips[@]+"${skips[@]}"}; do
            [[ "$src/" == "$dir/"* ]] && continue 2
        done
        local version state origin
        version="$(conf_get "$src" AGENTSYNC_VERSION)"
        [[ "$version" == "{{"* ]] && continue   # agentsync's own templates
        state="$(classify "$src" "$version")"
        origin="$(git -C "$src" config --get remote.origin.url 2>/dev/null || true)"
        # Sort key: shallowest path first, so a staging clone never outranks the original.
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(printf '%s' "$src" | tr -cd / | wc -c | tr -d ' ')" \
            "${origin:--}" "${state%%$'\t'*}" "${version:--}" \
            "$(git -C "$src" branch --show-current 2>/dev/null | grep . || echo -)" \
            "$(conf_get "$src" MODEL_PROFILE | grep . || echo inherit)" "$src" "${state#*$'\t'}"
    done | sort -t "$(printf '\t')" -k1,1n -k7,7 > "$WORK/rows"

    printf 'status\tversion\tbranch\tprofile\tsource\tnote\n'
    awk -F '\t' -v OFS='\t' '
        $3 !~ /^(unversioned|nested|worktree)$/ && $2 != "-" {
            if ($2 in first) { $3 = "duplicate"; $8 = "another clone of " first[$2] }
            else first[$2] = $7
        }
        { print $3, $4, $5, $6, $7, $8 }
    ' "$WORK/rows" | sort -t "$(printf '\t')" -k1,1 -k5,5
}

# Does agentsync own this generated file in the live project? Entries another
# tool or the user wrote are preserved by the sync, so they are not drift.
owned() {
    local root="$1" rel="$2" dir entry manifest
    case "$rel" in
        .claude/settings.json) dir=.claude; entry=settings.json ;;
        .*/agents/*|.*/skills/*|.*/rules/*)
            dir="$(printf '%s' "$rel" | cut -d/ -f1,2)"; entry="$(printf '%s' "$rel" | cut -d/ -f3)" ;;
        *) return 0 ;;
    esac
    [[ ! -L "$root/$dir/$entry" ]] || return 1
    manifest="$root/$dir/.agentsync-manifest"
    # Syncs older than the manifest owned the whole directory: report, don't assume.
    [[ -f "$manifest" || "$entry" == settings.json ]] || return 0
    grep -qxF -- "$entry" "$manifest" 2>/dev/null
}

drift() {
    local src root name rel found=0
    src="$(real_dir "$1")" && [[ -f "$src/scripts/sync_agents.sh" ]] || {
        echo "Not an agentsync source directory: $1" >&2; exit 1; }
    root="$(dirname "$src")"; name="$(basename "$src")"
    WORK="$(mktemp -d "${TMPDIR:-/tmp}/agentsync-drift.XXXXXX")"
    trap 'rm -rf "$WORK"' EXIT
    mkdir "$WORK/project"
    cp -R "$src" "$WORK/project/$name"
    rm -rf "${WORK:?}/project/$name/.git"
    if ! bash "$WORK/project/$name/scripts/sync_agents.sh" > "$WORK/log" 2>&1; then
        echo "The project's current sync fails:" >&2; cat "$WORK/log" >&2; exit 1
    fi
    (cd "$WORK/project" && find . -type f ! -path "./$name/*" ! -name .agentsync-manifest ! -path ./.gitignore) |
        sed 's|^\./||' | sort > "$WORK/generated"
    while IFS= read -r rel; do
        [[ -f "$root/$rel" ]] || continue   # never synced; nothing to lose
        owned "$root" "$rel" || continue
        cmp -s "$WORK/project/$rel" "$root/$rel" && continue
        found=1
        diff -u -L "sync would write: $rel" -L "live: $rel" "$WORK/project/$rel" "$root/$rel" || true
    done < "$WORK/generated"
    [[ $found -eq 0 ]] || exit 3
    echo "No drift in $root"
}

SKILL_VERSION="$(sed -n 's/^\*\*This skill is agentsync `\([0-9.]*\)`.*/\1/p' "$SKILL_DIR/SKILL.md")"
PROJECT_VERSION="$(sed -n 's/^\*\*Last version with project changes: `\([0-9.]*\)`.*/\1/p' "$SKILL_DIR/SKILL.md")"
[[ -n "$SKILL_VERSION" && -n "$PROJECT_VERSION" ]] || { echo "Cannot read the skill version from $SKILL_DIR/SKILL.md" >&2; exit 1; }

case "${1:-}" in
    list) shift; list "$@" ;;
    drift) [[ $# -eq 2 ]] || usage; drift "$2" ;;
    *) usage ;;
esac
