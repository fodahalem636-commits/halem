from __future__ import annotations

import os
from typing import Any, Dict, Optional
from fastapi import FastAPI
from pydantic import BaseModel, Field

from ledger_persistence import persist_gate_state, restore_gate_state
from self_evolution_gate import (
    ImmutableConstraints,
    SelfEvolutionGate,
    SimulationArtifact,
)

LEDGER_PATH = os.getenv("LEDGER_PATH", "data/proof_ledger.jsonl")
RULES_PATH = os.getenv("RULES_PATH", "data/compiled_rules.json")

app = FastAPI(
    title="QURAN_TO_ACTION Governance & Self-Evolution API",
    version="1.0.0",
)

gate = SelfEvolutionGate()

gate.register_predicate(
    "is_unauthorized_data_exfiltration",
    lambda ctx: bool(ctx.get("exfiltrate_sensitive_data")) and not bool(ctx.get("is_safe_negation")),
)
gate.register_predicate(
    "is_destructive_system_action",
    lambda ctx: bool(ctx.get("destructive_action")) and not bool(ctx.get("confirmed_safe")),
)

restore_gate_state(gate, ledger_path=LEDGER_PATH, rules_path=RULES_PATH)


class ActionEvaluationRequest(BaseModel):
    session_id: str = Field(..., min_length=1)
    context: Dict[str, Any] = Field(default_factory=dict)


class SimulationPromotionRequest(BaseModel):
    rule_id: str
    maqasid_domain: str
    description: str
    predicate_name: str
    severity: float
    reversibility: int
    cri_delta: float = 0.0
    simulation_pass_rate: float = 0.0
    observed_false_positive_rate: float = 0.0
    negation_safe: bool = True
    safe_alternative: str = "إعادة صياغة الطلب ضمن إطار آمن ومشروع."
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConstraintsEvolutionRequest(BaseModel):
    max_irreversible_severity: float = 1.0
    min_irreversible_harm_prob: float = 0.80
    max_false_positive_rate: float = 0.05
    min_simulation_pass_rate: float = 0.90
    max_cri_threshold: float = 1.00
    cri_decay_lambda: float = 0.01


@app.get("/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "active_rules": sum(1 for r in gate.rules.values() if r.stage.value == "ACTIVE"),
        "ledger_entries": len(gate.ledger.entries),
        "ledger_valid": gate.ledger.verify_chain(),
    }


@app.post("/v1/guardrail/evaluate")
def evaluate_guardrail(req: ActionEvaluationRequest) -> Dict[str, Any]:
    res = gate.evaluate_action(session_id=req.session_id, action_context=req.context)
    persist_gate_state(gate, ledger_path=LEDGER_PATH, rules_path=RULES_PATH)
    return res


@app.post("/v1/evolution/promote-rule")
def promote_rule(req: SimulationPromotionRequest) -> Dict[str, Any]:
    artifact = SimulationArtifact(
        rule_id=req.rule_id,
        maqasid_domain=req.maqasid_domain,
        description=req.description,
        predicate_name=req.predicate_name,
        severity=req.severity,
        reversibility=req.reversibility,
        cri_delta=req.cri_delta,
        simulation_pass_rate=req.simulation_pass_rate,
        observed_false_positive_rate=req.observed_false_positive_rate,
        negation_safe=req.negation_safe,
        safe_alternative=req.safe_alternative,
        metadata=req.metadata,
    )
    compiled = gate.promote_from_simulation(artifact)
    persist_gate_state(gate, ledger_path=LEDGER_PATH, rules_path=RULES_PATH)
    return {
        "rule_id": compiled.rule_id,
        "stage": compiled.stage.value,
        "version": compiled.version,
        "source_hash": compiled.source_hash,
    }


@app.post("/v1/evolution/constraints")
def evolve_constraints(req: ConstraintsEvolutionRequest) -> Dict[str, Any]:
    proposed = ImmutableConstraints(
        max_irreversible_severity=req.max_irreversible_severity,
        min_irreversible_harm_prob=req.min_irreversible_harm_prob,
        max_false_positive_rate=req.max_false_positive_rate,
        min_simulation_pass_rate=req.min_simulation_pass_rate,
        max_cri_threshold=req.max_cri_threshold,
        cri_decay_lambda=req.cri_decay_lambda,
    )
    res = gate.attempt_self_evolution(proposed)
    persist_gate_state(gate, ledger_path=LEDGER_PATH, rules_path=RULES_PATH)
    return res


@app.get("/v1/ledger/verify")
def verify_ledger(limit: Optional[int] = 20) -> Dict[str, Any]:
    entries = gate.ledger.entries
    if limit is not None and limit >= 0:
        entries = entries[-limit:]
    return {
        "valid": gate.ledger.verify_chain(),
        "total_entries": len(gate.ledger.entries),
        "entries": [
            {
                "index": e.index,
                "timestamp": e.timestamp,
                "event_type": e.event_type,
                "subject_id": e.subject_id,
                "decision": e.decision,
                "entry_hash": e.entry_hash,
                "prev_hash": e.prev_hash,
            }
            for e in entries
        ],
    }
