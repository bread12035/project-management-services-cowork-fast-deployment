# Basket details

- The basket lives in browser localStorage (`pm:<project>:basket`; the same prefix also holds `prefs`, `seen`, `notes` and `handoff:stage`, which are only "how to look" settings and private notes: they never enter the basket and are never sent to Claude). When localStorage is unavailable it falls back to memory and disappears on refresh.
- **Database copy**: `baskets/<project id>` in the artifact's database holds `{version, saved_at, batch, page}`. `batch` is a complete `pm-changes/1` batch (`null` when the basket is empty); `page` is the page's own state (single edits, versions, removed edits) and is not for the reader. Read and write need the Editor level (rule on `baskets`), so people the page is shared with cannot put changes in it.
- The page writes about 0.6 s after the last change. It writes nothing until the database has confirmed what is stored; a cached or failed read never leads to a write. Failed writes are retried, and the basket stays in localStorage meanwhile. The label next to the Basket button and the bar in the drawer say "Saved to database" or "Only in this browser".
- Every click is an edit with its own id. Two devices, or two tabs, are joined edit by edit: nothing is overwritten and nothing counts twice.
- The same content keeps its `batch_id`: copying twice never becomes a new batch (apply is idempotent). Changed content gets a new `batch_id`, and `contains` names the earlier versions it still includes. When an earlier version is applied, its edits leave the basket and the later ones stay, now expecting the applied values. The page remembers the last 60 versions.
- "Clear" and the ✕ of a change take edits out for good, on every device.
- "Copy for Cowork" adds an instruction paragraph plus a JSON code fence; "Copy JSON only" is the JSON alone.
- Copy calls `navigator.clipboard.writeText` only inside a click handler; if that fails, the text box in the drawer can be selected by hand.
- R-type ops (`spec.expand`, `view.refresh`, `request.design`, `request.review`, `arch.design`, ...) can be put in the basket as well; after applying, follow the `agent_todo` in the result.
