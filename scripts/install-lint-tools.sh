#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Install the lint tools that scripts/lint.sh uses (shellcheck, yamllint, actionlint) in a throwaway Python
# virtual environment, the same way CI gets them, and print the command that runs the full lint with them.
# Nothing is installed on the system and nothing in the repository changes. Needs uv (https://docs.astral.sh/uv/).
# usage: scripts/install-lint-tools.sh
set -euo pipefail
command -v uv > /dev/null 2>&1 || { echo "install-lint-tools: uv is not installed (see https://docs.astral.sh/uv/)" >&2; exit 1; }
venv="$(mktemp -d)/venv"
uv venv -q "$venv"
uv pip install -q --python "$venv/bin/python" shellcheck-py yamllint actionlint-py
echo "installed in $venv (remove its parent folder when you are done). Run the full lint with:"
echo "  PATH=$venv/bin:\$PATH CI=true bash scripts/lint.sh"
