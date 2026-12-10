# refactor-notify: split the legacy NotifyManager (sample data)

Status: draft  Related task: T-107

## Problem
`NotifyManager` handles Email, Slack, retries and formatting together, so changing one channel touches the others.

## Approach (deep module)
Expose only `send()`; hide each channel's details behind a `Sender` interface, so adding a channel never affects callers.

## Steps (the expand draft is in expand-draft.json and stays out of the database until approved)
1. Add characterization tests to lock the current behavior
2. Extract the `Sender` interface
3. Move the Email and Slack implementations behind it
4. Remove the old `NotifyManager`
