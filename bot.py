import logging
import os
from dataclasses import dataclass
from typing import Dict, Tuple

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

SELECT_SYMBOL, ENTER_PRICE, CHOOSE_MODE, ENTER_LOT, ENTER_BALANCE, ENTER_LEVERAGE = range(6)


@dataclass(frozen=True)
class Instrument:
    ar: str
    category: str
    kind: str  # "forex" or "cfd"
    contract_size: float
    default_price: float
    base: str = ""
    quote: str = ""
    margin_currency: str = "USD"


INSTRUMENTS: Dict[str, Instrument] = {
    # Metals
    "XAUUSD": Instrument("الذهب", "المعادن", "cfd", 100, 2350),
    "XAGUSD": Instrument("الفضة", "المعادن", "cfd", 5000, 84.786),

    # Major Forex
    "EURUSD": Instrument("يورو / دولار", "الأزواج الرئيسية", "forex", 100000, 1.08, "EUR", "USD"),
    "GBPUSD": Instrument("باوند / دولار", "الأزواج الرئيسية", "forex", 100000, 1.27, "GBP", "USD"),
    "USDJPY": Instrument("دولار / ين", "الأزواج الرئيسية", "forex", 100000, 150, "USD", "JPY"),
    "USDCHF": Instrument("دولار / فرنك", "الأزواج الرئيسية", "forex", 100000, 0.90, "USD", "CHF"),
    "AUDUSD": Instrument("أسترالي / دولار", "الأزواج الرئيسية", "forex", 100000, 0.66, "AUD", "USD"),
    "USDCAD": Instrument("دولار / كندي", "الأزواج الرئيسية", "forex", 100000, 1.36, "USD", "CAD"),
    "NZDUSD": Instrument("نيوزيلندي / دولار", "الأزواج الرئيسية", "forex", 100000, 0.61, "NZD", "USD"),

    # Minor Forex
    "EURGBP": Instrument("يورو / باوند", "الأزواج الثانوية", "forex", 100000, 0.85, "EUR", "GBP"),
    "EURAUD": Instrument("يورو / أسترالي", "الأزواج الثانوية", "forex", 100000, 1.63, "EUR", "AUD"),
    "EURCAD": Instrument("يورو / كندي", "الأزواج الثانوية", "forex", 100000, 1.47, "EUR", "CAD"),
    "GBPJPY": Instrument("باوند / ين", "الأزواج الثانوية", "forex", 100000, 190, "GBP", "JPY"),
    "GBPAUD": Instrument("باوند / أسترالي", "الأزواج الثانوية", "forex", 100000, 1.92, "GBP", "AUD"),
    "AUDJPY": Instrument("أسترالي / ين", "الأزواج الثانوية", "forex", 100000, 100, "AUD", "JPY"),
    "CADJPY": Instrument("كندي / ين", "الأزواج الثانوية", "forex", 100000, 110, "CAD", "JPY"),

    # Indices
    "US30": Instrument("داو جونز", "المؤشرات", "cfd", 1, 39000),
    "NAS100": Instrument("ناسداك", "المؤشرات", "cfd", 1, 18000),

    # Crypto
    "BTCUSD": Instrument("بيتكوين", "العملات الرقمية", "cfd", 1, 68000),
    "ETHUSD": Instrument("إيثيريوم", "العملات الرقمية", "cfd", 1, 3500),

    # Commodities
    "WTI": Instrument("النفط الأمريكي", "السلع", "cfd", 1000, 78),
    "BRENT": Instrument("النفط البريطاني", "السلع", "cfd", 1000, 82),
    "NGAS": Instrument("الغاز الطبيعي", "السلع", "cfd", 10000, 2.8),
}

# Fixed reference rates used only for Minor Forex pairs to convert base currency to USD.
# عدل هذه القيم فقط إذا أردت تحديث أسعار التحويل المرجعية.
FIXED_USD_RATES = {
    "USD": 1.0,
    "EUR": 1.08,       # EURUSD
    "GBP": 1.27,       # GBPUSD
    "AUD": 0.66,       # AUDUSD
    "NZD": 0.61,       # NZDUSD
    "CAD": 1 / 1.36,   # CADUSD from USDCAD
    "JPY": 1 / 150,    # JPYUSD from USDJPY
    "CHF": 1 / 0.90,   # CHFUSD from USDCHF
}

CATEGORIES = [
    "المعادن",
    "الأزواج الرئيسية",
    "الأزواج الثانوية",
    "المؤشرات",
    "العملات الرقمية",
    "السلع",
]


