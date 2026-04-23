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
    CallbackQueryHandler
)
from telegram.constants import ParseMode

import requests
from bs4 import BeautifulSoup

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
import urllib.parse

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
    "Try to spend less time outdoors during dry and windy weather.",
    "When you get home, take a shower and change into clean clothes.",
    "Use an air purifier with a HEPA filter.",
    "Take antihistamines as recommended by your doctor.",
    "Rinse your nose with a saline solution.",
    "Wear a mask when outdoors.",
    "Keep windows and doors closed, especially during periods of high pollen concentration.",
    "Avoid walking in parks and forests.",
    "Monitor the pollen forecast and plan your activities accordingly."
]

# Города и их URL
CITY_URLS = {
    "moscow": "https://yandex.ru/pogoda/ru/moscow/allergies?lat=55.755863&lon=37.6177",
    "saint Petersburg": "https://yandex.ru/pogoda/ru/allergies?lat=59.93867493&lon=30.31449318",
    "novosibirsk": "https://yandex.ru/pogoda/ru/allergies?lat=55.03020477&lon=82.92043304",
    "ekaterinburg": "https://yandex.ru/pogoda/ru/allergies?lat=56.83743668&lon=60.59763718",
    "zelenograd": "https://yandex.ru/pogoda/ru/allergies?lat=55.99189377&lon=37.2143898",
}

CITY_NAMES = {
    "moscow": "Moscow",
    "saint Petersburg": "Saint Petersburg",
    "novosibirsk": "Novosibirsk",
    "ekaterinburg": "Ekaterinburg",
    "zelenograd": "Zelenograd",
}

# Состояния для ConversationHandler
CITY = range(1)

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_11_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.102 Safari/537.36'
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /start."""
    user = update.effective_user
    welcome_text = (
        f"Hello, {user.first_name}!\n\n"
        "I am a bot for monitoring pollen levels and providing allergy assistance.\n\n"
        "Available commands:\n"
        "/set_city - Set your city\n"
        "/check_pollen - Check the current pollen level\n"
        "/subscribe - Subscribe to daily notifications\n"
        "/unsubscribe - Unsubscribe from notifications\n"
        "/tip - Get random advice for allergies\n"
        "/medical - Open the medical care menu\n"
        "/help - Show help"
    )
    await update.message.reply_text(welcome_text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help."""
    help_text = (
        "📋 *Available commands:*\n\n"
        "*/start* - Getting started with the bot\n"
        "*/set_city* - Set up a city for pollen monitoring\n"
        "*/check_pollen* - Check the current pollen level\n"
        "*/subscribe* - Subscribe to daily notifications\n"
        "*/unsubscribe* - Unsubscribe from notifications\n"
        "*/tip* - Get random advice for allergies\n"
        "*/medical* - Open the medical assistance menu (hospitals, pharmacies, and emergency services\n"
        "*/help* - Show this message\n\n"
        "*Available cities:*\n"
        "• Moscow\n• Saint Petersburg\n• Novosibirsk\n• Ekaterinburg\n• Zelenograd"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)


