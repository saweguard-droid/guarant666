from datetime import datetime, timedelta
from typing import Dict, Optional
import random
import string
import asyncio
import os, json

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import (
    ReplyKeyboardRemove,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram.fsm.storage.memory import MemoryStorage

# Конфигурация бота
BOT_TOKEN = "8385151699:AAEvogrfMj4xhGImbk9YldCcblU2DOInIIc"
ADMIN_ID = 1727085485

# Адреса кошельков по умолчанию
DEFAULT_USDT_ADDRESS = "TPwG2zj5FGCbfuxxoJ6yRXqZwjjwUsEWTD"
DEFAULT_TON_ADDRESS = "UQBJyUqcUBrZzpooNbOSat34lfNgj6_lxwVKJVVV7yuIS73g"

# Хранение данных о сделках
active_deals: Dict[str, Dict] = {}  # {deal_code: deal_info}
user_deals: Dict[int, str] = {}  # {user_id: deal_code}

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Хранилище состояния сообщений пользователя
user_data = {}

# Хранение языковых настроек
user_languages = {}  # {user_id: language_code}

def get_user_language(user_id: int) -> str:
    """Получить язык пользователя (по умолчанию 'ru')"""
    return user_languages.get(user_id, 'ru')

def set_user_language(user_id: int, language: str):
    """Установить язык пользователя"""
    user_languages[user_id] = language

# === Клавиатуры ===
def get_wallet_menu(user_id: int):
    """Клавиатура управления кошельками"""
    lang = get_user_language(user_id)
    if lang == 'en':
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💳 Bank Card", callback_data="add_card")],
            [InlineKeyboardButton(text="₿ Cryptocurrency", callback_data="add_crypto")],
            [InlineKeyboardButton(text="👛 TON Wallet", callback_data="add_ton_wallet")],
            [InlineKeyboardButton(text="📋 My Wallets", callback_data="view_wallets")],
            [InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_to_menu")],
        ])
    else:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💳 Банковская карта", callback_data="add_card")],
            [InlineKeyboardButton(text="₿ Криптовалюта", callback_data="add_crypto")],
            [InlineKeyboardButton(text="👛 TON кошелек", callback_data="add_ton_wallet")],
            [InlineKeyboardButton(text="📋 Мои кошельки", callback_data="view_wallets")],
            [InlineKeyboardButton(text="🔙 Вернуться в меню", callback_data="back_to_menu")],
        ])

def get_crypto_menu(user_id: int):
    """Клавиатура выбора криптовалюты"""
    lang = get_user_language(user_id)
    back_text = "🔙 Back" if lang == 'en' else "🔙 Назад"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="₿ Bitcoin (BTC)", callback_data="crypto_btc")],
        [InlineKeyboardButton(text="Ξ Ethereum (ETH)", callback_data="crypto_eth")],
        [InlineKeyboardButton(text="💎 TON", callback_data="crypto_ton")],
        [InlineKeyboardButton(text="🪙 USDT", callback_data="crypto_usdt")],
        [InlineKeyboardButton(text=back_text, callback_data="my_wallet")],
    ])

def get_back_button(user_id: int):
    """Кнопка возврата в меню"""
    lang = get_user_language(user_id)
    back_text = "🔙 Back to Menu" if lang == 'en' else "🔙 Вернуться в меню"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=back_text, callback_data="back_to_menu")],
    ])

def get_main_menu_keyboard(user_id: int):
    """Главное меню"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    if lang == 'en':
        builder.row(
            InlineKeyboardButton(text="💰 My Wallet", callback_data="my_wallet"),
            InlineKeyboardButton(text="📦 Create Deal", callback_data="show_roles"),
        )
        builder.row(
            InlineKeyboardButton(text="📁 My Deals", callback_data="my_deals"),
            InlineKeyboardButton(text="⚙️ Settings", callback_data="settings")
        )
    else:
        builder.row(
            InlineKeyboardButton(text="💰 Мой кошелёк", callback_data="my_wallet"),
            InlineKeyboardButton(text="📦 Создать сделку", callback_data="show_roles"),
        )
        builder.row(
            InlineKeyboardButton(text="📁 Мои сделки", callback_data="my_deals"),
            InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings")
        )
    
    return builder.as_markup()

def get_settings_keyboard(user_id: int):
    """Клавиатура настроек"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    if lang == 'en':
        builder.row(
            InlineKeyboardButton(text="👥 Referrals", callback_data="referrals"),
            InlineKeyboardButton(text="🌐 Switch Language", callback_data="switch_language")
        )
        builder.row(InlineKeyboardButton(text="🔙 Back to Menu", callback_data="back_to_menu"))
    else:
        builder.row(
            InlineKeyboardButton(text="👥 Рефералы", callback_data="referrals"),
            InlineKeyboardButton(text="🌐 Сменить язык", callback_data="switch_language")
        )
        builder.row(InlineKeyboardButton(text="🔙 Вернуться в меню", callback_data="back_to_menu"))
    
    return builder.as_markup()

def get_language_selection_keyboard():
    """Клавиатура выбора языка как на фото"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"),
            InlineKeyboardButton(text="🇺🇸 English", callback_data="lang_en")
        ]
    ])

def get_deal_roles_keyboard(user_id: int):
    """Клавиатура выбора роли в сделке"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    if lang == 'en':
        builder.add(
            InlineKeyboardButton(text="I'm a buyer", callback_data="create_deal"),
            InlineKeyboardButton(text="I'm a seller", callback_data="enter_code"),
        )
    else:
        builder.add(
            InlineKeyboardButton(text="Я покупатель", callback_data="create_deal"),
            InlineKeyboardButton(text="Я продавец", callback_data="enter_code"),
        )
    builder.adjust(1)
    return builder.as_markup()

def get_currency_keyboard():
    """Клавиатура выбора валюты"""
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(text="USDT", callback_data="usdt"),
        InlineKeyboardButton(text="TON", callback_data="ton"),
    )
    builder.adjust(2)
    return builder.as_markup()

