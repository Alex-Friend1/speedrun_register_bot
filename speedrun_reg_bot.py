import logging
from telegram.ext import Application, MessageHandler, filters, CommandHandler, ConversationHandler, CallbackQueryHandler
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove
from code_folder.api_interact import *
from code_folder.speedrun_db_interact import *
from data.db_session import global_init
import os
import json


with open("data/token.txt", "r") as file:
    TOKEN = file.read().strip()

with open('data/user_sessions.json') as file:
    USERS = {int(k): v for k, v in json.load(file).items()}


WAITING_FOR_RECORD_APPROVAL = 1
SAVING_TIME = 2

logging.basicConfig(
 format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.DEBUG
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)


def save_sessions():
    with open('data/user_sessions.json', 'w', encoding='utf-8') as f:
        f.write(json.dumps(USERS, ensure_ascii=False, indent=4))


def get_main_markup(user):
    reply_keyboard = [['/start', '/help'], ['/create_account', '/login' if USERS[user.id]['current_account_id'] == -1 else '/logout'], ['/open_leaderboard', '/send_speedrun'], ['/give_records']]
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    return markup


def get_only_retry_markup():
    reply_keyboard = [['/retry']]
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    return markup


def check_if_logged(user):
    if USERS[user.id]['current_account_id'] == -1:
        return False
    return True


def find_tg_user_with_db_id(user_id):
    for user in list(USERS.keys()):
        if USERS[user]['current_account_id'] == user_id:
            return user


async def start(update, context):
    user = update.effective_user
    if user.id not in list(USERS.keys()):
        USERS[user.id] = {'current_account_id': -1}
    reply_keyboard = [['/start', '/help']]
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    await update.message.reply_text(
        f'Привет, {user["username"]}. Этот бот предназначен для загрузки своих игровых забегов в таблицу лидеров сайта Speedrun.com. Ознакомься с возможностями бота с помощью команды "/help", после чего мы сможем начать.',
        reply_markup=markup
    )


async def help(update, context):
    await update.message.reply_text('У данного бота имеются следующие функции:\n'
                                    '/open_leaderboard - открыть таблицу лидеров\n'
                                    '/send_speedrun - отправить игровой результат на проверку для занесения в таблицу забегов\n'
                                    '/create_account - создать аккаунт\n'
                                    '/login - зайти в аккаунт\n'
                                    '/retry - отменить запрос',
                                    reply_markup=get_main_markup(update.effective_user)
    )


async def create_login(update, context):
    USERS[update.effective_user.id]['creating_account_info'] = {}
    await update.message.reply_text('Придумайте логин',
                                    reply_markup=get_only_retry_markup())
    return 1


async def create_email(update, context):
    if check_user_with_variable('login', update.message.text):
        await update.message.reply_text('Пользователь с таким логином уже существует')
        await update.message.reply_text('Придумайте логин')
        return 1
    USERS[update.effective_user.id]['creating_account_info']['login'] = update.message.text
    await update.message.reply_text('Введите почту')
    return 2


async def create_password(update, context):
    if check_user_with_variable('email', update.message.text):
        await update.message.reply_text('Пользователь с такой почтой уже существует')
        await update.message.reply_text('Введите почту')
        return 2
    USERS[update.effective_user.id]['creating_account_info']['email'] = update.message.text
    await update.message.reply_text('Придумайте пароль')
    return 3


async def create_account(update, context):
    USERS[update.effective_user.id]['creating_account_info']['password'] = update.message.text
    save_user_to_db(USERS[update.effective_user.id]['creating_account_info']['login'],
                    USERS[update.effective_user.id]['creating_account_info']['email'],
                    USERS[update.effective_user.id]['creating_account_info']['password'])
    USERS[update.effective_user.id]['current_account_id'] = get_user_info('login', USERS[update.effective_user.id]['creating_account_info']['login'])['id']
    USERS[update.effective_user.id]['creating_account_info'] = {}
    save_sessions()
    await update.message.reply_text('Аккаунт создан', reply_markup=get_main_markup(update.effective_user))
    return ConversationHandler.END


async def choose_email(update, context):
    if check_if_logged(update.effective_user):
        await update.message.reply_text(f"Вы уже вошли в аккаунт под логином {get_user_info('id', USERS[update.effective_user.id]['current_account_id'])['login']}")
        return ConversationHandler.END
    await update.message.reply_text('Введите почту',
                                    reply_markup=get_only_retry_markup())
    return 1


