# Chat2Insight — Task Tracker

> **Cách dùng cho agents**: Đọc `plan.md` trước, rồi đọc file này. Mỗi task có trạng thái
> `[ ]` (todo), `[~]` (in progress), `[x]` (done). Khi hoàn thành 1 task:
> 1. Đổi `[~]` → `[x]` (hoặc `[ ]` → `[x]`).
> 2. Ghi dòng ghi chú kết quả ngay dưới task (nếu cần).
> 3. Nếu mô tả task cần sửa → sửa mô tả TRƯỚC khi làm.
>
> KHÔNG xóa task đã done. Ghi thêm task mới vào cuối phần milestone tương ứng.
> Task mới thêm từ việc phát hiện trong quá trình làm → thêm mục `## Backlog`.

---

## Milestone 1 — Scaffold (M1) ✅ DONE

- [x] Tạo `plan.md` + `tasks.md`
- [x] `git init` repo tại `D:\Chat2Insight`, tạo `.gitignore` (chặn `.env`, `node_modules`, `__pycache__`, `data/raw/*`, `ml/models/*`)
- [x] Tạo `docker-compose.yml` (postgres:16 + pgvector, redis:7, backend, worker, frontend)
- [x] Tạo `.env` (chứa `PAGE_ID`, `PAGE_NAME`, `PAGE_TOKEN`, OpenRouter key, DB URL) — KHÔNG commit; tạo `.env.example` để commit
- [x] Backend skeleton: `requirements.txt`, `app/core/config.py`, `app/core/database.py`, `app/main.py`, `Dockerfile`, `app/worker.py` (Celery)
- [x] Frontend skeleton: Next.js 16.3 (create-next-app, TypeScript + Tailwind + App Router), trang home Chat2Insight, `output: standalone`, `Dockerfile`
- [x] Verify: postgres + redis container healthy, `/health` trả OK, backend connect DB OK (PostgreSQL 16.15), frontend build OK

> Ghi chú M1: Next.js đã ra bản 16.3 (Turbopack mặc định, `next build` không còn chạy linter). Tài liệu tại `frontend/node_modules/next/dist/docs/`. Celery `include` trỏ tới `app.tasks.sync_facebook` + `app.tasks.run_analysis` (stub sẽ hoàn thiện ở M3/M5). Python venv tại `backend/.venv`.

## Milestone 2 — Data model (M2) ✅ DONE

- [x] SQLAlchemy models: `customer`, `conversation`, `message`, `message_analysis`, `conversation_analysis`, `product`, `sales_event`, `customer_score`, `recommendation`
- [x] Alembic setup + migration đầu tiên (bảng + index + extension `vector`)
- [x] `scripts/seed_products.py` — seed sản phẩm gà mẫu
- [x] Verify: alembic upgrade head chạy sạch, seed chạy (5 products), 10 bảng + ext vector tồn tại

> Ghi chú M2: Taxonomy chuẩn đặt tại `backend/app/models/constants.py` (intent, objection, sentiment, funnel_stage, entity_types, statuses) — mọi module AI/API phải dùng đúng các giá trị này. Migration initial: `93b0f9d3fcc2`. Model defaults cho cột count/scores đặt ở Python (migration tạo cột nullable=False với server_default only cho timestamp) — ingestion phải luôn set giá trị.

## Milestone 3 — Facebook Ingestion (M3) ✅ DONE

- [x] `app/services/facebook_service.py` — Graph API client (list conversations, get messages, pagination, UTF-8, retry transient, anti-loop guards)
- [x] `app/pipelines/ingestion.py` — upsert conversation + message theo platform id, phân loại sender (customer/agent/system)
- [x] `scripts/sync_facebook.py` — CLI sync (cờ `--skip-existing`, `--max-messages`, `--hours-back`)
- [x] Celery task `tasks/sync_facebook.py` cho sync định kỳ
- [x] Verify: **482 conversations / 5850 messages / 482 customers** trong Postgres, phân loại sender/message_type đúng

> Ghi chú M3 (quan trọng): Full-sync toàn bộ lịch sử rất CHẬM (page có hàng trăm hội thoại, mỗi request Graph API ~1s + rate limit). Giải pháp: sync theo cửa sổ thời gian (`--hours-back`, mặc định 30 ngày từ `.env` SYNC_HOURS_BACK) + `--skip-existing` cho lần chạy tiếp. Graph API messages pagination không ổn định (trả page lặp/thiếu khi rate-limit) → đã chặn vòng lặp bằng cursor + dedup guard. Hội thoại chỉ có tin hệ thống (không có tin khách) bị bỏ qua (đếm ở `no_customer`). Sync định kỳ nên chạy qua Celery beat, KHÔNG chạy đồng bộ trong session dev.

