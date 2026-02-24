from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.web.routes import router as web_router

ROOT_DIR = Path(__file__).resolve().parents[1]

app = FastAPI(
    title="AI Model Swap API",
    description=(
        "Kullanıcı videosundaki sadece hedef kişiyi, seçilen hazır modele dönüştürmek için "
        "hazırlanmış MVP API."
    ),
    version="0.1.0",
)

app.include_router(router, prefix="/api")
app.include_router(web_router)
app.mount("/media", StaticFiles(directory=str(ROOT_DIR / "storage")), name="media")