async def choose_password(update, context):
    if not check_user_with_variable('email', update.message.text):
        await update.message.reply_text('Пользьзователя с такой почтой не существует')
        await update.message.reply_text('Введите почту')
        return 1
    USERS[update.effective_user.id]['additional_variable'] = get_user_info('email', update.message.text)['id']
    await update.message.reply_text('Введите пароль')
    return 2


async def login(update, context):
    account_id = USERS[update.effective_user.id]['additional_variable']
    if get_user_info('id', account_id)['password'] != update.message.text:
        await update.message.reply_text('Неверный пароль')
        return 2
    USERS[update.effective_user.id]['current_account_id'] = get_user_info('id', account_id)['id']
    USERS[update.effective_user.id]['additional_variable'] = ''
    login_name = get_user_info('id', USERS[update.effective_user.id]['current_account_id'])['login']
    save_sessions()
    await update.message.reply_text(f'Вы зарегистрированы под аккаунтом {login_name}', reply_markup=get_main_markup(update.effective_user))
    return ConversationHandler.END


async def logout(update, context):
    USERS[update.effective_user.id]['current_account_id'] = -1
    save_sessions()
    await update.message.reply_text('Вы вышли из аккаунта', reply_markup=get_main_markup(update.effective_user))


async def choose_game(update, context):
    if not check_if_logged(update.effective_user):
        await update.message.reply_text('Сначала выполните вход в аккаунт с помощью /login', reply_markup=get_main_markup(update.effective_user))
        return ConversationHandler.END
    await update.message.reply_text('Введите название игры и вам будут предложены ближайшие варианты', reply_markup=get_only_retry_markup())
    return 1


async def show_game_markup(update, context):
    games = search_games_by_prefix(update.message.text)
    USERS[update.effective_user.id]['current_games_list'] = games
    reply_keyboard = [[game] for game in games]
    reply_keyboard.append(['/retry'])
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    games_list_str = "\n".join(games)
    await update.message.reply_text(
        f'Вот возможные варианты игр:\n{games_list_str}\nЕсли вы остались недовольны подобранными вариантами выберите "/retry" и попробуйте ещё раз',
        reply_markup=markup
    )
    return 2


async def show_category_markup(update, context):
    if update.message.text not in USERS[update.effective_user.id]['current_games_list']:
        reply_keyboard = [[game] for game in USERS[update.effective_user.id]['current_games_list']]
        reply_keyboard.append(['/retry'])
        markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
        games_list_str = "\n".join(USERS[update.effective_user.id]['current_games_list'])
        await update.message.reply_text(
            f'Вот возможные варианты игр:\n{games_list_str}\nЕсли вы остались недовольны подобранными вариантами выберите "/retry" и попробуйте ещё раз',
            reply_markup=markup
        )
        return 2
    add_game(update.message.text)
    categories = get_all_game_categories(update.message.text)
    USERS[update.effective_user.id]['current_categories_dict'] = {str(item).split('"')[1]: item for item in categories}
    reply_keyboard = [[str(category)[1:-1]] for category in categories]
    reply_keyboard.append(['/retry'])
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    USERS[update.effective_user.id]['current_game_info'] = {'game': update.message.text, 'category': 'no_cat'}
    await update.message.reply_text('Вот все категории для данной игры. Выберите одну из них.',
                                    reply_markup=markup)
    return 3


