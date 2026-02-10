import logging
import random
from typing import Dict, Set
from datetime import time
import pytz

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.constants import ParseMode

import requests
from bs4 import BeautifulSoup

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
TOKEN = '8408633386:AAEuc3IDnq3uRnuIrcT9JpigPR2NEwHifko'
MOSCOW_TIMEZONE = pytz.timezone('Europe/Moscow')

# Хранилища данных
user_city: Dict[int, str] = {}
high_pollen_users: Set[int] = set()

# Советы при аллергии
allergy_tips = [
    "Try to spend less time outdoors in dry and windy weather.",
    "Upon arriving home, take a shower and change into clean clothes.",
    "Use an air purifier with a HEPA filter.",
    "Take antihistamines as recommended by a doctor.",
    "Rinse your nose with saline solution.",
    "Wear a mask outdoors.",
    "Keep windows and doors closed, especially during periods of high pollen concentration.",
    "Avoid walking in parks and forests.",
    "Monitor the pollen forecast and plan your activities accordingly."
]

# Города и их URL
CITY_URLS = {
    "Moscow": "https://yandex.ru/pogoda/ru/moscow/allergies?lat=55.755863&lon=37.6177",
    "St. Petersburg": "https://yandex.ru/pogoda/ru/allergies?lat=59.93867493&lon=30.31449318",
    "Novosibirsk": "https://yandex.ru/pogoda/ru/allergies?lat=55.03020477&lon=82.92043304",
    "Ekaterinburg": "https://yandex.ru/pogoda/ru/allergies?lat=56.83743668&lon=60.59763718",
    "Zelenograd": "https://yandex.ru/pogoda/ru/allergies?lat=55.99189377&lon=37.2143898",
}

CITY_NAMES = {
    "Moscow": "Moscow",
    "St. Petersburg": "St. Petersburg",
    "Novosibirsk": "Novosibirsk",
    "Ekaterinburg": "Ekaterinburg",
    "Zelenograd": "Zelenograd",
}

