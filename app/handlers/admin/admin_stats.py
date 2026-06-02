from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards.admin_kb import AdminStatsCallback, admin_stats_keyboard
from app.repositories.booking_repository import BookingRepository
from app.repositories.user_repository import UserRepository
from app.services.stats_service import StatsService

router = Router()
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == "📊 Статистика")
async def admin_stats_menu(message: Message) -> None:
    await message.answer(
        "📊 <b>Статистика</b>\n\nВыберите период:",
        reply_markup=admin_stats_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(AdminStatsCallback.filter())
async def admin_stats_show(
    callback: CallbackQuery,
    callback_data: AdminStatsCallback,
    session: AsyncSession,
) -> None:
    svc = StatsService(
        booking_repo=BookingRepository(session),
        user_repo=UserRepository(session),
    )
    stats = await svc.get_stats(callback_data.period)

    period_labels = {"day": "День", "week": "Неделя", "month": "Месяц"}
    period_label = period_labels.get(callback_data.period, callback_data.period)
    start_str = stats["start"].strftime("%d.%m.%Y")
    end_str = stats["end"].strftime("%d.%m.%Y")

    lines = [
        f"📊 <b>Статистика — {period_label}</b>",
        f"<i>{start_str} — {end_str}</i>\n",
        f"👥 Всего клиентов: <b>{stats['total_users']}</b>",
        f"📅 Записей: <b>{stats['confirmed']}</b>",
        f"❌ Отмен: <b>{stats['cancelled']}</b>",
        f"💶 Выручка: <b>{stats['revenue']:.2f}€</b>",
    ]

    if stats["popular"]:
        lines.append("\n🏆 <b>Популярные услуги:</b>")
        for i, (_, title, count) in enumerate(stats["popular"], 1):
            lines.append(f"{i}. {title} — {count} записей")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=admin_stats_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()
