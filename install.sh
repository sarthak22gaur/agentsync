#!/usr/bin/env bash
# Link the driver and its templates without depending on any client or marketplace.
set -euo pipefail
src="$(cd "$(dirname "$0")/skills/agentsync" && pwd -P)"
[[ -f "$src/SKILL.md" && -f "$src/templates/scripts/sync_agents.sh" ]] || exit 1
usage() { echo "Usage: bash install.sh [--remove] codex|opencode|claude [...]" >&2; exit 2; }
remove=no
if [[ ${1:-} == --remove ]]; then remove=yes; shift; fi
(( $# )) || usage
targets=()
for client in "$@"; do
    case "$client" in
        codex) dir="$HOME/.agents/skills" ;;
        opencode) dir="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills" ;;
        claude) dir="$HOME/.claude/skills" ;;
        *) usage ;;
    esac
    dest="$dir/agentsync"
    if [[ -e "$dest" || -L "$dest" ]]; then
        if [[ ! -L "$dest" || "$(readlink "$dest")" != "$src" ]]; then
            echo "Refusing to change existing skill: $dest" >&2
            exit 1
        fi
    fi
    targets+=("$dest")
done
for dest in "${targets[@]}"; do
    if [[ $remove == yes ]]; then
        if [[ -L "$dest" ]]; then unlink "$dest"; fi
    elif [[ ! -L "$dest" ]]; then
        mkdir -p "$(dirname "$dest")"
        ln -s "$src" "$dest"
    fi
    echo "$dest"
done
