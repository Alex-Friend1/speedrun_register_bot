import sqlalchemy.orm as orm
from data.db_session import global_init, create_session
from data.Person import Person
from data.Recs import Record
from data.AdminRecsCheck import AdminRecsCheck
from data.Game import Game
from data.Category import Category
import requests


vars = {'id': Person.id, 'email_address': Person.email_address, 'email': Person.email_address, 'password': Person.password, 'login': Person.login}

SqlAlchemyBase = orm.declarative_base()


def check_user_with_variable(var_type, var):
    db_sess = create_session()
    if db_sess.query(Person).filter(vars[var_type] == var).first():
        return True
    return False


def get_user_info(var_type, var):
    db_sess = create_session()
    user = db_sess.query(Person).filter(vars[var_type] == var).first()
    if not user:
        return None
    return {'login': user.login, 'id': user.id, 'password': user.password, 'email': user.email_address, 'is_admin': user.is_admin}


def get_record_info(record_id):
    db_sess = create_session()
    record = db_sess.query(Record).filter(Record.id == record_id).first()
    return {'game': record.game_id, 'category': record.category_id, 'time': record.time, 'user': record.person_id, 'video_id': record.video_id, 'approved': record.approved}


def get_game_id(game_name):
    db_sess = create_session()
    game = db_sess.query(Game).filter(Game.name == game_name).first()
    return game.id


def get_category_id(game_id, category_name):
    db_sess = create_session()
    category = db_sess.query(Category).filter(
        Category.game_id == int(game_id), 
        Category.name == category_name.replace("Category", "").replace('"', '').replace("'", "").strip()
    ).first()
    return category.id


def get_all_category_records(game_id, category_id):
    db_sess = create_session()
    records = db_sess.query(Record).filter(Record.game_id == game_id, Record.category_id == category_id).all()
    return [{'game': record.game_id, 'category': record.category_id, 'time': float(record.time), 'user': record.person_id, 'approved': record.approved} for record in records]


def save_user_to_db(login, email, password, is_admin=False):
    db_sess = create_session()
    user = Person()
    user.login = login
    user.email_address = email
    user.password = password
    if is_admin:
        user.is_admin = 1
    db_sess.add(user)
    db_sess.commit()


def remember_record(game_id, category_id, time, person_id, video_id):
    db_sess = create_session()
    record = Record()
    record.game_id = game_id
    record.category_id = category_id
    record.time = time
    record.person_id = person_id
    record.approved = 0
    record.video_id = video_id
    db_sess.add(record)
    db_sess.commit()


def set_record_time(record_id, time):
    db_sess = create_session()
    record = db_sess.query(Record).filter(Record.id == record_id).first()
    record.time = time
    db_sess.commit()


def accept_record(record_id, admin_id):
    db_sess = create_session()
    admin_check = AdminRecsCheck()
    admin_check.record_id = record_id
    admin_check.admin_id = admin_id
    record = db_sess.query(Record).filter(Record.id == record_id).first()
    if record:
        record.approved = 1
        db_sess.add(admin_check)
        db_sess.commit()


def reject_record(record_id):
    db_sess = create_session()
    record = db_sess.query(Record).filter(Record.id == record_id).first()
    if record:
        db_sess.delete(record)
        db_sess.commit()
        return True
    return False


def add_game(game_name):
    db_sess = create_session()
    checking_game = db_sess.query(Game).filter(Game.name == game_name).first()
    if not checking_game:
        game = Game()
        game.name = game_name
        db_sess.add(game)
        db_sess.commit()


def add_category(category_name, game_id):
    db_sess = create_session()
    category_name = category_name.replace("Category", "").replace('"', '').replace("'", "").strip()
    checking_category = db_sess.query(Category).filter(Category.game_id == game_id, Category.name == category_name).first()
    if not checking_category:
        category = Category()
        category.name = category_name
        category.game_id = game_id
        db_sess.add(category)
        db_sess.commit()


