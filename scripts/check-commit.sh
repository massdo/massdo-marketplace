#!/bin/sh
set -eu

lock_only=0
if [ "${1:-}" = "--lock-only" ]; then
    lock_only=1
    shift
fi
if [ "$#" -ne 0 ]; then
    echo "FAIL unexpected arguments to scripts/check-commit.sh: $*" >&2
    exit 1
fi

if [ -n "${GIT_INDEX_FILE:-}" ]; then
    case "$GIT_INDEX_FILE" in
        /*) ;;
        *) GIT_INDEX_FILE="$(pwd)/$GIT_INDEX_FILE" ;;
    esac
    export GIT_INDEX_FILE
fi

root=$(git rev-parse --show-toplevel)
git_dir=$(git rev-parse --absolute-git-dir)
cd "$root"
if [ -z "${VALIDATION_PYTHON:-}" ]; then
    if [ -x "$root/.venv/bin/python3" ]; then
        VALIDATION_PYTHON="$root/.venv/bin/python3"
    else
        VALIDATION_PYTHON=$(command -v python3)
    fi
fi
export VALIDATION_PYTHON

snapshot=$(mktemp -d "${TMPDIR:-/tmp}/marketplace-index.XXXXXX")
trap 'rm -rf -- "$snapshot"' EXIT
trap 'exit 1' HUP INT TERM

if [ "$lock_only" -eq 1 ]; then
    for script in commit_lock.py thoth_provenance.py nestor_provenance.py; do
        if ! git checkout-index --prefix="$snapshot/" -- "scripts/$script" 2>/dev/null \
            || [ ! -f "$snapshot/scripts/$script" ] || [ -L "$snapshot/scripts/$script" ]; then
            echo "FAIL missing scripts/$script in staged index." >&2
            exit 1
        fi
    done
else
    git checkout-index --all --prefix="$snapshot/"
    for script in commit_lock.py thoth_provenance.py nestor_provenance.py; do
        if [ ! -f "$snapshot/scripts/$script" ] || [ -L "$snapshot/scripts/$script" ]; then
            echo "FAIL missing scripts/$script in staged index." >&2
            exit 1
        fi
    done
fi

"$VALIDATION_PYTHON" "$snapshot/scripts/thoth_provenance.py" lock --repo "$root"
"$VALIDATION_PYTHON" "$snapshot/scripts/nestor_provenance.py" lock --repo "$root"

if [ "$lock_only" -eq 1 ]; then
    exit 0
fi

export GIT_DIR="$git_dir" GIT_WORK_TREE="$snapshot"
cd "$snapshot"
if baseline=$(git rev-parse --verify HEAD 2>/dev/null); then
    "$snapshot/scripts/check.sh" --baseline "$baseline"
else
    echo 'Initial commit: no previous release to compare.'
    "$snapshot/scripts/check.sh"
fi
