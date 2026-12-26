"""Choose a compaction boundary that keeps tool exchanges together."""

from typing import Any


def _size(message: dict[str, Any]) -> int:
    chars = len(message.get("content") or "")
    for call in message.get("tool_calls") or ():
        fn = call["function"]
        chars += len(fn["name"]) + len(str(fn.get("arguments") or ""))
    return chars


def find_cut(history: list[dict[str, Any]], keep_recent_tokens: int) -> int:
    """Return the first retained index, or zero when no split is possible."""
    if keep_recent_tokens < 0:
        raise ValueError("keep_recent_tokens must be nonnegative")

    requests: dict[str, int] = {}
    ends: dict[int, int] = {}
    sizes = []
    for i, message in enumerate(history):
        sizes.append(_size(message))
        if message["role"] == "assistant":
            for call in message.get("tool_calls") or ():
                requests[call["id"]] = i
        elif message["role"] == "tool":
            start = requests.pop(message["tool_call_id"], None)
            if start is not None:
                ends[start] = i

    remaining = sum(sizes)
    first = latest = 0
    protected_until = -1
    for i, message in enumerate(history):
        if i > 0 and i > protected_until and message["role"] in ("user", "assistant"):
            first = first or i
            if (remaining + 3) // 4 >= keep_recent_tokens:
                latest = i
        protected_until = max(protected_until, ends.get(i, -1))
        remaining -= sizes[i]
    return latest or first