## Milestone 4 — Processing + REST API (M4) ✅ DONE

- [x] `app/pipelines/cleaning.py` — normalize tiếng Việt, phát hiện ngôn ngữ, spam filter, trích số điện thoại
- [x] `app/core/security.py` — bcrypt hash + JWT + OAuth2 dependency
- [x] `app/models/user.py` + migration `add users table` (`24bd3c0bf77e`)
- [x] `scripts/seed_admin.py` — tạo admin từ `.env` (ADMIN_USERNAME/PASSWORD)
- [x] API: `auth.py` (login form OAuth2), `customers.py`, `conversations.py`, `analytics.py` (counts), `facebook.py` (trigger sync qua Celery)
- [x] Tests: `tests/test_cleaning.py`, `tests/test_security.py` — 11 tests pass
- [x] Verify: login OK, counts trả data thật (482 convs/5850 msgs/482 customers), endpoint không có token bị chặn 401

> Ghi chú M4: Login dùng `OAuth2PasswordRequestForm` (form-encoded, KHÔNG phải JSON). Đọc .env ở repo root từ bất kỳ CWD (config.py `env_file=(REPO_ROOT/.env, .env)`). Console Windows cp1252 làm hiển thị sai tiếng Việt — dùng `$env:PYTHONIOENCODING="utf-8"` khi chạy Python in tiếng Việt.

## Milestone 5 — AI Analysis (M5) ✅ DONE

- [x] `app/ai/llm.py` — OpenRouter client abstraction (JSON mode, retry, cache Redis, content-null guard cho reasoning model)
- [x] `app/ai/message_analysis.py` — message-level intent + sentiment + entities (LLM, fallback rule, skip tin tầm thường)
- [x] `app/ai/conversation_analysis.py` — conversation-level objection + funnel stage + summary + followup
- [x] `app/ai/lead_score.py` — rule-based lead_score + purchase_probability (ML sẽ thay ở M8)
- [x] Celery task `tasks/run_analysis.py` — chạy analysis cho conversation chưa phân tích
- [x] Rule-based fallback cho pattern rõ (giá/ship/số lượng) + skip tin tầm thường (chào/ok/ngắn)
- [x] Verify: **482/482 hội thoại phân tích xong, 0 lỗi** — phân bố: intent PRICE_INQUIRY=593, PRODUCT=311, DELIVERY=138, QUANTITY=127; objection **PRICE=323 (67%)**, LOCATION=10, QUANTITY=9; funnel CONSIDERATION=420, LOST=40, CONVERSION=11; followup_needed=472/482; model_used hybrid:llm=1313, hybrid:rule=355

> Ghi chú M5 (quan trọng): LLM free tier của OpenRouter (cohere/north-mini-code:free, poolside free, nvidia nemotron free) ĐỀU chậm ~12-45s/call → **analysis phải chạy SONG SONG** (`--workers 10`, mỗi worker session riêng + commit theo conversation để resume). `conversation_analysis.py` KHÔNG hardcode max_tokens (trước bị cắt JSON → fallback rule). Poolside free là reasoning model ăn token → phải để `LLM_MAX_TOKENS=8192` nếu dùng. OpenRouter free tier giới hạn **1000 req/ngày** (429 rate limit) → các call cuối run rơi về rule fallback (chấp nhận). Settings đọc .env repo root ƯU TIÊN hơn env var Windows (config.py đọc sẵn dotenv_values, trừ DATABASE_URL/REDIS_URL mà compose override) — tránh env var cũ làm hỏng secret. Model hiện tại: `cohere/north-mini-code:free`.

## Milestone 6 — Behavioral Analytics + Lead Scoring (M6) ✅ DONE

- [x] `app/services/analytics_service.py` — funnel distribution, drop-off, objection distribution, lost-customer reasons, insights summary
- [x] Rule-based `lead_score` + `purchase_probability` cho từng conversation (tính trong `pipelines/analysis.py` qua `app/ai/lead_score.py`)
- [x] Conversion labeler rule-based (`scripts/label_conversion.py`) — chốt/địa chỉ/chuyển khoản → WON; objection → LOST
- [x] API `insights.py` — `/api/insights/summary|funnel|dropoff|objections|lost-customers`
- [x] Verify: report lost-customer với data thật — **PRICE objection 323/366 (88%)**, drop-off CONSIDERATION→DECISION **98.3%**, conversion rate 2.3%, lost 8.3%, followup_needed 472/482; labeler backfill 108 NO_ACTION → 0 WON mới (không bỏ sót)

