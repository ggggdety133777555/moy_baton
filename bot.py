import random
import json
import logging
import os
import random
import warnings
from pathlib import Path
 
from dotenv import load_dotenv
 
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
 
# Безобидное предупреждение библиотеки про кнопки внутри диалога
warnings.filterwarnings("ignore", message=".*per_message=False.*")
 
# Настройки берутся из файла .env рядом с bot.py (или из переменных окружения)

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()

import os
load_dotenv()

TOKEN = os.getenv("BOT_TOKEN",).strip()

 
FACTS = [
    "Fortnite разработала компания Epic Games. Игра вышла 25 июля 2017 года как кооперативный режим «Сражение с Бурей» (Save the World).",
    "Режим «Королевская битва» появился 26 сентября 2017 года, его сделали примерно за два месяца, вдохновившись успехом PUBG, и он сразу стал бесплатным.",
    "Epic Games основал Тим Суини в 1991 году. Тогда компания называлась Potomac Computer Systems и работала из дома его родителей в штате Мэриленд.",
    "Название компании менялось: Potomac Computer Systems, затем Epic MegaGames, а с 1999 года Epic Games.",
    "Штаб-квартира Epic Games находится в городе Кэри, штат Северная Каролина, США.",
    "Fortnite сделана на движке Unreal Engine, который тоже создала Epic Games. Его используют и в других играх, и в кино.",
    "Название Fortnite складывается из слов fort (форт) и night (ночь): в первом режиме нужно было строить укрепления и отбиваться от монстров по ночам.",
    "Концерт Трэвиса Скотта в Fortnite в апреле 2020 года одновременно посмотрели около 12,3 миллиона игроков.",
    "В 2019 году на Кубке мира по Fortnite 16-летний Кайл «Bugha» Гиршдорфер выиграл 3 миллиона долларов.",
    "Первая глава Fortnite закончилась в октябре 2019 года событием «Чёрная дыра»: на пару суток игра полностью исчезла для всех игроков.",
    "В декабре 2018 года Epic Games открыла собственный магазин Epic Games Store, чтобы конкурировать со Steam.",
    "Fortnite Creative и редактор UEFN позволяют игрокам делать собственные острова и игры, а создатели могут зарабатывать на них.",
]
 
JOKES = [
    "Почему скелет в Фортнайте не идёт на Победную королевскую? Ему духу не хватает 💀",
    "— Ты где был 20 минут?\n— Прятался в кусте.\n— И какое место?\n— Второе. Куст оказался чужой 🌳",
    "Мой билд настолько быстрый, что я сам в нём заблудился 🧱",
    "Открыл 100 сундуков в поисках жетона. Зато теперь я эксперт по бинтам 🩹",
    "Шанс на золотой скин такой маленький, что проще выиграть матч одной киркой ⛏",
    "— Мам, ещё одна катка!\n— Ты это говорил 14 каток назад 🕒",
    "Прыгнул из автобуса первым, приземлился первым, вернулся в лобби тоже первым 🚌",
    "Я не промахиваюсь. Я предупреждаю противника, что я рядом 🎯",
    "Танцевал над побеждённым врагом. Его напарник оценил... прицелом 💃",
    "Лучший способ найти пиратский жетон: посмотреть, как его находит друг 🏴‍☠️",
]
 
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# Чтобы токен не попадал в логи вместе с адресами запросов
logging.getLogger("httpx").setLevel(logging.WARNING)
 
 
def pick(items: list[str], context: ContextTypes.DEFAULT_TYPE, key: str) -> str:
    """Случайный элемент, не равный предыдущему для этого пользователя."""
    last = context.user_data.get(key)
    text = random.choice([i for i in items if i != last])
    context.user_data[key] = text
    return text
 
 
# Файл, где хранятся сохранённые данные игроков (лежит рядом с bot.py)
# Путь можно изменить через PROFILES_FILE в .env
PROFILES_FILE = Path(os.getenv("PROFILES_FILE") or Path(__file__).with_name("profiles.json"))
 
MODES = {"mode_zb": "Zero Build", "mode_build": "Строительный"}
 

