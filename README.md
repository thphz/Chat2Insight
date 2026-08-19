# Chat2Insight

Customer Conversation Intelligence Platform for Sales (Facebook Messenger).

Hệ thống đồng bộ hội thoại Facebook Messenger của fanpage **"Ecolar - Nhật Ký Chăm Gà"**, phân tích
AI (intent / sentiment / entities / objection / funnel stage) và xuất dashboard kinh doanh: **vì sao
khách không mua**, hội thoại cần follow-up, recommendation cải thiện bán hàng, lead scoring.

## Kiến trúc

```
┌─────────────┐   ┌──────────────────────┐   ┌──────────────────┐
│  Facebook   │   │  Celery worker       │   │  FastAPI backend │──┐
│  Graph API  │──▶│  ingest + analyze    │──▶│  REST API (JWT)  │  │
└─────────────┘   └──────────────────────┘   └──────────────────┘  │
                                                 │                ┌─▼─────────┐
                                            ┌────▼────┐           │ PostgreSQL│
                                            │  Redis  │◀─────────▶│ + pgvector│
                                            └─────────┘           └───────────┘
                                                 ▲
                                            ┌────┴──────────┐
                                            │ Next.js admin │ (8 màn dashboard)
                                            └───────────────┘
```

- **backend/** — FastAPI (MVC), SQLAlchemy 2, Celery + Redis cache, OpenRouter LLM (fallback rule-based),
  Alembic migrations.
- **frontend/** — Next.js 16 (App Router, Turbopack), recharts, `lib/api.ts` (JWT từ localStorage).
- **ml/** — dev set đánh giá intent/entity (`ml/evaluate.py`), feature builder + train lead-score
  baseline (`ml/training/train_lead_score.py`).
- **scripts/** — thao tác thủ công: sync Facebook, seed products/admin, chạy analysis, gán label conversion.

## Quy tắc AI (plan.md §8)

**Rule-based trước, LLM sau.** Pattern rõ → rule (không tốn token); chưa rõ → LLM (OpenRouter, model rẻ,
cache Redis); LLM lỗi/hết hạn mức → fallback rule. Taxonomies bắt buộc dùng đúng giá trị trong
`backend/app/models/constants.py` (INTENTS, OBJECTIONS, SENTIMENTS, FUNNEL_STAGES, ENTITY_TYPES).

## Quickstart — Docker Compose (full stack)

Yêu cầu: Docker + Docker Compose, `git`, file `.env` (copy từ `.env.example`).

```bash
cp .env.example .env        # điền PAGE_TOKEN, OPENROUTER_API_KEY, JWT_SECRET_KEY, ADMIN_PASSWORD
docker compose up --build   # postgres + redis + backend + worker + frontend
```

- Dashboard: http://localhost:3000 (login admin/…)
- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

Chạy lần đầu (trong container backend): seed admin + products, sync Facebook, chạy analysis.

## Chạy local (không Docker)

```bash
# Backend (Python 3.12, venv)
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows; source .venv/bin/activate (Linux/mac)
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload                     # port 8000

# Worker (Celery) — chạy analysis bất đồng bộ
celery -A app.worker.celery_app worker --loglevel=info

# Frontend (Node 20+)
cd frontend
npm install
npm run dev                                       # port 3000
```

Trước khi chạy, copy `.env.example` → `.env` và điền đầy đủ (`PAGE_ID`, `PAGE_NAME`, `PAGE_TOKEN`,
`OPENROUTER_API_KEY`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`).

## Data flow

1. **Sync** (`scripts/sync_facebook.py` / celery `app.tasks.sync_facebook`): kéo hội thoại + tin nhắn
   qua Graph API → Postgres (`customers`, `conversations`, `messages`), giữ nguyên UTF-8 tiếng Việt.
2. **Analysis** (`scripts/run_analysis.py` / celery `app.tasks.run_analysis`): message-level
   (intent/sentiment/entities) → conversation-level (objection/funnel/summary/followup) → lead score.
   Song song nhiều hội thoại, resume an toàn (commit theo conversation).
3. **Analytics** (`app/services/analytics_service.py`): funnel distribution, drop-off, objection
   distribution, top lý do mất khách, insights summary, conversion labeling.
4. **Recommendations** (`app/services/recommendation_service.py`): đề xuất follow-up theo objection +
   kịch bản xử lý, đề xuất cải thiện từ analytics (rule-based, LLM optional).
5. **Dashboard**: 8 màn — Login, Overview, Conversations (kèm drawer chi tiết), Funnel, Customers,
   Insights, Products.

## ML & Evaluation

```bash
# Đánh giá nhận diện intent + trích xuất entity trên dev set
python -m ml.evaluate --rule          # baseline rule-based
python -m ml.evaluate                 # hybrid rule + LLM (cần key)

# Train lead-score baseline (Logistic Regression) + báo metrics
python -m ml.training.train_lead_score
```

- Dev set: `ml/dataset/dev_set.jsonl` (32 tin khách thực tế, có gold intent + entities).
- Kết quả baseline rule-based (đã verify): intent F1 ≈ 100%, entity F1 ≈ 98%.
- Lead-score baseline: 5-fold CV AUC ≈ 0.999 vs rule-based lead_score AUC ≈ 0.996. Lưu ý: label
  conversion hiện do rule tự gán (funnel_stage==CONVERSION) nên dễ trùng feature — để ML thực sự
  bổ sung giá trị cần label do người review (plan.md §8).

## API chính

| Endpoint | Mô tả |
|---|---|
| `POST /api/auth/login` | Đăng nhập (form-encoded), trả JWT |
| `GET /api/analytics/counts` | Tổng quan: số hội thoại/tin/khách/đơn |
| `GET /api/analytics/conversation-status` | Phân bố trạng thái conversion |
| `GET /api/insights/summary` | Insights summary (conversion rate, top objection) |
| `GET /api/insights/funnel` | Funnel stages |
| `GET /api/insights/dropoff` | Drop-off giữa các bước |
| `GET /api/insights/objections` | Phân bố objection |
| `GET /api/insights/lost-reasons` | Top lý do khách không mua |
| `GET /api/conversations` / `/{id}` | Danh sách + chi tiết hội thoại (kèm analysis) |
| `GET /api/customers` / `/{id}` | Danh sách + chi tiết khách hàng |
| `GET /api/products` | Danh sách sản phẩm |
| `GET /api/recommendations` | Đề xuất follow-up + cải thiện bán hàng |
| `POST /api/facebook/sync` | Trigger đồng bộ Facebook |

Mọi endpoint business yêu cầu `Authorization: Bearer <token>` (trừ `/health`, `/api/auth/login`).

## Cấu trúc thư mục

```
├── backend/
│   ├── app/
│   │   ├── api/            # routers: auth, conversations, customers, analytics, insights, products, recommendations, facebook
│   │   ├── ai/             # llm client, rules, message_analysis, conversation_analysis, lead_score
│   │   ├── core/           # config (đọc .env, ưu tiên .env), database, security (JWT)
│   │   ├── models/         # SQLAlchemy models + constants (taxonomy)
│   │   ├── pipelines/      # cleaning, ingestion, analysis
│   │   ├── services/       # facebook_service, analytics_service, recommendation_service
│   │   └── tasks/          # Celery tasks (sync_facebook, run_analysis)
│   ├── migrations/         # Alembic
│   └── tests/
├── frontend/
│   └── app/dashboard/*     # overview, conversations, funnel, customers, insights, products
├── ml/                     # dev set, evaluate.py, features/, training/, models/
├── scripts/                # sync_facebook, seed_products, seed_admin, run_analysis, label_conversion
├── docker-compose.yml
└── .env.example
```

## Security notes

- `.env` KHÔNG commit (chứa `PAGE_TOKEN`, `OPENROUTER_API_KEY`, `JWT_SECRET_KEY`). Copy từ `.env.example`.
- JWT cho admin dashboard; password bcrypt.
- **M8 còn mở**: tighten CORS trong production, webhook Facebook qua ngrok (plan.md §8), review tay
  label conversion để cải thiện ML.

## Roadmap

| M | Nội dung | Trạng thái |
|---|---|---|
| M1 | Scaffold + compose | ✅ |
| M2 | Data model + migrations + seed | ✅ |
| M3 | Facebook ingestion | ✅ |
| M4 | Processing + API + JWT | ✅ |
| M5 | AI analysis (OpenRouter + Celery) | ✅ |
| M6 | Behavioral analytics + lead scoring | ✅ |
| M7 | Dashboard Next.js | ✅ |
| M8 | Recommendation + Evaluation + Production | ✅ |