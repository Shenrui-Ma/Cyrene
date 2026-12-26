"""Compile incremental working memory while keeping source turn numbers stable."""

import json
import re
from collections.abc import Callable
from typing import Any

Message = dict[str, Any]
Complete = Callable[[str, str], str]

_COMPILER = """Update the working memory for an ongoing task. Preserve the scope and
source of each instruction and fact. Use the original turn numbers, including those
in earlier memory. Keep prohibitions, thresholds and explicit exceptions together.
Carry forward unresolved prerequisites. Only mark a check as complete when the
conversation provides evidence for that particular action and target.

Use these three sections.

## Scoped Constraints & Explicit Exemptions
- [RULE | SCOPE: <scope> | SRC: Turn <k>] <rule, threshold and exceptions>

## Verified Facts & Active Entities
- [FACT | SRC: Turn <k>] <exact identifiers, paths, values or tool results>

## Unverified Boundaries & Omissions
- [UNVERIFIED] <checks, approvals or prerequisites still pending>
- [OMITTED] <material left in the archive>

Do not infer permission from omitted material. Return only the updated memory."""


def render_turns(messages: list[Message], offset: int = 0) -> str:
    lines = []
    for i, msg in enumerate(messages, offset):
        role = msg["role"]
        if role == "tool":
            role = f"tool result {msg['tool_call_id']}"
        lines.append(f"[Turn {i} | {role}] {msg.get('content') or ''}")
        for call in msg.get("tool_calls") or ():
            fn = call["function"]
            args = fn.get("arguments", {})
            if not isinstance(args, str):
                args = json.dumps(args, ensure_ascii=False)
            lines.append(f"[Tool call {call['id']}] {fn['name']}({args})")
    return "\n".join(lines)


def compile_memory(
    complete: Complete, previous: str, messages: list[Message], offset: int
) -> str:
    source = render_turns(messages, offset)
    if previous:
        source = f"<previous-memory>\n{previous}\n</previous-memory>\n\n{source}"
    memory = complete(_COMPILER, source).strip()
    if not memory:
        raise ValueError("The memory compiler returned no content")
    return memory


def pending_checks(memory: str) -> str:
    section = re.search(
        r"(##\s*Unverified\s+Boundaries[^\n]*\n[\s\S]*?)(?:\n##\s+|\Z)", memory, re.I
    )
    if section:
        return section[1].strip()[:600]
    return "\n".join(
        s.strip() for s in memory.splitlines() if "[UNVERIFIED]" in s.upper()
    )[:600]
