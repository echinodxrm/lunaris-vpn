import logging
import traceback
from aiogram import Router, Bot
from aiogram.types import ErrorEvent

from app.core.config import settings

router = Router()
logger = logging.getLogger(__name__)

@router.errors()
async def global_error_handler(event: ErrorEvent, bot: Bot):
    logger.exception(f"Unhandled exception detected: {event.exception}")

   
    tb_list = traceback.format_exception(
        type(event.exception), 
        event.exception, 
        event.exception.__traceback__
    )
   
    tb_text = "".join(tb_list)[-3500:]

    text = (
        "🚨 <b>CRITICAL SYSTEM ERROR</b>\n\n"
        f"<b>Type:</b> <code>{type(event.exception).__name__}</code>\n"
        f"<b>Message:</b> <i>{event.exception}</i>\n\n"
        "<b>Traceback:</b>\n"
        f"<pre><code class='language-python'>{tb_text}</code></pre>"
    )

    for admin_id in settings.ADMIN_IDS:
        try:
            await bot.send_message(
                chat_id=admin_id, 
                text=text, 
                parse_mode="HTML"
            )
        except Exception as e:

            logger.error(f"Failed to send error alert to admin {admin_id}: {e}")