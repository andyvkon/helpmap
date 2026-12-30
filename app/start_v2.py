from fastapi import FastAPI
from app.fresh_static import FreshStaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from pathlib import Path
from app import db
from app.routes import router as api_router
from app.nearby_resources import router as nearby_router
from app.statistics import router as statistics_router
from app.control_center import router as control_center_router
from app.owner_card_audit import router as owner_card_audit_router
from app.aggregate_analytics import router as aggregate_analytics_router
from app.resource_feedback import router as feedback_router
from app.community_reviews import router as reviews_router, init_reviews
from app.review_quarantine import router as review_quarantine_router
from app.outcome_reports import router as outcome_reports_router, init_outcome_reports
from app.partnerships import router as partnerships_router

# Путь к папке web
WEB_PATH = Path(__file__).resolve().parents[1] / 'web'

def mount_static_and_routes(app: FastAPI):
    """Инициализирует БД, роуты и статику"""
    # 1. Инициализация БД. HelpMap never auto-seeds fake/demo resources.
    db.init_db()
    init_reviews()
    init_outcome_reports()
    from app.staging_open_batch import import_open_batch, import_nyc_esol_batch, import_workforce_batch
    import_open_batch()
    import_nyc_esol_batch()
    import_workforce_batch()
    from app.staging_relocation import apply_west_la_relocation
    apply_west_la_relocation()
    from app.staging_seattle_food import import_pending as import_seattle_food
    import_seattle_food()
    from app.staging_approved_feeds import import_approved_feeds
    import_approved_feeds()
    
    # 2. Подключаем API роутер с префиксом /api
    app.include_router(api_router, prefix="/api")
    app.include_router(nearby_router, prefix="/api")
    app.include_router(statistics_router, prefix="/api")
    app.include_router(control_center_router, prefix="/api")
    app.include_router(owner_card_audit_router, prefix="/api")
    app.include_router(aggregate_analytics_router, prefix="/api")
    app.include_router(feedback_router, prefix="/api")
    app.include_router(review_quarantine_router, prefix="/api")
    app.include_router(reviews_router, prefix="/api")
    app.include_router(outcome_reports_router, prefix="/api")
    app.include_router(partnerships_router, prefix="/api")
    
    # 3. Монтируем статику (папку web)
    if WEB_PATH.exists():
        app.mount("/web", FreshStaticFiles(directory=str(WEB_PATH), html=True), name="web")

    @app.get("/statistics", include_in_schema=False)
    async def statistics_page():
        return RedirectResponse(url="/web/helpmap/statistics.html")

    @app.get("/control-center", include_in_schema=False)
    async def control_center_page():
        return RedirectResponse(url="/web/control-center.html")

    @app.get("/services", include_in_schema=False)
    async def services_page():
        return RedirectResponse(url="/web/helpmap/services.html")

    @app.get("/reviews", include_in_schema=False)
    async def reviews_page(kind: str = ""):
        query = "?kind=" + kind if kind in {"community", "expert"} else ""
        return RedirectResponse(url="/web/helpmap/reviews.html" + query)

    @app.get("/community-reviews", include_in_schema=False)
    async def community_reviews_page():
        return RedirectResponse(url="/web/helpmap/reviews.html?kind=community")

    @app.get("/professional-reviews", include_in_schema=False)
    async def professional_reviews_page():
        return RedirectResponse(url="/web/helpmap/reviews.html?kind=expert")

    @app.get("/partner", include_in_schema=False)
    async def partnership_page():
        return RedirectResponse(url="/web/helpmap/partnership.html")

    # 4. Редирект с главной на карту
    @app.get("/")
    async def root():
        if WEB_PATH.exists():
            return RedirectResponse(url="/web/helpmap/index.html")
        return JSONResponse({"status": "error", "details": f"Folder web not found at {WEB_PATH}"})