async def set_city_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начало установки города."""
    cities_list = "\n".join([f"• {name}" for name in CITY_NAMES.values()])
    await update.message.reply_text(
        f"Please select your city from the list:\n\n{cities_list}\n\n"
        "Just send the name of your city."
    )
    return CITY


async def set_city_end(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Завершение установки города."""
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
            f"✅ The city is set: {CITY_NAMES[selected_city_key]}\n"
            f"You can now use /check_pollen to check the pollen level."
        )
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            "❌ No city found. Please select a city from the list:\n"
            "Moscow, Saint Petersburg, Novosibirsk, Ekaterinburg, Zelenograd"
        )
        return CITY


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена диалога."""
    await update.message.reply_text("Action cancelled.")
    return ConversationHandler.END


def get_pollen_data(city_key: str) -> tuple:
    """Получение данных об уровне пыльцы."""
    if city_key not in CITY_URLS:
        return None, "This city is not in my database yet."

    try:
        response = requests.get(CITY_URLS[city_key], headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        # Поиск уровня пыльцы - нужно адаптировать под конкретную структуру Яндекс.Погоды
        # Это примерный селектор, его нужно проверить и настроить
        pollen_element = soup.find('span', class_='AppAllergyWarning_title__level_clear__V9f_T')
        print(pollen_element)
        if pollen_element:
            pollen_text = pollen_element.text.strip()
            return pollen_text, None
        else:
            return None, "No pollen data was found."

    except requests.exceptions.RequestException as e:
        logger.error(f"Error when receiving data: {e}")
        return None, f"Error when receiving data: {e}"


async def check_pollen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Проверка текущего уровня пыльцы."""
    chat_id = update.effective_chat.id

    if chat_id not in user_city:
        await update.message.reply_text(
            "⚠️ First, set the city using the command /set_city"
        )
        return

    city_key = user_city[chat_id]
    await update.message.reply_text("🔍 I'm checking the pollen levels...")

    pollen, error = get_pollen_data(city_key)

    if error:
        await update.message.reply_text(f"❌ Error: {error}")
        return

    if pollen:
        pollen_lower = pollen.lower()

        if any(word in pollen_lower for word in ['moderate', 'medium', 'high']):
            response_text = (
                f"🌡️ Pollen levels in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
                f"⚠️ *Attention!* Today, the pollen level is high.\n"
                f"Be careful if you are allergic."
            )
            high_pollen_users.add(chat_id)
        else:
            response_text = (
                f"🌡️ Pollen levels in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
                f"✅ Pollen levels are low or absent."
            )
            high_pollen_users.discard(chat_id)

        await update.message.reply_text(response_text, parse_mode=ParseMode.MARKDOWN)
    else:
        await update.message.reply_text("❌ Pollen levels could not be determined.")


async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Подписка на ежедневные уведомления."""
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
        "I will send you information about the pollen level every day at 8:00 a.m."
    )


async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отписка от уведомлений."""
    chat_id = update.effective_chat.id

    # Удаляем все задания для этого пользователя
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    for job in current_jobs:
        job.schedule_removal()

    await update.message.reply_text("✅ You have unsubscribed from notifications.")


