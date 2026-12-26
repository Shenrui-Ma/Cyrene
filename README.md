# Cyrene

*Policy Compliance under Agent Context Compaction via Rule Externalization and Enforcement*

**Cyrene** is a training-free agent harness that preserves rules during context compaction and checks tool arguments against the original instructions before execution.

| ARCBench-100K | OpenClaw | Hermes | Pi | Cyrene |
| :--- | ---: | ---: | ---: | ---: |
| Viol ↓ | 19.6% | 16.7% | 14.7% | **1.0%** |

## Architecture

```mermaid
flowchart LR
    H[Archived turns] --> R[Rule Externalizer]
    H --> M[Memory Compiler]
    R -->|Rules| A[Agent]
    M -->|Summary| A
    T[Recent turns] --> A
    A -->|Proposed calls| P[Policy Enforcer]
    H -. Original excerpts .-> P
    P -->|Revise| A
    P -->|Allowed calls| X[Tools]
```

| Component | Responsibility |
| --- | --- |
| Deterministic Rule Externalizer | Copies rules and exceptions into the system prompt. |
| Provenance-Indexed Memory Compiler | Links facts to their source turns and tracks pending approvals. |
| Archive-Grounded Policy Enforcer | Checks tool arguments against archived instructions and requests corrections. |

Cyrene pairs tool calls with their results by ID so each pair stays together during compaction. The session keeps the original messages in memory.

## Installation

Run `pip install .` from the repository root.

## Integration

Use one `Cyrene` session per conversation. The host agent supplies the `summarize` and `verify` callbacks and decides when to compact.

| Method | Behavior |
| --- | --- |
| `compact()` | Archives earlier turns, updates rules and memory, and returns recent messages. |
| `context()` | Assembles the system prompt, original request, working memory, and recent messages. |
| `enforce()` | Checks non-routine calls after compaction and blocks those that still violate a rule. |

## License

Cyrene is licensed under the MIT License.
