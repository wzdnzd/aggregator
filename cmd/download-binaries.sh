#!/bin/sh
set -eu

script_dir=""
if [ -n "${0:-}" ] && [ -f "$0" ]; then
    script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || true)
fi
if [ -z "$script_dir" ]; then
    echo "error: cannot determine script directory; run download-binaries.sh from the repository" >&2
    exit 1
fi

local_py="$script_dir/../subscribe/binaries.py"
if [ ! -f "$local_py" ]; then
    echo "error: local subscribe/binaries.py not found next to cmd directory: $local_py" >&2
    exit 1
fi

py_bin="${PYTHON_BIN:-}"
if [ -z "$py_bin" ]; then
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 && "$candidate" --version >/dev/null 2>&1; then
            py_bin="$candidate"
            break
        fi
    done
fi
if [ -z "$py_bin" ]; then
    echo "error: python3 or python is required" >&2
    exit 1
fi

exec "$py_bin" "$local_py" "$@"
