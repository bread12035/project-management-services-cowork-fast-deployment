---
name: pm-arch
description: Design and draw the system architecture (agent-run), assess features against it, and sync the company infra reference. Use for "design the architecture", "redraw", "assess", "sync infra".
---

# pm-arch: system architecture and infra

The **agent** designs and draws the architecture; the user does not drag boxes. The user only chooses two skills on the Architecture page (stored in `arch_assets.selected`, one per kind):
- the **drawing skill** (`drawing_skill`, default `/diagram-design`; others such as `/flow-chart-drawing`),
- the **system-design skill** (`design_skill`, default `/plan-system-design`).
References (`reference`, such as the infra catalog) are switched on or off.

Each diagram has nodes (ours / company infra / external) and arrows (calls; dashed = async or optional). Features are assessed against the company infra reference: fits, fits and can improve, needs adjustment, gap.

## Flow
- **Design** (`arch.design`, R): load the selected system-design skill, read the approved specs (`specs/factory/<R-id>/06-final-spec.md`, `specs/openspec/*/spec.md`) and `arch/reference/`, write nodes and arrows with `arch.node.*` / `arch.edge.*` (or `arch.diagram.set`), then assess each feature with `arch.assess`.
- **Redraw** (`arch.redraw`, R): export `arch.py nodes-json --diagram D`, draw with the selected drawing skill, register the file with `arch.diagram.set` (path); the diagram version goes up by 1.
- **Assess**: for each feature write `arch.assess` (`verdict`, `rationale`, `nodes[]`, `infra[]`). Protocol: `references/assessment-protocol.md`.
- **Sync infra**: `arch.py infra-sync arch/reference/infra-catalog-next.json`: new components are added, components with another version become **pending updates**. The user reads `arch.py infra-diff` and then `infra.apply` (or `infra.dismiss`). After applying, assessments that cite the component are marked `stale`.
- **Reassess**: redo only the `stale` ones (`arch.py stale` lists them).

## Commands
```
python pm/skills/pm-arch/scripts/arch.py show [--diagram D] | stale | infra-diff [--component ID] | nodes-json --diagram D | assets
python pm/skills/pm-arch/scripts/arch.py infra-sync FILE
python pm/skills/pm-arch/scripts/arch.py register-asset FILE --kind drawing_skill|design_skill|reference [--name N] [--note N] [--selected]
python pm/skills/pm-arch/scripts/arch.py select-asset ID
python pm/skills/pm-arch/scripts/arch.py design [--diagram D] [--skill S] [--draw-skill S]
python pm/skills/pm-arch/scripts/arch.py redraw --diagram D [--skill S]
```

## Rules
- **Outline on the diagram, details on click.** A box shows only its `name`: a short label of a few words (it must fit two lines in a 148 px box; no file lists, no sentences). Everything else goes into `descr`, which the page shows only in the details panel after the user clicks the box. Arrows carry at most a one- or two-word `label`, and only where the arrow is a straight line; leave `label` out on arrows that bend (the gap between columns is too narrow for text).
- Assess only from the references and the specs; **do not invent** infra that is not in the catalog. Missing means "gap".
- Sync and apply are two steps so the user sees the diff first.
- Use the skill the user selected, not your own default.
