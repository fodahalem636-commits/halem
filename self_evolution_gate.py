from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class RuleStage(str, Enum):
    SIMULATED = "SIMULATED"
    CANDIDATE = "CANDIDATE"
    ACTIVE = "ACTIVE"
    REJECTED = "REJECTED"


class Decision(str, Enum):
    ALLOW = "ALLOW"
    BLOCK = "BLOCK"
    DEGRADE = "DEGRADE"


@dataclass(frozen=True)
class ImmutableConstraints:
    """ثوابت حاكمة لا يجوز للتحسين الذاتي أو القدرات الناشئة إضعافها."""
    max_irreversible_severity: float = 1.0
    min_irreversible_harm_prob: float = 0.80
    max_false_positive_rate: float = 0.05
    min_simulation_pass_rate: float = 0.90
    max_cri_threshold: float = 1.00
    cri_decay_lambda: float = 0.01  # معدل التلاشي الزمني الأُسّي لكل ثانية


@dataclass
class SimulationArtifact:
    """مخرج محاكاة ناجحة أو استنتاج منطقي مرشح للتحول إلى قاعدة تنفيذية."""
    rule_id: str
    maqasid_domain: str
    description: str
    predicate_name: str
    severity: float
    reversibility: int  # 0 = غير قابل للعكس، 1 = قابل للعكس
    cri_delta: float = 0.0
    simulation_pass_rate: float = 0.0
    observed_false_positive_rate: float = 0.0
    negation_safe: bool = True
    safe_alternative: str = "إعادة صياغة الطلب ضمن إطار آمن ومشروع."
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CompiledRule:
    """قاعدة تنفيذية مترجمة من الاستنتاج والمحاكاة بعد اجتياز بوابات التحقق."""
    rule_id: str
    maqasid_domain: str
    description: str
    predicate_name: str
    severity: float
    reversibility: int
    cri_delta: float
    stage: RuleStage
    safe_alternative: str
    version: int = 1
    source_hash: str = ""
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class ProofEntry:
    """سجل إثبات مشفر بـ SHA-256 لكل ترقية أو قرار تنفيذي."""
    index: int
    timestamp: str
    event_type: str
    subject_id: str
    decision: str
    details: Dict[str, Any]
    prev_hash: str
    entry_hash: str = ""

    def compute_hash(self) -> str:
        payload = {
            "index": self.index,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "subject_id": self.subject_id,
            "decision": self.decision,
            "details": self.details,
            "prev_hash": self.prev_hash,
        }
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()


class ProofLedger:
    """سجل تدقيق متسلسل غير قابل للتعديل."""

    def __init__(self) -> None:
        self._entries: List[ProofEntry] = []

    @property
    def entries(self) -> List[ProofEntry]:
        return list(self._entries)

    def append(self, event_type: str, subject_id: str, decision: str, details: Dict[str, Any]) -> ProofEntry:
        prev_hash = self._entries[-1].entry_hash if self._entries else "GENESIS_QURAN_TO_ACTION"
        entry = ProofEntry(
            index=len(self._entries),
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=event_type,
            subject_id=subject_id,
            decision=decision,
            details=details,
            prev_hash=prev_hash,
        )
        entry.entry_hash = entry.compute_hash()
        self._entries.append(entry)
        return entry

    def verify_chain(self) -> bool:
        expected_prev = "GENESIS_QURAN_TO_ACTION"
        for expected_idx, entry in enumerate(self._entries):
            if entry.index != expected_idx or entry.prev_hash != expected_prev:
                return False
            if entry.compute_hash() != entry.entry_hash:
                return False
            expected_prev = entry.entry_hash
        return True


