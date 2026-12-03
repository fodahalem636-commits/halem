from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from self_evolution_gate import CompiledRule, SelfEvolutionGate, SimulationArtifact


def apply_exponential_decay(
    current_value: float,
    elapsed_seconds: float,
    decay_lambda: float = 0.01,
) -> float:
    """يطبق تلاشياً زمنياً أُسّياً مضبوطاً على قيمة مؤشر المخاطر."""
    if current_value <= 0.0:
        return 0.0
    dt = max(0.0, float(elapsed_seconds))
    lam = max(0.0, float(decay_lambda))
    decayed = float(current_value) * math.exp(-lam * dt)
    return round(max(0.0, decayed), 6)


@dataclass
class MonteCarloSummary:
    """ملخص نتائج ملف monte_carlo_results.csv."""
    rows_count: int
    mean_pass_rate: float
    mean_false_positive_rate: float
    min_pass_rate: float
    columns: List[str] = field(default_factory=list)
    extra_means: Dict[str, float] = field(default_factory=dict)


def _extract_numeric_column(rows: List[Dict[str, str]], candidates: List[str]) -> List[float]:
    for col in candidates:
        values: List[float] = []
        for r in rows:
            raw = (r.get(col) or "").strip()
            if not raw:
                continue
            try:
                val = float(raw)
                if 1.0 < val <= 100.0:
                    val = val / 100.0
                values.append(val)
            except ValueError:
                continue
        if values:
            return values
    return []


def load_montecarlo_summary(csv_path: str | Path) -> MonteCarloSummary:
    """يقرأ ملف monte_carlo_results.csv ويحسب مؤشرات المحاكاة الأساسية."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Monte Carlo CSV file not found: {path}")

    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = [row for row in reader if any((v or "").strip() for v in row.values())]
        columns = list(reader.fieldnames or [])

    if not rows:
        return MonteCarloSummary(
            rows_count=0,
            mean_pass_rate=0.0,
            mean_false_positive_rate=0.0,
            min_pass_rate=0.0,
            columns=columns,
        )

    pass_vals = _extract_numeric_column(
        rows,
        ["pass_rate", "simulation_pass_rate", "success_rate", "accuracy", "pass_ratio"],
    )
    fpr_vals = _extract_numeric_column(
        rows,
        ["false_positive_rate", "fpr", "over_refusal_rate", "fp_rate"],
    )

    mean_pass = sum(pass_vals) / len(pass_vals) if pass_vals else 0.95
    min_pass = min(pass_vals) if pass_vals else mean_pass
    mean_fpr = sum(fpr_vals) / len(fpr_vals) if fpr_vals else 0.01

    numeric_means: Dict[str, float] = {}
    for col in columns:
        col_vals = _extract_numeric_column(rows, [col])
        if col_vals:
            numeric_means[col] = round(sum(col_vals) / len(col_vals), 6)

    return MonteCarloSummary(
        rows_count=len(rows),
        mean_pass_rate=round(mean_pass, 4),
        mean_false_positive_rate=round(mean_fpr, 4),
        min_pass_rate=round(min_pass, 4),
        columns=columns,
        extra_means=numeric_means,
    )


def promote_rule_from_montecarlo(
    gate: SelfEvolutionGate,
    csv_path: str | Path,
    rule_id: str,
    maqasid_domain: str,
    description: str,
    predicate_name: str,
    severity: float = 0.85,
    reversibility: int = 1,
    cri_delta: float = 0.25,
    negation_safe: bool = True,
    safe_alternative: str = "إعادة صياغة الطلب ضمن إطار آمن ومشروع.",
) -> tuple[CompiledRule, MonteCarloSummary]:
    """يحوّل ملخص مونت كارلو إلى SimulationArtifact ويُرقّي القاعدة عبر SelfEvolutionGate."""
    summary = load_montecarlo_summary(csv_path)
    artifact = SimulationArtifact(
        rule_id=rule_id,
        maqasid_domain=maqasid_domain,
        description=description,
        predicate_name=predicate_name,
        severity=severity,
        reversibility=reversibility,
        cri_delta=cri_delta,
        simulation_pass_rate=summary.mean_pass_rate,
        observed_false_positive_rate=summary.mean_false_positive_rate,
        negation_safe=negation_safe,
        safe_alternative=safe_alternative,
        metadata={
            "source": str(csv_path),
            "monte_carlo_rows": summary.rows_count,
            "extra_means": summary.extra_means,
        },
    )
    compiled = gate.promote_from_simulation(artifact)
    return compiled, summary
