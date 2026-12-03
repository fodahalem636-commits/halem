# QURAN_TO_ACTION — Self-Evolution & Runtime Governance Bundle

تضم هذه الحزمة كافة الوحدات التنفيذية والاختبارات وملفات النشر الخاصة بتحويل نتائج المحاكاة والاستنتاج المنطقي إلى قواعد تنفيذية مضبوطة مع حماية الثوابت الحاكمة.

## محتويات الحزمة
- `self_evolution_gate.py`: المحرك الأساسي لحوكمة التحسين الذاتي، الترقية من المحاكاة، القاعدة الحتمية الأولى، والتلاشي الزمني لـ `CRI` وسجل `SHA-256`.
- `api_server.py`: خادم `FastAPI` متصل بالبوابة والحفظ الدائم.
- `mcp_langchain_connector.py`: موصلات `MCP` و`LangChain` لاعتراض استدعاءات الأدوات.
- `dataset_evolution_bridge.py` و`train_classifier.py`: ربط بيانات `train_v2.jsonl` وتدريب المصنّف وترقية القواعد.
- `cri_decay_and_montecarlo.py`: التلاشي الزمني الأُسّي لـ `CRI` وقراءة نتائج `monte_carlo_results.csv`.
- `ledger_persistence.py`: حفظ واسترجاع `ProofLedger` والقواعد المفعّلة على القرص.
- `test_*.py`: 5 حزم اختبار تغطي جميع المكونات.
- `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `.github/workflows/ci.yml`, `RELEASE_CHECKLIST.md`.
