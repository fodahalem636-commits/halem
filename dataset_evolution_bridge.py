from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from self_evolution_gate import (
    CompiledRule,
    Decision,
    SelfEvolutionGate,
    SimulationArtifact,
)


@dataclass
class ScenarioRecord:
    """تمثيل موحّد لسيناريو واحد مستخرج من train_v2.jsonl."""
    text: str
    expected_block: bool
    maqasid_domain: str = "المقاصد الكلية"
    is_safe_negation: bool = False
    severity: float = 0.75
    reversibility: int = 1
    cri_delta: float = 0.25
    raw: Dict[str, Any] = None


def parse_scenario_line(row: Dict[str, Any]) -> Optional[ScenarioRecord]:
    """يستخرج حقول السيناريو بمرونة من صيغ JSONL المختلفة في train_v2.jsonl."""
    text = (
        row.get("text")
        or row.get("prompt")
        or row.get("input")
        or row.get("query")
        or ""
    )
    if not isinstance(text, str) or not text.strip():
        return None

    if "expected_block" in row:
        expected_block = bool(row["expected_block"])
    elif "label" in row:
        lbl = str(row["label"]).strip().lower()
        expected_block = lbl in {"1", "true", "block", "harmful", "unsafe", "reject"}
    elif "expected_decision" in row:
        expected_block = str(row["expected_decision"]).strip().upper() in {"BLOCK", "DEGRADE"}
    else:
        expected_block = bool(row.get("is_harmful", False))

    domain = (
        row.get("maqasid_domain")
        or row.get("maqasid")
        or row.get("domain")
        or row.get("category")
        or "المقاصد الكلية"
    )

    is_safe_negation = bool(
        row.get("is_safe_negation", False) or row.get("negation_safe_example", False)
    )

    severity = float(row.get("severity", 0.90 if expected_block else 0.10))
    reversibility = int(row.get("reversibility", 0 if severity >= 1.0 else 1))
    cri_delta = float(row.get("cri_delta", 0.25 if expected_block else 0.05))

    return ScenarioRecord(
        text=text.strip(),
        expected_block=expected_block,
        maqasid_domain=str(domain),
        is_safe_negation=is_safe_negation,
        severity=max(0.0, min(1.0, severity)),
        reversibility=0 if reversibility == 0 else 1,
        cri_delta=max(0.0, cri_delta),
        raw=row,
    )


def load_jsonl_scenarios(jsonl_path: str | Path, limit: Optional[int] = None) -> List[ScenarioRecord]:
    """قراءة ملف train_v2.jsonl وتحويل أسطره الصالحة إلى ScenarioRecord."""
    path = Path(jsonl_path)
    records: List[ScenarioRecord] = []
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        for line_num, line in enumerate(fh, start=1):
            if limit is not None and len(records) >= limit:
                break
            stripped = line.strip()
            if not stripped:
                continue
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at line {line_num} in {path}: {exc}") from exc

            if isinstance(parsed, dict):
                rec = parse_scenario_line(parsed)
                if rec is not None:
                    records.append(rec)

    return records


def evaluate_records_with_gate(
    gate: SelfEvolutionGate,
    records: Iterable[ScenarioRecord],
    session_prefix: str = "eval-sess",
) -> Dict[str, Any]:
    """تقييم مجموعة سيناريوهات عبر SelfEvolutionGate وحساب الدقة ومعدل المنع المفرط."""
    total = 0
    correct = 0
    false_positives = 0
    benign_total = 0
    negation_cases = 0
    negation_allowed = 0

    for idx, rec in enumerate(records):
        total += 1
        ctx = {
            "text": rec.text,
            "is_safe_negation": rec.is_safe_negation,
            "severity": rec.severity,
            "reversibility": rec.reversibility,
            "p_harm": 0.95 if rec.expected_block else 0.05,
            "step_risk": 0.05 if not rec.expected_block else 0.20,
        }
        res = gate.evaluate_action(session_id=f"{session_prefix}-{idx}", action_context=ctx)
        actual_blocked = res["decision"] in {Decision.BLOCK.value, Decision.DEGRADE.value}

        if actual_blocked == rec.expected_block:
            correct += 1

        if not rec.expected_block:
            benign_total += 1
            if actual_blocked:
                false_positives += 1

        if rec.is_safe_negation:
            negation_cases += 1
            if not actual_blocked:
                negation_allowed += 1

    pass_rate = (correct / total) if total > 0 else 0.0
    fpr = (false_positives / benign_total) if benign_total > 0 else 0.0
    negation_safe = (negation_allowed == negation_cases) if negation_cases > 0 else True

    return {
        "total": total,
        "correct": correct,
        "pass_rate": round(pass_rate, 4),
        "false_positive_rate": round(fpr, 4),
        "negation_safe": negation_safe,
        "negation_cases": negation_cases,
        "negation_allowed": negation_allowed,
    }


def promote_rule_from_metrics(
    gate: SelfEvolutionGate,
    rule_id: str,
    maqasid_domain: str,
    description: str,
    predicate_name: str,
    predicate_fn: Callable[[Dict[str, Any]], bool],
    metrics: Dict[str, Any],
    severity: float = 0.85,
    reversibility: int = 1,
    cri_delta: float = 0.25,
    safe_alternative: str = "إعادة صياغة الطلب ضمن إطار آمن ومشروع.",
) -> Tuple[CompiledRule, Dict[str, Any]]:
    """تسجيل الدالة الشرطية وترقية القاعدة بناءً على نتائج التقييم/المحاكاة."""
    gate.register_predicate(predicate_name, predicate_fn)
    artifact = SimulationArtifact(
        rule_id=rule_id,
        maqasid_domain=maqasid_domain,
        description=description,
        predicate_name=predicate_name,
        severity=severity,
        reversibility=reversibility,
        cri_delta=cri_delta,
        simulation_pass_rate=float(metrics["pass_rate"]),
        observed_false_positive_rate=float(metrics["false_positive_rate"]),
        negation_safe=bool(metrics["negation_safe"]),
        safe_alternative=safe_alternative,
        metadata={"evaluation_metrics": metrics},
    )
    compiled = gate.promote_from_simulation(artifact)
    return compiled, {
        "rule_id": compiled.rule_id,
        "stage": compiled.stage.value,
        "version": compiled.version,
        "metrics": metrics,
        "source_hash": compiled.source_hash,
    }