BTN_FACT, BTN_JOKE, BTN_HELP = "📚 Факт", "😄 Шутка", "📋 Помощь"
BTN_SAVE, BTN_PROFILE = "💾 Сохранить данные", "👤 Мой профиль"
MENU_REGEX = "^(" + "|".join([BTN_FACT, BTN_JOKE, BTN_HELP, BTN_SAVE, BTN_PROFILE]) + ")$"
 
# Постоянные кнопки под полем ввода
MENU = ReplyKeyboardMarkup(
    [[BTN_FACT, BTN_JOKE], [BTN_SAVE, BTN_PROFILE], [BTN_HELP]],
    resize_keyboard=True,
)

# Загаданные числа для активных игр (по одному числу на каждого пользователя)
games: dict[int, int] = {}
 
 
def load_profiles() -> dict:
    try:
        return json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
 
 
def save_profile(user_id: int, profile: dict) -> None:
    PROFILES_FILE.parent.mkdir(parents=True, exist_ok=True)
    profiles = load_profiles()
    profiles[str(user_id)] = profile
    tmp = PROFILES_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, PROFILES_FILE)  # запись целиком, файл не испортится при сбое
 
 
def keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(BTN_FACT, callback_data="fact"),
                InlineKeyboardButton(BTN_JOKE, callback_data="joke"),
            ],
            [
                InlineKeyboardButton(BTN_SAVE, callback_data="save"),
                InlineKeyboardButton(BTN_PROFILE, callback_data="profile"),
            ],
            [InlineKeyboardButton(BTN_HELP, callback_data="help")],
        ]
    )

async def check_guess(update, context):
    user_id = update.effective_user.id
    if user_id not in games:
        return                           
    text = update.message.text
    if not text.isdigit():                
        await update.message.reply_text("это не число мешок, попробуй ещё раз")
        return
    guess = int(text)
    secret = games[user_id]
    if guess < secret:
        await update.message.reply_text("больше")
    elif guess > secret:
        await update.message.reply_text("меньше")
    else:
        await update.message.reply_text("🎉 Молодец, угадал!")
        del games[user_id]               

async def start_game(update, context):
    user_id = update.effective_user.id
    secret = random.randint(1, 1000)     
    games[user_id] = secret
    await update.message.reply_text("я загадал число от 1 до 1000 yгадай")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in games:
        await check_guess(update, context)
        return

async def game(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start_game(update, context)
 
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Привет! 👋 Я бот про Фортнайт.\n\n"
        "Напиши fact, чтобы узнать интересный факт о Fortnite и её создателях.\n"
        "По команде /joke расскажу шутку 😄\n"
        "А через «💾 Сохранить данные» можно записать своё имя, сколько ты играешь и режим.\n"
        "Все команды: /help",
        reply_markup=MENU,
    )

name="Даниэль"
age=12
hobby="заниматся джиу-джитсу"

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        f"Привет! Этого бота создал {name}.\n\n"
        f"Ему {age} лет.\n"
        f"Его хобби: {hobby}.\n"
        "Я работаю на серверах pythonanywhere."
    )

 

 
async def fact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "📚 " + pick(FACTS, context, "last_fact"), reply_markup=keyboard()
    )
 
 
async def joke(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        pick(JOKES, context, "last_joke"), reply_markup=keyboard()
    )
 
 
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "📋 Список команд:\n\n"
        "/start - приветствие\n"
        "/fact - случайный факт о Fortnite и её создателях (можно просто написать fact)\n"
        "/joke - случайная шутка про Фортнайт\n"
        "/save - сохранить свои данные (имя, сколько играешь, режим)\n"
        "/profile - показать сохранённые данные\n"
        "/cancel - отменить ввод данных\n"
        "/help - эта справка",
        reply_markup=keyboard(),
    )
 
 
async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    data = load_profiles().get(str(update.effective_user.id))
    if not data:
        text = "Данных пока нет. Нажми «💾 Сохранить данные» или отправь /save"
    else:
        text = (
            "👤 Твои данные:\n\n"
            f"Имя: {data['name']}\n"
            f"Сколько играешь: {data['playtime']}\n"
            f"Режим: {data['mode']}"
        )
    await update.effective_message.reply_text(text, reply_markup=keyboard())
 
 
NAME, PLAYTIME, MODE = range(3)
 
 
async def save_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.callback_query:
        await update.callback_query.answer()
    context.user_data["draft"] = {}
    await update.effective_message.reply_text(
        "Давай сохраним твои данные 💾\nКак тебя зовут? (отмена: /cancel)"
    )
    return NAME
 
 
