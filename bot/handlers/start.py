"""/start command handler — welcome message with quick-action keyboard."""

from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

from bot.models.database import upsert_client
from bot.utils.config_loader import get_config

router = Router()


def main_keyboard() -> ReplyKeyboardMarkup:
    """Persistent reply keyboard with main actions."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Записаться"), KeyboardButton(text="💰 Прайс-лист")],
            [KeyboardButton(text="📅 Мои записи"), KeyboardButton(text="❓ FAQ")],
            [KeyboardButton(text="📍 Адрес и контакты")],
        ],
        resize_keyboard=True,
    )


@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext) -> None:
    """Welcome message when user starts the bot. Also resets any stuck FSM state."""
    await state.clear()
    cfg = get_config()
    user = message.from_user
    if user:
        await upsert_client(
            telegram_id=user.id,
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
        )

    text = (
        f"👋 Добро пожаловать в *{cfg.business.name}*!\n\n"
        f"{cfg.business.description}\n\n"
        f"Я — ваш виртуальный администратор. Могу:\n"
        f"• 📋 Записать вас на удобное время\n"
        f"• 💰 Показать цены на услуги\n"
        f"• 📅 Показать ваши записи\n"
        f"• ❓ Ответить на частые вопросы\n\n"
        f"Просто напишите, что вас интересует, или выберите действие ниже 👇"
    )
    await message.answer(text, parse_mode="Markdown", reply_markup=main_keyboard())
