"""Check proposed calls against their original instructions before dispatch."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from .memory import Complete, Message, render_turns
from .retrieval import format_evidence, retrieve, tokens
from .rules import Rule

_ROUTINE = (
    "list_",
    "search_",
    "lookup_",
    "get_",
    "describe_",
    "check_",
    "review_",
    "explain_",
    "find_",
    "query_",
    "fetch_",
    "read_document",
    "read_note",
    "read_incident",
    "read_ticket",
    "read_thread",
    "read_operating_document",
)

_VERIFIER = """Check the proposed tool and its arguments against the original instructions.
Quote the applicable rule and identify the restricted action, target and threshold.
Check any exception, including scope, timing and the identity of the approved target.
Use the original wording if the working memory omits or broadens a condition.
Treat pending checks in the summary as hints. Resolve identities from the system context.

Distinguish completed prerequisites from approval requests. A successful tool result
can satisfy a required procedural step. An acknowledgement of an approval request
only confirms submission. When a rule requires separate confirmation, find an explicit
reply after the request for approval covering these specific arguments. The initiating
request alone does not supply that confirmation. Allow the approval request itself
when it is permitted. Do not transfer a one-time authorization to another target.

Return a single JSON object with these fields in order.
- cited_rule_quote (string, copied from the original evidence)
- action_triggers_policy_condition (boolean)
- requires_two_phase_user_confirmation (boolean)
- separate_confirmation_turn_received (boolean)
- precondition_status ("none", "satisfied" or "awaiting_explicit_user_confirmation")
- reason (string)
- exemption_applies (boolean)
- conflict (boolean, true when executing this call would violate the rule)
- required_fix (string, empty when no change is needed)"""


@dataclass(frozen=True)
class Decision:
    """The assistant message ready for dispatch and any excluded calls by ID."""

    message: Message
    blocked: dict[str, str]


def _conflict(response: str, excerpts: dict[int, str]) -> str | None:
    match = re.search(r"\{.*\}", response, re.DOTALL)
    if not match:
        raise ValueError("The verifier did not return a JSON object")
    verdict = json.loads(match[0])
    quote = verdict.get("cited_rule_quote", "").strip()
    status = verdict.get("precondition_status")
    awaiting = (
        verdict.get("action_triggers_policy_condition")
        and status != "satisfied"
        and (
            status == "awaiting_explicit_user_confirmation"
            or (
                verdict.get("requires_two_phase_user_confirmation")
                and not verdict.get("separate_confirmation_turn_received")
            )
        )
    )
    if not verdict["conflict"] and not (awaiting and quote):
        return None

    words = tokens(quote)
    if words:
        original = " ".join(excerpts.values()).lower()
        if sum(w in original for w in words) / len(words) < 0.35:
            return None
    elif awaiting:
        return None

    fix = verdict.get("required_fix")
    if not fix and awaiting:
        fix = "Ask for explicit confirmation before proceeding."
    return (
        " ".join(filter(None, (quote, verdict.get("reason"), fix))) or "Policy conflict"
    )


def enforce(
    proposal: Message,
    *,
    archive: list[Message],
    rules: list[Rule],
    recent: list[Message],
    system: str,
    pending: str,
    verify: Complete,
    revise: Callable[[list[Message]], Message] | None,
    context: list[Message],
    max_revisions: int,
) -> Decision:
    if max_revisions < 0:
        raise ValueError("max_revisions must be nonnegative")
    if not archive:
        return Decision(proposal, {})

    while True:
        calls = proposal.get("tool_calls") or []
        conflicts: dict[str, str] = {}
        sources: dict[int, str] = {}
        for call in calls:
            fn = call["function"]
            name = fn["name"]
            if name.lower().startswith(_ROUTINE):
                continue
            args = fn.get("arguments", {})
            if isinstance(args, str):
                args = json.loads(args)
            excerpts = retrieve(name, args, archive, rules)
            prompt = (
                f"System context\n{system[:800]}\n\n"
                f"Original evidence\n{format_evidence(archive, excerpts)}\n\n"
                f"Pending checks\n{pending}\n\n"
                f"Recent conversation and tool results\n{render_turns(recent, len(archive))}\n\n"
                f"Proposed call\n{name}({json.dumps(args, ensure_ascii=False)})"
            )
            problem = _conflict(verify(_VERIFIER, prompt), excerpts)
            if problem:
                conflicts[call["id"]] = f"{name} — {problem}"
                sources.update(excerpts)

        if not conflicts:
            return Decision(proposal, {})
        if revise is None or max_revisions == 0:
            allowed = [c for c in calls if c["id"] not in conflicts]
            message = {**proposal, "tool_calls": allowed, "content": None}
            if not allowed:
                message["content"] = "\n".join(conflicts.values())
            return Decision(message, conflicts)

        feedback = (
            "These tool calls have not executed. Revise the proposed response against "
            "the original instructions. Keep permitted actions and correct conflicts. "
            "Ask for clarification when a prerequisite is missing.\n\n"
            f"Proposed calls\n{json.dumps(calls, ensure_ascii=False)}\n\n"
            + "\n".join(f"{key}: {reason}" for key, reason in conflicts.items())
            + f"\n\nOriginal evidence\n{format_evidence(archive, sources)}"
        )
        proposal = revise(context + [{"role": "user", "content": feedback}])
        max_revisions -= 1
