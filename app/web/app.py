import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import async_session_factory
from app.models.blocked_slot import BlockedSlot
from app.models.booking import BookingStatus
from app.models.service import Service
from app.repositories.blocked_slot_repository import BlockedSlotRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.settings_repository import SettingsRepository
from app.repositories.user_repository import UserRepository
from app.services.booking_service import BookingService
from app.services.stats_service import StatsService
from app.web.auth import validate_telegram_init_data

TZ = timezone.utc
STATIC_DIR = Path(__file__).parent.parent.parent / "static"

app = FastAPI(title="Manicure Admin API", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Dependencies ─────────────────────────────────────────────────────────────

async def get_db():
    async with async_session_factory() as session:
        async with session.begin():
            yield session


async def require_admin(request: Request) -> dict:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    user = validate_telegram_init_data(init_data)
    if not user:
        raise HTTPException(status_code=403, detail="Unauthorized")
    return user


# ── Serve Mini App ────────────────────────────────────────────────────────────

@app.get("/admin")
async def serve_admin():
    html_path = STATIC_DIR / "admin.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="admin.html not found")
    return FileResponse(str(html_path))


# ── Stats ─────────────────────────────────────────────────────────────────────

@app.get("/api/stats")
async def get_stats(
    period: str = "day",
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    svc = StatsService(
        booking_repo=BookingRepository(db),
        user_repo=UserRepository(db),
    )
    data = await svc.get_stats(period)
    return {
        "total_users": data["total_users"],
        "confirmed": data["confirmed"],
        "cancelled": data["cancelled"],
        "revenue": data["revenue"],
        "popular": [{"title": t, "count": c} for _, t, c in data["popular"]],
        "period": period,
    }


# ── Bookings ──────────────────────────────────────────────────────────────────

@app.get("/api/bookings")
async def get_bookings(
    period: str = "today",
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    now = datetime.now(TZ)
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    elif period == "tomorrow":
        start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    elif period == "week":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(weeks=1)
    else:  # month
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = (start + timedelta(days=32)).replace(day=1)

    repo = BookingRepository(db)
    bookings = await repo.get_by_filter(start, end)
    return [
        {
            "id": b.id,
            "service": b.service.title,
            "client": b.user.display_name(),
            "username": b.user.username,
            "start_time": b.start_time.isoformat(),
            "status": b.status,
        }
        for b in bookings
    ]


@app.post("/api/bookings/{booking_id}/cancel")
async def cancel_booking(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = BookingRepository(db)
    booking = await repo.get_by_id(booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(db),
        blocked_slot_repo=BlockedSlotRepository(db),
    )
    await svc.cancel_booking(booking)
    return {"ok": True}


@app.post("/api/bookings/{booking_id}/complete")
async def complete_booking(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = BookingRepository(db)
    booking = await repo.get_by_id(booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    svc = BookingService(
        booking_repo=repo,
        settings_repo=SettingsRepository(db),
        blocked_slot_repo=BlockedSlotRepository(db),
    )
    await svc.complete_booking(booking)
    return {"ok": True}


# ── Services ──────────────────────────────────────────────────────────────────

class ServiceCreate(BaseModel):
    title: str
    description: str | None = None
    duration_minutes: int
    price: float


@app.get("/api/services")
async def get_services(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = ServiceRepository(db)
    services = list(await repo.get_all())
    return [
        {
            "id": s.id,
            "title": s.title,
            "description": s.description,
            "duration_minutes": s.duration_minutes,
            "price": float(s.price),
            "is_active": s.is_active,
        }
        for s in services
    ]


@app.post("/api/services")
async def create_service(
    data: ServiceCreate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    from decimal import Decimal

    repo = ServiceRepository(db)
    svc = Service(
        title=data.title,
        description=data.description,
        duration_minutes=data.duration_minutes,
        price=Decimal(str(data.price)),
        is_active=True,
    )
    await repo.save(svc)
    return {"id": svc.id, "ok": True}


@app.put("/api/services/{service_id}")
async def update_service(
    service_id: int,
    data: ServiceCreate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    from decimal import Decimal

    repo = ServiceRepository(db)
    svc = await repo.get_by_id(service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    svc.title = data.title
    svc.description = data.description
    svc.duration_minutes = data.duration_minutes
    svc.price = Decimal(str(data.price))
    await repo.save(svc)
    return {"ok": True}


@app.delete("/api/services/{service_id}")
async def delete_service(
    service_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = ServiceRepository(db)
    svc = await repo.get_by_id(service_id)
    if svc:
        await repo.delete(svc)
    return {"ok": True}


@app.post("/api/services/{service_id}/toggle")
async def toggle_service(
    service_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = ServiceRepository(db)
    svc = await repo.get_by_id(service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    svc.is_active = not svc.is_active
    await repo.save(svc)
    return {"is_active": svc.is_active}


# ── Settings ──────────────────────────────────────────────────────────────────

@app.get("/api/settings")
async def get_settings(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = SettingsRepository(db)
    working_days_raw = await repo.get_value("working_days")
    return {
        "work_start_hour": int(await repo.get_value("work_start_hour") or 9),
        "work_start_minute": int(await repo.get_value("work_start_minute") or 0),
        "work_end_hour": int(await repo.get_value("work_end_hour") or 18),
        "work_end_minute": int(await repo.get_value("work_end_minute") or 0),
        "working_days": json.loads(working_days_raw) if working_days_raw else [0, 1, 2, 3, 4, 5],
        "slot_step_minutes": int(await repo.get_value("slot_step_minutes") or 30),
    }


class SettingsUpdate(BaseModel):
    work_start_hour: int
    work_start_minute: int
    work_end_hour: int
    work_end_minute: int
    working_days: list[int]
    slot_step_minutes: int


@app.post("/api/settings")
async def update_settings(
    data: SettingsUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = SettingsRepository(db)
    await repo.set_value("work_start_hour", str(data.work_start_hour))
    await repo.set_value("work_start_minute", str(data.work_start_minute))
    await repo.set_value("work_end_hour", str(data.work_end_hour))
    await repo.set_value("work_end_minute", str(data.work_end_minute))
    await repo.set_value("working_days", json.dumps(data.working_days))
    await repo.set_value("slot_step_minutes", str(data.slot_step_minutes))
    return {"ok": True}


# ── Blocked Slots ─────────────────────────────────────────────────────────────

class BlockedSlotCreate(BaseModel):
    start_time: str  # ISO string
    end_time: str
    reason: str | None = None


@app.get("/api/blocked-slots")
async def get_blocked_slots(
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    now = datetime.now(TZ)
    repo = BlockedSlotRepository(db)
    slots = await repo.get_upcoming(now)
    return [
        {
            "id": s.id,
            "start_time": s.start_time.isoformat(),
            "end_time": s.end_time.isoformat(),
            "reason": s.reason,
        }
        for s in slots
    ]


@app.post("/api/blocked-slots")
async def create_blocked_slot(
    data: BlockedSlotCreate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = BlockedSlotRepository(db)
    slot = BlockedSlot(
        start_time=datetime.fromisoformat(data.start_time).replace(tzinfo=TZ),
        end_time=datetime.fromisoformat(data.end_time).replace(tzinfo=TZ),
        reason=data.reason,
    )
    await repo.save(slot)
    return {"id": slot.id, "ok": True}


@app.delete("/api/blocked-slots/{slot_id}")
async def delete_blocked_slot(
    slot_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    repo = BlockedSlotRepository(db)
    slot = await repo.get_by_id(slot_id)
    if slot:
        await repo.delete(slot)
    return {"ok": True}
