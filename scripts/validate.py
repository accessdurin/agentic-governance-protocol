"""Validate the AGP OpenAPI document, HTTP example and action binding fixtures."""

import hashlib
import json
import re
from pathlib import Path

import rfc8785
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate
from yaml import safe_load

ROOT = Path(__file__).resolve().parent.parent
SAFE_INTEGER = (1 << 53) - 1


def reject_number(token):
    raise ValueError(f"Invalid number token {token!r}")


def parse_integer(token):
    value = int(token)
    if token == "-0" or not -SAFE_INTEGER <= value <= SAFE_INTEGER:
        reject_number(token)
    return value


def unique_members(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON member")
    return result


def parse_input(raw):
    return json.loads(
        raw, object_pairs_hook=unique_members, parse_int=parse_integer,
        parse_float=reject_number, parse_constant=reject_number,
    )


def schema_for(api, name):
    return Draft202012Validator(
        {"$ref": f"#/components/schemas/{name}", "components": api["components"]},
        format_checker=FormatChecker(),
    )


def validate_vectors(api):
    fixture = json.loads((ROOT / "examples/action-digests.json").read_text(encoding="utf-8"))
    action_schema = schema_for(api, "Action")
    digests = []
    for vector in fixture["valid"]:
        action = parse_input(vector["input"])
        action_schema.validate(action)
        canonical = rfc8785.dumps(action)
        digest = hashlib.sha256(b"AGP/1 action\n" + canonical).hexdigest()
        digests.append(digest)
        if canonical.decode("utf-8") != vector["canonical"] or digest != vector["digest"]:
            raise ValueError(f"Canonicalization fixture failed: {vector['name']}")
    if digests[0] != digests[1] or len(set(digests)) != len(digests) - 1:
        raise ValueError("Reordering keys must preserve the digest, and each action change must differ")
    for vector in fixture["invalid"]:
        try:
            rfc8785.dumps(parse_input(vector["input"]))
        except (ValueError, rfc8785.CanonicalizationError):
            continue
        raise ValueError(f"Accepted invalid input: {vector['name']}")
    return len(fixture["valid"]) + len(fixture["invalid"])


def validate_http_example(api):
    example = (ROOT / "examples/ticket-approval.http").read_text(encoding="utf-8")
    expanded = example.replace("{{receiptId}}", "rcpt_example")
    expanded = expanded.replace("{{batchReceiptId}}", "rcpt_batch_example")
    bodies = re.findall(r"\n(\{.*?\n?\})(?=\n\n|\n\Z)", expanded, flags=re.DOTALL)
    create, redeem, completed, unresolved, partial = [parse_input(body) for body in bodies]
    schema_for(api, "ApprovalRequest").validate(create)
    schema_for(api, "Action").validate(redeem)
    outcome_schema = schema_for(api, "OutcomeReport")
    for outcome in (completed, unresolved, partial):
        outcome_schema.validate(outcome)
    if create["action"] != redeem:
        raise ValueError("The example must redeem the same action it submitted")
    if unresolved != {**partial, "status": "unknown"} or partial["status"] != "partial":
        raise ValueError("The batch example must settle an unknown outcome on the same receipt")
    return len(bodies)


def validate_outcome_projection(api):
    approval_schema = schema_for(api, "Approval")
    approved = {
        "approvalId": "appr_batch_example",
        "status": "approved",
        "expiresAt": "2030-01-01T12:15:00Z",
        "reviewUrl": "https://approvals.example.org/reviews/appr_batch_example",
        "decisionId": "decision_batch_example",
    }
    outcome = {"status": "partial", "reportedAt": "2030-01-01T12:05:00Z"}
    approval_schema.validate({**approved, "status": "redeemed", "outcome": outcome})
    if approval_schema.is_valid({**approved, "outcome": outcome}):
        raise ValueError("An approval must be redeemed before it can show a partial outcome")


def main():
    api = safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    validate(api)
    vectors = validate_vectors(api)
    bodies = validate_http_example(api)
    validate_outcome_projection(api)
    print(f"Validated OpenAPI 3.1.1, {vectors} action-binding vectors, {bodies} example request bodies, and partial outcome projection.")


if __name__ == "__main__":
    main()
