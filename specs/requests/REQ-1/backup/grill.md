# Grill-me Q&A backup: REQ-1 Retry and idempotency

Generated from the database; do not edit by hand.

## Q1 (grill-me, answered)

On a retry, how do we make sure the same notification is never sent twice?

**Answer:** Every notification carries a notification_id; retries de-duplicate on it

## Q2 (grill-me, answered)

How many times should a failed send be retried?

**Answer:** 3 times

## Q3 (grill-me, answered)

Where do failed sends wait for the retry: the internal MQ's dead-letter queue, or a retry table of our own?

Options: Reuse the MQ dead-letter queue / Own retry table / List the differences first

**Answer:** Own retry table for now; revisit the DLQ later

## Q4 (grill-me, open)

Is the limit of 3 per notification or per channel? For example, if Email fails 3 times, may Slack still try 3 times?

Options: 3 per notification in total / 3 per channel

**Answer:** (none yet)
