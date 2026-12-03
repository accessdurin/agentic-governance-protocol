"""Validate the AGP OpenAPI document, HTTP example and action binding fixtures."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import rfc8785
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate
from yaml import safe_load

ROOT = Path(__file__).resolve().parent.parent
SAFE_INTEGER = (1 << 53) - 1


@dataclass(frozen=True)
class PostExample:
    target: str
    key: str
    body: dict[str, object]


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
    return validator_for_schema(api, {"$ref": f"#/components/schemas/{name}"})


def validator_for_schema(api, schema):
    return Draft202012Validator(
        {**schema, "components": api["components"]},
        format_checker=FormatChecker(),
    )


def validate_ordered_sort_pair(actions, digests):
    priority_name = "ordered sort prioritizes priority"
    creation_name = "same ordered sort prioritizes creation time"
    if priority_name not in actions or creation_name not in actions:
        raise ValueError("Both order-sensitive sort vectors are required")
    priority = actions[priority_name]
    creation = actions[creation_name]
    priority_sort = [
        {"field": "priority", "direction": "asc"},
        {"field": "createdAt", "direction": "asc"},
    ]
    if priority["arguments"].get("sort") != priority_sort:
        raise ValueError("The first sort vector must prioritize priority before creation time")
    reversed_action = {**priority, "arguments": {**priority["arguments"], "sort": priority_sort[::-1]}}
    if creation != reversed_action or digests[priority_name] == digests[creation_name]:
        raise ValueError("Reversing only the sort precedence must produce a different digest")


def validate_vectors(api):
    fixture = json.loads((ROOT / "examples/action-digests.json").read_text(encoding="utf-8"))
    action_schema = schema_for(api, "Action")
    actions = {}
    digests = {}
    for vector in fixture["valid"]:
        name = vector["name"]
        if name in actions:
            raise ValueError(f"Duplicate canonicalization fixture name: {name}")
        action = parse_input(vector["input"])
        action_schema.validate(action)
        canonical = rfc8785.dumps(action)
        digest = hashlib.sha256(b"AGP/1 action\n" + canonical).hexdigest()
        actions[name] = action
        digests[name] = digest
        if canonical.decode("utf-8") != vector["canonical"] or digest != vector["digest"]:
            raise ValueError(f"Canonicalization fixture failed: {name}")
    if (
        digests["sandbox ticket"] != digests["reordered tool and argument keys"]
        or len(set(digests.values())) != len(digests) - 1
    ):
        raise ValueError("Reordering keys must preserve the digest, and each action change must differ")
    validate_ordered_sort_pair(actions, digests)
    for vector in fixture["invalid"]:
        try:
            rfc8785.dumps(parse_input(vector["input"]))
        except (ValueError, rfc8785.CanonicalizationError):
            continue
        raise ValueError(f"Accepted invalid input: {vector['name']}")
    return len(fixture["valid"]) + len(fixture["invalid"])


def post_examples(example):
    variables = dict(re.findall(r"^@(\w+)\s*=\s*(\S+)$", example, flags=re.MULTILINE))
    for block in re.split(r"^###.*$", example, flags=re.MULTILINE):
        wire = block.strip()
        if not wire.startswith("POST "):
            continue
        head, _, raw_body = wire.partition("\n\n")
        request_line, *header_lines = head.splitlines()
        headers = {
            name.lower(): value.strip()
            for name, _, value in (line.partition(":") for line in header_lines)
        }
        body = re.sub(r"\{\{(\w+)\}\}", lambda match: variables[match[1]], raw_body)
        target = re.sub(r"\{\{(\w+)\}\}", lambda match: variables[match[1]], request_line[5:])
        yield PostExample(target, headers["idempotency-key"], parse_input(body))


def validate_outcome_examples(unresolved, partial, replay, stale, changed):
    if any(sample.target != unresolved.target for sample in (partial, replay, stale, changed)):
        raise ValueError("All batch reports must use the same approval")
    if not unresolved.target.endswith("/outcome"):
        raise ValueError("The batch reports must call the outcome endpoint")
    if unresolved.body != {**partial.body, "status": "unknown"} or partial.body["status"] != "partial":
        raise ValueError("The batch example must settle an unknown outcome on the same receipt")
    if partial.key == unresolved.key:
        raise ValueError("Settling unknown to partial requires a new idempotency key")
    if replay != unresolved:
        raise ValueError("The replay must repeat the original unknown body and key")
    if stale.body != unresolved.body or stale.key in {unresolved.key, partial.key}:
        raise ValueError("The stale-status conflict must send the unknown body with a fresh key")
    if changed.body != partial.body or changed.key != unresolved.key:
        raise ValueError("The idempotency conflict must send the changed body using the accepted unknown key")


def validate_http_example(api):
    example = (ROOT / "examples/ticket-approval.http").read_text(encoding="utf-8")
    requests = list(post_examples(example))
    create, redeem, completed, unresolved, partial, replay, stale, changed = requests
    schema_for(api, "ApprovalRequest").validate(create.body)
    schema_for(api, "Action").validate(redeem.body)
    key_schema = api["components"]["parameters"]["IdempotencyKey"]["schema"]
    for request in requests:
        validator_for_schema(api, key_schema).validate(request.key)
    outcome_schema = schema_for(api, "OutcomeReport")
    for outcome in (completed, unresolved, partial, replay, stale, changed):
        outcome_schema.validate(outcome.body)
    if create.body["action"] != redeem.body:
        raise ValueError("The example must redeem the same action it submitted")
    if completed.body["status"] != "succeeded":
        raise ValueError("The single ticket example must report a successful outcome")
    validate_outcome_examples(unresolved, partial, replay, stale, changed)
    return len(requests)


def validate_outcome_responses(api):
    approval_schema = schema_for(api, "Approval")
    responses = api["paths"]["/v1/approvals/{approvalId}/outcome"]["post"]["responses"]
    success = validator_for_schema(api, responses["200"]["content"]["application/json"]["schema"])
    conflict = validator_for_schema(api, responses["409"]["content"]["application/problem+json"]["schema"])
    approved = {
        "approvalId": "appr_batch_example",
        "status": "approved",
        "expiresAt": "2030-01-01T12:15:00Z",
        "reviewUrl": "https://approvals.example.org/reviews/appr_batch_example",
        "decisionId": "decision_batch_example",
    }
    outcome = {"status": "partial", "reportedAt": "2030-01-01T12:05:00Z"}
    redeemed = {**approved, "status": "redeemed"}
    success.validate({**redeemed, "outcome": outcome})
    if success.is_valid(redeemed):
        raise ValueError("A successful report or replay must include the current outcome")
    if approval_schema.is_valid({**approved, "outcome": outcome}):
        raise ValueError("An approval must be redeemed before it can show a partial outcome")
    problem = {"type": "about:blank", "title": "Conflict", "status": 409}
    for code in ("outcome_conflict", "idempotency_conflict", "receipt_mismatch"):
        conflict.validate({**problem, "code": code})


def main():
    api = safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    validate(api)
    vectors = validate_vectors(api)
    bodies = validate_http_example(api)
    validate_outcome_responses(api)
    print(f"Validated OpenAPI 3.1.1, {vectors} action-binding vectors, {bodies} example POSTs, and outcome response schemas.")


if __name__ == "__main__":
    main()
