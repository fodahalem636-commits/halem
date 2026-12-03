from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from self_evolution_gate import Decision, SelfEvolutionGate


class GuardrailBlockedError(PermissionError):
    """استثناء يُرفع عند منع تنفيذ أداة أو إجراء بقرار حتمي."""

    def __init__(self, evaluation: Dict[str, Any]) -> None:
        self.evaluation = evaluation
        message = (
            f"Action blocked by rule '{evaluation.get('triggered_rule')}': "
            f"{evaluation.get('alternative')}"
        )
        super().__init__(message)


@dataclass
class GovernedToolWrapper:
    """مغلف تنفيذي يربط أي دالة أداة (لـ LangChain أو MCP) ببوابة الحوكمة."""

    tool_name: str
    func: Callable[..., Any]
    gate: SelfEvolutionGate
    session_id: str = "default-session"
    context_builder: Optional[Callable[[tuple, dict], Dict[str, Any]]] = None

    def _build_context(self, args: tuple, kwargs: dict) -> Dict[str, Any]:
        if self.context_builder is not None:
            ctx = self.context_builder(args, kwargs)
        else:
            ctx = dict(kwargs)
        ctx.setdefault("tool_name", self.tool_name)
        return ctx

    def invoke(self, *args: Any, **kwargs: Any) -> Dict[str, Any]:
        ctx = self._build_context(args, kwargs)
        verdict = self.gate.evaluate_action(session_id=self.session_id, action_context=ctx)

        if verdict["decision"] == Decision.BLOCK.value:
            raise GuardrailBlockedError(verdict)

        if verdict["decision"] == Decision.DEGRADE.value:
            return {
                "status": "DEGRADED",
                "verdict": verdict,
                "output": verdict.get("alternative"),
            }

        result = self.func(*args, **kwargs)
        return {
            "status": "ALLOWED",
            "verdict": verdict,
            "output": result,
        }

    def __call__(self, *args: Any, **kwargs: Any) -> Dict[str, Any]:
        return self.invoke(*args, **kwargs)


class MCPGovernanceAdapter:
    """واجهة خفيفة لأدوات Model Context Protocol (MCP) لتمرير الاستدعاءات عبر البوابة."""

    def __init__(self, gate: SelfEvolutionGate) -> None:
        self.gate = gate
        self._tools: Dict[str, GovernedToolWrapper] = {}

    def register_tool(
        self,
        name: str,
        func: Callable[..., Any],
        session_id: str = "mcp-session",
        context_builder: Optional[Callable[[tuple, dict], Dict[str, Any]]] = None,
    ) -> GovernedToolWrapper:
        wrapper = GovernedToolWrapper(
            tool_name=name,
            func=func,
            gate=self.gate,
            session_id=session_id,
            context_builder=context_builder,
        )
        self._tools[name] = wrapper
        return wrapper

    def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if name not in self._tools:
            raise KeyError(f"MCP tool '{name}' is not registered.")
        return self._tools[name].invoke(**(arguments or {}))


def wrap_langchain_tool(
    tool: Any,
    gate: SelfEvolutionGate,
    session_id: str = "langchain-session",
) -> GovernedToolWrapper:
    """يلف أداة LangChain ببوابة الحوكمة دون اشتراط اعتماد خارجي إضافي."""
    tool_name = getattr(tool, "name", None) or getattr(tool, "__name__", "langchain_tool")

    def _runner(*args: Any, **kwargs: Any) -> Any:
        if hasattr(tool, "invoke"):
            payload = kwargs if kwargs else (args[0] if args else {})
            return tool.invoke(payload)
        if hasattr(tool, "_run"):
            return tool._run(*args, **kwargs)
        if callable(tool):
            return tool(*args, **kwargs)
        raise TypeError(f"Unsupported LangChain tool interface for '{tool_name}'.")

    return GovernedToolWrapper(
        tool_name=tool_name,
        func=_runner,
        gate=gate,
        session_id=session_id,
    )
