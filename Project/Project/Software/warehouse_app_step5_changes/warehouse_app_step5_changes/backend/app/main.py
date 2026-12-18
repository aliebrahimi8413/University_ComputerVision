# نقطه‌ی شروع برنامه
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine, upgrade_schema
from .routers import auth, detections, devices, stats, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)     # ساخت جدول‌ها در صورت نبودن
    upgrade_schema()                     # افزودن ستون‌های جدید به پایگاه‌داده‌ی قدیمی
    yield


app = FastAPI(title="Warehouse Label Monitor", lifespan=lifespan)

# CORS فقط برای آدرس فرانت‌اند خودمان
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(devices.router)
app.include_router(devices.ping_router)
app.include_router(detections.router)
app.include_router(stats.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
