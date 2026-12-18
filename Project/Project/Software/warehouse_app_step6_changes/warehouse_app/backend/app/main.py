# نقطه‌ی شروع برنامه
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine, upgrade_schema
from .routers import auth, detections, devices, settings as settings_router, stats, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)     # ساخت جدول‌ها در صورت نبودن
    upgrade_schema()                     # افزودن ستون‌های جدید به پایگاه‌داده‌ی قدیمی
    yield


app = FastAPI(title="Warehouse Label Monitor", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # پاسخ ۴۲۲ بدون بازتاب «ورودی» کاربر (input). این کار هم از بازتاب داده جلوگیری می‌کند و هم از خطای
    # سریال‌سازی وقتی ورودی NaN است (که FastAPI به‌طور پیش‌فرض با آن ۵۰۰ می‌دهد).
    errors = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})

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
app.include_router(settings_router.router)
app.include_router(settings_router.device_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
