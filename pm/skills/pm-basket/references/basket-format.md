# Basket details

- The basket lives in browser localStorage (`pm:<project>:basket`; the same prefix also holds `prefs`, `seen`, `notes` and `handoff:stage`, which are only "how to look" settings and private notes: they never enter the basket and are never sent to Claude). When localStorage is unavailable it falls back to memory and disappears on refresh.
- `batch_id` is fixed after the first build: copying twice never becomes a new batch (apply is idempotent). Changing the basket does not change the id, so **after changing the content, clear the basket or make sure it was not pasted yet**.
- "Copy for Cowork" adds an instruction paragraph plus a JSON code fence; "Copy JSON only" is the JSON alone.
- Copy calls `navigator.clipboard.writeText` only inside a click handler; if that fails, the text box in the drawer can be selected by hand.
- R-type ops (`spec.expand`, `view.refresh`, `request.design`, `request.review`, `arch.design`, ...) can be put in the basket as well; after applying, follow the `agent_todo` in the result.
