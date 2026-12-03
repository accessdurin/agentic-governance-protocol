# Conformance cases

The authority, trusted executor and optional notification profile have separate responsibilities. These cases are acceptance criteria for implementations. The repository's validator checks the HTTP document, sample shapes and canonicalization fixtures without a running service.

## Authority

| Case | Expected behavior |
| --- | --- |
| A1. Same create key and same body, including reordered keys | One approval. Replay returns the same ID and current state. |
| A2. Same create key, different reason or action | `409 idempotency_conflict`. Original request is unchanged. |
| A3. Requester attempts review through another account linked to the same subject | Review is refused. No decision is committed. |
| A4. An expired request races an allow decision | At or beyond the deadline, no approval can be committed. |
| A5. Different tenant, environment, integration or executor reads or redeems a known ID | `404 not_found`. No evidence or state change is disclosed. |
| A6. Requester access, reviewer eligibility or applicable policy changes before redeem | Redemption fails despite an earlier approval. No receipt is issued. |
| A7. Changing target, version, requester, agent, tool or one argument | `409 action_mismatch` for a caller with authority to redeem the original. No claim is made. |
| A8. Approved action with order-insensitive object keys reordered | Redemption succeeds. Review and dispatch produce the same semantics from the canonical action. An array reordered or distinct Unicode scalar sequence requires new review. |
| A8a. Two otherwise identical actions reverse the order of a sort array | They have different digests. Redeeming an approval with reversed sort precedence returns `409 action_mismatch`. |
| A8b. A tool input uses an object to express order-sensitive sort precedence | Reject before review with `400 invalid_request`. When translating a valid approved array into a provider-specific ordered object, preserve its sequence. |
| A9. Two different redemption keys race | Exactly one receipt. The losing key receives `409 already_redeemed`. |
| A10. Response lost after committed redemption | Same key, exact action and authenticated scope recover the original receipt. The dispatch window is unchanged. |
| A11. Cancellation races a human decision | The authority serializes the transitions. If cancellation wins no decision is written. If the decision wins, cancellation returns `409 not_cancellable`. |
| A12. An explicit revocation races redemption | A revocation that commits first prevents a new receipt. A committed redemption remains historical evidence. |
| A13. The executor reports `unknown`, then proves success | Both transitions are audited. A conflicting terminal result is refused. |
| A13a. A completed batch has one confirmed effect, one confirmed omission, and one unresolved effect | The executor reports `unknown`. Once it reconciles every effect and confirms a mixed result, a new key can settle the outcome to `partial`. |
| A13b. The executor replays the original `unknown` report with its accepted key after settling to `partial` | `200` returns the current `partial` outcome with its original `reportedAt`. The replay creates no audit transition. |
| A13c. The executor uses a fresh key for a stale `unknown` report after settlement | `409 outcome_conflict`. The terminal outcome is unchanged. |
| A13d. The executor uses an accepted key with a different body | `409 idempotency_conflict`, even if the submitted status happens to match the terminal outcome. |
| A13e. The executor repeats the current outcome using a new key | `200` returns the current outcome and the new key is recorded. The current `reportedAt` and outcome audit history are preserved. |
| A14. Duplicate JSON member, unpaired surrogate, fractional/exponent number, negative zero or unsafe integer | `400 invalid_request` before application dispatch. |

## Trusted executor

| Case | Expected behavior |
| --- | --- |
| E1. Pending, denied, revoked, cancelled or expired approval | No protected effect. |
| E2. Restart while waiting, then successful review | Resume the same scoped approval and exact action. One downstream effect with the idempotent fixture. |
| E3. Crash after provider accepted the action, before outcome was recorded | Preserve uncertainty. Reconcile using the stable downstream operation ID. Never create a fresh operation automatically. |
| E4. Same receipt arrives twice or on two workers | One local dispatch claim. For a provider with idempotency, replay uses the same downstream key. |
| E5. Receipt recovered after `dispatchBefore` | Read-only recovery of history. No new dispatch. |
| E6. Downstream access withdrawn before dispatch | Executor blocks the effect. |
| E7. Runner submits a proposal while a protected provider is reachable by a second path | Deployment test fails if the agent can use that second path without the gate. |
| E8. A confirmed partial outcome leaves one intended effect undone | The receipt grants no further dispatch. Submitting the remaining work requires a new approval. |

## Optional notifications

| Case | Expected behavior |
| --- | --- |
| N1. Body or target URL is altered | Signature or content digest verification fails. |
| N2. Webhook is redelivered | Acknowledge after durable acceptance and schedule at most one wake-up per event ID. |
| N3. Earlier allowed event arrives after revocation | Read current state; a new redemption still fails. |
| N4. Delivery is lost or delayed | Polling can recover the authoritative state. |
| N5. Valid event arrives signed for a different registered receiver | Reject. A registration establishes which key and integration scope may use the receiver. |

## Run the portable checks

Run `uv run --with rfc8785 --with openapi-spec-validator python scripts/validate.py`. The validator uses [action-digests.json](../examples/action-digests.json) to test sorted members, changed arguments and targets, case and Unicode behavior, order-sensitive arrays, number limits and invalid raw JSON. The validator requires both ordered sort fixtures and checks the HTTP example's settlement and replay keys. Independent implementations should reproduce the canonical byte strings and digests and exercise the authority transitions against a running service. To rebuild the PDF from source, run `uv run --with reportlab python scripts/render-whitepaper.py`.