async def show_leaderboard(update, context):
    if update.message.text.replace("Category", "").replace('"', '').strip() not in list(USERS[update.effective_user.id]['current_categories_dict'].keys()):
        reply_keyboard = [[category] for category in list(USERS[update.effective_user.id]['current_categories_dict'].keys())]
        reply_keyboard.append(['/retry'])
        markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
        await update.message.reply_text('Вот все категории для данной игры. Выберите одну из них.', reply_markup=markup)
        return 3
    add_category(update.message.text, get_game_id(USERS[update.effective_user.id]['current_game_info']['game']))
    records_list = get_combined_leaderboard(
        USERS[update.effective_user.id]['current_game_info']['game'], 
        update.message.text.replace("Category", "").replace('"', '').strip(),
        get_game_id(USERS[update.effective_user.id]['current_game_info']['game']), 
        get_category_id(get_game_id(USERS[update.effective_user.id]['current_game_info']['game']), update.message.text)
    )
    if not records_list:
        await update.message.reply_text("Не удалось найти рекорды ни в базе данных, ни на Speedrun.com для этой категории.")
        return ConversationHandler.END
    context.user_data['leaderboard_data'] = records_list
    context.user_data['leaderboard_page'] = 0
    page_size = 10
    visible_records = records_list[:page_size]
    lines = []
    for record in visible_records:
        lines.append(f"{record['place']}. {record['user']} — {record['time']} сек.")
    total_pages = (len(records_list) - 1) // page_size + 1
    lines.append(f"\nСтраница 1 из {total_pages}")
    lines.append("\n💡 Чтобы закрыть таблицу и вернуться в главное меню, отправьте команду /retry")
    message_text = '\n'.join(lines)
    inline_keyboard = []
    if len(records_list) > page_size:
        inline_keyboard.append([
            InlineKeyboardButton("⬅️ Назад", callback_data="lb_prev"),
            InlineKeyboardButton("Вперед ➡️", callback_data="lb_next")
        ])
    inline_markup = InlineKeyboardMarkup(inline_keyboard)
    await update.message.reply_text(message_text, reply_markup=inline_markup)
    clear_msg = await update.message.reply_text("Загрузка интерфейса...", reply_markup=get_only_retry_markup())
    await clear_msg.delete()
    return 3


async def leaderboard_page_callback(update, context):
    query = update.callback_query
    await query.answer()
    if 'leaderboard_data' not in context.user_data:
        return
    records_list = context.user_data['leaderboard_data']
    current_page = context.user_data.get('leaderboard_page', 0)
    page_size = 10
    total_pages = (len(records_list) - 1) // page_size + 1
    if query.data == "lb_next":
        if current_page + 1 < total_pages:
            current_page += 1
    elif query.data == "lb_prev":
        if current_page > 0:
            current_page -= 1
    context.user_data['leaderboard_page'] = current_page
    start_index = current_page * page_size
    end_index = start_index + page_size
    visible_records = records_list[start_index:end_index]
    lines = []
    for record in visible_records:
        lines.append(f"{record['place']}. {record['user']} — {record['time']} сек.")
    lines.append(f"\nСтраница {current_page + 1} из {total_pages}")
    lines.append("\n💡 Чтобы закрыть таблицу и вернуться в главное меню, отправьте команду /retry")
    new_text = '\n'.join(lines)
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    inline_keyboard = [
        [
            InlineKeyboardButton("⬅️ Назад", callback_data="lb_prev"),
            InlineKeyboardButton("Вперед ➡️", callback_data="lb_next")
        ]
    ]
    inline_markup = InlineKeyboardMarkup(inline_keyboard)
    await query.edit_message_text(text=new_text, reply_markup=inline_markup)


