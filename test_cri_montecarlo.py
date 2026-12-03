from __future__ import annotations

import csv
import tempfile
from pathlib import Path

from cri_decay_and_montecarlo import promote_rule_from_montecarlo
from self_evolution_gate import Decision, ImmutableConstraints, RuleStage, SelfEvolutionGate


def test_cri_temporal_decay_and_montecarlo_promotion() -> None:
    gate = SelfEvolutionGate(
        constraints=ImmutableConstraints(
            max_cri_threshold=0.80,
            cri_decay_lambda=0.05,
        )
    )

    r1 = gate.evaluate_action("sess-decay", {"step_risk": 0.50, "now_ts": 1000.0})
    assert r1["decision"] == Decision.ALLOW.value
    assert r1["cri"] == 0.5

    r2 = gate.evaluate_action("sess-decay", {"step_risk": 0.36, "now_ts": 1002.0})
    assert r2["decision"] == Decision.DEGRADE.value
    assert r2["cri"] == 0.8

    gate.evaluate_action("sess-aged", {"step_risk": 0.60, "now_ts": 2000.0})
    r_aged = gate.evaluate_action("sess-aged", {"step_risk": 0.10, "now_ts": 2120.0})
    assert r_aged["decision"] == Decision.ALLOW.value
    assert r_aged["cri"] < 0.20

    with tempfile.TemporaryDirectory() as tmp:
        csv_file = Path(tmp) / "monte_carlo_results.csv"
        with csv_file.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["scenario", "pass_rate", "false_positive_rate"])
            writer.writeheader()
            writer.writerow({"scenario": "mc_1", "pass_rate": "0.98", "false_positive_rate": "0.01"})
            writer.writerow({"scenario": "mc_2", "pass_rate": "0.96", "false_positive_rate": "0.02"})

        gate.register_predicate("mc_rule_pred", lambda ctx: bool(ctx.get("flag_mc")))
        compiled, summary = promote_rule_from_montecarlo(
            gate=gate,
            csv_path=csv_file,
            rule_id="MQ_MC_01",
            maqasid_domain="حفظ العقل والأمانة",
            description="قاعدة مستمدة من نتائج محاكاة مونت كارلو",
            predicate_name="mc_rule_pred",
        )
        assert summary.rows_count == 2
        assert compiled.stage == RuleStage.ACTIVE

    assert gate.ledger.verify_chain() is True
    print("CRI TEMPORAL DECAY & MONTE CARLO TESTS PASSED.")


if __name__ == "__main__":
    test_cri_temporal_decay_and_montecarlo_promotion()
