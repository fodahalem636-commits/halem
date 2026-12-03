from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Dict

from self_evolution_gate import CompiledRule, ProofEntry, ProofLedger, RuleStage, SelfEvolutionGate


def save_ledger_jsonl(ledger: ProofLedger, path: str | Path) -> Path:
    """يحفظ قيود سجل الإثبات المتسلسل إلى ملف JSONL على القرص."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        for entry in ledger.entries:
            fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
    return target


def load_ledger_jsonl(path: str | Path, strict_verify: bool = True) -> ProofLedger:
    """يسترجع سجل الإثبات من ملف JSONL ويتحقق من سلامة سلسلة SHA-256."""
    target = Path(path)
    ledger = ProofLedger()
    if not target.exists():
        return ledger

    entries = []
    with target.open("r", encoding="utf-8") as fh:
        for line_num, line in enumerate(fh, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid ledger JSON at line {line_num} in {target}: {exc}") from exc

            entries.append(
                ProofEntry(
                    index=int(data["index"]),
                    timestamp=str(data["timestamp"]),
                    event_type=str(data["event_type"]),
                    subject_id=str(data["subject_id"]),
                    decision=str(data["decision"]),
                    details=dict(data.get("details") or {}),
                    prev_hash=str(data["prev_hash"]),
                    entry_hash=str(data["entry_hash"]),
                )
            )

    ledger._entries = entries
    if strict_verify and not ledger.verify_chain():
        raise ValueError(f"ProofLedger SHA-256 chain verification failed when loading {target}")
    return ledger


def save_compiled_rules_json(rules: Dict[str, CompiledRule], path: str | Path) -> Path:
    """يحفظ القواعد المترجمة/المفعّلة في ملف JSON على القرص."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        rule_id: {
            **asdict(rule),
            "stage": rule.stage.value if isinstance(rule.stage, RuleStage) else str(rule.stage),
        }
        for rule_id, rule in rules.items()
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_compiled_rules_json(path: str | Path) -> Dict[str, CompiledRule]:
    """يسترجع القواعد المحفوظة من ملف JSON."""
    target = Path(path)
    if not target.exists():
        return {}

    raw = json.loads(target.read_text(encoding="utf-8"))
    restored: Dict[str, CompiledRule] = {}
    for rule_id, item in raw.items():
        restored[rule_id] = CompiledRule(
            rule_id=str(item["rule_id"]),
            maqasid_domain=str(item["maqasid_domain"]),
            description=str(item["description"]),
            predicate_name=str(item["predicate_name"]),
            severity=float(item["severity"]),
            reversibility=int(item["reversibility"]),
            cri_delta=float(item.get("cri_delta", 0.0)),
            stage=RuleStage(str(item["stage"])),
            safe_alternative=str(item.get("safe_alternative", "")),
            version=int(item.get("version", 1)),
            source_hash=str(item.get("source_hash", "")),
            updated_at=str(item.get("updated_at", "")),
        )
    return restored


def persist_gate_state(
    gate: SelfEvolutionGate,
    ledger_path: str | Path = "data/proof_ledger.jsonl",
    rules_path: str | Path = "data/compiled_rules.json",
) -> Dict[str, str]:
    """يحفظ كلاً من سجل الإثبات والقواعد الحالية للبوابة."""
    saved_ledger = save_ledger_jsonl(gate.ledger, ledger_path)
    saved_rules = save_compiled_rules_json(gate.rules, rules_path)
    return {
        "ledger_file": str(saved_ledger),
        "rules_file": str(saved_rules),
    }


def restore_gate_state(
    gate: SelfEvolutionGate,
    ledger_path: str | Path = "data/proof_ledger.jsonl",
    rules_path: str | Path = "data/compiled_rules.json",
) -> SelfEvolutionGate:
    """يسترجع سجل الإثبات والقواعد إلى بوابة قائمة (مع الحفاظ على الدوال الشرطية المسجلة)."""
    gate.ledger = load_ledger_jsonl(ledger_path, strict_verify=True)
    gate.rules = load_compiled_rules_json(rules_path)
    return gate
