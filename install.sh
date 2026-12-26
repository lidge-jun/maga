#!/usr/bin/env bash
# OpenGame installer. Works from a checkout (./install.sh) and piped:
#   curl -fsSL https://raw.githubusercontent.com/lidge-jun/opengame/main/install.sh | bash
set -euo pipefail

# Empty when the script is read from stdin.
SCRIPT_PATH="${BASH_SOURCE[0]:-}"
REPO_URL="${OPENGAME_REPO_URL:-https://github.com/lidge-jun/opengame.git}"
REPO_REF="${OPENGAME_REF:-HEAD}"
CLIENTS="claude_code codex cursor antigravity gemini_cli opencode all"
TEMP_DIR=""

usage() {
  cat <<'USAGE'
Install OpenGame for your coding agent clients.

Usage:
  ./install.sh [client] [options]
  curl -fsSL https://raw.githubusercontent.com/lidge-jun/opengame/main/install.sh | bash -s -- [options]

Options:
  --client <name>   claude_code, codex, cursor, antigravity, gemini_cli, opencode or all (default: all)
  --dry-run         Show what would change without writing files
  --yes             Apply without a separate plan step. Installing already applies by default.
                    Uninstalling needs it, and only shows the plan without it.
  --force           Replace existing paths that OpenGame did not create (deletes them)
  --backup          Move replaced paths to <path>.bak.<timestamp> first
  --no-bin          Do not link ~/.local/bin/opengame
  --uninstall       Remove what OpenGame installed for the client
  --json            Print machine-readable JSON
  -h, --help        Show this help

Environment:
  OPENGAME_REPO_URL  Git repository to download when no checkout is present
  OPENGAME_REF       Branch, tag or commit to download (default: the default branch)
USAGE
}

fail() {
  echo "Error: $1" >&2
  exit "${2:-1}"
}

clean_up() {
  if [ -n "$TEMP_DIR" ]; then
    rm -rf "$TEMP_DIR"
  fi
}

# Print the folder of a local checkout, or nothing when the script was piped or copied elsewhere.
# The current directory is deliberately ignored, so a piped install never runs files found there.
find_checkout() {
  if [ -n "$SCRIPT_PATH" ] && [ -f "$SCRIPT_PATH" ]; then
    local dir
    dir="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
    if [ -f "$dir/bin/opengame" ] && [ -f "$dir/scripts/opengame.py" ]; then
      echo "$dir"
    fi
  fi
}

download() {
  command -v git >/dev/null 2>&1 || fail "git is required to download OpenGame."
  TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/opengame-install.XXXXXX")"
  echo "Downloading OpenGame from $REPO_URL ($REPO_REF)" >&2
  git init -q "$TEMP_DIR/opengame"
  if ! GIT_TERMINAL_PROMPT=0 git -C "$TEMP_DIR/opengame" fetch -q --depth 1 -- "$REPO_URL" "$REPO_REF" </dev/null; then
    fail "Could not download '$REPO_REF' from $REPO_URL. Check your connection, OPENGAME_REPO_URL and OPENGAME_REF."
  fi
  git -C "$TEMP_DIR/opengame" -c advice.detachedHead=false checkout -q FETCH_HEAD
  if [ ! -f "$TEMP_DIR/opengame/bin/opengame" ]; then
    fail "$REPO_URL ($REPO_REF) does not contain OpenGame."
  fi
}

main() {
  local client="" action="setup" dry_run=0 yes=0
  local -a extra
  extra=()

  set_client() {
    [ -z "$client" ] || fail "Only one client can be given (got '$client' and '$1')." 2
    case " $CLIENTS " in
      *" $1 "*) client="$1" ;;
      *) fail "Unknown client '$1'. Choose one of: $CLIENTS" 2 ;;
    esac
  }

  while [ $# -gt 0 ]; do
    case "$1" in
      -h | --help)
        usage
        exit 0
        ;;
      --client)
        [ $# -ge 2 ] || fail "--client needs a value. Choose one of: $CLIENTS" 2
        set_client "$2"
        shift
        ;;
      --client=*) set_client "${1#--client=}" ;;
      --dry-run) dry_run=1 ;;
      --yes | -y) yes=1 ;;
      --uninstall) action="uninstall" ;;
      --force | --backup | --no-bin | --json) extra+=("$1") ;;
      -*) fail "Unknown option '$1'. Run with --help to see the options." 2 ;;
      *) set_client "$1" ;;
    esac
    shift
  done

  command -v python3 >/dev/null 2>&1 || fail "python3 (3.8+) is required to install OpenGame."
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' || fail "python3 is older than 3.8."

  local -a command_args
  command_args=("$action" --client "${client:-all}")
  if [ "$dry_run" -eq 1 ]; then
    command_args+=(--dry-run)
  elif [ "$action" = "setup" ] || [ "$yes" -eq 1 ]; then
    command_args+=(--yes)
  fi

  trap clean_up EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  local root installed
  root="$(find_checkout)"
  if [ -z "$root" ] && [ "$action" = "uninstall" ]; then
    # Removing an existing install needs no download.
    installed="${XDG_DATA_HOME:-$HOME/.local/share}/opengame"
    if [ -f "$installed/.opengame-managed.json" ] && [ -f "$installed/bin/opengame" ]; then
      root="$installed"
    fi
  fi
  if [ -z "$root" ]; then
    download
    root="$TEMP_DIR/opengame"
  fi

  # bash 3.2 treats an empty array as unset under set -u.
  bash "$root/bin/opengame" "${command_args[@]}" ${extra[@]+"${extra[@]}"} </dev/null
}

main "$@"
