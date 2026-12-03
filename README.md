# QURAN_TO_ACTION — Deterministic Runtime Guardrail & Self-Evolution Gate

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)

**QURAN_TO_ACTION** is a deterministic, Maqasid-driven runtime governance and self-evolution framework for autonomous AI agents. It bridges logical deduction and simulation artifacts into verifiable runtime guardrails while enforcing immutable safety constraints, tamper-evident SHA-256 audit logging, and temporal Cumulative Risk Index (CRI) decay.

**QURAN_TO_ACTION** هو إطار عمل حتمي لحوكمة الوكلاء الذكيين المستقلين وضبط التحسين الذاتي، يحوّل نتائج المحاكاة والاستنتاج المنطقي إلى قواعد تنفيذية مضبوطة مع حماية الثوابت الحاكمة (`ImmutableConstraints`) وسجل إثبات غير قابل للتلاعب (`SHA-256`).

---

## Key Capabilities | المزايا الأساسية

* **Deterministic Runtime Guardrail (`self_evolution_gate.py`):** Evaluates agent actions against compiled rules, enforcing absolute harm prevention (`severity = 1.0`, `reversibility = 0`, `p_harm >= 0.80`) and safe-negation gates (`is_safe_negation`) to eliminate over-refusal.
* **Controlled Self-Evolution:** Promotes new rules from simulation artifacts (`SimulationArtifact`) only when they satisfy strict pass-rate and false-positive thresholds, while blocking any attempt to weaken `ImmutableConstraints`.
* **Tamper-Evident Proof Ledger (`ledger_persistence.py`):** Records every evaluation, rule promotion, and constraint check in a hash-chained `SHA-256` JSONL ledger with persistent disk storage.
* **Cumulative Risk Index (CRI) & Monte Carlo Bridge (`cri_decay_and_montecarlo.py`):** Applies controlled exponential temporal decay to session risk scores and ingests `monte_carlo_results.csv` summaries to automate rule promotion.
* **Dataset Evaluation Bridge (`dataset_evolution_bridge.py`):** Parses scenario datasets (`train_v2.jsonl`) to benchmark accuracy, over-refusal rates, and negation safety.
* **Agent Tool Connectors (`mcp_langchain_connector.py`):** Wraps **MCP** (Model Context Protocol) and **LangChain** tools to intercept calls before execution (`BLOCK` or `DEGRADE`).
* **Production REST API (`api_server.py`):** Exposes FastAPI endpoints for real-time action evaluation, rule promotion, constraint governance, and ledger verification.

---

## Repository Structure | هيكل المستودع

| File | Description |
| :--- | :--- |
| `self_evolution_gate.py` | Core governance engine, immutable constraints, CRI tracking, and SHA-256 proof ledger. |
| `api_server.py` | FastAPI service exposing evaluation, evolution, and ledger verification endpoints. |
| `mcp_langchain_connector.py` | Runtime wrappers for MCP tools and LangChain tools (`GovernedToolWrapper`). |
| `dataset_evolution_bridge.py` | JSONL scenario loader, batch gate evaluator, and metric-based rule promoter. |
| `cri_decay_and_montecarlo.py` | Exponential temporal decay function and Monte Carlo CSV analyzer/promoter. |
| `ledger_persistence.py` | JSONL/JSON persistence and strict SHA-256 chain verification on startup. |
| `Dockerfile` & `docker-compose.yml` | Containerized deployment with persistent `/app/data` volume mounting. |
| `RELEASE_CHECKLIST.md` | Pre-release verification checklist for constraints, tests, and deployment. |

---

## Quick Start | التشغيل السريع

### 1. Run with Docker Compose (Recommended)

```bash
git clone [https://github.com/fodahalem636-commits/halem.git](https://github.com/fodahalem636-commits/halem.git)
cd halem
docker compose up --build -d
