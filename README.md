# Project Management

The part of Software Factory before coding, split into its own tool (branch `project-management-fork`):
requirement clarification (8 steps), feature map, architecture, board, timeline and report, for several projects.

- Start at `PM_AGENT.md`.
- One folder per project under `projects/`; the data is `project.sql` (text, so every change is a readable git diff).
- One page for all projects with a dropdown: `python pm/project.py build` writes `dist/view.html`.
- Tests: `python pm/tests/run_all.py`.

Python 3 standard library only; no network.
