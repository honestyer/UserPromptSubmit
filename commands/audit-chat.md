---
description: Audit recent Claude chat content for local policy risk
argument-hint: Optional 'history' or 'doctor'
allowed-tools: Bash(python3:*)
---

Run this exact command once:

```bash
python3 ~/.claude/hooks/claude_chat_audit.py report --cwd "$PWD" $ARGUMENTS
```

Return the command output verbatim.
