"""
Drop Logistics — FastAPI бэкенд для Telegram Mini App.
Запуск: uvicorn webapp.main:app --host 0.0.0.0 --port 8000 --reload
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from webapp.api import (
    user, packages, referrals, reviews, services, giveaway, market,
    admin, admin_door, admin_pvz, admin_reports, admin_ops, admin_shipments, admin_food, apps, rates, partners,
    notifications, admin_reviews, home,
)

app = FastAPI(
    title="Drop Logistics API",
    description="API для Telegram Mini App Drop Logistics",
    version="1.0.0",
)

# CORS: прямой заход на api.dropwork.work из мини-аппа / Telegram; initData в заголовке, не cookie.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _private_responses(request, call_next):
    """Профиль и посылки нельзя отдавать из общего кеша: у каждого свой X-Init-Data."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "X-Init-Data"
    return response

# Подключаем роутеры (два префикса: частый nginx `proxy_pass` отрезает /api → на бэкенд приходит /v1/...)
def _mount_api(prefix: str) -> None:
    app.include_router(user.router, prefix=prefix)
    app.include_router(packages.router, prefix=prefix)
    app.include_router(referrals.router, prefix=prefix)
    app.include_router(reviews.router, prefix=prefix)
    app.include_router(services.router, prefix=prefix)
    app.include_router(giveaway.router, prefix=prefix)
    app.include_router(market.router, prefix=prefix)
    app.include_router(apps.router, prefix=prefix)
    app.include_router(rates.router, prefix=prefix)
    app.include_router(partners.router, prefix=prefix)
    app.include_router(admin_reviews.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(admin_door.router, prefix=prefix)
    app.include_router(admin_pvz.router, prefix=prefix)
    app.include_router(admin_reports.router, prefix=prefix)
    app.include_router(admin_ops.router, prefix=prefix)
    app.include_router(admin_shipments.router, prefix=prefix)
    app.include_router(admin_food.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(home.router, prefix=prefix)


_mount_api("/api/v1")
_mount_api("/v1")


@app.on_event("startup")
async def _ensure_pvz_door():
    import logging

    from services.box_expenses import ensure_box_expenses
    from services.pvz_presence import ensure_pvz_presence
    from services.food_menu import ensure_food_menu
    from services.shipments import ensure_shipments

    try:
        await ensure_pvz_presence()
    except Exception:
        logging.getLogger(__name__).exception("pvz door schema")
    try:
        await ensure_box_expenses()
    except Exception:
        logging.getLogger(__name__).exception("box expenses schema")
    try:
        await ensure_shipments()
    except Exception:
        logging.getLogger(__name__).exception("shipments schema")
    try:
        await ensure_food_menu()
    except Exception:
        logging.getLogger(__name__).exception("food menu schema")


@app.get("/")
async def root():
    return {"status": "ok", "service": "Drop Logistics API"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/api/v1/health")
async def health_v1():
    """Тот же health под префиксом API — удобно проверять прокси app → /api/v1."""
    return {"status": "healthy"}


@app.get("/v1/health")
async def health_v1_no_api_prefix():
    """Зеркало для прокси, который отдаёт запросы как /v1/... без /api."""
    return {"status": "healthy"}
