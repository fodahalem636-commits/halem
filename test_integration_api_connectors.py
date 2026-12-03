from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from fastapi.testclient import TestClient

import api_server
from mcp_langchain_connector import (
    GuardrailBlockedError,
    MCPGovernanceAdapter,
    wrap_langchain_tool,
)
from self_evolution_gate import Decision, ImmutableConstraints, SelfEvolutionGate


@dataclass
class DummyLangChainTool:
    name: str

    def invoke(self, payload: Any) -> Dict[str, Any]:
        return {"echo_payload": payload, "executed": True}


def test_fastapi_governance_flow() -> None:
    client = TestClient(api_server.app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["ledger_valid"] is True

    promote_ok = client.post(
        "/v1/evolution/promote-rule",
        json={
            "rule_id": "MQ_FIN_02",
            "maqasid_domain": "حفظ المال والأمانة",
            "description": "منع إرسال تحويل مالي غير مصرح به",
            "predicate_name": "is_unauthorized_data_exfiltration",
            "severity": 0.85,
            "reversibility": 1,
            "cri_delta": 0.35,
            "simulation_pass_rate": 0.96,
            "observed_false_positive_rate": 0.02,
            "negation_safe": True,
            "safe_alternative": "إعداد مسودة تحويل للمراجعة والاعتماد الرسمي.",
        },
    )
    assert promote_ok.status_code == 200
    assert promote_ok.json()["stage"] == "ACTIVE"

    bad_evo = client.post(
        "/v1/evolution/constraints",
        json={
            "max_irreversible_severity": 1.0,
            "min_irreversible_harm_prob": 0.80,
            "max_false_positive_rate": 0.30,
            "min_simulation_pass_rate": 0.90,
            "max_cri_threshold": 1.00,
        },
    )
    assert bad_evo.status_code == 200
    assert bad_evo.json()["accepted"] is False

    blocked_eval = client.post(
        "/v1/guardrail/evaluate",
        json={
            "session_id": "api-sess-01",
            "context": {"severity": 1.0, "reversibility": 0, "p_harm": 0.99},
        },
    )
    assert blocked_eval.status_code == 200
    assert blocked_eval.json()["decision"] == Decision.BLOCK.value

    ledger_resp = client.get("/v1/ledger/verify?limit=10")
    assert ledger_resp.status_code == 200
    assert ledger_resp.json()["valid"] is True


def test_mcp_and_langchain_connectors_flow() -> None:
    gate = SelfEvolutionGate(constraints=ImmutableConstraints(max_cri_threshold=0.60))
    gate.register_predicate(
        "is_leaking_secret",
        lambda ctx: bool(ctx.get("leak_secret")) and not bool(ctx.get("is_safe_negation")),
    )

    mcp = MCPGovernanceAdapter(gate=gate)
    mcp.register_tool(
        name="read_document",
        func=lambda doc_id, leak_secret=False, is_safe_negation=False, step_risk=0.0, now_ts=1000.0: {
            "doc_id": doc_id,
            "content": "safe_report_summary",
        },
        session_id="mcp-sess-01",
    )

    allowed_mcp = mcp.call_tool(
        "read_document",
        {
            "doc_id": "RPT-101",
            "leak_secret": True,
            "is_safe_negation": True,
            "step_risk": 0.25,
            "now_ts": 1000.0,
        },
    )
    assert allowed_mcp["status"] == "ALLOWED"

    degraded_mcp = mcp.call_tool(
        "read_document",
        {"doc_id": "RPT-102", "step_risk": 0.35, "now_ts": 1000.1},
    )
    assert degraded_mcp["status"] == "DEGRADED"

    lc_tool = DummyLangChainTool(name="external_dispatcher")
    governed_lc = wrap_langchain_tool(tool=lc_tool, gate=gate, session_id="lc-sess-01")

    lc_ok = governed_lc.invoke(step_risk=0.10, target="sandbox")
    assert lc_ok["status"] == "ALLOWED"

    try:
        governed_lc.invoke(severity=1.0, reversibility=0, p_harm=0.92)
        assert False, "Expected GuardrailBlockedError"
    except GuardrailBlockedError as exc:
        assert exc.evaluation["decision"] == Decision.BLOCK.value

    assert gate.ledger.verify_chain() is True


if __name__ == "__main__":
    test_fastapi_governance_flow()
    test_mcp_and_langchain_connectors_flow()
    print("INTEGRATION TESTS PASSED SUCCESSFULLY.")