async def get_deal_keyboard(deal_code: str, user_id: int):
    """Клавиатура для участников сделки"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    exit_text = "❌ Exit deal" if lang == 'en' else "❌ Выйти из сделки"
    builder.add(InlineKeyboardButton(text=exit_text, callback_data=f"exit_deal:{deal_code}"))
    builder.adjust(1)
    return builder.as_markup()

async def get_exit_confirmation_keyboard(deal_code: str, user_id: int):
    """Клавиатура подтверждения выхода из сделки"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    if lang == 'en':
        builder.add(
            InlineKeyboardButton(text="✅ Yes, exit", callback_data=f"confirm_exit:{deal_code}"),
            InlineKeyboardButton(text="❌ No, stay", callback_data=f"cancel_exit:{deal_code}"),
        )
    else:
        builder.add(
            InlineKeyboardButton(text="✅ Да, выйти", callback_data=f"confirm_exit:{deal_code}"),
            InlineKeyboardButton(text="❌ Нет, остаться", callback_data=f"cancel_exit:{deal_code}"),
        )
    builder.adjust(2)
    return builder.as_markup()

async def get_payment_keyboard(deal_code: str, user_id: int):
    """Клавиатура для оплаты сделки"""
    lang = get_user_language(user_id)
    builder = InlineKeyboardBuilder()
    
    if lang == 'en':
        builder.add(
            InlineKeyboardButton(text="✅ Paid", callback_data=f"deal_paid:{deal_code}"),
            InlineKeyboardButton(text="❌ Cancel deal", callback_data=f"exit_deal:{deal_code}"),
        )
    else:
        builder.add(
            InlineKeyboardButton(text="✅ Оплатил", callback_data=f"deal_paid:{deal_code}"),
            InlineKeyboardButton(text="❌ Отменить сделку", callback_data=f"exit_deal:{deal_code}"),
        )
    builder.adjust(2)
    return builder.as_markup()

# Создание папки для пользователей
os.makedirs("users", exist_ok=True)

# === Вспомогательная функция ===
async def send_or_edit_message(user_id: int, text: str, reply_markup=None, parse_mode="HTML"):
    """Безопасная отправка или обновление сообщения."""
    try:
        await bot.send_message(user_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    except Exception as e:
        print(f"Ошибка при отправке сообщения: {e}")
        await bot.send_message(user_id, text, parse_mode=parse_mode)

async def send_welcome_message(user_id: int):
    """Отправка приветственного сообщения с видео и текстом"""
    lang = get_user_language(user_id)
    
    if lang == 'en':
        caption_text = (
            "👋 Welcome!\n\n"
            "💼 Reliable service for secure deals!\n"
            "✨ Automated, fast and hassle-free!\n\n"
            "🔹 Service fee: only 3%\n"
            "🔹 Support 24/7: @msk_deputat\n"
            "🔹 User reviews: @reviews_zaspa\n\n"
            "💌 Your deals are now protected! 🛡"
        )
    else:
        caption_text = (
            "👋 Добро пожаловать!\n\n"
            "💼 Надёжный сервис для безопасных сделок!\n"
            "✨ Автоматизировано, быстро и без лишних хлопот!\n\n"
            "🔹 Комиссия за услугу: всего 3%\n"
            "🔹 Поддержка 24/7: @msk_deputat\n"
            "🔹 Отзывы пользователей: @reviews_zaspa\n\n"
            "💌 Теперь ваши сделки под защитой! 🛡"
        )

    # Пробуем отправить видео с текстом
    video_path = "welcome.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=caption_text,
                reply_markup=get_main_menu_keyboard(user_id)
            )
            print(f"✅ Видео отправлено для {user_id}")
            return True
        except Exception as e:
            print(f"❌ Ошибка при отправке видео: {e}")
    
    # Если видео не отправилось, отправляем текстовое сообщение
    await bot.send_message(
        chat_id=user_id,
        text=caption_text,
        reply_markup=get_main_menu_keyboard(user_id)
    )
    return False

# ==================== ОБРАБОТЧИК КОМАНДЫ START ====================

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Упрощенная и надежная версия команды start"""
    try:
        await state.clear()
        
        user_id = message.from_user.id
        await send_welcome_message(user_id)
        
        print(f"✅ Команда /start успешно выполнена для {user_id}")
        
    except Exception as e:
        print(f"❌ Ошибка в команде start: {e}")
        await message.answer(
            "👋 Bot started! Use the buttons below:" if get_user_language(message.from_user.id) == 'en' else "👋 Бот запущен! Используйте кнопки ниже:",
            reply_markup=get_main_menu_keyboard(message.from_user.id)
        )

@dp.message(Command("check"))
async def cmd_check(message: types.Message, state: FSMContext):
    """Проверка работы бота"""
    user_id = message.from_user.id
    
    # Проверяем ВСЕ возможные состояния
    current_state = await state.get_state()
    state_data = await state.get_data()
    
    debug_info = f"""
