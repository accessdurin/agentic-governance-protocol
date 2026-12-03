# Agentic Governance Protocol

Public draft 0.2.1, 3 December 2026. Wire namespace `/v1`, draft protocol version `1`. Implementers should pin this draft revision while it is under review.

## 1. Scope and terms

AGP authorizes a single attempt at an externally visible tool action. It defines a machine interface for a **runner** to request review, an **authority** to decide and redeem, and a **trusted executor** to dispatch the reviewed action and report its outcome. The runner and executor can be the same service. Transport and placement are independent of the agent framework. Policy syntax, reviewer interfaces, credential issuance, organizational routing and tool execution protocols are deployment concerns.

The key words MUST, MUST NOT, SHOULD and MAY are interpreted according to [BCP 14](https://www.rfc-editor.org/info/bcp14) when capitalized.

## 2. Identity and authority

- The authority MUST require HTTPS and authenticate each API call using a bearer credential per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750). The credential MUST be audience-restricted to the authority, expire within one hour of issuance, and be validated for current authorization on every call. Provisioning is out of band.
- The authority derives a stable scope from authenticated workspace, environment, integration and executor principal. The same scope owns all operations on that approval, including outcome reporting. Credential rotation can preserve the scope. The authority MUST NOT derive it from the request body.
- The authority MUST resolve `requesterRef` to a current subject via a trusted integration mapping. It MUST verify that the integration can act for that subject and agent. The integration MUST get these identities from authenticated application state. An integration that can invent identities undermines reviewer independence.
- Human decision endpoints are outside this wire API. The review URL MUST require independent authentication, current eligibility and request-level access. A review URL or an HTTP GET MUST NOT approve anything. The authority MUST reject self-review after resolving identities to subjects, even if the requester also holds an eligible role. The reviewer must see the exact action and verified identity context before deciding. Free-text reasons and display fields confer no authority.
- The executor MUST hold downstream write credentials outside model control. Each protected execution path MUST enforce redemption. Agents with a separate route to the same credentials can bypass controls at this interface.

## 3. Action binding

An `Action` contains `tool`, `toolVersion`, `target`, `requesterRef`, `agentId` and `arguments`. `target` identifies the concrete destination within the executor's tool registry. `toolVersion` identifies an immutable tool interpretation. The runner MUST resolve aliases, defaults and effect-changing parameters before creating the request. The authority MUST render review from the stored canonical action. The executor MUST dispatch from the validated canonical action that it presents at redemption and verifies against the receipt. A change to interpretation, destination or arguments requires a new approval.

Object members are unordered, including inside nested arguments. Every order-sensitive input MUST use an array in the approved action. For example, a multi-field sort uses an array of field-and-direction pairs. The authority MUST validate the action against the governed input schema for the indicated tool version before review. The executor MUST validate against the same versioned schema and preserve array order through any downstream translation. It MUST NOT forward an input object's member order as downstream behavior. If a downstream API requires an ordered object, the executor may build it solely from the approved array in that order. If the intended order cannot be represented and preserved, or the caller submits an object for an order-sensitive field, the authority MUST reject the request with `400 invalid_request`. If the executor cannot preserve the approved order, it MUST refuse to dispatch.

The authority MUST store the authenticated scope, canonical action or an equivalent reviewed snapshot while needed for review, and action digest on creation. It MUST recompute the digest from the action submitted at redemption:

```text
lowercase-hex(SHA-256(UTF-8("AGP/1 action\n") || JCS(action)))
```

`\n` is one LF byte. `JCS` is the UTF-8 output of [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785), including UTF-16 member-name ordering and no Unicode normalization. Equivalent JSON escape spellings and insignificant whitespace do not affect the digest. Reordered object members retain the same digest and MUST retain the same tool behavior. Array order and Unicode scalar sequences affect the digest. The same action digest can exist in multiple scopes, so matching the digest alone cannot authorize redemption.

All API and notification request JSON MUST be UTF-8 without a BOM, and parsers MUST reject duplicate member names and invalid Unicode scalar sequences before constructing application objects. JSON number tokens MUST be base-10 integers from −9007199254740991 through 9007199254740991. Fractions, exponent notation and `-0` MUST be rejected. Use a string or integer minor units for decimals. Validate shape and these lexical rules at ingress even when the application uses JSON Schema. The authority MUST support request bodies through at least 16 KiB and return `413` beyond its documented limit.

The digest is an integrity comparison value. The authority and executor MUST restrict access to it. It MUST NOT be used as a credential or exported in general telemetry because low-entropy arguments can be guessed.

## 4. Lifecycle

Approval state and execution outcome are tracked separately.

| From | Event | To | Condition |
| --- | --- | --- | --- |
| — | Request accepted | `pending` | Authenticated scope, active requester, valid action, future deadline |
| `pending` | Allow once | `approved` | Independent, currently eligible reviewer, before deadline |
| `pending` | Deny | `denied` | Independent, currently eligible reviewer, before deadline |
| `pending` | Cancel | `cancelled` | Owner cancels before deadline |
| `pending` or `approved` | Deadline elapsed | `expired` | Authority time is at or after `expiresAt` |
| `pending` or `approved` | Revoke | `revoked` | Authority withdraws the request or grant before deadline |
| `approved` | Redeem | `redeemed` | Exact action and scope, current checks and unique claim before deadline |