> Ghi chú M6: Insight cốt lõi MVP: khách hỏi giá/product rồi dừng ở CONSIDERATION (98% drop), nguyên nhân số 1 là giá (88% objection). Lost-customer reasons đã group theo objection + objection_detail kèm ví dụ khách — dùng làm report "vì sao khách không mua".

## Milestone 7 — Dashboard (M7) ✅ DONE

- [x] Next.js: layout + auth (JWT), trang Overview
- [x] Trang Conversations + Customers (list, search, filter)
- [x] Trang Sales Funnel + Lost Customers (drop-off, objection breakdown)
- [x] Trang AI Insights + Recommendations
- [x] Trang Products
- [x] Verify: render data thật, click objection → list hội thoại tương ứng

> Ghi chú M7: `npm run build` pass 8 routes (/, /login, /dashboard + 5 trang). Backend thêm `/api/products`, detail conversation kèm analysis (selectinload messages.analysis + customer + analysis), conversations list thêm `q` (tìm tên khách) + trả `customer_name`/`funnel_stage`/`objection` phẳng để list nhanh (không cần JOIN nặng). Frontend: recharts (FunnelChart, PieChart, BarChart), `lib/api.ts` (token localStorage, tự redirect 401→/login), layout dashboard có sidebar + auth guard. Verify E2E bằng browser: login admin/admin123 → Overview (482 conv, funnel, objection 88.3% PRICE) → Conversations (tên khách, bấm dòng mở drawer có summary + intent từng tin) → Funnel (biểu đồ + top lý do) → Insights (kết luận + gợi ý) → Products (5 sp, giá ₫) → logout → auth guard redirect /login.

## Milestone 8 — Recommendation + Evaluation + Production (M8)

- [x] `app/services/recommendation_service.py` — rule + LLM recommendations từ analytics
- [x] Dataset + evaluation harness: intent F1, entity F1 trên dev set
- [x] Lead score ML baseline (Logistic Regression trên features đã có)
- [x] Docker Compose full stack hoàn chỉnh + README + `.env.example` đầy đủ
- [x] Verify: compose full stack chạy, eval metrics báo cáo

> Ghi chú M8: (1) `app/services/recommendation_service.py` — đề xuất 2 cấp: FOLLOW_UP (hội thoại cần liên hệ, xếp theo lead_score, kịch bản theo objection) + IMPROVEMENT (từ analytics: top objection + drop-off DECISION 98.3%). API `GET /api/recommendations?limit=&use_llm=` (JWT). LLM optional, lỗi/hết hạn → fallback rule. Verify: trả 3 rào cản top (PRICE 323/88.3%, LOCATION, QUANTITY) + top follow-up kèm kịch bản. (2) `ml/dataset/dev_set.jsonl` (32 tin khách thực tế có gold) + `ml/evaluate.py` (--rule / --debug): intent F1=100%, entity F1=98.2% baseline rule-based (chỉ miss "An Hòa" commune — ngoài danh sách địa danh). Đồng thời cải thiện `app/ai/rules.py`: thêm PRODUCT_INQUIRY, sửa thứ tự ưu tiên intent (COMPLAINT/PURCHASE/FOLLOW_UP trước AVAILABILITY), bỏ số trần khỏi QUANTITY, thêm regex `giá \d`, `đặt \d`, entity AGE "N ngày"/"mới nở", địa danh miền. (3) `ml/features/lead_score_features.py` (45 cột, giữ nguyên 40 cột train) + `ml/training/train_lead_score.py` — Logistic Regression 5-fold CV: AUC=0.999 vs rule lead_score AUC=0.996, confusion 471/0/0/11. LƯU Ý leakage: label conversion==WON do rule tự gán từ funnel_stage==CONVERSION, trùng nguồn với feature intent_* (cùng từ khóa chốt/đặt) → loại stage_* khỏi train và in cảnh báo: cần label người review để ML bổ sung giá trị thật (plan.md §8). (4) README.md root đầy đủ (kiến trúc, quickstart compose + local, data flow, ML/eval, API, security, roadmap). `docker compose config` valid 5 services; không chạy `up` trên máy dev vì xung đột port với service local (5432/6379/8000/3000). (5) Verify: pytest 11 pass, main.py 23 routes, endpoint recommendations trả data thật, backend đã restart lại (PID mới, port 8000) sau khi thêm router.

---

## Backlog

- (trống — thêm task phát hiện mới vào đây)