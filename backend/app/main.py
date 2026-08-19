from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    analytics,
    auth,
    conversations,
    customers,
    facebook,
    insights,
    products,
    recommendations,
)
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="Chat2Insight API",
    description="Customer Conversation Intelligence Platform for Sales (Facebook Messenger)",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(conversations.router)
app.include_router(analytics.router)
app.include_router(insights.router)
app.include_router(products.router)
app.include_router(recommendations.router)
app.include_router(facebook.router)


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.ENVIRONMENT}
