# Chat2Insight — Project Plan

> **Bắt buộc đọc trước khi code.** File này định nghĩa mục tiêu, kiến trúc, stack, data model và lộ trình
> triển khai. Mọi agent làm việc trong repo này PHẢI đọc `plan.md` + `tasks.md` trước khi thực hiện task.

---

## 1. Mục tiêu project

**Chat2Insight** — Nền tảng phân tích hội thoại bán hàng trên Facebook Messenger cho fanpage
**"Ecolar - Nhật Ký Chăm Gà"** (bán gà giống / combo nuôi gà).

Chuỗi giá trị:

```
Messenger Conversation → Data Pipeline → Customer/Conversation Analytics
→ AI Behavioral Analysis → Conversion Insights → Dashboard → Action Recommendations
```

Trả lời câu hỏi kinh doanh chính:

> **Tại sao khách hỏi mà không mua? Và nhân viên nên làm gì để tăng conversion?**

12 mục tiêu chức năng (xem Phần 2 của bài toán): thu thập hội thoại, chuẩn hóa & lưu trữ,
nhận diện khách/phiên, phân loại ý định, trích xuất entity (sản phẩm/giá/số lượng/khu vực),
phân tích hành vi, phát hiện lý do không mua, phân tích chất lượng tư vấn, tìm điểm rơi,
dự đoán khả năng mua, đề xuất follow-up, hiển thị dashboard.

---

## 2. Kiến trúc tổng thể

```
                    FACEBOOK PAGE (Ecolar - Nhật Ký Chăm Gà)
                         │
                         ▼
                 Graph API (polling) ──► FacebookGateway ──► Webhook (tùy chọn, cần URL public)
                         │
                         ▼
                ┌─────────────────┐
                │ Data Ingestion  │  scripts/sync_facebook.py + facebook_service (Celery task)
                └────────┬────────┘
                         │
                         ▼
                ┌─────────────────┐
                │  PostgreSQL     │  + pgvector (embedding)
                │  + Redis/Celery │
                └────────┬────────┘
                         │
                         ▼
             ┌─────────────────────┐
             │ Processing Pipeline │  cleaning → normalize → classify → spam
             └────────┬────────────┘
                      │
                      ▼
             ┌─────────────────────┐
             │  NLP / AI Layer     │  OpenRouter (JSON mode), rule-based fallback
             │  intent / sentiment │
             │  entity / objection │
             │  lead_score / purchase_probability
             └────────┬────────────┘
                      │
                      ▼
             ┌─────────────────────┐
             │  Analytics Engine   │  funnel, drop-off, objection distribution, response time
             └────────┬────────────┘
                      │
                      ▼
             ┌─────────────────────┐
             │  FastAPI Backend    │  REST API (JWT auth)
             └────────┬────────────┘
                      │
                      ▼
             ┌─────────────────────┐
             │ Next.js Dashboard   │  Overview / Conversations / Customers / Funnel / Lost / AI Insights
             └─────────────────────┘
```

Quyết định kiến trúc QUAN TRỌNG:

1. **Ingestion chính = Graph API polling** (token đã xác nhận đọc được conversations + messages).
   Webhook realtime KHÔNG dùng cho MVP (cần HTTPS public + đăng ký app) — để sau.
2. **SQLAlchemy 2.0 (sync) + psycopg** cho import/worker; FastAPI endpoints sync đơn giản.
3. **Celery + Redis** chạy các job async: import Facebook, chạy AI analysis.
4. **LLM chỉ gọi cho tin của khách** (không gửi tin của page) → tiết kiệm ~50% cost.
   Dùng OpenRouter JSON mode; fallback rule-based cho pattern rõ ràng.

---

## 3. Stack công nghệ

| Thành phần      | Công nghệ                                      |
| --------------- | ---------------------------------------------- |
| Backend         | FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2  |
| DB              | PostgreSQL 16 (Docker) + pgvector              |
| Cache/Queue     | Redis 7 (Docker) + Celery                      |
| LLM             | OpenRouter (JSON mode) — abstraction `LLMProvider` |
| Frontend        | Next.js 14 + TypeScript + Tailwind + Recharts  |
| Data processing | Python 3.12, pandas (phân tích nặng mới dùng)  |
| Auth            | JWT (1 admin user)                             |
| Container       | Docker Compose (postgres, redis, backend, worker, frontend) |
| Testing         | pytest                                         |
| Version control | git                                            |

Environment đã xác nhận: Python 3.12.10, Node 24.15, Docker 29.5 + Compose v5.1.4, git 2.54.

---

## 4. Repository structure

```
chat2insight/
├── backend/
│   ├── app/
│   │   ├── api/           # auth.py, customers.py, conversations.py, analytics.py, insights.py, facebook.py
│   │   ├── core/          # config.py, security.py, database.py
│   │   ├── models/        # customer.py, conversation.py, message.py, analysis.py, product.py ...
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # facebook_service.py, conversation_service.py, customer_service.py, analytics_service.py
│   │   ├── ai/            # llm.py (abstraction), intent.py, sentiment.py, entity.py, objection.py, lead_score.py
│   │   ├── pipelines/     # ingestion.py, cleaning.py, analysis.py
│   │   ├── worker.py      # Celery app
│   │   ├── tasks/         # Celery tasks (sync_facebook, run_analysis, score_leads)
│   │   └── main.py
│   ├── migrations/        # Alembic
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/              # Next.js app
├── ml/                    # notebooks/, features/, training/, evaluation/, models/
├── data/                  # raw/, processed/, samples/
├── scripts/               # sync_facebook.py, seed_products.py, init_db.sh
├── docker-compose.yml
├── .env.example           # (KHÔNG bao giờ commit .env)
├── plan.md
├── tasks.md
└── README.md
```

---