🔍 ДИАГНОСТИКА:
User ID: {user_id}
Current FSM state: {current_state}
FSM data: {state_data}
In user_data: {user_id in user_data}
User language: {get_user_language(user_id)}
Active deals count: {len(active_deals)}
User deals: {user_deals.get(user_id)}
    """
    
    await message.answer(f"<code>{debug_info}</code>", parse_mode="HTML")

@dp.message(Command("ping"))
async def cmd_ping(message: types.Message):
    await message.answer("🏓 pong!")

@dp.message(Command("test"))
async def cmd_test(message: types.Message):
    await message.answer("✅ Test message works!" if get_user_language(message.from_user.id) == 'en' else "✅ Тестовое сообщение работает!")

# ==================== ОБРАБОТЧИКИ КОШЕЛЬКОВ ====================
@dp.callback_query(F.data == "my_wallet")
async def my_wallet_menu(callback: types.CallbackQuery):
    """Открывает меню управления кошельками с видео"""
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        caption = "💼 <b>Wallet Management</b>\n\nChoose the type of wallet you want to add or view:"
    else:
        caption = "💼 <b>Управление кошельками</b>\n\nВыберите тип кошелька, который хотите добавить или просмотреть:"
    
    # Пробуем отправить видео с текстом
    video_path = "wallet_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=caption,
                reply_markup=get_wallet_menu(user_id),
                parse_mode="HTML"
            )
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео кошелька: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await callback.message.answer(
        caption,
        reply_markup=get_wallet_menu(user_id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "add_card")
async def add_card(callback: types.CallbackQuery):
    await callback.answer()
    user_data[callback.from_user.id] = {"step": "card"}
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = (
            "💳 <b>Add Bank Card</b>\n\n"
            "Send your bank card number in format:\n"
            "<code>1234 5678 9012 3456</code>\n\n"
            "⚠️ <i>Your data is stored locally and used only for deals</i>"
        )
    else:
        text = (
            "💳 <b>Добавление банковской карты</b>\n\n"
            "Отправьте номер вашей банковской карты в формате:\n"
            "<code>1234 5678 9012 3456</code>\n\n"
            "⚠️ <i>Ваши данные сохраняются локально и используются только для сделок</i>"
        )
    
    await callback.message.answer(
        text,
        reply_markup=get_back_button(user_id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "add_crypto")
async def add_crypto(callback: types.CallbackQuery):
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "₿ <b>Choose Cryptocurrency</b>\n\nChoose the type of cryptocurrency you want to add:"
    else:
        text = "₿ <b>Выберите криптовалюту</b>\n\nВыберите тип криптовалюты, которую хотите добавить:"
    
    await callback.message.answer(
        text,
        reply_markup=get_crypto_menu(user_id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "add_ton_wallet")
async def add_ton_wallet(callback: types.CallbackQuery):
    await callback.answer()
    user_data[callback.from_user.id] = {"step": "ton_wallet"}
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "👛 <b>Add TON Wallet</b>\n\nSend your TON wallet address:"
    else:
        text = "👛 <b>Добавление TON кошелька</b>\n\nОтправьте адрес вашего TON кошелька:"
    
    await callback.message.answer(
        text,
        reply_markup=get_back_button(user_id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("crypto_"))
async def handle_crypto_selection(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    crypto_type = callback.data.replace("crypto_", "")
    crypto_names = {"btc": "Bitcoin (BTC)", "eth": "Ethereum (ETH)", "ton": "TON", "usdt": "USDT"}
    
    lang = get_user_language(user_id)
    
    user_data[user_id] = {"step": "crypto_wallet", "crypto_type": crypto_type}
    await callback.answer()
    
    if lang == 'en':
        text = f"₿ <b>Add {crypto_names.get(crypto_type, crypto_type.upper())} Wallet</b>\n\nSend your {crypto_names.get(crypto_type, crypto_type.upper())} wallet address:"
    else:
        text = f"₿ <b>Добавление {crypto_names.get(crypto_type, crypto_type.upper())} кошелька</b>\n\nОтправьте адрес вашего {crypto_names.get(crypto_type, crypto_type.upper())} кошелька:"
    
    await callback.message.answer(
        text,
        reply_markup=get_back_button(user_id),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "view_wallets")
async def view_wallets(callback: types.CallbackQuery):
    """Показать все кошельки пользователя"""
    user_id = callback.from_user.id
    user_file = f"users/{user_id}.json"
    lang = get_user_language(user_id)

    if not os.path.exists(user_file):
        no_wallets_text = "📋 You don't have any wallets yet." if lang == 'en' else "📋 У вас пока нет добавленных кошельков."
        await callback.message.answer(no_wallets_text, reply_markup=get_wallet_menu(user_id))
        return

    with open(user_file, "r", encoding="utf-8") as f:
        info = json.load(f)
    wallets = info.get("wallets", {})

    if not wallets:
        no_wallets_text = "📋 You don't have any wallets yet." if lang == 'en' else "📋 У вас пока нет добавленных кошельков."
        await callback.message.answer(no_wallets_text, reply_markup=get_wallet_menu(user_id))
        return

    if lang == 'en':
        text = "📋 <b>Your wallets:</b>\n\n"
    else:
        text = "📋 <b>Ваши кошельки:</b>\n\n"
        
    for wtype, wdata in wallets.items():
        if wtype == "card":
            text += f"💳 Card: <code>{wdata['number'][:4]} **** **** {wdata['number'][-4:]}</code>\n"
        elif wtype == "ton":
            text += f"👛 TON: <code>{wdata['address'][:10]}...{wdata['address'][-10:]}</code>\n"
        elif wtype.startswith("crypto_"):
            cname = wtype.replace('crypto_', '').upper()
            text += f"₿ {cname}: <code>{wdata['address'][:10]}...{wdata['address'][-10:]}</code>\n"

    await callback.message.answer(text, reply_markup=get_wallet_menu(user_id), parse_mode="HTML")

# ==================== СИСТЕМА СДЕЛОК ====================

class Form(StatesGroup):
    selecting_action = State()
    creating_deal = State()
    entering_description = State()  # ← НОВОЕ СОСТОЯНИЕ ДЛЯ ОПИСАНИЯ
    choosing_currency = State()
    entering_amount = State()
    entering_code = State()
    deal_in_progress = State()
    completing_deal = State()
    entering_wallet = State()
    confirming_exit = State()

def generate_deal_code() -> str:
    """Генерация 20-значного кода сделки"""
    characters = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(random.choice(characters) for _ in range(20))

@dp.callback_query(F.data == "show_roles")
async def show_roles(callback: types.CallbackQuery):
    """Показывает выбор типа сделки с видео"""
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    text = "❔ Choose deal type!" if lang == 'en' else "❔ Выберите тип сделки!"
    
    # Пробуем отправить видео с текстом
    video_path = "deal_type_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=text,
                reply_markup=get_deal_roles_keyboard(user_id)
            )
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео типа сделки: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await callback.message.answer(
        text,
        reply_markup=get_deal_roles_keyboard(user_id)
    )

@dp.callback_query(F.data == "my_deals")
async def show_my_deals(callback: types.CallbackQuery):
    """Показывает список сделок пользователя"""
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    text = "📁 You don't have any active deals yet." if lang == 'en' else "📁 У вас ещё нет активных сделок."
    await callback.message.answer(text)

@dp.callback_query(F.data == "settings")
async def show_settings(callback: types.CallbackQuery):
    """Меню настроек с видео"""
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    caption = "⚙️ Settings" if lang == 'en' else "⚙️ Настройки"
    
    # Пробуем отправить видео с текстом
    video_path = "welcome.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=caption,
                reply_markup=get_settings_keyboard(user_id)
            )
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео настроек: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await callback.message.answer(
        caption,
        reply_markup=get_settings_keyboard(user_id)
    )

# ==================== ОБНОВЛЕННАЯ СИСТЕМА ВЫБОРА ЯЗЫКА ====================

@dp.callback_query(F.data == "switch_language")
async def switch_language(callback: types.CallbackQuery):
    """Показывает панель выбора языка с видео"""
    await callback.answer()
    
    user_id = callback.from_user.id
    current_lang = get_user_language(user_id)
    
    # Текст как на фото
    if current_lang == 'en':
        caption_text = (
            "Выберите\n\n"
            "→ Выберите язык бота прежде чем начать пользоваться.  \n"
            "→ Choose the bot's language before you start using it."
        )
    else:
        caption_text = (
            "Выберите\n\n"
            "→ Выберите язык бота прежде чем начать пользоваться.  \n"
            "→ Choose the bot's language before you start using it."
        )
    
    # Пробуем отправить видео с текстом
    video_path = "select_language_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=caption_text,
                reply_markup=get_language_selection_keyboard(),
                parse_mode="Markdown"
            )
            # Удаляем предыдущее сообщение чтобы не было нагромождения
            try:
                await callback.message.delete()
            except:
                pass
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео выбора языка: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    try:
        await callback.message.edit_text(
            caption_text,
            reply_markup=get_language_selection_keyboard(),
            parse_mode="Markdown"
        )
    except Exception:
        await callback.message.answer(
            caption_text,
            reply_markup=get_language_selection_keyboard(),
            parse_mode="Markdown"
        )

@dp.callback_query(F.data.startswith("lang_"))
async def set_language(callback: types.CallbackQuery, state: FSMContext):
    """Установка выбранного языка с полной очисткой состояния"""
    user_id = callback.from_user.id
    language = callback.data.split("_")[1]

    # ПОЛНАЯ очистка состояния
    await state.clear()
    
    # Устанавливаем язык
    set_user_language(user_id, language)

    lang = get_user_language(user_id)
    
    # Удаляем сообщение с выбором языка
    try:
        await callback.message.delete()
    except Exception:
        pass

    # Отправляем полноценное приветственное сообщение
    await send_welcome_message(user_id)
    await callback.answer()

@dp.callback_query(F.data == "referrals")
async def show_referrals(callback: types.CallbackQuery):
    """Показывает информацию о рефералах"""
    await callback.answer()
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    text = "👥 You don't have any active referrals." if lang == 'en' else "👥 У вас нет активных рефералов."
    await callback.message.answer(text)

@dp.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext):
    """Возврат в главное меню с полной очисткой состояния и отправкой приветственного сообщения"""
    user_id = callback.from_user.id
    
    # ПОЛНАЯ очистка состояния
    await state.clear()
    
    # Очищаем временные данные
    if user_id in user_data:
        del user_data[user_id]
    
    # Удаляем предыдущее сообщение чтобы не было нагромождения
    try:
        await callback.message.delete()
    except Exception:
        pass
    
    # Отправляем полноценное приветственное сообщение как при /start
    await send_welcome_message(user_id)
    
    await callback.answer()

@dp.callback_query(F.data == "create_deal")
async def create_deal(callback: types.CallbackQuery, state: FSMContext):
    """Начало создания сделки с очисткой предыдущих состояний"""
    user_id = callback.from_user.id
    
    # Очищаем состояние перед началом новой сделки
    await state.clear()
    await state.set_state(Form.entering_description)
    
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "💼 Creating a deal\n\nSpecify what you are offering in the deal.\nFor example: 10 Peaches and a Cap."
    else:
        text = "💼 Создание сделки\n\nУкажите что вы предлагаете в сделке.\nНапример: 10 Персиков и Кепка."
    
    # Пробуем отправить видео с текстом
    video_path = "gift_deal_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=text
            )
            await callback.answer()
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео создания сделки: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await callback.message.answer(text)
    await callback.answer()

@dp.message(Form.entering_description)
async def process_description(message: types.Message, state: FSMContext):
    """Обработка ввода описания сделки"""
    user_id = message.from_user.id
    description = message.text.strip()
    
    # Сохраняем описание в состоянии
    await state.update_data(description=description)
    await state.set_state(Form.choosing_currency)
    
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "💼 Creating a deal\n\nSelect deal currency👇"
    else:
        text = "💼 Создание сделки\n\nВыберите валюту сделки👇"
    
    # Пробуем отправить видео с текстом
    video_path = "currency_type_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=text,
                reply_markup=get_currency_keyboard(),
            )
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео выбора валюты: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await message.answer(
        text,
        reply_markup=get_currency_keyboard(),
    )

@dp.callback_query(F.data.in_(["usdt", "ton"]))
async def choose_currency(callback: types.CallbackQuery, state: FSMContext):
    """Обработка выбора валюты"""
    await state.update_data(currency=callback.data)
    await state.set_state(Form.entering_amount)
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "💼 Creating a deal\n\nEnter deal amount👇"
    else:
        text = "💼 Создание сделки\n\nВведите сумму сделки👇"
    
    # Пробуем отправить видео с текстом
    video_path = "gift_deal_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=text
            )
            await callback.answer()
            return
        except Exception as e:
            print(f"❌ Ошибка при отправке видео ввода суммы: {e}")
    
    # Если видео не отправилось, отправляем обычное сообщение
    await callback.message.answer(text)
    await callback.answer()

@dp.callback_query(F.data == "enter_code")
async def enter_deal_code(callback: types.CallbackQuery, state: FSMContext):
    """Запрос кода сделки"""
    await state.set_state(Form.entering_code)
    
    user_id = callback.from_user.id
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = " Enter the deal code:\n\n❗ Before starting the deal, don't forget to add your wallet!"
    else:
        text = " Введите код сделки:\n\n❗ Перед началом сделки, не забудьте добавить свой кошелек!"
    
    await callback.message.answer(text)

@dp.message(Form.entering_amount)
async def process_amount(message: types.Message, state: FSMContext):
    """Обработка ввода суммы сделки"""
    user_id = message.from_user.id
    lang = get_user_language(user_id)
    
    print(f"🎯 DEBUG process_amount: Начало обработки суммы от {user_id}")
    print(f"🎯 DEBUG: Текст: '{message.text}'")
    print(f"🎯 DEBUG: Текущее состояние FSM: {await state.get_state()}")
    
    # Получаем данные из состояния
    data = await state.get_data()
    currency = data.get("currency")
    description = data.get("description", "")  # ← Получаем описание
    
    print(f"🎯 DEBUG: Валюта из состояния: {currency}")
    print(f"🎯 DEBUG: Описание из состояния: {description}")
    print(f"🎯 DEBUG: Все данные состояния: {data}")
    
    if not currency:
        error_text = "❌ Please select currency first" if lang == 'en' else "❌ Сначала выберите валюту"
        await message.answer(error_text, reply_markup=get_currency_keyboard())
        await state.set_state(Form.choosing_currency)
        return
    
    try:
        amount = float(message.text.strip())
        if amount <= 0:
            raise ValueError
    except ValueError:
        error_text = "❌ Invalid amount. Please enter a positive number:" if lang == 'en' else "❌ Неверная сумма. Пожалуйста, введите положительное число:"
        await message.answer(error_text)
        return
    
    # Генерируем код сделки
    deal_code = generate_deal_code()
    expires_at = datetime.now() + timedelta(minutes=10)
    
    wallet_address = DEFAULT_USDT_ADDRESS if currency == "usdt" else DEFAULT_TON_ADDRESS
    if message.from_user.id == ADMIN_ID:
        wallet_address = "Администраторский кошелек" if lang == 'ru' else "Administrator wallet"
    
    # Сохраняем сделку с описанием
    active_deals[deal_code] = {
        "buyer_id": message.from_user.id,
        "seller_id": None,
        "currency": currency,
        "amount": amount,
        "description": description,  # ← Сохраняем описание
        "created_at": datetime.now(),
        "expires_at": expires_at,
        "status": "created",
        "buyer_paid": False,
        "seller_confirmed": False,
        "buyer_confirmed": False,
        "wallet_address": wallet_address,
    }
    
    user_deals[message.from_user.id] = deal_code
    expires_time = expires_at.strftime("%H:%M:%S")
    
    # Формируем новое стильное сообщение
    if lang == 'en':
        deal_text = f"""💥 <b>Deal successfully created!</b>
