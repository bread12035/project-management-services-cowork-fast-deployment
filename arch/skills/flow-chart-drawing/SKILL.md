---
name: "flow-chart-drawing"
description: "Draw grid flow/architecture diagrams: X axis = steps, Y axis = environment and owner lanes, actions written on arrows, dashed lookups. Then explain and save a doc."
---

# Flow chart drawing (grid: steps x environment x owner)

Use this skill when the user wants a flow or architecture diagram where something (a request, data, a prompt, control) moves from one place to the next, and the picture must also show WHEN (step) and WHERE / WHO (environment, owner). Examples: on-prem to GCP traffic, Postgres to GCS publishing, team A to team B handover, pipeline stages.

This is the grid version of tmic-handover-flow-drawing. Same family look, plus two axes so a long flow stays easy to lay out.

The user draws many of these. Keep every diagram in the same visual grammar so they look like one family.

## Language and tone

- Reply in Traditional Chinese. Keep technical terms in English.
- Follow the user's learning mode: one main concept per answer, short sentences (STE100 style), same name for the same thing, first-time term in English followed by a plain-words gloss, an analogy plus where it differs.
- Steps use Step 1, Step 2, Step 3. Give one small example with real input and output.
- End with one line: the next concept to learn. Do not expand into advanced topics unless the user says expand.
- If details are inferred (hostnames, IPs, TLS point, naming, team names), say so once, and add a short checklist of what to confirm with the owning team.

## The grid

- X axis (columns) = steps, left to right. Max 5 columns.
- Y axis (rows) = lanes. Each lane = one owner. One or more lanes sit inside one environment (On-prem, GCP, a team, a mesh). Max 3 lanes at the default size.
- Every box sits in exactly one cell: one step x one owner. The takeaway line says this in 10 words or fewer.
- Put each box in the lane of the team that owns it. A lookup (DNS, registry, config) sits in the lane of ITS owner, not the asker's.

## Workflow

1. Find the boundaries. Ask: what are the environments? Who owns each part? What crosses each boundary?
2. Find the main path. List the hops in order. Max 5 hops (= 5 columns). If more, merge steps or start a second grid below.
3. Separate lookups from traffic. Anything that only answers "where is it" is a side lookup, not a step.
4. Place every hop: step -> column, owner -> lane.
5. Write the action for each arrow (see Arrows).
6. Pick the output (see Output choice) and draw with the visual grammar.
7. Explain in the reply: short Step list with a small example, then one short block per component (what it does, an analogy, where the analogy differs).
8. Save a doc to the Project (see Project doc).

## Output choice

- Default: a Whiteboard artifact, if the Whiteboard type is listed. Call list_types first, then create_from_type once. Follow the Whiteboard type's own instructions for element format and writing. Do not create a second board for the same subject. Revise the existing one in place.
- If the user only wants a quick look, or no Whiteboard type is available: one inline SVG (see Inline SVG fallback).
- Do not repeat the diagram as text in the reply.
- When the user asks for another version, edit the same board. Do not leave two versions side by side.

## Visual grammar (the style)

- Grid cells are thin light-grey lines. Environments are merged cells on the far left. Owners are cells next to them. Step names are header cells on top.
- Boxes have square corners (rect, never rounded). Each box has two lines: a short title (numbered "1. 2. 3." on the main path, a fork is 6a and 6b), then a role of 5 words or fewer. The role says what the thing IS. The action goes on the arrow, not in the box.
- Arrows: solid = main flow, with the action written on the line. Dashed = lookup, also with its action on the line (for example "query address"). All lines use right angles.
- Lookup nodes sit beside or below the node that asks them, never on the main path.
- Color means kind, never more than 3 kinds: blue = main path, white = lookup or support, purple = data store. Add a legend: solid arrow = flow (action on line), dashed arrow = lookup, plus one pill per color used.
- Title at top (large) and one takeaway sentence of 10 words or fewer below it. One small note line says the demo topic and that inferred details are not real specs.
- Read left to right, then top to bottom. Never make a row turn back. Nothing overlaps.

## Arrows and action labels

