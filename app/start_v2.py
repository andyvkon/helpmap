from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from pathlib import Path
from app import db
from app.routes import router as api_router
from app.nearby_resources import router as nearby_router
from app.statistics import router as statistics_router
from app.resource_feedback import router as feedback_router

# Путь к папке web
WEB_PATH = Path(__file__).resolve().parents[1] / 'web'

def mount_static_and_routes(app: FastAPI):
    """Инициализирует БД, роуты и статику"""
    # 1. Инициализация БД. HelpMap never auto-seeds fake/demo resources.
    db.init_db()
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
    app.include_router(feedback_router, prefix="/api")
    
    # 3. Монтируем статику (папку web)
    if WEB_PATH.exists():
        app.mount("/web", StaticFiles(directory=str(WEB_PATH), html=True), name="web")

    @app.get("/statistics", include_in_schema=False)
    async def statistics_page():
        return RedirectResponse(url="/web/helpmap/statistics.html")

    @app.get("/services", include_in_schema=False)
    async def services_page():
        return RedirectResponse(url="/web/helpmap/services.html")

    # 4. Редирект с главной на карту
    @app.get("/")
    async def root():
        if WEB_PATH.exists():
            return RedirectResponse(url="/web/helpmap/index.html")
        return JSONResponse({"status": "error", "details": f"Folder web not found at {WEB_PATH}"})
