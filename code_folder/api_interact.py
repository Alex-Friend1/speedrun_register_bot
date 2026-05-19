import srcomapi
import srcomapi.datatypes as dt
from .speedrun_db_interact import *


def search_games_by_prefix(query, limit=5):
    api = srcomapi.SpeedrunCom()
    results = api.search(dt.Game, {"name": query})
    filtered = [
        game.name for game in results
        if game.name.lower().startswith(query.lower())
    ]
    return sorted(filtered, key=len)[:limit]


def get_all_game_categories(game):
    api = srcomapi.SpeedrunCom()
    games = api.search(dt.Game, {"name": game})
    game = games[0]
    return game.categories


def find_user_place(game, category, record_id):
    leaderboard_records = get_records(game, category)
    record_info = get_record_info(record_id)
    db_records = get_all_category_records(game, category)
    place = 0
    for record in leaderboard_records:
        if record['time'] < record_info['time']:
            place += 1
    additional_modifier = 0
    for record in db_records:
        if record['time'] < record_info['time']:
            additional_modifier += 1
    place += additional_modifier
    return place
