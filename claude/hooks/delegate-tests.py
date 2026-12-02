#!/usr/bin/env python3
"""PreToolUse hook (Claude Code + Codex): keep test logs out of the main context.

When the main agent tries to run a test command through Bash, deny it and tell
the agent to hand the run to a subagent (Claude: `test-runner`) or to the
`test-quiet` wrapper (Codex), so only a short pass/fail summary comes back.

Usage: delegate-tests.py [claude|codex]   (hook JSON on stdin)
Bypass: prefix the command with `test-quiet`, or set ALLOW_RAW_TESTS=1.
"""
import json
import os
import re
import sys

target = sys.argv[1] if len(sys.argv) > 1 else "claude"

TEST_PATTERNS = [
    r"(npm|pnpm|yarn|bun)\s+(run\s+)?(test|t|test:\S+)\b",
    r"(npx|pnpm\s+exec|yarn|bunx)\s+(jest|vitest|mocha|playwright\s+test|cypress\s+run)\b",
    r"(jest|vitest|mocha|pytest|py\.test|rspec|phpunit|tox|nox)\b",
    r"python3?\s+-m\s+(pytest|unittest)\b",
    r"go\s+test\b",
    r"cargo\s+(test|nextest)\b",
    r"(mvn|\./mvnw)\s+.*\b(test|verify)\b",
    r"(gradle|\./gradlew)\s+.*\b(test|check)\b",
    r"make\s+(test|check)\b",
    r"bundle\s+exec\s+(rspec|rake\s+test)\b",
    r"dotnet\s+test\b",
    r"mix\s+test\b",
    r"swift\s+test\b",
    r"sbt\s+(.*\s)?[\"\']?(test|testOnly|testQuick|it:test|\S*/test|\S*:test\S*)\b",
]
# A test command must appear at the start of a command segment.
SEGMENT_START = r"(?:^|&&|\|\||;|\||\()\s*(?:\w+=\S*\s+)*(?:cd\s+\S+\s*&&\s*)?"
TEST_RE = re.compile(SEGMENT_START + r"(?:" + "|".join(TEST_PATTERNS) + r")")


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if data.get("tool_name") != "Bash" or os.environ.get("ALLOW_RAW_TESTS"):
        return
    # Already inside a subagent: let it run (that is the whole point).
    if data.get("agent_id") or data.get("agent_type"):
        return
    command = (data.get("tool_input") or {}).get("command", "").strip()
    if not command or command.startswith("test-quiet") or not TEST_RE.search(command):
        return

    if target == "claude":
        reason = (
            "Test runs are delegated to keep logs out of the main context. "
            "Spawn the `test-runner` subagent (Agent tool, subagent_type "
            "\"test-runner\") with this command and the working directory, e.g.: "
            f"{command!r}. It returns only a pass/fail summary and the reason "
            "for any failure. Do not re-run the tests yourself."
        )
    else:
        reason = (
            "Test runs must not flood the main context. Either delegate this to "
            "a subagent and ask for a pass/fail summary only, or re-run it as: "
            f"test-quiet {command}  (prints a short summary; full log path is "
            "shown, read it only if needed)."
        )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


main()
