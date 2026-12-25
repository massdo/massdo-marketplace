#!/bin/sh
set -eu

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
git checkout-index --all --prefix="$snapshot/"

for lock in thoth_provenance.py nestor_provenance.py; do
    if [ ! -f "$snapshot/scripts/$lock" ]; then
        echo "FAIL missing scripts/$lock in staged index." >&2
        exit 1
    fi
    "$VALIDATION_PYTHON" "$snapshot/scripts/$lock" lock --repo "$root"
done

export GIT_DIR="$git_dir" GIT_WORK_TREE="$snapshot"
cd "$snapshot"
if baseline=$(git rev-parse --verify HEAD 2>/dev/null); then
    "$snapshot/scripts/check.sh" --baseline "$baseline"
else
    echo 'Initial commit: no previous release to compare.'
    "$snapshot/scripts/check.sh"
fi