## 5. Data model (PostgreSQL + pgvector)

Quan hệ chính:

```
customers ──1:N── conversations ──1:N── messages ──1:N── message_analysis
                        │                                    └── entities (JSONB / pgvector optional)
                        └──1:1── conversation_analysis (intent, objection, lead_score, purchase_probability, conversion_status)
```

### customers
```
id, platform_customer_id (facebook user id, unique), name,
first_seen_at, last_seen_at, total_conversations, total_messages,
purchase_count, lifetime_value
```

### conversations
```
id, customer_id (FK), platform_conversation_id (facebook conv id, unique),
started_at, ended_at, message_count, customer_message_count, agent_message_count,
status, conversion_status (OPEN/WON/LOST/NO_ACTION), lead_score, purchase_probability
```

### messages
```
id, conversation_id (FK), sender_type (customer/agent/system), sender_id, sender_name,
content, timestamp, message_type (text/attachment/link),
created_at, raw_payload (JSONB)
```

### message_analysis
```
id, message_id (FK), intent, sentiment, entities (JSONB),
processed_at, model_used
```

### conversation_analysis
```
id, conversation_id (FK, unique), objection, objection_detail, funnel_stage,
summary, followup_needed, followup_reason, analyzed_at, model_used
```

### Phụ: products, sales_events, customer_scores, recommendations

Import dùng **upsert theo `platform_message_id` / `platform_conversation_id`** để chống duplicate.

---

## 6. AI Pipeline (OpenRouter — tiết kiệm chi phí)

```
Message (khách) → cleaning/normalize → LLM JSON extract (message-level):
                  intent, sentiment, entities {PRODUCT, QUANTITY, PRICE, LOCATION, DATE, PHONE, DELIVERY, AGE, BREED}
Conversation (khi kết thúc) → LLM JSON extract (conversation-level):
                  objection, funnel_stage, summary, followup_needed
→ lead_score (rule-based trước, ML sau khi có label)
```

Taxonomy (bắt buộc dùng đúng trong prompt + DB):

- **Intent**: `PRICE_INQUIRY, PRODUCT_INQUIRY, QUANTITY_INQUIRY, DELIVERY_INQUIRY, AVAILABILITY, PURCHASE_INTENT, SUPPORT, COMPLAINT, FOLLOW_UP, OTHER`
- **Objection**: `PRICE, QUALITY, DELIVERY, TRUST, QUANTITY, LOCATION, TIMING, NO_NEED, COMPETITOR, DECISION_MAKER, OTHER`
- **Sentiment/emotion**: `INTERESTED, UNCERTAIN, HESITANT, FRUSTRATED, READY_TO_BUY, NEUTRAL`
- **Funnel stage**: `AWARENESS, CONSIDERATION, DECISION, CONVERSION, LOST`

Nguyên tắc: Rule-based → ML nhỏ → LLM. LLM chỉ xử lý phần cần reasoning.

---

## 7. Milestones & trạng thái

Chi tiết task từng milestone nằm trong `tasks.md`. Mô hình:

| Milestone | Nội dung | Định nghĩa done |
|---|---|---|
| M1 | Scaffold repo + docker-compose + skeleton backend/frontend | compose up OK, health check OK |
| M2 | Data model + Alembic migrations + seed products | migration sạch, seed chạy |
| M3 | Facebook ingestion (Graph API) | data thật trong Postgres, đếm được |
| M4 | Processing + REST API + JWT | API trả data thật |
| M5 | AI analysis OpenRouter + Celery | hội thoại sample có intent/entity/objection đúng |
| M6 | Behavioral analytics + lead scoring | "vì sao khách không mua" sinh được |
| M7 | Dashboard Next.js (8 màn) | render data thật |
| M8 | Recommendation + Evaluation + Production | compose full stack, README, evaluation |

---

## 8. Rủi ro & quyết định cần nhớ

1. **Token Facebook**: nằm trong `.env` (biến `PAGE2_TOKEN`, `PAGE2_ID`, `PAGE2_NAME`). KHÔNG commit.
   Page token có thể hết hạn → `scripts/sync_facebook.py` phải báo lỗi rõ khi token hết hạn.
2. **Conversion label**: chưa có data đơn hàng → dùng rule-based labeler (tin "chốt/chuyển khoản/địa chỉ"...) +
   review tay để tạo dev set cho ML.
3. **Encoding UTF-8 tiếng Việt**: xử lý ở tầng ingestion; DB dùng encoding UTF8; không để mất dấu.
4. **Cost LLM**: gọi theo conversation (không từng message vô tội vạ), cache kết quả, dùng model rẻ
   (DeepSeek/Qwen qua OpenRouter), chỉ gửi tin khách.
5. **Webhook**: cần URL public (ngrok) — để phase sau, không chặn MVP.

---

## 9. KPI theo dõi

- **Sales**: Conversation→Lead, Lead→Qualified, Qualified→Order, Order→Revenue
- **Customer**: new/returning, avg conversations, avg messages
- **Conversation**: avg response time, duration, messages/conv, customer response rate, follow-up rate
- **AI**: Intent F1, NER F1, Sentiment F1, Lead Score AUC

---

## 10. Quy tắc làm việc cho agents

1. Đọc `plan.md` + `tasks.md` trước.
2. Cập nhật trạng thái task trong `tasks.md` NGAY sau khi hoàn thành (đúng format, không xóa task cũ).
3. Nếu mô tả task thay đổi → cập nhật mô tả trong `tasks.md` trước khi làm.
4. KHÔNG commit token, secret. `.env` luôn trong `.gitignore`.
5. Mỗi milestone chạy được thì kiểm tra theo "Định nghĩa done" rồi mới qua milestone sau.
6. Viết test (pytest) cho service quan trọng ở mỗi phase.