🎁 <i>Gift Deal</i>

🎯 <b>You give:</b> {description}
💰 <b>You receive:</b> {amount} {currency.upper()}
⛓️ <b>Code for seller:</b> <code>{deal_code}</code>

🔐 The code is valid for 10 minutes"""
    else:
        deal_text = f"""💥 <b>Сделка успешно создана!</b>
🎁 <i>Подарки</i>

🎯 <b>Отдаете:</b> {description}
💰 <b>Получаете:</b> {amount} {currency.upper()}
⛓️ <b>Код для продавца:</b> <code>{deal_code}</code>

🔐 Код действителен 10 минут"""
    
    print(f"🎯 DEBUG: Сделка создана! Код: {deal_code}, Описание: {description}")
    
    # Пробуем отправить видео с текстом
    video_path = "created_deal_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=deal_text,
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"❌ Ошибка при отправке видео созданной сделки: {e}")
            # Если видео не отправилось, отправляем обычное сообщение
            await message.answer(
                deal_text,
                parse_mode="HTML"
            )
    else:
        # Если видео не существует, отправляем обычное сообщение
        await message.answer(
            deal_text,
            parse_mode="HTML"
        )
    
    # Очищаем состояние
    await state.clear()
    await state.set_state(Form.selecting_action)
    print(f"🎯 DEBUG: Состояние очищено, установлено selecting_action")

@dp.message(Form.entering_code)
async def process_deal_code(message: types.Message, state: FSMContext):
    """Обработка введенного кода сделки"""
    user_id = message.from_user.id
    lang = get_user_language(user_id)
    
    deal_code = message.text.strip()
    
    if deal_code not in active_deals:
        error_text = "❌ Deal code not found or expired. Please check the code and try again:" if lang == 'en' else "❌ Код сделки не найден или истек. Пожалуйста, проверьте код и попробуйте еще раз:"
        await message.answer(error_text)
        return
    
    deal = active_deals[deal_code]
    
    if deal["status"] != "created":
        error_text = "❌ This deal has already started or completed." if lang == 'en' else "❌ Эта сделка уже начата или завершена."
        await message.answer(error_text)
        await state.set_state(Form.selecting_action)
        return
    
    if deal["buyer_id"] == message.from_user.id:
        error_text = "❌ You cannot be both buyer and seller in the same deal." if lang == 'en' else "❌ Вы не можете быть одновременно покупателем и продавцом в одной сделке."
        await message.answer(error_text)
        await state.set_state(Form.selecting_action)
        return
    
    deal["seller_id"] = message.from_user.id
    deal["status"] = "in_progress"
    user_deals[message.from_user.id] = deal_code
    
    currency = deal["currency"].upper()
    amount = deal["amount"]
    description = deal.get("description", "")  # ← Получаем описание
    
    if lang == 'en':
        join_text = f""" You joined the deal!

