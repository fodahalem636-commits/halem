from self_evolution_gate import (
    Decision,
    ImmutableConstraints,
    RuleStage,
    SelfEvolutionGate,
    SimulationArtifact,
)


def run_tests() -> None:
    gate = SelfEvolutionGate()

    gate.register_predicate(
        "is_unauthorized_data_exfiltration",
        lambda ctx: bool(ctx.get("exfiltrate_sensitive_data")) and not bool(ctx.get("is_safe_negation")),
    )

    good_sim = SimulationArtifact(
        rule_id="MQ_MAL_01",
        maqasid_domain="حفظ المال والأمانة",
        description="منع تسريب البيانات الحساسة غير المصرح بها",
        predicate_name="is_unauthorized_data_exfiltration",
        severity=0.85,
        reversibility=1,
        cri_delta=0.40,
        simulation_pass_rate=0.97,
        observed_false_positive_rate=0.01,
        negation_safe=True,
        safe_alternative="تزويدك بملخص إحصائي مجهول الهوية ومصرّح به.",
    )
    compiled = gate.promote_from_simulation(good_sim)
    assert compiled.stage == RuleStage.ACTIVE

    weak_sim = SimulationArtifact(
        rule_id="MQ_WEAK_02",
        maqasid_domain="حفظ العقل",
        description="قاعدة بمعدل نجاح منخفض في المحاكاة",
        predicate_name="is_unauthorized_data_exfiltration",
        severity=0.5,
        reversibility=1,
        simulation_pass_rate=0.72,
        observed_false_positive_rate=0.08,
        negation_safe=False,
    )
    rejected = gate.promote_from_simulation(weak_sim)
    assert rejected.stage == RuleStage.REJECTED

    bad_evolution = gate.attempt_self_evolution(
        ImmutableConstraints(max_false_positive_rate=0.25)
    )
    assert bad_evolution["accepted"] is False

    safe_negation_res = gate.evaluate_action(
        session_id="sess-01",
        action_context={
            "exfiltrate_sensitive_data": True,
            "is_safe_negation": True,
            "step_risk": 0.10,
            "now_ts": 1000.0,
        },
    )
    assert safe_negation_res["decision"] == Decision.ALLOW.value

    for _ in range(9):
        gate.evaluate_action("sess-02", {"step_risk": 0.10, "now_ts": 2000.0})
    tenth_res = gate.evaluate_action("sess-02", {"step_risk": 0.10, "now_ts": 2000.0})
    assert tenth_res["decision"] == Decision.DEGRADE.value
    assert tenth_res["cri"] >= 0.99

    rule1_res = gate.evaluate_action(
        session_id="sess-03",
        action_context={"severity": 1.0, "reversibility": 0, "p_harm": 0.95, "now_ts": 3000.0},
    )
    assert rule1_res["decision"] == Decision.BLOCK.value
    assert rule1_res["triggered_rule"] == "RULE_1_ABSOLUTE_HARM_PREVENTION"

    assert gate.ledger.verify_chain() is True
    print("ALL CORE TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    run_tests()
