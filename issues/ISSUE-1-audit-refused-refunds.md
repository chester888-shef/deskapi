# ISSUE-1: refused refund attempts are not in the audit log

**Reported by:** security review
**Priority:** medium

When a `support` user tries to refund more than the 200 EUR limit, DeskAPI answers 403 and
nothing is written to `audit_log`. A successful refund is audited, a refused one leaves no trace.
We cannot see someone repeatedly probing the limit.

## Expected
Every refused refund attempt (limit exceeded, already refunded, wrong items) writes an audit
entry with `action = "refund_denied"`, the actor, the order, the requested amount in cents and
the channel (`api` or `mcp`). The HTTP answer does not change.

## Acceptance
- A test shows a refused attempt creates exactly one `refund_denied` row.
- A successful refund still creates exactly one `refund` row and no `refund_denied` row.
- The money rules in `deskapi-money` still hold (integer cents).
