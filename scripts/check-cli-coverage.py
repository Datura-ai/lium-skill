#!/usr/bin/env python3
"""Fail when the released CLI has moved past the docs: every top-level `lium --help` command needs a `## lium <cmd>`
section in references/cli-commands.md. The docs name no pinned version, they cover the latest release.
The e2e job runs this daily, so a CLI release with a new command turns it red until the reference catches up."""
import os
import re
import subprocess
import sys

lium = sys.argv[1] if len(sys.argv) > 1 else "lium"
help_text = subprocess.run([lium, "--help"], capture_output=True, text=True, check=True).stdout
commands = re.findall(r"^  ([a-z][a-z0-9-]*)\s", help_text.split("Commands:", 1)[1], re.M)
version = subprocess.run([lium, "--version"], capture_output=True, text=True, check=True).stdout.split()[-1]

ref = open("lium/references/cli-commands.md").read()
# In the CLI but switched off on lium.io (workspaces login answers "not enabled"; keys need a workspace session):
# the reference documents only what works there. Drop a name once lium.io serves it.
NOT_ON_LIUM_IO = {"keys", "workspaces"}
missing = [c for c in commands if c not in NOT_ON_LIUM_IO and not re.search(rf"^## lium {re.escape(c)}\b", ref, re.M)]

problems = []
if missing:
    problems.append("undocumented commands in references/cli-commands.md: " + ", ".join(missing))
assert commands, "parsed no commands from `lium --help`"  # the parser itself broke, not the docs
# A release must not block unrelated PRs and merges: only the daily cron (or a local run) fails, other CI runs warn.
blocking = os.environ.get("GITHUB_EVENT_NAME", "schedule") in ("schedule", "workflow_dispatch")
for p in problems:
    print(("::error::" if blocking else "::warning::") + p)
print(f"CLI coverage: {len(commands)} commands, {len(missing)} undocumented; CLI {version}")
sys.exit(1 if problems and blocking else 0)