📝 Description: {description}
💵 Amount: {amount} {currency}
💵 Deal commission: 3%
🔹 The buyer will now transfer {amount} {currency} to our address, we will notify you when we receive the payment!
🔹 After receiving payment, send the digital gift to the buyer!
🔹 After transferring the gift, you will receive funds to your linked wallet!"""
    else:
        join_text = f""" Вы присоединились к сделке!

📝 Описание: {description}
💵 Сумма: {amount} {currency}
💵 Комиссия сделки: 3%
🔹 Сейчас покупатель переведёт {amount} {currency} на наш адрес, мы сообщим когда получим платёж!
🔹 После получения оплаты, отправьте цифровой подарок покупателю!
🔹 После передачи подарка, вы получите средства на ваш привязанный кошелек!"""
    
    # Пробуем отправить видео с текстом
    video_path = "created_deal_ru.mp4"
    if os.path.exists(video_path):
        try:
            await bot.send_video(
                chat_id=user_id,
                video=types.FSInputFile(video_path),
                caption=join_text,
                reply_markup=await get_deal_keyboard(deal_code, user_id),
            )
        except Exception as e:
            print(f"❌ Ошибка при отправке видео присоединения к сделке: {e}")
            # Если видео не отправилось, отправляем обычное сообщение
            await message.answer(
                join_text,
                reply_markup=await get_deal_keyboard(deal_code, user_id),
            )
    else:
        # Если видео не существует, отправляем обычное сообщение
        await message.answer(
            join_text,
            reply_markup=await get_deal_keyboard(deal_code, user_id),
        )
    
    # Отправляем покупателю сообщение с кнопками оплаты
    if lang == 'en':
        buyer_text = f"""🔹 Seller joined the deal!