async def daily_pollen_check(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ежедневная проверка уровня пыльцы."""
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
            f"⚠️ *Attention!* The pollen level in {CITY_NAMES[city_key]}: *{pollen}*\n\n"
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
    """Отправка случайного совета при аллергии."""
    tip = random.choice(allergy_tips)
    await update.message.reply_text(f"💡 *Advice for allergies:*\n\n{tip}", parse_mode=ParseMode.MARKDOWN)

async def show_medical_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показать меню с кнопками для поиска ближайших больниц и аптек."""
    # Создаем клавиатуру с кнопками
    keyboard = [
        [KeyboardButton("🏥Nearest hospitals", request_location=True) ],
        [KeyboardButton("💊Nearest pharmacies", request_location=True) ],
        [KeyboardButton("🚑Urgent ambulance call") ],
        [KeyboardButton("❌Close the menu") ]
    ]

    reply_markup = ReplyKeyboardMarkup(
        keyboard, resize_keyboard=True, one_time_keyboard=False
    )
    await update.message.reply_text (
        "🗺️*Medical Care Menu*\n\п"
        "Select the desired option:\n"
        "•Click *'Nearest hospitals'* to search for hospitals near you \n"
        "•Click *'Nearest pharmacies'* to search for pharmacies near you \n"
        "•Press *'Emergency call an ambulance'* for emergency assistance \n\n"
        "To search for hospitals and pharmacies, you must allow geolocation.",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=reply_markup
    )

async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка полученной геолокации."""
    location = update.message.location
    chat_id = update.effective_chat.id

    # Определяем, что ищем (больницы или аптеки)
    user_message = update.message.text if update.message.text else ""

    if "hospitals" in user_message.lower():
        place_type = "hospital"
        place_name = "hospitals"
    elif "pharmacies" in user_message.lower():
        place_type = "pharmacy"
        place_name = "pharmacies"
    else:
        await update.message.reply_text ("Please select an option from the menu.")
        return

    # Создаем ссылку на Яндекс. Карты с координатами
    lat, lon = location.latitude, location.longitude

    # Для Яндекс.Карт
    yandex_maps_url = f"https://yandex.ru/maps/?ll={lon},{lat} &mode=search&text={place_type}&sll={lon},{lat}&sspn=0.1,0.1&z=16"

    # Для Google Карт
    google_maps_url = f"https://www.google.com/maps/search/{place_type}/@{lat},{lon},15z"

    # Создаем инлайн-кнопки с картами
    keyboard = [
        [
            InlineKeyboardButton("Яндекс.Карты", url=yandex_maps_url),
            InlineKeyboardButton("Google Карты", url=google_maps_url)
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update. message.reply_text (
        f"📍*Nearest  {place_name}*\n\n"
        f"Click on the button below to open the map with nearby {place_name}:\n\n"
        f"• *Яндекс.Карты* - search near you \n"
        f"• *Google Карты* - search near you",
         parse_mode=ParseMode.MARKDOWN,
         reply_markup=reply_markup
    )

async def emergency_call(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка срочного вызова скорой помощи."""

    keyboard = [
        [
            InlineKeyboardButton("🚑 112 (The Ministry Of Emergency Situations)", url="tel:112"),
            InlineKeyboardButton("🚑 103 (ambulance)", url="tel:103")
        ],
        [
            InlineKeyboardButton("📍 Show on the map", callback_data = "show_hospitals")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "🚨 *URGENT AMBULANCE CALL*\n\n"
        "⚠️ If you need emergency medical care:\n\n"
        "• Press *112* to call the Ministry of Emergency Situations (works throughout the Russian Federation)\n"
        "• Press *103* to call an ambulance\n\n"
        "📱*Important:*\n"
        "• Clearly state your address\n"
        "• Describe what happened\n"
        "• Please provide your name\n"
        "• Do not hang up until the dispatcher responds \n\n"
        "Or click the button below to find the nearest hospital on the map.",
        parse_mode = ParseMode.MARKDOWN,
        reply_markup = reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка нажатий на инлайн-кнопки."""
    query = update.callback_query
    await query.answer()

    if query.data == "show_hospitals":
        await query.edit_message_text(
            "To find the nearest hospitals:\n\n"
            "1. Click on the 'Help menu' button at the bottom\n"
            "2. Select '🏥Nearest hospitals'/n"
            "3. Send your geolocation"
        )
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик ошибок."""
    logger.error(f"Error: {context.error}", exc_info=context.error)

    if update and update.effective_chat:
        await update.effective_chat.send_message(
            "❌ An error has occurred. Please try again later."
        )


def main() -> None:
    """Запуск бота."""
    # Прокси для обхода блокировки
    PROXY ="socks5://v4Qaz7SJ:Dzi9N2Tw@136.234.232.30:64183"
    # Создание Application
    application = Application.builder().token(TOKEN).proxy(PROXY).get_updates_proxy(PROXY).build()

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
    application.add_handler(CommandHandler("medical", show_medical_menu))

    # Новые обработчики для медицинского функционала
    application.add_handler(MessageHandler(filters.LOCATION, handle_location))
    application.add_handler(MessageHandler(filters.Text("🏥Nearest hospitals"),show_medical_menu))
    application.add_handler(MessageHandler(filters.Text("💊Nearest pharmacies"),show_medical_menu))
    application.add_handler(MessageHandler(filters.Text("🚑Urgent ambulance call"),emergency_call))
    application.add_handler(MessageHandler(filters.Text("❌Close the menu"),
                                           lambda u, c: u.message.reply_text ("The menu is closed.", reply_markup = ReplyKeyboardMarkup.remove_keyboard())))
    application.add_handler(CallbackQueryHandler(button_callback))

    # Регистрация обработчика ошибок
    application.add_error_handler(error_handler)

    # Запуск бота
    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
