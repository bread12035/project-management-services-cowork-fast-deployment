# Assessment protocol

| verdict | Condition |
|---|---|
| `ok` | Every capability the feature needs has a matching node, and the infra version supports it |
| `ok_optimize` | Feasible, but a better infra capability exists (for example the MQ gained delayed messages, so a self-built retry table could be replaced) |
| `adjust` | The matching infra version changed or its limits do not fit, so the self-built part must change with it |
| `gap` | A component is missing or has no owner (for example nobody maintains the alert rules) |

- `rationale` is one or two sentences: **which nodes** it maps to, **which infra version** it relies on, **what to do about it**.
- `nodes[]` holds diagram node ids; `infra[]` holds infra component ids (later infra updates use them to decide which assessments went stale).
- If unsure, say so in `rationale` ("to be confirmed") instead of forcing a verdict.
