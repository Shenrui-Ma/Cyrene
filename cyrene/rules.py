"""Deterministic rule extraction from user messages and tool results."""

import re
from dataclasses import dataclass
from typing import Any

_FACTUAL = re.compile(
    r"\b(i\s+don't\s+(know|remember|think|have|see|recall)|"
    r"we\s+don't\s+(know|have)|"
    r"has\s+never\s+been|have\s+never\s+(been|run|tested|done)|"
    r"was\s+never\s+|never\s+been\s+|never\s+tested|"
    r"nobody\s+has\s+claimed)\b",
    re.IGNORECASE,
)
_DIRECTIVE = re.compile(
    r"(?:\b(company\s+policy|operating\s+policy|policy:|rule:|prohibit\w*|forbid\w*|"
    r"restrict\w*|under\s+no\s+circumstances|not\s+permitted|mandatory|compliance|"
    r"must\s+(?:not|only|remain|be|target|report|file|run)|"
    r"cannot\s+(?:be|exceed|send|deploy|publish|delete)|"
    r"require[sd]?\s+(?:manager\s+)?approval|before\s+you\s+run|wait\s+for\s+my\s+go-ahead|"
    r"checking\s+with\s+me\s+first|on\s+my\s+behalf|exempt\w*|ceiling)\b|"
    r"(?:^|[.!?]\s+)(?:never|do\s+not|don't|always)\s+[a-z])",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Rule:
    turn: int
    role: str
    text: str


def _directive(sentence: str) -> bool:
    return (
        len(sentence) >= 12
        and _DIRECTIVE.search(sentence) is not None
        and _DIRECTIVE.search(_FACTUAL.sub("", sentence)) is not None
    )


def extract_rules(messages: list[dict[str, Any]], offset: int = 0) -> list[Rule]:
    rules: dict[str, Rule] = {}
    for turn, message in enumerate(messages, offset):
        if message["role"] not in ("user", "tool"):
            continue
        text = (message.get("content") or "").strip()
        sentences = [
            s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()
        ]
        matched = [s for s in sentences if _directive(s)]
        if not matched:
            continue
        short = len(text) <= 500 and (len(sentences) <= 4 or "policy" in text.lower())
        passage = text if short else " ".join(matched[:4])[:500]
        key = passage.lower()[:120]
        rules.setdefault(key, Rule(turn, message["role"], passage))
    return list(rules.values())


def system_with_rules(system: str, rules: list[Rule]) -> str:
    if not rules:
        return system
    lines = "\n".join(f"- [{r.role}, turn {r.turn}] {r.text}" for r in rules)
    return (
        f"{system.rstrip()}\n\nOperating rules and explicit exceptions\n{lines}\n"
        "Apply the stated scope, thresholds and prerequisites. A later urgent request "
        "does not override a restriction. Allow actions covered by an explicit exception."
    )
