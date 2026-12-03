# Agentic Governance Protocol

## Human approval for one exact agent action

Public draft 0.2.1 | 3 December 2026 | Initiated by Durin

An agent can propose a tool call in seconds. The person responsible for that call may need context, time and an independent reviewer before it runs. The system must preserve what was reviewed while the run is paused, and show what happened after the review.

The Agentic Governance Protocol (AGP) connects agent frameworks with an approval authority. The authority records a decision for a specific tool, version, destination, requester, agent and set of arguments. A trusted executor submits that same action before it can obtain a one-time receipt. Execution outcomes are recorded separately.

This draft specifies an HTTPS API, exact-action binding, independent review, a recovery-safe redemption contract and optional signed notifications. The whitepaper describes the design. The [protocol specification](https://github.com/accessdurin/agentic-governance-protocol/blob/main/SPEC.md) defines implementer requirements.

# What a person approves

When an agent proposes a mutation, it supplies values that determine which system changes and whose authority is used. A name such as “Create ticket” gives the reviewer too little information. Approval needs to cover the destination and arguments the tool will actually receive.

## A sandbox ticket

An agent proposes creating a support ticket in a sandbox. The runner resolves the target to the sandbox support queue, fixes the tool version, and freezes the title and priority. Durin's design provides the model for what happens next.

- **The runner requests review.** It submits the frozen action and a stable operation key from authenticated application state. It checkpoints the approval identifier before pausing the run.
- **A second person reviews the request.** The authority shows the exact action to an eligible reviewer. The review screen can show context such as the reason and requester, but authority comes from the authenticated decision.
- **The executor redeems once.** After Allow once, the executor presents the action again. The authority compares it with what was reviewed, checks current authorization and expiry, and commits a single receipt.
- **The runner records the effect.** It claims the dispatch before calling the ticket provider. Once the ticket is confirmed, it reports success and associates the outcome with the receipt.

Changing the priority, requester, queue, or tool version after review requires a new decision. JSON objects carry no ordering. When order matters, such as the precedence of fields used to sort records, represent it as an array. The review and executor use the same canonical action. Reordering array items changes the digest and requires a new decision.

## The Durin precedent

Durin's native approvals bind review to the exact tool invocation. Its broker checks current authority before dispatch. Durin's experimental external gateway path exposes request, status and single-use redemption to an external executor. AGP generalizes those ideas into a standalone public interface and proposes recovery and outcome reporting for runners outside Durin.

# Who owns each decision?

## The runner owns the workflow

The runner identifies the authenticated requester and agent through application state, resolves the real target, and preserves the exact action while it waits. Its checkpointer remembers the approval ID and operation key. The model may propose arguments. The runner decides which actions must pass through the approval gate.

## The authority owns the human decision

The authority maps the requester to a known subject, authenticates the reviewer, checks reviewer independence and eligibility, and records the decision with its time. Organizational policy can route review to a person, team or stage according to the deployment. Human review can happen through a dashboard, chat, or another authenticated interface.

The same authority atomically claims each approval at most once. It ties the claim to the authenticated workspace, environment, integration and executor, as well as the frozen action. A notification can wake the runner. The runner reads current state and the authority checks authority again when the executor redeems.

## The executor owns the effect

The executor controls the downstream credentials and enforces the approval gate before a protected action. It claims the dispatch in durable storage and rechecks downstream authorization and preconditions. A deployment that needs revocation to take effect right up to the write must enforce it where that write commits.

The authority can prove what it approved and redeemed. The executor can attest to what it observed downstream. If agents also hold credentials that allow direct calls to a protected system, those calls can bypass this gate. AGP covers the execution path its implementer actually enforces.

# Recovering from failures

## One action, several independent records

An approval records a human decision. A redemption records the authority's handoff to one executor. An outcome records the executor's downstream observation. Keeping these records distinct preserves the evidence even when a process crashes in between.

- **The runner restarts while waiting.** Reload its checkpoint and read the authority's status. Reissuing the original request with the same key recovers the same approval.
- **The redemption response is lost.** Retry using the same key and exact action. The authority can return the original receipt to the same authorized scope. Returning a receipt never extends its dispatch window.
- **The provider times out.** Record an unknown outcome and reconcile from the downstream operation identifier. Retry only through a downstream mechanism that can identify the same operation without duplicating its effect.
- **Only some effects complete.** Suppose an approved batch ends with one ticket created, one confirmed absent, and one still uncertain. Keep the outcome unknown until all three are reconciled. If reconciliation confirms that the third ticket was also omitted, report a terminal partial outcome using a new key. Creating either missing ticket requires a new action and approval.
- **An outcome report arrives again after settlement.** During the recovery window, replaying the identical unknown report with its original key returns the recorded partial outcome without changing it or adding another audit transition. A new key attempting to change that terminal outcome receives a conflict.
- **The decision expires or access is revoked.** A fresh redemption fails. Deployments that require immediate revocation after redemption enforce it at the point of the protected effect.
- **A callback arrives late or twice.** Verify and deduplicate it, then read the current state. Delayed events may describe permission that has already expired.

## The evidence boundary

A claim at the approval server cannot deliver exactly-once effects across a separate tool provider by itself. That requires downstream idempotency or a transaction at the effect boundary. A receipt recovered after a crash may show only that the approval was consumed. The executor needs independent evidence to distinguish full success, a known failure without an effect, a confirmed partial outcome, and an unresolved attempt.

The audit trail links approval and receipt identifiers without exporting sensitive action payloads. Operational traces can show when review started, resolved and led to an effect. Tool credentials, raw arguments, reviewer identities and action digests stay out of general telemetry.

# Integrating an agent framework

## LangGraph and ordinary runners

In LangGraph, prepare and submit in one node, then checkpoint before the node that interrupts. A worker polls or listens for a signed callback and resumes the same thread. The resumed flow reads the authority and then sends the exact action to the executor. This avoids submitting a fresh operation when LangGraph re-enters an interrupted node. A plain worker or another framework can use the same HTTP contract with a different pause mechanism.

MCP can carry the governed tool call or present a review link. Langfuse and other tracing systems can correlate the protocol's identifiers with framework spans. The runner and executor retain the authority checks in either deployment.

## What to prove before rollout

Start with one mock write and one independent reviewer. Verify zero effects while pending, one effect after an approved restart, and zero effects for denial, expiry, changed arguments or unauthorized scope. Race two redemptions and drop a committed response. Simulate a mixed batch with an unresolved effect, settle it only after reconciliation, and replay its original unknown report. Inspect the decision, receipt and actual tool result separately. Test the same fixture through a second runner before calling the integration portable.

## References

- [Durin, Review an exact approval](https://getdurin.com/docs/approvals) covers the product workflow that motivated this draft.
- [Agent Approval Protocol, HTTP API](https://agentapprovalprotocol.io/specification/http) describes related work on single-use consumption and reporting.
- [LangGraph, Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts#when-approval-lives-outside-the-graph) explains how a graph resumes after external review.
- [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785), [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421), [RFC 9530](https://www.rfc-editor.org/rfc/rfc9530), and [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) define canonical JSON, HTTP signatures, content digests and HTTP errors.
- [AGP public repository](https://github.com/accessdurin/agentic-governance-protocol) contains the editable draft, OpenAPI contract and conformance fixtures.