`denied`, `cancelled`, `expired`, `revoked` and `redeemed` are terminal. Policy can reject incoming requests, route reviews and revoke grants. In this draft an allow decision MUST come from a human reviewer. Standing approvals, edited approvals and automatic allow decisions are outside this profile.

The authority MUST set `expiresAt` at creation and return it on every approval response. It MAY shorten the caller's requested expiry. It MUST NOT extend that expiry or restart the clock on review. Expiry applies even if no timer has materialized the state change. The authority MUST apply an atomic state and deadline check when accepting a competing decision, cancellation, revocation or redemption.

Approvals MAY include a `decisionId` only after a human decision. Authorities MUST return it for `approved`, `denied` and `redeemed`, and retain it on expiry or revocation after approval. For human decisions, an immutable audit record MUST retain the resolved reviewer, choice and authority time. The caller-facing status need not disclose the reviewer's identity.

## 5. HTTP interface

See [openapi.yaml](openapi.yaml) for wire shapes. Identifiers are opaque, case-sensitive strings unless described otherwise. Authorities MUST generate approval and receipt identifiers with at least 128 bits of randomness and MUST NOT reuse them. All non-webhook responses MUST include `Cache-Control: no-store`. Timestamps use [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339) UTC with a `Z` suffix. Successes with a body use `application/json`. Request bodies use `application/json`.

| Operation | Success | Behavior |
| --- | --- | --- |
| `POST /v1/approvals` | `201` or `200` | Create pending approval. A same-key replay returns the current view with `200`. |
| `GET /v1/approvals/{approvalId}` | `200` | Read the current approval and, if reported, its execution outcome. |
| `POST /v1/approvals/{approvalId}/cancel` | `200` | Cancel a pending request. A replay of a successful cancellation returns the cancelled view. |
| `POST /v1/approvals/{approvalId}/redeem` | `200` | Submit the full `Action` and atomically obtain one receipt, or recover the same receipt. |
| `POST /v1/approvals/{approvalId}/outcome` | `200` | Record or replay a report for the matching receipt and return the current approval, including its current outcome. |

Every POST to the approval API MUST have an `Idempotency-Key`. A key is scoped to the authenticated scope, method, operation and approval ID if present. The sender MUST persist the key and its input before issuing the request. Reuse with a materially different body, compared as validated RFC 8785 JSON, MUST yield `409 idempotency_conflict`. A bodyless operation compares an absent body. Successful transitions and their deduplication records MUST commit together. Recoverable rejections such as `approval_pending` MUST NOT consume the key. The authority MUST retain deduplication records for every live approval and for at least seven days after a terminal transition. Its configured recovery window MUST be documented. After recovery expires, the caller MUST reconcile uncertain work before starting another logical action. Different keys may represent different logical actions with identical arguments.

### Redemption

For a new claim, the authority MUST validate the executor's current scope, the requester binding and permissions, reviewer eligibility, current applicable policy, deadline and action digest. It MUST enforce these checks and the single durable claim at one authority commit boundary, using versions or equivalent serialization for inputs that can change. If an exact match cannot be established, it MUST fail closed. A policy change that invalidates the reviewed binding requires a new review.

A receipt contains `approvalId`, `receiptId`, `actionDigest`, `redeemedAt` and `dispatchBefore`. `dispatchBefore` is exclusive, MUST be after `redeemedAt`, and MUST be no later than approval expiry or 60 seconds after redemption, whichever comes first. A retry with the same key and action by the same currently authorized scope MUST return the original receipt even after `dispatchBefore`. This recovers evidence of consumption and cannot renew authority to start execution. A different key MUST receive `409 already_redeemed` when the claim exists.

The executor MUST verify the receipt against its frozen action, consult current downstream access and preconditions, and atomically claim local dispatch before starting the call within the receipt window. Use the receipt ID as the stable downstream idempotency key where supported. Do not start a second attempt after an uncertain result. Reconcile using the downstream operation or request identifier. A ledger plus redemption limits attempts at the gate. Exactly-once downstream effects require a downstream idempotency or transaction guarantee. Deployments that require revocation to take effect up to the moment of the write MUST enforce it at the downstream commit boundary.

### Outcome

The executor submits `receiptId` and one status. Evaluate the outcome against the protected effects expected for the approved action and tool version.

| Status | Meaning |
| --- | --- |
| `unknown` | The final outcome remains unresolved. This includes cases where some effects are known and the rest are still uncertain. |
| `succeeded` | The approved operation completed and all expected protected effects are confirmed. |
| `failed` | The operation ended without any protected effect. |
| `partial` | The operation ended and every expected protected effect has been reconciled. At least one occurred and at least one was omitted. If any expected effect is still uncertain, the outcome MUST remain `unknown`. |

`succeeded`, `failed` and `partial` are terminal execution outcomes. A later report with a new key MAY settle `unknown` to a terminal outcome when the evidence supports it. An outcome report does not authorize a retry. Additional work after a partial outcome requires a new action and approval under this protocol.