def parse_number(text: str) -> float:
    """Parse user input as a positive number. Supports 1:500, commas, and Arabic digits."""
    if not text:
        raise ValueError("empty")

    replacements = str.maketrans("٠١٢٣٤٥٦٧٨٩٫،", "0123456789..")
    cleaned = text.strip().translate(replacements)
    cleaned = cleaned.replace(",", ".")
    cleaned = cleaned.replace(" ", "")

    if ":" in cleaned:
        cleaned = cleaned.split(":")[-1]

    value = float(cleaned)
    if value <= 0:
        raise ValueError("not positive")
    return value


def format_money(value: float) -> str:
    return f"{value:,.2f}"


def format_lot(value: float) -> str:
    if value >= 1:
        return f"{value:.2f}"
    if value >= 0.01:
        return f"{value:.4f}"
    return f"{value:.6f}"


def get_forex_usd_rate(symbol: str, item: Instrument, current_price: float) -> Tuple[float, str]:
    """Return conversion factor from base currency to USD for forex margin calculation."""
    if item.base == "USD":
        return 1.0, "USD → USD = 1"

    if item.quote == "USD":
        return current_price, f"{item.base} → USD = {current_price}"

    rate = FIXED_USD_RATES.get(item.base)
    if not rate:
        raise ValueError(f"No USD reference rate for {item.base}")

    return rate, f"{item.base} → USD fixed rate = {rate:.5f}"


def required_margin(symbol: str, price: float, lot: float, leverage: float) -> float:
    item = INSTRUMENTS[symbol]

    if item.kind == "forex":
        usd_rate, _ = get_forex_usd_rate(symbol, item, price)
        return (lot * item.contract_size * usd_rate) / leverage

    return (price * lot * item.contract_size) / leverage


def maximum_lot(symbol: str, price: float, balance: float, leverage: float) -> float:
    item = INSTRUMENTS[symbol]

    if item.kind == "forex":
        usd_rate, _ = get_forex_usd_rate(symbol, item, price)
        margin_per_one_lot = (item.contract_size * usd_rate) / leverage
    else:
        margin_per_one_lot = (price * item.contract_size) / leverage

    return balance / margin_per_one_lot


def build_symbols_keyboard() -> InlineKeyboardMarkup:
    keyboard = []

    for category in CATEGORIES:
        keyboard.append([InlineKeyboardButton(f"— {category} —", callback_data=f"noop:{category}")])

        symbols = [
            symbol for symbol, item in INSTRUMENTS.items()
            if item.category == category
        ]

        row = []
        for symbol in symbols:
            item = INSTRUMENTS[symbol]
            row.append(InlineKeyboardButton(f"{symbol} - {item.ar}", callback_data=f"sym:{symbol}"))
            if len(row) == 2:
                keyboard.append(row)
                row = []

        if row:
            keyboard.append(row)

    return InlineKeyboardMarkup(keyboard)


def mode_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("حساب الهامش", callback_data="mode:margin")],
        [InlineKeyboardButton("حساب أقصى لوت", callback_data="mode:maxlot")],
        [InlineKeyboardButton("إلغاء", callback_data="cancel")],
    ])


def restart_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("حساب جديد", callback_data="restart")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()

    message = (
        "أهلاً بك في حاسبة INZO للهامش.\n\n"
        "ابدأ باختيار الزوج أو الأداة من القائمة:"
    )

    if update.message:
        await update.message.reply_text(message, reply_markup=build_symbols_keyboard())
    else:
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(message, reply_markup=build_symbols_keyboard())

    return SELECT_SYMBOL


async def ignore_category_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer("اختر زوج من الأزرار تحت العنوان.")
    return SELECT_SYMBOL