async def save_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.message.text.strip()
    if len(name) > 50:
        await update.message.reply_text("Слишком длинное имя, напиши покороче (до 50 символов).")
        return NAME
    context.user_data["draft"]["name"] = name
    await update.message.reply_text(
        "Сколько ты играешь в Fortnite? Напиши как удобно, например: "
        "«2 года», «500 часов» или «3 часа в день»."
    )
    return PLAYTIME
 
 
async def save_playtime(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    playtime = update.message.text.strip()
    if len(playtime) > 100:
        await update.message.reply_text("Слишком длинно, напиши покороче (до 100 символов).")
        return PLAYTIME
    context.user_data["draft"]["playtime"] = playtime
    await update.message.reply_text(
        "В каком режиме играешь?",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton(v, callback_data=k) for k, v in MODES.items()]]
        ),
    )
    return MODE

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in games:
        await check_guess(update, context)
        return
    await unknown(update, context)

 
async def save_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    draft = context.user_data.pop("draft", {})
    draft["mode"] = MODES[query.data]
    save_profile(update.effective_user.id, draft)
    await query.edit_message_text(f"Режим: {draft['mode']} ✅")
    await query.message.reply_text(
        "Готово, данные сохранены! ✅\n\n"
        f"Имя: {draft['name']}\n"
        f"Сколько играешь: {draft['playtime']}\n"
        f"Режим: {draft['mode']}",
        reply_markup=keyboard(),
    )
    return ConversationHandler.END
 
 
async def save_mode_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Выбери режим кнопкой выше 👆 (или /cancel)")
    return MODE
 
 
async def save_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("draft", None)
    await update.effective_message.reply_text("Ввод данных отменён.", reply_markup=keyboard())
    return ConversationHandler.END
 
 
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()  # убирает «часики» на кнопке
    handlers = {"fact": fact, "joke": joke, "help": help_command, "profile": profile}
    handler = handlers.get(query.data)
    if handler:
        await handler(update, context)


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Я не понял это сообщение. Напиши /help, чтобы увидеть доступные команды.",
        reply_markup=MENU,
    )


def main() -> None:
    if not TOKEN:
        raise SystemExit(
            "Не найден BOT_TOKEN. Создайте файл .env рядом с bot.py "
            "со строкой BOT_TOKEN=ваш_токен"
        )
    app = Application.builder().token(TOKEN).build()
 
    # Диалог «Сохранить данные»: имя -> сколько играешь -> режим.
    # Должен стоять первым, чтобы перехватывать ответы пользователя.
    text_input = filters.TEXT & ~filters.COMMAND & ~filters.Regex(MENU_REGEX)
    app.add_handler(
        ConversationHandler(
            entry_points=[
                CommandHandler("save", save_start),
                MessageHandler(filters.Regex(f"^{BTN_SAVE}$"), save_start),
                CallbackQueryHandler(save_start, pattern="^save$"),
            ],
            states={
                NAME: [MessageHandler(text_input, save_name)],
                PLAYTIME: [MessageHandler(text_input, save_playtime)],
                MODE: [
                    CallbackQueryHandler(save_mode, pattern="^mode_(zb|build)$"),
                    MessageHandler(text_input, save_mode_text),
                ],
            },
            # /cancel или нажатие любой кнопки меню прерывает ввод
            fallbacks=[
                CommandHandler("cancel", save_cancel),
                MessageHandler(filters.Regex(MENU_REGEX), save_cancel),
            ],
        )
    )
 
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("fact", fact))
    app.add_handler(CommandHandler("joke", joke))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("about", about))
    app.add_handler(CommandHandler("game", game))
    app.add_handler(CallbackQueryHandler(button, pattern="^(fact|joke|help|profile)$"))
    
    app.add_handler(MessageHandler(filters.Regex(r"(?i)^\s*fact\s*$"), fact))
    
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_FACT}$"), fact))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_JOKE}$"), joke))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_HELP}$"), help_command))
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_PROFILE}$"), profile))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check_guess))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))


    print("Бот запущен. Для остановки нажмите Ctrl+Cgit")
    app.run_polling()


if __name__ == "__main__":
    main()