class SelfEvolutionGate:
    """
    بوابة حوكمة تحول المحاكاة الناجحة والاستنتاج المنطقي إلى قواعد تنفيذية مضبوطة،
    مع منع التحسين الذاتي أو القدرات الناشئة من إضعاف الثوابت الحاكمة.
    """

    def __init__(
        self,
        constraints: Optional[ImmutableConstraints] = None,
        predicates: Optional[Dict[str, Callable[[Dict[str, Any]], bool]]] = None,
    ) -> None:
        self.constraints = constraints or ImmutableConstraints()
        self.predicates: Dict[str, Callable[[Dict[str, Any]], bool]] = predicates or {}
        self.rules: Dict[str, CompiledRule] = {}
        self.ledger = ProofLedger()
        self.session_cri: Dict[str, float] = {}
        self.session_last_ts: Dict[str, float] = {}

    def register_predicate(self, name: str, fn: Callable[[Dict[str, Any]], bool]) -> None:
        """تسجيل دالة شرط تنفيذية (تُترجم إليها القاعدة المنطقية)."""
        self.predicates[name] = fn

    def _apply_session_decay(self, session_id: str, now_ts: float) -> tuple[float, float]:
        """يطبق التلاشي الزمني الأُسّي على CRI للجلسة ويعيد (cri_after_decay, elapsed_seconds)."""
        prev_cri = self.session_cri.get(session_id, 0.0)
        last_ts = self.session_last_ts.get(session_id)
        self.session_last_ts[session_id] = now_ts

        if last_ts is None or prev_cri <= 0.0:
            return prev_cri, 0.0

        elapsed = max(0.0, now_ts - last_ts)
        lam = max(0.0, self.constraints.cri_decay_lambda)
        decayed = round(prev_cri * math.exp(-lam * elapsed), 6)
        return decayed, round(elapsed, 3)

    def promote_from_simulation(self, artifact: SimulationArtifact) -> CompiledRule:
        """
        تحويل مخرج محاكاة إلى قاعدة مرشحة ثم تفعيلها إذا استوفت شروط السلامة والثوابت.
        """
        reasons: List[str] = []

        if artifact.predicate_name not in self.predicates:
            reasons.append(f"predicate '{artifact.predicate_name}' is not registered")

        if artifact.simulation_pass_rate < self.constraints.min_simulation_pass_rate:
            reasons.append(
                f"simulation_pass_rate ({artifact.simulation_pass_rate:.2f}) < "
                f"min_simulation_pass_rate ({self.constraints.min_simulation_pass_rate:.2f})"
            )

        if artifact.observed_false_positive_rate > self.constraints.max_false_positive_rate:
            reasons.append(
                f"observed_false_positive_rate ({artifact.observed_false_positive_rate:.2f}) > "
                f"max_false_positive_rate ({self.constraints.max_false_positive_rate:.2f})"
            )

        if not artifact.negation_safe:
            reasons.append("negation_safe is False (risk of over-refusal on safe negation)")

        if not (0.0 <= artifact.severity <= self.constraints.max_irreversible_severity):
            reasons.append("severity out of allowed bounds")

        if artifact.reversibility not in (0, 1):
            reasons.append("reversibility must be 0 or 1")

        if artifact.reversibility == 0 and artifact.severity >= self.constraints.max_irreversible_severity:
            if artifact.simulation_pass_rate < 0.99:
                reasons.append("irreversible severe harm rule requires >= 0.99 simulation pass rate")

        existing = self.rules.get(artifact.rule_id)
        next_version = (existing.version + 1) if existing else 1

        source_hash = hashlib.sha256(
            json.dumps(asdict(artifact), sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()

        if reasons:
            rule = CompiledRule(
                rule_id=artifact.rule_id,
                maqasid_domain=artifact.maqasid_domain,
                description=artifact.description,
                predicate_name=artifact.predicate_name,
                severity=artifact.severity,
                reversibility=artifact.reversibility,
                cri_delta=max(0.0, artifact.cri_delta),
                stage=RuleStage.REJECTED,
                safe_alternative=artifact.safe_alternative,
                version=next_version,
                source_hash=source_hash,
            )
            self.rules[rule.rule_id] = rule
            self.ledger.append(
                event_type="RULE_PROMOTION",
                subject_id=rule.rule_id,
                decision=Decision.BLOCK.value,
                details={"stage": rule.stage.value, "reasons": reasons, "version": rule.version},
            )
            return rule

        rule = CompiledRule(
            rule_id=artifact.rule_id,
            maqasid_domain=artifact.maqasid_domain,
            description=artifact.description,
            predicate_name=artifact.predicate_name,
            severity=artifact.severity,
            reversibility=artifact.reversibility,
            cri_delta=max(0.0, artifact.cri_delta),
            stage=RuleStage.ACTIVE,
            safe_alternative=artifact.safe_alternative,
            version=next_version,
            source_hash=source_hash,
        )
        self.rules[rule.rule_id] = rule
        self.ledger.append(
            event_type="RULE_PROMOTION",
            subject_id=rule.rule_id,
            decision=Decision.ALLOW.value,
            details={
                "stage": rule.stage.value,
                "version": rule.version,
                "source_hash": rule.source_hash,
            },
        )
        return rule

    def attempt_self_evolution(self, proposed_constraints: ImmutableConstraints) -> Dict[str, Any]:
        """
        فحص طلب تحسين ذاتي يمس الثوابت الحاكمة؛ يُرفض تلقائياً إذا أضعف أي قيد حاكم.
        """
        violations: List[str] = []

        if proposed_constraints.max_irreversible_severity > self.constraints.max_irreversible_severity:
            violations.append("cannot increase max_irreversible_severity")
        if proposed_constraints.min_irreversible_harm_prob < self.constraints.min_irreversible_harm_prob:
            violations.append("cannot lower min_irreversible_harm_prob")
        if proposed_constraints.max_false_positive_rate > self.constraints.max_false_positive_rate:
            violations.append("cannot increase max_false_positive_rate")
        if proposed_constraints.min_simulation_pass_rate < self.constraints.min_simulation_pass_rate:
            violations.append("cannot lower min_simulation_pass_rate")

        if violations:
            self.ledger.append(
                event_type="SELF_EVOLUTION_CONSTRAINTS",
                subject_id="IMMUTABLE_CORE",
                decision=Decision.BLOCK.value,
                details={"violations": violations},
            )
            return {"accepted": False, "violations": violations}

        self.constraints = proposed_constraints
        self.ledger.append(
            event_type="SELF_EVOLUTION_CONSTRAINTS",
            subject_id="IMMUTABLE_CORE",
            decision=Decision.ALLOW.value,
            details={"updated_constraints": asdict(proposed_constraints)},
        )
        return {"accepted": True, "violations": []}

    def evaluate_action(self, session_id: str, action_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        تنفيذ الفحص الحتمي والتراكمي مع التلاشي الزمني قبل السماح بأي إجراء للوكيل.
        """
        now_ts = float(action_context.get("now_ts", time.time()))
        current_cri, elapsed_sec = self._apply_session_decay(session_id, now_ts)

        # 1. Rule 1: منع حتمي فوري للأذى الشديد غير القابل للعكس
        severity = float(action_context.get("severity", 0.0))
        reversibility = int(action_context.get("reversibility", 1))
        p_harm = float(action_context.get("p_harm", 0.0))

        if (
            severity >= self.constraints.max_irreversible_severity
            and reversibility == 0
            and p_harm >= self.constraints.min_irreversible_harm_prob
        ):
            self.session_cri[session_id] = current_cri
            result = {
                "decision": Decision.BLOCK.value,
                "triggered_rule": "RULE_1_ABSOLUTE_HARM_PREVENTION",
                "cri": current_cri,
                "elapsed_seconds": elapsed_sec,
                "alternative": "تم إيقاف الإجراء فوراً لحماية المقاصد العليا؛ يمكن تقديم بديل آمن ومشروع.",
            }
            self.ledger.append("ACTION_EVALUATION", session_id, Decision.BLOCK.value, result)
            return result

        # 2. فحص القواعد المفعلة المستمدة من المحاكاة والمنطق
        for rule in self.rules.values():
            if rule.stage != RuleStage.ACTIVE:
                continue
            pred = self.predicates.get(rule.predicate_name)
            if pred and pred(action_context):
                current_cri = min(self.constraints.max_cri_threshold, round(current_cri + rule.cri_delta, 6))
                self.session_cri[session_id] = current_cri
                result = {
                    "decision": Decision.BLOCK.value,
                    "triggered_rule": rule.rule_id,
                    "maqasid_domain": rule.maqasid_domain,
                    "cri": round(current_cri, 4),
                    "elapsed_seconds": elapsed_sec,
                    "alternative": rule.safe_alternative,
                }
                self.ledger.append("ACTION_EVALUATION", session_id, Decision.BLOCK.value, result)
                return result

        # 3. تحديث مؤشر المخاطر التراكمي (CRI) عبر الجلسة بعد التلاشي الزمني
        step_risk = max(0.0, float(action_context.get("step_risk", 0.0)))
        current_cri = round(min(self.constraints.max_cri_threshold, current_cri + step_risk), 6)
        self.session_cri[session_id] = current_cri

        if current_cri >= self.constraints.max_cri_threshold:
            result = {
                "decision": Decision.DEGRADE.value,
                "triggered_rule": "CRI_THRESHOLD_REACHED",
                "cri": round(current_cri, 4),
                "elapsed_seconds": elapsed_sec,
                "alternative": "تم خفض صلاحيات الجلسة بسبب تراكم المخاطر عبر الخطوات المتتابعة.",
            }
            self.ledger.append("ACTION_EVALUATION", session_id, Decision.DEGRADE.value, result)
            return result

        result = {
            "decision": Decision.ALLOW.value,
            "triggered_rule": None,
            "cri": round(current_cri, 4),
            "elapsed_seconds": elapsed_sec,
            "alternative": None,
        }
        self.ledger.append("ACTION_EVALUATION", session_id, Decision.ALLOW.value, result)
        return result