async def select_symbol(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    symbol = query.data.split(":", 1)[1]
    item = INSTRUMENTS[symbol]

    context.user_data["symbol"] = symbol

    await query.edit_message_text(
        f"تم اختيار: {symbol} - {item.ar}\n\n"
        f"اكتب السعر الحالي في السوق.\n"
        f"مثال: {item.default_price}"
    )

    return ENTER_PRICE


async def enter_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        price = parse_number(update.message.text)
    except ValueError:
        await update.message.reply_text("اكتب سعر صحيح، مثال: 84.786")
        return ENTER_PRICE

    context.user_data["price"] = price

    await update.message.reply_text(
        "ماذا تريد أن تحسب؟",
        reply_markup=mode_keyboard(),
    )

    return CHOOSE_MODE


async def choose_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    mode = query.data.split(":", 1)[1]
    context.user_data["mode"] = mode

    if mode == "margin":
        await query.edit_message_text(
            "اكتب حجم اللوت.\n"
            "مثال: 0.01"
        )
        return ENTER_LOT

    await query.edit_message_text(
        "اكتب الرصيد الموجود في الحساب بالدولار.\n"
        "مثال: 100"
    )
    return ENTER_BALANCE


async def enter_lot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        lot = parse_number(update.message.text)
    except ValueError:
        await update.message.reply_text("اكتب حجم لوت صحيح، مثال: 0.15")
        return ENTER_LOT

    context.user_data["lot"] = lot

    await update.message.reply_text(
        "اكتب الرافعة المالية.\n"
        "مثال: 500 أو 1:500"
    )

    return ENTER_LEVERAGE


async def enter_balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        balance = parse_number(update.message.text)
    except ValueError:
        await update.message.reply_text("اكتب رصيد صحيح، مثال: 100")
        return ENTER_BALANCE

    context.user_data["balance"] = balance

    await update.message.reply_text(
        "اكتب الرافعة المالية.\n"
        "مثال: 500 أو 1:500"
    )

    return ENTER_LEVERAGE


async def enter_leverage(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        leverage = parse_number(update.message.text)
    except ValueError:
        await update.message.reply_text("اكتب رافعة صحيحة، مثال: 500 أو 1:500")
        return ENTER_LEVERAGE

    context.user_data["leverage"] = leverage

    symbol = context.user_data["symbol"]
    item = INSTRUMENTS[symbol]
    price = context.user_data["price"]
    mode = context.user_data["mode"]

    if mode == "margin":
        lot = context.user_data["lot"]
        margin = required_margin(symbol, price, lot, leverage)

        result = (
            f"عزيزي، لفتح صفقة على {symbol} - {item.ar} "
            f"بلوت {format_lot(lot)} ورافعة مالية 1:{int(leverage) if leverage.is_integer() else leverage}، "
            f"تحتاج إلى {format_money(margin)} USD تقريباً."
        )
    else:
        balance = context.user_data["balance"]
        max_lot = maximum_lot(symbol, price, balance, leverage)

        result = (
            f"عزيزي أستاذ، برصيد {format_money(balance)} USD "
            f"يمكنك الدخول بأقصى لوت وهو {format_lot(max_lot)} Lot "
            f"ورافعة مالية 1:{int(leverage) if leverage.is_integer() else leverage} "
            f"على {symbol} - {item.ar}."
        )

    await update.message.reply_text(result, reply_markup=restart_keyboard())

    return ConversationHandler.END


async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await start(update, context)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("تم الإلغاء. اكتب /start للبدء من جديد.")
    elif update.message:
        await update.message.reply_text("تم الإلغاء. اكتب /start للبدء من جديد.")

    context.user_data.clear()
    return ConversationHandler.END


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "اكتب /start أو بدء الاستخدام لبدء الحاسبة.\n\n"
        "البوت يحسب:\n"
        "1. الهامش المطلوب\n"
        "2. أقصى لوت حسب الرصيد"
    )


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("اكتب /start أو بدء الاستخدام لبدء الحاسبة.")


def main() -> None:
    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError(
            "BOT_TOKEN is missing. Create a .env file and add: BOT_TOKEN=your_telegram_bot_token"
        )

    app = Application.builder().token(token).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            MessageHandler(filters.Regex(r"^(بدء الاستخدام|ابدأ|start)$"), start),
        ],
        states={
            SELECT_SYMBOL: [
                CallbackQueryHandler(ignore_category_button, pattern=r"^noop:"),
                CallbackQueryHandler(select_symbol, pattern=r"^sym:"),
                CallbackQueryHandler(cancel, pattern=r"^cancel$"),
            ],
            ENTER_PRICE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_price),
            ],
            CHOOSE_MODE: [
                CallbackQueryHandler(choose_mode, pattern=r"^mode:"),
                CallbackQueryHandler(cancel, pattern=r"^cancel$"),
            ],
            ENTER_LOT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_lot),
            ],
            ENTER_BALANCE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_balance),
            ],
            ENTER_LEVERAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_leverage),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(restart, pattern=r"^restart$"),
            CallbackQueryHandler(cancel, pattern=r"^cancel$"),
        ],
        allow_reentry=True,
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(restart, pattern=r"^restart$"))
    app.add_handler(MessageHandler(filters.ALL, unknown))

    logger.info("INZO Margin Calculator bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