def get_unchecked_records(limit=3):
    db_sess = create_session()
    records = db_sess.query(Record).filter(Record.approved == 0).limit(limit).all()
    result = []
    for record in records:
        game = db_sess.query(Game).filter(Game.id == record.game_id).first()
        category = db_sess.query(Category).filter(Category.id == record.category_id).first()
        person = db_sess.query(Person).filter(Person.id == record.person_id).first()
        result.append({
            'id': record.id,
            'game_name': game.name if game else 'Неизвестно',
            'category_name': category.name if category else 'Неизвестно',
            'time': record.time,
            'person_login': person.login if person else 'Неизвестно',
            'person_id': record.person_id,
            'video_id': record.video_id
        })
    db_sess.close()
    return result


def approve_record(record_id, admin_id):
    db_sess = create_session()
    record = db_sess.query(Record).filter(Record.id == record_id).first()
    if record:
        record.approved = 1
        admin_check = AdminRecsCheck()
        admin_check.record_id = record_id
        admin_check.admin_id = admin_id
        db_sess.add(admin_check)
        db_sess.commit()
        return True
    return False


def get_records(game_name, category_name):
    BASE_URL = "https://www.speedrun.com/api/v1"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    game_response = requests.get(f"{BASE_URL}/games", params={"name": game_name}, headers=headers)
    game_data = game_response.json()
    if not game_data.get('data') or len(game_data['data']) == 0:
        return []
    game_id = game_data['data'][0]['id']
    cat_response = requests.get(f"{BASE_URL}/games/{game_id}/categories", headers=headers)
    categories_raw = cat_response.json()
    category_data = next(
        (cat for cat in categories_raw.get('data', []) if cat.get('name', '').strip().lower() == category_name.lower()), 
        None
    )
    if not category_data:
        return []
    lb_response = requests.get(
        f"{BASE_URL}/leaderboards/{game_id}/category/{category_data['id']}", 
        params={"embed": "players"},
        headers=headers
    )
    lb_data = lb_response.json()
    return {
        "runs": lb_data['data'].get('runs', []),
        "players_pool": lb_data['data'].get('players', {}).get('data', [])
    }


def get_combined_leaderboard(game_name, category_name, db_game_id, db_category_id):
    combined_list = []
    api_data = get_records(game_name, category_name)
    api_runs = api_data.get("runs", [])
    players_pool = api_data.get("players_pool", [])
    names_map = {}
    for p in players_pool:
        p_id = p.get('id')
        p_name = p.get('names', {}).get('international', 'Anonymous')
        if p_id:
            names_map[p_id] = p_name
    for run in api_runs:
        players_list = run['run'].get('players', [])
        player_name = 'Anonymous'
        if players_list and isinstance(players_list, list) and len(players_list) > 0:
            raw_player_id = players_list[0].get('id')
            player_name = names_map.get(raw_player_id, raw_player_id)
        combined_list.append({
            'user': player_name,
            'time': float(run['run']['times']['primary_t']),
        })
    db_runs = [record if record['approved'] else '#' for record in get_all_category_records(db_game_id, db_category_id)]
    for time in range(db_runs.count('#')):
        del db_runs[db_runs.index('#')]
    for run in db_runs:
        combined_list.append({
            'user': get_user_info('id', run['user'])['login'],
            'time': float(run['time']),
        })
    unique_runs_map = {}
    for run in combined_list:
        user_key = run['user']
        if user_key not in unique_runs_map or run['time'] < unique_runs_map[user_key]['time']:
            unique_runs_map[user_key] = run
    cleaned_runs = list(unique_runs_map.values())
    sorted_runs = sorted(cleaned_runs, key=lambda x: x['time'])
    leaderboard = []
    for index, run in enumerate(sorted_runs, start=1):
        leaderboard.append({
            'place': index,
            'user': run['user'],
            'time': run['time'],
        })
    return leaderboard
