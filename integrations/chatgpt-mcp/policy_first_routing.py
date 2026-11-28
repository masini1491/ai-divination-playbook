"""Policy-first route contract for new MCP casts; no keyword method selection.

ChatGPT reads the SHA-pinned METHOD_ROUTING.md and chooses the judgment function
and method. The MCP only checks source identity and structural/contract gates.
Hash identity does NOT prove the model understood the natural-language policy.
"""
from __future__ import annotations
import hashlib
import json
import re
from typing import Any

from auto_routing import FUNCTION_METHOD, TOOLS
from policy_adapter import _bundle

POLICY_ROUTE_VERSION = "policy-first-v1"
QUESTION_ID_PATTERN = re.compile(r"^q_[0-9a-f]{16,32}$")
ROUTE_BASIS = frozenset({"policy_routing", "user_method_override"})
DECISION_KEYS = frozenset({
    "source_commit", "policy_sha256", "selected_method",
    "judgment_function", "selection_basis", "has_completion_rule",
    "has_horizon",
})


def routing_identity() -> dict[str, str]:
    """Read verified generated owner; never fetch an unpinned URL."""
    pack = _bundle()  # validates all owners and the manifest
    owner = pack["owners"]["METHOD_ROUTING.md"]
    return {"source_commit": pack["source_commit"],
            "policy_sha256": owner["sha256"],
            "owner": "METHOD_ROUTING.md",
            "routing_version": POLICY_ROUTE_VERSION}


def _reject(status: str, reason_code: str, question: str | None = None,
            field: str | None = None, expected: Any = None) -> dict:
    result = {"status": status, "router_version": POLICY_ROUTE_VERSION,
              "reason_code": reason_code, "cast_executed": False}
    if question is not None:
        result["question"] = question
    if field is not None:
        result["field"] = field
        result["expected"] = expected
    return result


def route_from_policy(question_id: str, route_decision: dict,
                      tarot_count: int = 3) -> dict[str, Any]:
    """Verify a caller-selected route without receiving any question text.

    question_id is an opaque client-local identifier, never a digest of the
    original question. The server cannot verify semantics or claimed overrides.
    """
    if not isinstance(question_id, str) or not QUESTION_ID_PATTERN.fullmatch(question_id):
        return _reject("invalid_input", "invalid_opaque_question_id",
                       field="question_id", expected="q_[0-9a-f]{16,32}")
    if type(tarot_count) is not int or not 1 <= tarot_count <= 24:
        return _reject("invalid_input", "invalid_tarot_count",
                       field="tarot_count", expected="integer 1..24")
    if not isinstance(route_decision, dict) or set(route_decision) != DECISION_KEYS:
        return _reject("invalid_input", "invalid_route_decision_schema",
                       field="route_decision", expected=sorted(DECISION_KEYS))
    if (type(route_decision["has_completion_rule"]) is not bool
            or type(route_decision["has_horizon"]) is not bool):
        return _reject("invalid_input", "boolean_flags_required",
                       field="route_decision.has_completion_rule"
                       if type(route_decision["has_completion_rule"]) is not bool
                       else "route_decision.has_horizon", expected="boolean")

    identity = routing_identity()
    if (route_decision["source_commit"] != identity["source_commit"]
            or route_decision["policy_sha256"] != identity["policy_sha256"]):
        return _reject("invalid_input", "ROUTING_POLICY_IDENTITY_MISMATCH",
                       field="route_decision.source_commit"
                       if route_decision["source_commit"] != identity["source_commit"]
                       else "route_decision.policy_sha256",
                       expected="exact values returned by get_routing_policy")

    method = route_decision["selected_method"]
    judgment = route_decision["judgment_function"]
    basis = route_decision["selection_basis"]
    if not isinstance(method, str) or method not in TOOLS:
        return _reject("unsupported_method", "method_not_in_mcp_allowlist",
                       field="route_decision.selected_method", expected=sorted(TOOLS))
    if not isinstance(judgment, str) or judgment not in {*FUNCTION_METHOD, "unclear"}:
        return _reject("invalid_input", "invalid_route_function_or_basis",
                       field="route_decision.judgment_function",
                       expected=sorted([*FUNCTION_METHOD, "unclear"]))
    if not isinstance(basis, str) or basis not in ROUTE_BASIS:
        return _reject("invalid_input", "invalid_route_function_or_basis",
                       field="route_decision.selection_basis", expected=sorted(ROUTE_BASIS))
    if basis == "policy_routing":
        if judgment == "unclear":
            return _reject("needs_clarification", "judgment_function_unclear",
                           "你要看人物心理／選項比較、事件演變，還是具體事件的結果？")
        if FUNCTION_METHOD[judgment] != method:
            return _reject("invalid_input", "ROUTE_FUNCTION_METHOD_MISMATCH",
                           field="route_decision.selected_method",
                           expected=FUNCTION_METHOD[judgment])
    # User overrides may legitimately differ from the default function.
    # Route execution MUST NOT quietly reinterpret the selected method.
    if method == "liuyao" and (
            not route_decision["has_completion_rule"]
            or not route_decision["has_horizon"]):
        return _reject("needs_clarification", "completion_contract_incomplete",
                       "請確認這件事的可驗證完成條件與判定期限。")

    ticket = hashlib.sha256(json.dumps(
        {"question_id": question_id, "decision": route_decision,
         "tarot_count": tarot_count},
        sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return {
        "status": "ready",
        "router_version": POLICY_ROUTE_VERSION,
        "question_id": question_id,
        "routing_source": "client_canonical_policy_read",
        "selection_reason": basis,
        "judgment_function": judgment,
        "selected_method": method,
        "selected_tool": TOOLS[method],
        "tarot_count": tarot_count if method == "tarot" else None,
        "routing_policy_identity": identity,
        "route_request_sha256": ticket,
    }
