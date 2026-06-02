from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.service_repository import ServiceRepository

router = Router()


@router.message(F.text == "💅 Услуги и цены")
async def services_list(message: Message, session: AsyncSession) -> None:
    repo = ServiceRepository(session)
    services = await repo.get_active()

    if not services:
        await message.answer("Список услуг пока пуст. Загляните позже!")
        return

    lines = ["<b>💅 Услуги и цены</b>\n"]
    for svc in services:
        duration_h = svc.duration_minutes // 60
        duration_m = svc.duration_minutes % 60
        duration_str = ""
        if duration_h:
            duration_str += f"{duration_h} ч "
        if duration_m:
            duration_str += f"{duration_m} мин"
        duration_str = duration_str.strip()

        lines.append(
            f"<b>{svc.title}</b> — <b>{svc.price}€</b>\n"
            f"⏱ {duration_str}"
            + (f"\n📝 {svc.description}" if svc.description else "")
            + "\n"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")