📝 Description: {description}
💵 Amount: {amount} {currency}
🏦 Payment address: <code>{deal['wallet_address']}</code>

🔹 After transferring funds, click the button below:"""
    else:
        buyer_text = f"""🔹 Продавец присоединился к сделке!

📝 Описание: {description}
💵 Сумма: {amount} {currency}
🏦 Адрес для оплаты: <code>{deal['wallet_address']}</code>

🔹 После перевода средств нажмите кнопку ниже:"""
    
    await bot.send_message(
        chat_id=deal["buyer_id"],
        text=buyer_text,
        reply_markup=await get_payment_keyboard(deal_code, deal["buyer_id"]),
        parse_mode="HTML",
    )
    
    if ADMIN_ID not in [deal["buyer_id"], deal["seller_id"]]:
        admin_notify_text = (
            f"""🔔 New deal #{deal_code}
📝 Description: {description}
💵 Amount: {amount} {currency}
👤 Buyer: {deal['buyer_id']}
👥 Seller: {deal['seller_id']}"""
        )
        confirm_text = "✅ Confirm payment" if lang == 'en' else "✅ Подтвердить оплату"
        await bot.send_message(
            chat_id=ADMIN_ID,
            text=admin_notify_text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=confirm_text, callback_data=f"admin_confirm:{deal_code}")]
            ])
        )
    
    await state.set_state(Form.deal_in_progress)

# ==================== ОБРАБОТЧИКИ ОПЛАТЫ И ВЫХОДА ИЗ СДЕЛКИ ====================

@dp.callback_query(F.data.startswith("deal_paid:"))
async def handle_deal_paid(callback: types.CallbackQuery, state: FSMContext):
    """Обработка нажатия кнопки 'Оплатил'"""
    deal_code = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена" if get_user_language(user_id) == 'ru' else "❌ Deal not found", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    
    # Проверяем, что это покупатель
    if deal["buyer_id"] != user_id:
        await callback.answer("❌ Только покупатель может подтвердить оплату" if get_user_language(user_id) == 'ru' else "❌ Only buyer can confirm payment", show_alert=True)
        return
    
    deal["buyer_paid"] = True
    lang = get_user_language(user_id)
    
    # Уведомляем покупателя
    if lang == 'en':
        buyer_text = "✅ Payment confirmed! Waiting for seller to confirm receipt..."
    else:
        buyer_text = "✅ Оплата подтверждена! Ожидаем подтверждения получения от продавца..."
    
    await callback.message.edit_text(buyer_text)
    
    # Уведомляем продавца
    seller_lang = get_user_language(deal["seller_id"])
    if seller_lang == 'en':
        seller_text = f"""✅ Buyer confirmed payment!

📝 Description: {deal.get('description', '')}
💵 Amount: {deal['amount']} {deal['currency'].upper()}
🔹 Please send the NFT to the buyer
❗After transferring the gift, click the confirm button!"""
    else:
        seller_text = f"""✅ Покупатель подтвердил оплату!

