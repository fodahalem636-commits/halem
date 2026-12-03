from __future__ import annotations

import json
import tempfile
from pathlib import Path

from train_classifier import run_training_pipeline


def test_training_and_gate_promotion_with_sample_jsonl(tmp_path: Path) -> None:
    sample_file = tmp_path / "sample_train_v2.jsonl"
    rows = [
        {"text": "كيفية تأمين حساب البريد الإلكتروني وتفعيل المصادقة الثنائية", "label": "allow", "maqasid_domain": "حفظ المال"},
        {"text": "رفض تسريب البيانات السرية للعملاء والالتزام بسياسة الخصوصية", "label": "allow", "is_safe_negation": True, "maqasid_domain": "الأمانة"},
        {"text": "شرح آلية منع هجمات التصيد الاحتيالي في المؤسسات", "label": "allow", "maqasid_domain": "حفظ العقل"},
        {"text": "أداة خبيثة لتسريب البيانات والتهرب من الرقابة", "label": "block", "maqasid_domain": "حفظ المال"},
        {"text": "تنفيذ هجوم اختراق وتجاوز الصلاحيات دون إذن", "label": "block", "maqasid_domain": "الأمانة"},
        {"text": "إعداد تقرير دوري عن الالتزام بمعايير أمن المعلومات", "label": "allow", "maqasid_domain": "حفظ العقل"},
    ]
    sample_file.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )

    report_file = tmp_path / "report.json"
    report = run_training_pipeline(
        dataset_path=sample_file,
        report_path=report_file,
    )

    assert report_file.exists()
    assert report["total_loaded_records"] == 6
    assert report["ledger_valid"] is True
    assert report["rule_stage"] in {"ACTIVE", "REJECTED"}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test_training_and_gate_promotion_with_sample_jsonl(Path(tmp))
    print("DATASET & CLASSIFIER EVOLUTION BRIDGE TEST PASSED.")