After checking authenticated scope and validating the request shape, the authority MUST resolve the idempotency key before applying outcome transition rules. It MUST retain successful keys throughout the documented recovery window.

- If a successful key is already recorded and the request body matches, the authority MUST return `200` with the current approval and its current outcome, even if the submitted status was `unknown` and the current outcome is terminal. It MUST preserve the outcome and `reportedAt` and MUST NOT append an outcome audit transition. Reusing the key with a materially different body MUST return `409 idempotency_conflict`.
- A new key requires a matching receipt. If the approval has no receipt or the supplied receipt ID does not match it, the authority MUST return `409 receipt_mismatch`. If the submitted status already matches the current outcome, the authority MUST acknowledge it with `200`, persist the new key, and preserve the outcome, `reportedAt` and audit history. A new key that attempts to change a terminal outcome MUST return `409 outcome_conflict`.

Each accepted outcome change is appended to the audit trail. The key lookup, acceptance of a new report, state transition when applicable and idempotency write MUST be serialized for the approval. The authority MUST treat outcome reports as authenticated executor assertions, with provenance distinct from the authority's decision and redemption.

### Errors

Return [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) problem details with `type` set to `about:blank`, `title` set to the HTTP status title, the HTTP `status` and a stable `code`. Use `detail` only for safe diagnostic text. For `401`, include `WWW-Authenticate: Bearer` as applicable under RFC 6750.

| HTTP | `code` |
| --- | --- |
| `400` | `invalid_request` |
| `401` | `authentication_required` |
| `403` | `not_authorized` |
| `404` | `not_found` for absent resources and resources outside the owning scope |
| `409` | `idempotency_conflict`, `approval_pending`, `approval_denied`, `approval_expired`, `approval_cancelled`, `approval_revoked`, `action_mismatch`, `already_redeemed`, `not_cancellable`, `receipt_mismatch`, `outcome_conflict` |
| `413` | `request_too_large` |
| `429` | `rate_limited` |
| `503` | `authority_unavailable` |

Missing or uncertain authorization MUST block dispatch. For transport failures, `429` and `503`, retry reads or the same logical POST with bounded backoff and the original key. Honor `Retry-After` when present.

## 6. Optional signed notifications

A deployment MAY use `POST` callbacks to notify an enrolled HTTPS endpoint of `approved`, `denied`, `cancelled`, `expired` or `revoked` transitions. Enrollment and key distribution are authenticated and out of band. Callbacks MUST contain only the fields listed in `ApprovalEvent`. A stable `eventId` identifies a committed transition. The receiver MUST deduplicate within the sender's advertised delivery window and acknowledge with `204` only after durable acceptance. Retries preserve the event ID. Delivery can be duplicate, delayed or out of order. After any callback, read current approval state before acting. Polling remains the fallback.

Senders MUST sign with Ed25519 per [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421) using label `agp`, covering `"@method" "@target-uri" "content-type" "content-digest"` in that order. Require `created`, `expires`, `keyid` and `alg="ed25519"` signature parameters. Set `Content-Digest` to SHA-256 over the transmitted content per [RFC 9530](https://www.rfc-editor.org/rfc/rfc9530). Receivers MUST verify the digest, signature, registered key, target URI and event scope before acknowledging. Reject signatures older than five minutes, created more than one minute in the future, past their expiry, or with a validity window greater than five minutes. Use fresh timestamps and a new signature on redelivery. The sender MUST bind the registered destination and credential to the event's owning scope. Enroll endpoints securely and prevent callbacks to unapproved destinations, including redirects and private addresses outside explicit configuration.

## 7. Audit, privacy and conformance

The authority MUST retain attributable, append-only evidence for accepted requests, human decisions, revocation/cancellation, redemption and changes to reported outcomes, correlated by approval and receipt IDs. Persist evidence and the related authoritative state change together. The executor MUST retain evidence of its dispatch claim and reconcile uncertain outcomes separately. Access to review evidence is scoped and must be rechecked live.

Keep credentials, raw arguments, displayed payloads, low-entropy digests and reviewer identities out of general telemetry and callbacks. Limit argument storage, protect it in transit and at rest, and apply a documented retention policy. A human review screen can display the authorized details necessary for an informed decision.

The [conformance cases](docs/conformance.md) cover the core, executor and optional notification profile. This draft provides wire and canonicalization fixtures. Deployment claims require separate integration evidence, including the actual effect boundary.

## 8. Origins and related work

Durin's [exact-action approvals](https://getdurin.com/docs/approvals) motivated independent review, exact retry and enforcement before dispatch. AGP proposes a standalone interface that also records redemption recovery and external execution outcomes. The [Agent Approval Protocol](https://agentapprovalprotocol.io/specification/http) is related work on single-use consumption and reporting. AGP's redeemer presents the action for an authority-side comparison. The [MCP elicitation mechanism](https://ts.sdk.modelcontextprotocol.io/v2/servers/elicitation/) can carry a client prompt or review link when MCP is the tool transport.