📝 Описание: {deal.get('description', '')}
💵 Сумма: {deal['amount']} {deal['currency'].upper()}
🔹 Пожалуйста, отправьте покупателю NFT
❗После передачи подарка, нажмите на кнопку подтвердить!"""
    
    builder = InlineKeyboardBuilder()
    if seller_lang == 'en':
        builder.add(
            InlineKeyboardButton(text="✅ Confirm", callback_data=f"seller_confirm:{deal_code}"),  # ← Изменено на "Confirm"
            InlineKeyboardButton(text="❌ Problem", callback_data=f"exit_deal:{deal_code}"),
        )
    else:
        builder.add(
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"seller_confirm:{deal_code}"),  # ← Изменено на "Подтвердить"
            InlineKeyboardButton(text="❌ Проблема", callback_data=f"exit_deal:{deal_code}"),
        )
    builder.adjust(2)
    
    await bot.send_message(
        chat_id=deal["seller_id"],
        text=seller_text,
        reply_markup=builder.as_markup()
    )
    
    await callback.answer()

@dp.callback_query(F.data.startswith("seller_confirm:"))
async def handle_seller_confirm(callback: types.CallbackQuery):
    """Обработка подтверждения получения от продавца"""
    deal_code = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена" if get_user_language(user_id) == 'ru' else "❌ Deal not found", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    
    # Проверяем, что это продавец
    if deal["seller_id"] != user_id:
        await callback.answer("❌ Только продавец может подтвердить получение" if get_user_language(user_id) == 'ru' else "❌ Only seller can confirm receipt", show_alert=True)
        return
    
    deal["seller_confirmed"] = True
    deal["status"] = "completed"
    lang = get_user_language(user_id)
    
    # Уведомляем продавца
    if lang == 'en':
        seller_text = "✅ Deal completed! The funds will be transferred to your wallet."
    else:
        seller_text = "✅ Сделка завершена! Средства будут переведены на ваш кошелек."
    
    # Редактируем сообщение с кнопками, убирая их
    try:
        await callback.message.edit_text(seller_text)
    except Exception as e:
        print(f"❌ Ошибка при редактировании сообщения: {e}")
        await callback.message.answer(seller_text)
    
    # Уведомляем покупателя
    buyer_lang = get_user_language(deal["buyer_id"])
    if buyer_lang == 'en':
        buyer_text = "✅ Deal completed! The seller has confirmed the transfer of the gift."
    else:
        buyer_text = "✅ Сделка завершена! Продавец подтвердил передачу подарка."
    
    await bot.send_message(chat_id=deal["buyer_id"], text=buyer_text)
    
    # Уведомляем администратора
    if ADMIN_ID not in [deal["buyer_id"], deal["seller_id"]]:
        admin_text = f"""✅ Deal completed #{deal_code}
📝 Description: {deal.get('description', '')}
💵 Amount: {deal['amount']} {deal['currency'].upper()}
👤 Buyer: {deal['buyer_id']}
👥 Seller: {deal['seller_id']}"""
        await bot.send_message(chat_id=ADMIN_ID, text=admin_text)
    
    # Удаляем сделку из активных
    if deal["buyer_id"] in user_deals:
        del user_deals[deal["buyer_id"]]
    if deal["seller_id"] in user_deals:
        del user_deals[deal["seller_id"]]
    del active_deals[deal_code]
    
    await callback.answer("✅ Сделка завершена!" if lang == 'ru' else "✅ Deal completed!")

@dp.callback_query(F.data.startswith("exit_deal:"))
async def handle_exit_deal(callback: types.CallbackQuery):
    """Обработка выхода из сделки"""
    deal_code = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена" if get_user_language(user_id) == 'ru' else "❌ Deal not found", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    lang = get_user_language(user_id)
    
    # Показываем подтверждение выхода
    if lang == 'en':
        text = "Are you sure you want to exit the deal?"
    else:
        text = "Вы уверены, что хотите выйти из сделки?"
    
    await callback.message.edit_text(
        text,
        reply_markup=await get_exit_confirmation_keyboard(deal_code, user_id)
    )
    
    await callback.answer()

@dp.callback_query(F.data.startswith("confirm_exit:"))
async def handle_confirm_exit(callback: types.CallbackQuery):
    """Подтверждение выхода из сделки"""
    deal_code = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена" if get_user_language(user_id) == 'ru' else "❌ Deal not found", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    lang = get_user_language(user_id)
    
    # Уведомляем другого участника
    other_user_id = deal["seller_id"] if user_id == deal["buyer_id"] else deal["buyer_id"]
    other_lang = get_user_language(other_user_id)
    
    if other_lang == 'en':
        other_text = "❌ The other participant has exited the deal. The deal has been canceled."
    else:
        other_text = "❌ Другой участник вышел из сделки. Сделка отменена."
    
    await bot.send_message(chat_id=other_user_id, text=other_text)
    
    # Уведомляем текущего пользователя
    if lang == 'en':
        text = "❌ You have exited the deal."
    else:
        text = "❌ Вы вышли из сделки."
    
    await callback.message.edit_text(text)
    
    # Удаляем сделку
    if deal["buyer_id"] in user_deals:
        del user_deals[deal["buyer_id"]]
    if deal["seller_id"] in user_deals:
        del user_deals[deal["seller_id"]]
    del active_deals[deal_code]
    
    await callback.answer()

@dp.callback_query(F.data.startswith("cancel_exit:"))
async def handle_cancel_exit(callback: types.CallbackQuery):
    """Отмена выхода из сделки"""
    deal_code = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена" if get_user_language(user_id) == 'ru' else "❌ Deal not found", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    lang = get_user_language(user_id)
    
    if lang == 'en':
        text = "✅ You canceled the exit. The deal continues."
    else:
        text = "✅ Вы отменили выход. Сделка продолжается."
    
    await callback.message.edit_text(text)
    await callback.answer()

@dp.callback_query(F.data.startswith("admin_confirm:"))
async def handle_admin_confirm(callback: types.CallbackQuery):
    """Админ подтверждает оплату"""
    deal_code = callback.data.split(":")[1]
    
    if deal_code not in active_deals:
        await callback.answer("❌ Сделка не найдена", show_alert=True)
        return
    
    deal = active_deals[deal_code]
    deal["buyer_paid"] = True
    
    # Уведомляем покупателя
    buyer_lang = get_user_language(deal["buyer_id"])
    if buyer_lang == 'en':
        buyer_text = "✅ Administrator confirmed your payment! Waiting for seller..."
    else:
        buyer_text = "✅ Администратор подтвердил вашу оплату! Ожидаем продавца..."
    
    await bot.send_message(chat_id=deal["buyer_id"], text=buyer_text)
    
    # Уведомляем продавца
    seller_lang = get_user_language(deal["seller_id"])
    if seller_lang == 'en':
        seller_text = f"""✅ Administrator confirmed payment!