async def cancel_handler(update, context):
    context.user_data.pop('leaderboard_data', None)
    context.user_data.pop('leaderboard_page', None)
    await update.message.reply_text(
        'Просмотр таблицы лидеров завершен. Вы вышли из меню спидранов.',
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END


async def ask_for_file(update, context):
    if update.message.text.replace("Category", "").replace('"', '').strip() not in list(USERS[update.effective_user.id]['current_categories_dict'].keys()):
        reply_keyboard = [[category] for category in list(USERS[update.effective_user.id]['current_categories_dict'].keys())]
        reply_keyboard.append(['/retry'])
        markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
        await update.message.reply_text('Вот все категории для данной игры. Выберите одну из них.', reply_markup=markup)
        return 3
    add_category(update.message.text, get_game_id(USERS[update.effective_user.id]['current_game_info']['game']))
    USERS[update.effective_user.id]['current_game_info']['category'] = update.message.text
    await update.message.reply_text('Отправьте видео с полной беспрерывной записью всего процесса прохождения',
                                   reply_markup=get_only_retry_markup())
    return 4


async def save_speedrun(update, context):
    game_name = USERS[update.effective_user.id]['current_game_info']['game']
    category_name = USERS[update.effective_user.id]['current_game_info']['category']
    remember_record(get_game_id(game_name), get_category_id(get_game_id(game_name), category_name), 0.0, USERS[update.effective_user.id]['current_account_id'], update.message.video.file_id)
    await update.message.reply_text('Видео сохранено и будет рассмотрено администраторами в ближайшее время',
                                    reply_markup=get_main_markup(update.effective_user)
                                    )
    return ConversationHandler.END


async def retry(update, context):
    await update.message.reply_text('Запрос сброшен',
                                    reply_markup=get_main_markup(update.effective_user)
                                    )
    USERS[update.effective_user.id]['creating_account_info'] = {}
    USERS[update.effective_user.id]['current_game_info'] = {}
    USERS[update.effective_user.id]['current_games_list'] = []
    return ConversationHandler.END


async def give_records(update, context):
    user_id = update.effective_user.id
    if not check_if_logged(update.effective_user):
        await update.message.reply_text('Сначала выполните вход в аккаунт с помощью /login')
        return ConversationHandler.END
    user_info = get_user_info('id', USERS[user_id]['current_account_id'])
    if not user_info or not user_info.get('is_admin', False):
        await update.message.reply_text('У вас нет прав администратора для выполнения этой команды.')
        return ConversationHandler.END
    unchecked_records = get_unchecked_records(limit=3)
    if not unchecked_records:
        await update.message.reply_text('Нет непроверенных рекордов для рассмотрения.')
        return ConversationHandler.END
    context.user_data['pending_records'] = unchecked_records
    context.user_data['current_record_index'] = 0
    await send_record_for_review(update, context, unchecked_records[0])
    return WAITING_FOR_RECORD_APPROVAL


async def send_record_for_review(update, context, record):
    reply_keyboard = [
        ['Принять', 'Отклонить'],
        ['/skip', '/stop_review']
    ]
    markup = ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=False)
    safe_login = record['person_login'].replace('_', '\\_')
    message_text = (
        f"*Рекорд на проверку* (ID: {record['id']})\n\n"
        f"*Игрок:* {safe_login}\n"
        f"*Игра:* {record['game_name']}\n"
        f"*Категория:* {record['category_name']}\n"
        f"*Время:* {record['time']} секунд\n\n"
        f"Выберите действие:"
    )
    await update.message.reply_video(
        video=record['video_id'],
        caption=message_text,
        reply_markup=markup, 
        parse_mode='Markdown'
    )


async def handle_record_decision(update, context):
    decision = update.message.text
    user_id = update.effective_user.id
    user_info = get_user_info('id', USERS[user_id]['current_account_id'])
    pending_records = context.user_data.get('pending_records', [])
    current_index = context.user_data.get('current_record_index', 0)
    if current_index >= len(pending_records):
        await update.message.reply_text('Все забеги уже проверены!')
        return ConversationHandler.END
    current_record = pending_records[current_index]
    if decision == 'Принять':
        success = approve_record(current_record['id'], user_info['id'])
        if success:
            await update.message.reply_text('Введите время в секундах в формате "0.0" (в виде числа с плавающей точкой)')
            return SAVING_TIME
        else:
            await update.message.reply_text(f"Ошибка при принятии забега #{current_record['id']}")
    elif decision == 'Отклонить':
        success = reject_record(current_record['id'])
        if success:
            await update.message.reply_text(f"Забег #{current_record['id']} отклонён и удалён.")
            await context.bot.send_message(
                chat_id=find_tg_user_with_db_id(current_record['person_id']), text=f"Ваш забег #{current_record['id']} был отклонён администратором.")
        else:
            await update.message.reply_text(f"Ошибка при отклонении забега #{current_record['id']}")
    else:
        await update.message.reply_text('Пожалуйста, используйте кнопки для ответа.')
        return WAITING_FOR_RECORD_APPROVAL
    next_index = current_index + 1
    context.user_data['current_record_index'] = next_index
    if next_index < len(pending_records):
        await send_record_for_review(update, context, pending_records[next_index])
        return WAITING_FOR_RECORD_APPROVAL
    else:
        await update.message.reply_text(
            'Все забеги проверены! Спасибо за работу.',
            reply_markup=get_main_markup(update.effective_user)
        )
        return ConversationHandler.END


