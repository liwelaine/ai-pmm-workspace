#!/bin/bash
# Double-click on a Mac to open the browser view of this workspace.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Cannot start: python3 was not found. Install it, then try again."
  exit 1
fi
exec python3 ui/app.py