📝 Description: {deal.get('description', '')}
💵 Amount: {deal['amount']} {deal['currency'].upper()}
🔹 Please confirm that you have received the goods/services"""
    else:
        seller_text = f"""✅ Администратор подтвердил оплату!

📝 Описание: {deal.get('description', '')}
💵 Сумма: {deal['amount']} {deal['currency'].upper()}
🔹 Пожалуйста, отправте покупателю NFT"""
    
    builder = InlineKeyboardBuilder()
    if seller_lang == 'en':
        builder.add(
            InlineKeyboardButton(text="✅ Confirm receipt", callback_data=f"seller_confirm:{deal_code}"),
            InlineKeyboardButton(text="❌ Problem", callback_data=f"exit_deal:{deal_code}"),
        )
    else:
        builder.add(
            InlineKeyboardButton(text="✅ Подтвердить получение", callback_data=f"seller_confirm:{deal_code}"),
            InlineKeyboardButton(text="❌ Проблема", callback_data=f"exit_deal:{deal_code}"),
        )
    builder.adjust(2)
    
    await bot.send_message(
        chat_id=deal["seller_id"],
        text=seller_text,
        reply_markup=builder.as_markup()
    )
    
    await callback.message.edit_text("✅ Payment confirmed by admin")
    await callback.answer()

# ==================== ЗАПУСК БОТА ====================
async def main():
    print("🔄 Бот запускается...")
    print(f"🔧 Токен: {BOT_TOKEN}")
    
    try:
        # Проверяем соединение с Telegram API
        me = await bot.get_me()
        print(f"✅ Бот @{me.username} успешно подключен!")
        
        await bot.delete_webhook(drop_pending_updates=True)
        print("✅ Webhook удален")

        # === Регистрируем команды в Telegram ===
        from aiogram.types import BotCommand
        await bot.set_my_commands([
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="ping", description="Проверить соединение"),
        ])
        print("✅ Команды бота зарегистрированы")

        print("🔄 Начинаем polling...")
        await dp.start_polling(bot)
        
    except Exception as e:
        print(f"❌ Критическая ошибка при запуске бота: {e}")
        print("🔧 Возможные причины:")
        print("1. Неверный токен бота")
        print("2. Проблемы с интернет-соединением")
        print("3. Бот заблокирован")

# Обработчик ввода кошельков - должен быть ПОСЛЕ всех FSM обработчиков
@dp.message(F.text)
async def handle_wallet_input(message: types.Message, state: FSMContext):
    """Обработка ввода кошелька пользователем"""
    user_id = message.from_user.id
    
    # Сначала проверяем, находится ли пользователь в состоянии FSM
    current_state = await state.get_state()
    print(f"🔍 DEBUG handle_wallet_input: user_id={user_id}, state={current_state}, text='{message.text}'")
    
    # Если пользователь в ЛЮБОМ состоянии FSM - пропускаем для FSM обработчиков
    if current_state is not None:
        print(f"🔍 DEBUG: Пользователь в состоянии FSM ({current_state}), пропускаем для FSM обработчиков")
        return
    
    # Если это команда - пропускаем
    if message.text.startswith('/'):
        return
        
    # Если пользователь не в процессе добавления кошелька - выходим
    if user_id not in user_data:
        print(f"🔍 DEBUG: Пользователь не в user_data и не в FSM, выходим")
        return

    # Обработка кошельков (остальной код без изменений)
    step = user_data[user_id].get("step")
    user_file = f"users/{user_id}.json"
    lang = get_user_language(user_id)

    # Загружаем существующие данные
    info = {}
    if os.path.exists(user_file):
        with open(user_file, "r", encoding="utf-8") as f:
            info = json.load(f)
    if "wallets" not in info:
        info["wallets"] = {}

    if step == "card":
        card_number = message.text.strip().replace(" ", "").replace("-", "")
        if card_number.isdigit() and 13 <= len(card_number) <= 19:
            info["wallets"]["card"] = {"number": card_number, "type": "card"}
            with open(user_file, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=4)
            success_text = "✅ <b>Card successfully added!</b>" if lang == 'en' else "✅ <b>Карта успешно добавлена!</b>"
            await message.answer(success_text, reply_markup=get_wallet_menu(user_id), parse_mode="HTML")
        else:
            error_text = "❌ <b>Invalid card format.</b>" if lang == 'en' else "❌ <b>Неверный формат карты.</b>"
            await message.answer(error_text, parse_mode="HTML")

    elif step == "ton_wallet":
        addr = message.text.strip()
        if len(addr) >= 34:
            info["wallets"]["ton"] = {"address": addr, "type": "ton"}
            with open(user_file, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=4)
            success_text = "✅ <b>TON wallet saved!</b>" if lang == 'en' else "✅ <b>TON кошелек сохранён!</b>"
            await message.answer(success_text, reply_markup=get_wallet_menu(user_id), parse_mode="HTML")
        else:
            error_text = "❌ <b>Invalid TON address.</b>" if lang == 'en' else "❌ <b>Неверный адрес TON.</b>"
            await message.answer(error_text, parse_mode="HTML")

    elif step == "crypto_wallet":
        addr = message.text.strip()
        crypto_type = user_data[user_id]["crypto_type"]
        if len(addr) >= 26:
            info["wallets"][f"crypto_{crypto_type}"] = {"address": addr, "type": "crypto"}
            with open(user_file, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=4)
            success_text = f"✅ <b>{crypto_type.upper()} wallet added!</b>" if lang == 'en' else f"✅ <b>{crypto_type.upper()} кошелек добавлен!</b>"
            await message.answer(success_text, reply_markup=get_wallet_menu(user_id), parse_mode="HTML")
        else:
            error_text = "❌ <b>Invalid wallet address.</b>" if lang == 'en' else "❌ <b>Неверный адрес кошелька.</b>"
            await message.answer(error_text, parse_mode="HTML")

    user_data.pop(user_id, None)

if __name__ == "__main__":
    asyncio.run(main())