- Same lane, next column: straight, right side to left side.
- Lane changes: leave from the right side, enter the target from its top side (right, then down). One turn only. Never run through a box.
- Label = one action, 2 to 4 Chinese characters or one short English word (for example "送出請求", "放行", "走專線", "轉送", "查位址"). No sentences.
- A straight arrow only has about 80 units of line, so keep its label to 2 or 3 characters. A longer label goes on a lane-changing arrow (its horizontal leg is about 160). If a straight arrow must carry a long label, widen the column pitch so the gap is 144 or more, and check the board still fits.
- Do not say the same thing twice: the box says what it is, the arrow says what happens.

## Layout recipe (Whiteboard units)

Whole board about 1440 x 730 (up to 1500 x 750).

- Title text (size title) at x=0, y=0. Takeaway (size large) at y=72. Note line (body, wrap 1200) at y=112.
- Header row y=150, h=52. Corner cell x=0, w=240, small text "Y 軸：環境 ・ 負責人 ↓ / X 軸：步驟 →". Step cells x = 240 + 240*i, w=240, text "**Step n**  name English". All header and cell shapes are rect, hollow, stroke #c8c8c8.
- Lanes: top y = 202 + 150*j, h=150. Lane body = one hollow rect, x=240, w=1200, stroke #c8c8c8.
- Column dividers: one pen line per divider at x = 480, 720, 960, 1200, y=202, points [0,0,0,150*lanes], color #dcdcdc, width 2.
- Left side: environment cell x=0, w=100, merged over its lanes (h = 150 * lanes in it), bold name. Owner cell x=100, w=140, h=150 per lane, two lines (中文 / English).
- Boxes: rect 160 x 84. x = 240 + 240*col + 40. y = laneTop + 33. Same-lane gap = 80. Vertical gap between boxes in neighbouring lanes = 66.
- A lookup below its asker (same column, next lane) keeps the 66 gap, so its dashed arrow still shows a line.
- For a fork (one node to two data stores), stack the targets with 24 between them.
- Legend sits 28 or more below the last lane: solid arrow + label, dashed arrow + label, then color pills.
- Write order (back to front): title, takeaway, note, header cells, lane rects, column dividers, environment cells, owner cells, boxes, arrows, legend. Write board meta first, then elements, in batches of 50 or fewer. Ids e1, e2, ...
- Claim the board area first if the page gives a claim id, and end the claim with an empty write at the last entry.

## Variants (only if the user asks)

- Dashed big frames: draw each environment as a frame made of grey dashed lines with its title above, and put owner labels inside. This makes the board about 80 to 100 units taller.
- Lane lines dashed: draw the grid lines as grey dashed lines with no arrowhead.

## Inline SVG fallback

- viewBox width 900. Lanes as horizontal bands, left label column 110 wide (environment merged, owner next to it), 4 columns of 170 across the top as step headers.
- Boxes 130 x 50, square corners, two lines. Solid arrows with the action written on the line, dashed arrows for lookups, all at right angles.
- Legend in free space at the bottom right.

## Project doc

After drawing, write one doc to the Project with project_write. Name it claude/<topic>-pattern.md in lowercase kebab-case. Sections:

1. Title and background. One note that inferred details are not the owner's real spec.
2. Flow diagram (text version, dashed = lookup).
3. Grid table: step (column), lane (environment + owner), box, arrow action out of it.
4. Step table with one small example (input, steps, output).
5. Component blocks: what it does, analogy, where the analogy differs.
6. Design reasons table (component, why here).
7. Checklist to confirm with the owning team.
8. One line: next concept to learn.

If a related doc already exists, link to it by path instead of repeating it.

## Final check

- Every box is in one cell (one step, one owner) and has a number or a clear role.
- Every arrow is solid (flow) or dashed (lookup), has an action on the line, and uses right angles.
- Boxes have square corners. Colors are 3 kinds or fewer and appear in the legend.
- No overlaps, no row turns back, labels do not cover a box.
- The reply has Steps, a small example, component blocks and one next-step line.
- Inferred details are flagged once.