#!/bin/bash
# PreToolUse hook: stop Claude from reading .env files, which hold API keys.
# .env.example (placeholders only) is allowed.
input=$(cat)
tool=$(jq -r '.tool_name' <<<"$input")

case "$tool" in
  Read) target=$(jq -r '.tool_input.file_path // empty' <<<"$input") ;;
  Grep) target=$(jq -r '"\(.tool_input.path // "") \(.tool_input.glob // "")"' <<<"$input") ;;
  Bash) target=$(jq -r '.tool_input.command // empty' <<<"$input") ;;
  *) exit 0 ;;
esac

# Every mention of .env or .env.<name> as a whole word (so os.environ doesn't count),
# minus .env.example.
hits=$(grep -oE '\.env(\.[A-Za-z0-9_-]+)?([^A-Za-z0-9_.-]|$)' <<<"$target" \
  | sed -E 's/[^A-Za-z0-9_.-]$//' \
  | grep -vx '\.env\.example')

if [ -n "$hits" ]; then
  echo "Blocked by .claude/hooks/block-env.sh: .env files hold API keys and must not be read. Use .env.example to see which variables exist." >&2
  exit 2
fi
exit 0
