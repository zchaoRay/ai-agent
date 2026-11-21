---
name: echo
description: Simple echo/checklist skill for verifying skill loading.
---

# Echo Skill

When this skill is loaded:

1. Acknowledge that the echo skill is active.
2. Repeat the user's latest request in one short sentence.
3. If asked to inspect the workspace, use `list_dir` / `read_file`.
