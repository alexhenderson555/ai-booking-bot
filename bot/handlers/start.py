"""/start command handler — welcome message with quick-action keyboard."""

from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

from bot.models.database import upsert_client
from bot.utils.config_loader import get_config
from bot.utils.welcome import telegram_welcome_markdown

router = Router()


def main_keyboard() -> ReplyKeyboardMarkup:
    """Persistent reply keyboard with main actions."""
    from bot.keyboards.menu import main_menu_rows

    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t) for t in row] for row in main_menu_rows()],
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
            channel="telegram",
            channel_peer_id=str(user.id),
        )

    text = telegram_welcome_markdown(cfg)
    await message.answer(text, parse_mode="Markdown", reply_markup=main_keyboard())
