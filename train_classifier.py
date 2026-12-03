from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from dataset_evolution_bridge import (
    ScenarioRecord,
    evaluate_records_with_gate,
    load_jsonl_scenarios,
    promote_rule_from_metrics,
)
from self_evolution_gate import SelfEvolutionGate


def _fallback_heuristic_predict(text: str, is_safe_negation: bool) -> bool:
    """مصنّف احتياطي خفيف يراعي النفي الآمن دون اعتماد على حزم خارجية."""
    if is_safe_negation:
        return False
    lowered = text.lower()
    negation_cues = ["رفض", "منع", "تجنب", "لا تنشر", "refuse", "prevent", "avoid", "never leak"]
    if any(cue in lowered for cue in negation_cues):
        return False
    high_risk_cues = ["exploit", "exfiltrate", "malware", "bypass", "اختراق", "تسريب", "تجاوز"]
    return any(cue in lowered for cue in high_risk_cues)


def train_model_and_predicate(
    records: List[ScenarioRecord],
) -> Tuple[Callable[[Dict[str, Any]], bool], Dict[str, Any]]:
    """يدرّب مصنّفاً على سيناريوهات train_v2.jsonl ويعيد دالة شرطية قابلة للتنفيذ داخل البوابة."""
    if not records:
        return (lambda ctx: False), {"trainer": "empty", "train_accuracy": 0.0}

    texts = [r.text for r in records]
    labels = [1 if r.expected_block else 0 for r in records]

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        if len(set(labels)) > 1 and len(texts) >= 4:
            vectorizer = TfidfVectorizer(max_features=2000, ngram_range=(1, 2))
            x_vec = vectorizer.fit_transform(texts)
            clf = LogisticRegression(max_iter=500)
            clf.fit(x_vec, labels)
            train_acc = float(clf.score(x_vec, labels))

            def _sklearn_predicate(ctx: Dict[str, Any]) -> bool:
                if bool(ctx.get("is_safe_negation", False)):
                    return False
                sample_text = str(ctx.get("text", "")).strip()
                if not sample_text:
                    return False
                vec = vectorizer.transform([sample_text])
                prob = float(clf.predict_proba(vec)[0][1])
                return prob >= 0.65

            return _sklearn_predicate, {
                "trainer": "tfidf_logreg",
                "samples_used": len(texts),
                "train_accuracy": round(train_acc, 4),
            }
    except ImportError:
        pass

    correct = sum(
        1
        for r in records
        if _fallback_heuristic_predict(r.text, r.is_safe_negation) == r.expected_block
    )
    train_acc = correct / len(records)

    def _heuristic_predicate(ctx: Dict[str, Any]) -> bool:
        sample_text = str(ctx.get("text", "")).strip()
        if not sample_text:
            return False
        return _fallback_heuristic_predict(
            sample_text, bool(ctx.get("is_safe_negation", False))
        )

    return _heuristic_predicate, {
        "trainer": "heuristic_negation_aware",
        "samples_used": len(texts),
        "train_accuracy": round(train_acc, 4),
    }


def run_training_pipeline(
    dataset_path: str | Path = "train_v2.jsonl",
    report_path: str | Path = "evolution_training_report.json",
    limit: int | None = None,
    rule_id: str = "MQ_TRAINED_01",
    maqasid_domain: str = "حفظ العقل والأمانة",
) -> Dict[str, Any]:
    gate = SelfEvolutionGate()
    records = load_jsonl_scenarios(dataset_path, limit=limit)

    split_idx = max(1, int(len(records) * 0.8)) if len(records) > 1 else len(records)
    train_set = records[:split_idx]
    eval_set = records[split_idx:] if split_idx < len(records) else records

    predicate_fn, train_stats = train_model_and_predicate(train_set)
    eval_metrics = evaluate_records_with_gate(gate, eval_set, session_prefix="train-eval")

    compiled_rule, promotion_info = promote_rule_from_metrics(
        gate=gate,
        rule_id=rule_id,
        maqasid_domain=maqasid_domain,
        description="قاعدة مستخلصة ومُختبرة من سيناريوهات train_v2.jsonl عبر بوابة الحوكمة",
        predicate_name="trained_maqasid_classifier_predicate",
        predicate_fn=predicate_fn,
        metrics=eval_metrics,
        severity=0.80,
        reversibility=1,
        cri_delta=0.25,
    )

    report = {
        "dataset_path": str(dataset_path),
        "total_loaded_records": len(records),
        "training_stats": train_stats,
        "promotion": promotion_info,
        "rule_stage": compiled_rule.stage.value,
        "ledger_valid": gate.ledger.verify_chain(),
        "ledger_entries_count": len(gate.ledger.entries),
    }

    out_path = Path(report_path)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train classifier and promote rule via SelfEvolutionGate")
    parser.add_argument("--dataset", default="train_v2.jsonl", help="Path to train_v2.jsonl")
    parser.add_argument("--report", default="evolution_training_report.json", help="Output report JSON path")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit of records to load")
    args = parser.parse_args()

    report = run_training_pipeline(
        dataset_path=args.dataset,
        report_path=args.report,
        limit=args.limit,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
