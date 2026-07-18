#!/bin/bash
# PreToolUse(Agent) gate — every subagent dispatch carries its model tier in the description
# (CLAUDE.md «Agent model tiers», owner policy): the description must END with
# [sonnet]|[opus]|[haiku]|[fable], and when an explicit model param is present the tag must
# MATCH it. Keeps the live agent line honest about which model burns the tokens.
INPUT=$(cat)
DESC=$(printf '%s' "$INPUT" | jq -r '.tool_input.description // empty')
[ -z "$DESC" ] && exit 0
TAG=$(printf '%s' "$DESC" | grep -oE '\[(sonnet|opus|haiku|fable)\]$' | tr -d '[]')
if [ -z "$TAG" ]; then
  {
    echo "BLOCKED — Agent dispatch without a model tier tag."
    echo "CLAUDE.md «Agent model tiers»: end the description with [sonnet]/[opus]/[haiku]/[fable]"
    echo "(sonnet is the default tier — escalate only on demonstrated need)."
  } >&2
  exit 2
fi
MODEL=$(printf '%s' "$INPUT" | jq -r '.tool_input.model // empty')
if [ -n "$MODEL" ] && [ "$MODEL" != "$TAG" ]; then
  {
    echo "BLOCKED — description tag [$TAG] does not match model param '$MODEL'."
    echo "Make the tag tell the truth about which model runs."
  } >&2
  exit 2
fi
exit 0