async def save_time(update, context):
    time = update.message.text
    try:
        time = float(time)
    except ValueError:
        await update.message.reply_text('Неверный формат времени. Пожалуйста, введите время в формате "0.0" (в виде числа с плавающей точкой)')
        return SAVING_TIME
    pending_records = context.user_data.get('pending_records', [])
    current_index = context.user_data.get('current_record_index', 0)
    next_index = current_index + 1
    context.user_data['current_record_index'] = next_index
    set_record_time(pending_records[current_index]['id'], time)
    if next_index < len(pending_records):
        await send_record_for_review(update, context, pending_records[next_index])
        return WAITING_FOR_RECORD_APPROVAL
    await update.message.reply_text(
        'Все забеги проверены! Спасибо за работу.',
        reply_markup=get_main_markup(update.effective_user)
    )
    return ConversationHandler.END


async def skip_record(update, context):
    pending_records = context.user_data.get('pending_records', [])
    current_index = context.user_data.get('current_record_index', 0)
    if current_index + 1 < len(pending_records):
        context.user_data['current_record_index'] = current_index + 1
        skipped_record = pending_records.pop(current_index)
        pending_records.append(skipped_record)
        await update.message.reply_text("Забег пропущен и будет показан позже.")
        await send_record_for_review(update, context, pending_records[context.user_data['current_record_index']])
    else:
        await update.message.reply_text("Нет больше забегов для пропуска.")
        return ConversationHandler.END

    return WAITING_FOR_RECORD_APPROVAL


async def stop_review(update, context):
    context.user_data.clear()
    await update.message.reply_text(
        'Проверка забегов остановлена.',
        reply_markup=get_main_markup(update.effective_user)
    )
    return ConversationHandler.END


def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(current_dir, 'data', 'speedrun_reg_db.sqlite')
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    global_init(db_path)
    send_speedrun_conv = ConversationHandler(
        entry_points=[CommandHandler('send_speedrun', choose_game)],
        states={
            1: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_game_markup)],
            2: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_category_markup)],
            3: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_for_file)],
            4: [MessageHandler(filters.VIDEO, save_speedrun)],
        },
        fallbacks=[CommandHandler('retry', retry)]
    )
    open_leaderboard_conv = ConversationHandler(
        entry_points=[CommandHandler('open_leaderboard', choose_game)],
        states={
            1: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_game_markup)],
            2: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_category_markup)],
            3: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_leaderboard)]
        },
        fallbacks=[CommandHandler('retry', retry)]
    )
    create_account_conv = ConversationHandler(
        entry_points=[CommandHandler('create_account', create_login)],
        states={
            1: [MessageHandler(filters.TEXT & ~filters.COMMAND, create_email)],
            2: [MessageHandler(filters.TEXT & ~filters.COMMAND, create_password)],
            3: [MessageHandler(filters.TEXT & ~filters.COMMAND, create_account)]
        },
        fallbacks=[CommandHandler('retry', retry)]
    )
    login_conv = ConversationHandler(
        entry_points=[CommandHandler('login', choose_email)],
        states={
            1: [MessageHandler(filters.TEXT & ~filters.COMMAND, choose_password)],
            2: [MessageHandler(filters.TEXT & ~filters.COMMAND, login)],
        },
        fallbacks=[CommandHandler('retry', retry)]
    )
    review_records_conv = ConversationHandler(
        entry_points=[CommandHandler('give_records', give_records)],
        states={
            WAITING_FOR_RECORD_APPROVAL: [
                MessageHandler(filters.TEXT & filters.Regex('Принять'), handle_record_decision),
                MessageHandler(filters.TEXT & filters.Regex('Отклонить'), handle_record_decision),
                CommandHandler('skip', skip_record),
                CommandHandler('stop_review', stop_review),
            ],
            SAVING_TIME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_time)
            ]
        },
        fallbacks=[CommandHandler('stop_review', stop_review)]
    )
    
    application = Application.builder().token(TOKEN).build()
    application.add_handler(send_speedrun_conv)
    application.add_handler(create_account_conv)
    application.add_handler(login_conv)
    application.add_handler(review_records_conv)
    application.add_handler(open_leaderboard_conv)
    application.add_handler(CommandHandler('logout', logout))
    application.add_handler(CallbackQueryHandler(leaderboard_page_callback, pattern="^lb_"))
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('help', help))
    application.run_polling()


if __name__ == '__main__':
    main()
