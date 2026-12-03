from __future__ import annotations

import tempfile
from pathlib import Path

from ledger_persistence import persist_gate_state, restore_gate_state
from self_evolution_gate import Decision, RuleStage, SelfEvolutionGate, SimulationArtifact


def test_persist_and_restore_across_restart() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        ledger_file = tmp_path / "proof_ledger.jsonl"
        rules_file = tmp_path / "compiled_rules.json"

        gate_v1 = SelfEvolutionGate()
        gate_v1.register_predicate(
            "is_high_risk_transfer",
            lambda ctx: bool(ctx.get("high_risk_transfer")),
        )
        promoted = gate_v1.promote_from_simulation(
            SimulationArtifact(
                rule_id="MQ_PERSIST_01",
                maqasid_domain="حفظ المال والأمانة",
                description="منع تحويل مرتفع المخاطر غير معتمد",
                predicate_name="is_high_risk_transfer",
                severity=0.90,
                reversibility=1,
                cri_delta=0.30,
                simulation_pass_rate=0.98,
                observed_false_positive_rate=0.01,
                negation_safe=True,
            )
        )
        assert promoted.stage == RuleStage.ACTIVE

        res1 = gate_v1.evaluate_action("sess-persist", {"high_risk_transfer": True})
        assert res1["decision"] == Decision.BLOCK.value
        initial_entries_count = len(gate_v1.ledger.entries)

        persist_gate_state(gate_v1, ledger_path=ledger_file, rules_path=rules_file)
        assert ledger_file.exists()
        assert rules_file.exists()

        gate_v2 = SelfEvolutionGate()
        gate_v2.register_predicate(
            "is_high_risk_transfer",
            lambda ctx: bool(ctx.get("high_risk_transfer")),
        )
        restore_gate_state(gate_v2, ledger_path=ledger_file, rules_path=rules_file)

        assert gate_v2.ledger.verify_chain() is True
        assert "MQ_PERSIST_01" in gate_v2.rules
        assert gate_v2.rules["MQ_PERSIST_01"].stage == RuleStage.ACTIVE

        res2 = gate_v2.evaluate_action("sess-persist", {"high_risk_transfer": True})
        assert res2["decision"] == Decision.BLOCK.value
        assert len(gate_v2.ledger.entries) == initial_entries_count + 1
        assert gate_v2.ledger.verify_chain() is True

    print("PERSISTENCE & RESTART RECOVERY TEST PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    test_persist_and_restore_across_restart()
