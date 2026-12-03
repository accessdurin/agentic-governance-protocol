# Agentic Governance Protocol

An open protocol for authorizing one exact agent action before it runs.

**Status:** Public draft 0.2.0 · 3 December 2026 · Apache-2.0

AGP connects an agent runner to an approval authority. The runner submits the exact tool, target, requester, agent and arguments. An independent reviewer decides. Immediately before dispatch, a trusted executor presents the same action and redeems the decision once. The authority records the decision and redemption, and the executor reports the outcome separately.

| Start here | Contents |
| --- | --- |
| [Whitepaper (PDF)](output/pdf/agentic-governance-protocol-whitepaper.pdf) | The design, trust boundaries, and a worked example |
| [Whitepaper source](docs/whitepaper.md) | Editable text version |
| [Protocol specification](SPEC.md) | Normative behavior for authorities and executors |
| [OpenAPI contract](openapi.yaml) | HTTP operations, schemas, and signed webhook shape |
| [Conformance cases](docs/conformance.md) | Required behavior and portable action-digest vectors |
| [Worked HTTP example](examples/ticket-approval.http) | Request, status, exact redemption, and outcome |

## How it works

1. **Request.** A trusted runner freezes a proposed action and submits it with a stable operation key.
2. **Review.** The authority verifies reviewer eligibility and records one attributable decision. The requester cannot approve their own action.
3. **Redeem.** The executor resubmits the action. The authority checks the exact payload, current authorization and expiry before issuing one execution receipt.
4. **Report.** The executor uses its dispatch ledger and reports whether execution succeeded, failed without an effect, ended with confirmed partial effects, or remains unresolved.

The core works over HTTPS. Agent frameworks supply pause and resume, and tools can still run through a governed MCP gateway. A callback can wake the runner, which reads the current authority state before attempting redemption.

AGP was initiated by Durin. This repository contains the first protocol draft and conformance material. Reference servers, framework packages and deployed conformance are future work. Feedback on the draft is welcome through [GitHub Issues](https://github.com/accessdurin/agentic-governance-protocol/issues).