# Состояния для ConversationHandler
CITY = range(1)

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_11_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.102 Safari/537.36'
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The handler of the command /start."""
    user = update.effective_user
    welcome_text = (
        f"Hi, {user.first_name}!\n\n"
        "I am a bot for monitoring pollen levels and allergy assistance.\n\n"
        "Available commands:\n"
        "/set_city - Set your city\n\n"
        "/check_pollen - Check the current pollen level\n"
        "/subscribe - Subscribe to daily notifications\n"
        "/unsubscribe - Unsubscribe from notifications\n"
        "/tip - Get a random allergy tip\n"
        "/help - Show help"
    )
    await update.message.reply_text(welcome_text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The handler of the command /help."""
    help_text = (
        "📋 *Available commands:*\n\n"
        "*/start* - Start working with the bot\n"
        "/set_city - Set a city for pollen monitoring\n"
        "/check_pollen - Check the current pollen level\n"
        "/subscribe - Subscribe to daily notifications\n"
        "/unsubscribe - Unsubscribe from notifications\n"
        "/tip - Get a random allergy tip\n"
        "/help - Show this message\n\n"
        "*Available cities:*\n"
        "• Moscow\n• St.Petersburg\n• Novosibirsk\n• Yekaterinburg\n• Zelenograd"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def set_city_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """The beginning of the city installation."""
    cities_list = "\n".join([f"• {name}" for name in CITY_NAMES.values()])
    await update.message.reply_text(
        f"Please choose your city from the list:\n\n{cities_list}\n\n"
        "Simply send the name of the city."
    )
    return CITY


async def set_city_end(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Completing the installation of the city."""
    user_input = update.message.text.strip().lower()
    chat_id = update.effective_chat.id

    # Поиск города по русскому названию
    selected_city_key = None
    for key, russian_name in CITY_NAMES.items():
        if user_input in [key, russian_name.lower()]:
            selected_city_key = key
            break

    if selected_city_key:
        user_city[chat_id] = selected_city_key
        await update.message.reply_text(
            f" City set: {CITY_NAMES[selected_city_key]}\n"
            f"Now you can use /check_pollen to check the pollen level."
        )
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            "❌ City not found. Please choose a city from the list:\n"
            "Moscow, Saint Petersburg, Novosibirsk, Yekaterinburg, Zelenograd"
        )
        return CITY


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Canceling the dialog."""
    await update.message.reply_text("Action canceled.")
    return ConversationHandler.END


def get_pollen_data(city_key: str) -> tuple:
    """Getting pollen level data."""
    if city_key not in CITY_URLS:
        return None, "this city is not in my database yet."

    try:
        response = requests.get(CITY_URLS[city_key], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        pollen_element = soup.find('span', class_='AppAllergyWarning_title__level_clear__V9f_T')
        print(pollen_element)
        if pollen_element:
            pollen_text = pollen_element.text.strip()
            return pollen_text, None
        else:
            return None, "Failed to find pollen level data."

    except requests.exceptions.RequestException as e:
        logger.error(f"Error when receiving data: {e}")
        return None, f"Error while receiving data: {e}"


async def check_pollen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Checking the current pollen level."""
    chat_id = update.effective_chat.id

    if chat_id not in user_city:
        await update.message.reply_text(
            "⚠️ First, set a city using the /set_city command"
        )
        return

    city_key = user_city[chat_id]
    await update.message.reply_text("🔍 I'm checking the pollen levels....")

    pollen, error = get_pollen_data(city_key)

    if error:
        await update.message.reply_text(f"❌ Error: {error}")
        return

    if pollen:
        pollen_lower = pollen.lower()

        if any(word in pollen_lower for word in ['moderate', 'medium', 'high']):
            response_text = (
                f"🌡️ Pollen level in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
                f"⚠️ Attention! High pollen levels today.\n"
                f"Be careful if you suffer from allergies."
            )
            high_pollen_users.add(chat_id)
        else:
            response_text = (
                f"🌡️ Pollen level in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
                f"✅ Pollen level is low or absent."
            )
            high_pollen_users.discard(chat_id)

        await update.message.reply_text(response_text, parse_mode=ParseMode.MARKDOWN)
    else:
        await update.message.reply_text("❌ Pollen levels could not be determined.")


async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Subscribe from notifications."""
    chat_id = update.effective_chat.id

    if chat_id not in user_city:
        await update.message.reply_text(
            "⚠️ First, set the city using the command /set_city"
        )
        return

    # Устанавливаем задание для ежедневной проверки
    context.job_queue.run_daily(
        daily_pollen_check,
        time=time(hour=8, minute=0, tzinfo=MOSCOW_TIMEZONE),
        days=(0, 1, 2, 3, 4, 5, 6),
        chat_id=chat_id,
        name=str(chat_id)
    )

    await update.message.reply_text(
        "✅ You have subscribed to the daily notifications!\n"
        "Every day at 8:00 a.m., I will send you information about the pollen level."
    )


async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Unsubscribe from notifications."""
    chat_id = update.effective_chat.id

    # Удаляем все задания для этого пользователя
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    for job in current_jobs:
        job.schedule_removal()

    await update.message.reply_text("✅ You have unsubscribed from notifications.")


async def daily_pollen_check(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Daily pollen level check."""
    job = context.job
    chat_id = job.chat_id

    if chat_id not in user_city:
        return

    city_key = user_city[chat_id]
    pollen, error = get_pollen_data(city_key)
    print(pollen, error)
    if error or not pollen:
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"❌ Failed to retrieve pollen level data for {CITY_NAMES[city_key]}"
        )
        return

    pollen_lower = pollen.lower()

    if any(word in pollen_lower for word in ['moderate', 'medium', 'high']):
        tip = random.choice(allergy_tips)
        message = (
            f"⚠️ *Attention!* The pollen level in the {CITY_NAMES[city_key]}: *{pollen}*\n\n"
            f"💡 *Advice of the day:* {tip}"
        )
        high_pollen_users.add(chat_id)
    else:
        message = (
            f"✅ Pollen levels in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
            f"Today is a favorable day for allergy sufferers."
        )
        high_pollen_users.discard(chat_id)

    await context.bot.send_message(
        chat_id=chat_id,
        text=message,
        parse_mode=ParseMode.MARKDOWN
    )


async def send_tip(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sending Random advice for Allergies."""
    tip = random.choice(allergy_tips)
    await update.message.reply_text(f"💡 *Advice for allergies:*\n\n{tip}", parse_mode=ParseMode.MARKDOWN)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Error Handler."""
    logger.error(f"Error: {context.error}", exc_info=context.error)

    if update and update.effective_chat:
        await update.effective_chat.send_message(
            "❌ An error has occurred. Please try again later."
        )


def main() -> None:
    """Launching the bot."""
    # Создание Application
    application = Application.builder().token(TOKEN).build()

    # Создание ConversationHandler для установки города
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('set_city', set_city_start)],
        states={
            CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_city_end)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    # Регистрация обработчиков команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler("check_pollen", check_pollen))
    application.add_handler(CommandHandler("subscribe", subscribe))
    application.add_handler(CommandHandler("unsubscribe", unsubscribe))
    application.add_handler(CommandHandler("tip", send_tip))

    # Регистрация обработчика ошибок
    application.add_error_handler(error_handler)

    # Запуск бота
    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
