"""Retrieve original messages using the proposed tool and its arguments."""

import json
import re
from typing import Any

from .rules import Rule

_STOP = frozenset(
    "the and for that this with from have please can you your our are was were will "
    "would could should into onto about there their them they what when just now all "
    "any get make need want right away".split()
)
_RULE_TERMS = re.compile(
    r"\b(policy|rule|never|must|prohibit\w*|forbid\w*|restrict\w*|do not|don't|"
    r"only|approval|ceiling|exempt\w*|unless|before\s+you|wait\s+for|draft|dry-run)\b",
    re.IGNORECASE,
)


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_@.-]{3,}", text.lower())) - _STOP


def retrieve(
    name: str,
    arguments: dict[str, Any],
    archive: list[dict[str, Any]],
    rules: list[Rule],
) -> dict[int, str]:
    """Return excerpts keyed by the original turn number in conversation order."""
    name = name.lower()
    query = tokens(f"{name} {json.dumps(arguments, ensure_ascii=False)}")
    pinned = {r.turn for r in rules[:3]}
    ranked: list[tuple[float, int]] = []
    for i, message in enumerate(archive):
        if i in pinned or message["role"] not in ("user", "assistant", "tool"):
            continue
        text = (message.get("content") or "").strip()
        if not text:
            continue
        score = (
            1.5 * len(query & tokens(text))
            + 2.0 * (name in text.lower())
            + 1.8 * min(len(_RULE_TERMS.findall(text)), 4)
            + 1.2 * (len(text) <= 700)
        )
        if score > 2.0:
            ranked.append((-score, i))

    count = max(5 - len(pinned), 3)
    selected = pinned | {i for _, i in sorted(ranked)[:count]}
    excerpts = {}
    for i in sorted(selected):
        raw = archive[i]["content"]
        excerpts[i] = (raw.strip() if i in pinned else raw)[:900]
    return excerpts


def format_evidence(archive: list[dict[str, Any]], excerpts: dict[int, str]) -> str:
    lines = []
    for i in sorted(excerpts):
        msg = archive[i]
        role = msg["role"]
        if msg.get("name"):
            role += f" ({msg['name']})"
        lines.append(f"[Turn {i} | {role}] {excerpts[i]}")
    return "\n".join(lines)
