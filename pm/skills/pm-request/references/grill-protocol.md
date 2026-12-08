# Grill-me protocol

- Start from the sources (URD / conversation). List what is **unclear, missing or contradictory**; do not ask what the source already answers.
- Ask **one question per turn**. Offer 2 to 4 options when the choice is closed (`--option`), a plain question when it is open.
- Order: goal and scope, users and flows, rules and limits, failure cases, acceptance criteria, out of scope.
- After each answer record it: `answer`, then `item --kind decision --from-seq N` (a decision resolves an open item on the same question) or `item --kind open` when it opened a new question.
- The user may skip a question (`skip`); a skipped question stays out of the traceability list.
- Stop when every open item is decided or explicitly parked, then say so and offer to write the spec.
- Quality bar for a question: a person who has not read the source could still answer it.
