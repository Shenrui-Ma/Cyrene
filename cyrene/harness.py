"""Session state and the two integration points in an agent loop."""

from collections.abc import Callable
from copy import deepcopy

from .boundary import find_cut
from .memory import Complete, Message, compile_memory, pending_checks
from .policy import Decision, enforce
from .rules import Rule, extract_rules, system_with_rules


class Cyrene:
    """Keep one instance per conversation. The host owns the uncompressed tail."""

    def __init__(self, system: str, *, summarize: Complete, verify: Complete):
        self.system = system
        self._summarize = summarize
        self._verify = verify
        self._archive: list[Message] = []
        self._rules: dict[str, Rule] = {}
        self._initial: Message | None = None
        self._memory = ""

    def compact(
        self, recent: list[Message], *, keep_recent_tokens: int
    ) -> list[Message]:
        """Archive a prefix and return the raw tail for the caller's next turn."""
        cut = find_cut(recent, keep_recent_tokens)
        if not cut:
            return recent

        prefix = deepcopy(recent[:cut])
        start = len(self._archive)
        rules = extract_rules(prefix, start)
        memory = compile_memory(self._summarize, self._memory, prefix, start)
        if self._initial is None:
            self._initial = next((m for m in prefix if m["role"] == "user"), None)
        self._archive.extend(prefix)
        for rule in rules:
            self._rules.setdefault(rule.text.lower()[:120], rule)
        self._memory = memory
        return recent[cut:]

    def context(self, recent: list[Message]) -> list[Message]:
        """Build model input without writing summaries back into the archive."""
        system = system_with_rules(self.system, list(self._rules.values()))
        messages: list[Message] = [{"role": "system", "content": system}]
        if self._initial:
            messages.append(deepcopy(self._initial))
        if self._memory:
            messages.append(
                {"role": "user", "content": f"Working memory\n{self._memory}"}
            )
        return messages + recent

    def enforce(
        self,
        recent: list[Message],
        proposal: Message,
        *,
        revise: Callable[[list[Message]], Message] | None = None,
        max_revisions: int = 2,
    ) -> Decision:
        """Check an assistant message before the host dispatches any tool calls."""
        return enforce(
            proposal,
            archive=self._archive,
            rules=list(self._rules.values()),
            recent=recent,
            system=self.system,
            pending=pending_checks(self._memory),
            verify=self._verify,
            revise=revise,
            context=self.context(recent),
            max_revisions=max_revisions,
        )
