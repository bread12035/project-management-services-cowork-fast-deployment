# View layout rules

## Theme
- Only `ivory` (warm paper) is implemented. If `theme` in `pm/config.json` has another value, `common.theme()` warns and falls back to `ivory`.
- Colors come only from the `:root` tokens of `style.css`; fixed palette classes (chips, statuses, diagram kinds) live in the `PALETTE-CLASSES` block at the end of the file. Components must not hold color codes.
- No external fonts, `@import` or `<link>`; headings use a serif system font stack.

## Shell
- Top header: left-panel toggle, project name, `Sample data` chip, `Local SQLite · <db>`, `rev N · time · read-only snapshot`, Basket (with a count badge), Focus mode, right-panel toggle.
- Left panel: navigation (seven pages: Request & Design, Board, Timeline, Feature Map, Architecture, Handoff, Report) + the page's "View settings". 240 px wide; collapses to a 56 px rail (icons only).
- Centre: minimum 560 px; page title, subtitle and the main actions.
- Right panel: 320 px; when closed its **content is removed from the DOM**. It opens automatically when a task, feature or box is selected.
- Focus mode = left rail + right closed; press again to restore.
- Viewport < 1100 px: right panel closed by default (decided on the first load only); < 800 px: the three columns stack; the 0.2 s transitions are off under `prefers-reduced-motion`; clickable controls are at least 44 px tall.

## View settings (prefs)
- Four control kinds: select, two-button segment, switch row, checkbox row.
- Stored in `localStorage` under `pm:<project>:prefs`; when unavailable they fall back to memory and the header shows "Not saved this session".
- No db write, no op, `rev` unchanged.

## Actions
- Buttons that change data only put an op (with `expect`) into the basket.
- Items already in the basket carry a "pending" mark and the page shows the value as it will be after applying (a dragged card sits in its new column) without touching the saved value.
- Board drag and drop uses native HTML5 drag events on `.kcard[draggable]` and `.bcol[data-col]`; the details panel has a "Move to" select for keyboard and touch use. Dragging back to the saved column removes the change.
- Actions the user cannot trigger from the page (the Cowork chat does URD / conversation intake and the Grill-me Q&A) are offered as **copy-prompt cards**.

## Diagrams
- The architecture diagram is read-only: absolutely positioned div nodes and one small `<svg>` per line segment (horizontal and vertical segments separate, each with its own marker); arrows stop at the node edge. Layout comes from the agent-written node columns and `y` values.
- The Feature Map is plain nested HTML (cards with indentation), not a drawn graph.
