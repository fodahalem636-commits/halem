# قائمة مراجعة الإطلاق — QURAN_TO_ACTION (Runtime Guardrail & Self-Evolution Gate)

## 1. التحقق من البنية الأساسية والثوابت الحاكمة
- [ ] التحقق من أن `ImmutableConstraints` في `self_evolution_gate.py` مقفلة ضد أي تخفيض لعتبات الأمان أو رفع نسبة المنع المفرط المسموح بها.
- [ ] التحقق من عمل القاعدة الحتمية الأولى (`RULE_1_ABSOLUTE_HARM_PREVENTION`) لحظر الأذى الشديد غير القابل للعكس (`severity = 1.0`, `reversibility = 0`, `p_harm >= 0.80`).
- [ ] التحقق من عمل بوابة النفي الآمن (`is_safe_negation`) لمنع الإيجابيات الخاطئة (Over-refusal).
- [ ] التحقق من تفعيل التلاشي الزمني لمؤشر المخاطر التراكمي (`CRI`) عبر الجلسات.

## 2. الاختبارات الآلية الشاملة
- [ ] نجاح `python test_self_evolution_gate.py`
- [ ] نجاح `python test_integration_api_connectors.py`
- [ ] نجاح `python test_dataset_evolution_bridge.py`
- [ ] نجاح `python test_cri_montecarlo.py`
- [ ] نجاح `python test_persistence.py`

## 3. سلامة البيانات وسجل الإثبات
- [ ] التحقق من قراءة `train_v2.jsonl` و`monte_carlo_results.csv` دون أخطاء ترميز أو تنسيق.
- [ ] التحقق من صحة سلسلة التجزئة `SHA-256` عبر نقطة النهاية `GET /v1/ledger/verify`.
- [ ] التأكد من ربط مجلد `/app/data` كوحدة تخزين دائمة (`Volume`) لحفظ `proof_ledger.jsonl` و`compiled_rules.json`.

## 4. الجاهزية للنشر المفتوح المصدر
- [ ] بناء الحاوية وتشغيلها محلياً: `docker compose up --build -d`
- [ ] فحص حالة الخادم: `curl http://localhost:8000/health`
- [ ] استبدال الروابط النائبة (`[رابط المستودع على GitHub]`) في منشورات الإطلاق بالرابط الفعلي للمستودع.
- [ ] اعتماد وسم الإصدار (Release Tag) بعد مرور خط `GitHub Actions CI` باللون الأخضر.
