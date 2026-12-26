# Cyrene

*Policy Compliance under Agent Context Compaction via Rule Externalization and Enforcement*

Even when a summary retains a user's instructions, an agent may choose a permitted tool and supply arguments that violate those instructions. **Cyrene** is a training-free agent harness that enforces task-specific rules at two points in the agent loop.

- **During compaction**, Cyrene preserves rules as system-level instructions separate from the summary. It links verified facts to their source turns and tracks pending checks.
- **Before execution**, Cyrene uses the proposed tool name and arguments to retrieve relevant instructions and approvals from the original conversation. It corrects conflicting arguments and blocks calls that still violate the rules.

On **ARCBench-100K**, Cyrene achieves a **1.0% violation rate** and **100% rule retention** across six models, with a mean compression ratio of **113.4×**.

Code will be released here.
