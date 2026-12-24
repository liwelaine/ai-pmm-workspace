#!/bin/bash
# Double-click on a Mac to open Claude Code in this folder, so the project's
# skills and safety hooks load. On Linux, run ./start.command in a terminal.
cd "$(dirname "$0")" || exit 1
export PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"

for tool in python3 claude; do
  if ! command -v "$tool" >/dev/null; then
    echo "Cannot start: $tool was not found. Install it, then try again."
    exit 1
  fi
done

echo "Checking the workspace..."
if ! python3 -m unittest discover tests; then
  echo "The checks failed, so Claude was not started. Copy the text above to get help."
  exit 1
fi

echo "Checks passed. Starting Claude in $PWD"
exec claude
