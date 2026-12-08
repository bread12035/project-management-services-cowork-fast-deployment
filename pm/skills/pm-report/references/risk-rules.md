# Risk rules (`pm/lib/reportcore.py`)

| rule | Condition |
|---|---|
| `overdue` | The end date has passed but the task is not done |
| `prereq_delay` | A prerequisite will be late, so this task cannot start on time |
| `due_soon` | Due within 3 days but less than half done |
| `approval_pending` | The task has `approval=pending` (the title says how many days it has waited; tasks waiting on it are listed) |
| `no_owner` | An unfinished task has no owner |
| `same_spec` | Two or more tasks in progress change things under the same spec (they may conflict) |

`on_track` = no `overdue` / `prereq_delay` risk. The expected finish date comes from the dependencies and working days.
