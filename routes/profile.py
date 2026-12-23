from flask import Blueprint, render_template, request

from models.achievements import ACHIEVEMENTS
from models.game import GameRecord
from models.player import PlayerProfile, PlayerStatistic


profile_bp = Blueprint("profile", __name__)

CATEGORIES = [
    ("overall_wins", "Overall Wins"),
    ("highest_win_rate", "Win Rate (10+ games)"),
    ("best_mafia", "Best Mafia"),
    ("best_godfather", "Best Godfather"),
    ("best_vampire", "Best Vampire"),
    ("best_detective", "Best Detective"),
    ("best_doctor", "Best Doctor"),
    ("best_jester", "Best Jester"),
    ("fun_stats", "Fun Stats"),
]


def _profile_rows():
    profiles = PlayerProfile.query.order_by(PlayerProfile.games_won.desc()).all()
    headers = ["Player", "Games", "Wins", "Losses", "Win %", "Streak"]
    rows = [
        [p.display_name, p.games_played, p.games_won, p.games_lost, f"{p.win_rate}%", p.current_win_streak]
        for p in profiles
    ]
    return headers, rows


def _win_rate_rows():
    profiles = PlayerProfile.query.filter(PlayerProfile.games_played >= 10).all()
    profiles.sort(key=lambda p: (p.games_won * 1.0 / p.games_played) if p.games_played else 0, reverse=True)
    headers = ["Player", "Games", "Wins", "Win %"]
    rows = [[p.display_name, p.games_played, p.games_won, f"{p.win_rate}%"] for p in profiles]
    return headers, rows


def _role_rows(role: str):
    stats = PlayerStatistic.query.filter_by(role=role).all()
    rows = [
        [s.profile.display_name, s.role.capitalize(), s.games, s.wins, f"{round(s.wins * 100.0 / s.games, 1)}%"]
        for s in stats
        if s.games > 0
    ]
    rows.sort(key=lambda r: float(str(r[4]).rstrip("%")), reverse=True)
    return ["Player", "Role", "Games", "Wins", "Win %"], rows


def _fun_rows():
    definitions = [
        ("kills", "Most kills"),
        ("deaths", "Most deaths"),
        ("votes_received", "Most votes received"),
        ("successful_investigations", "Most investigations"),
        ("successful_protections", "Most protections"),
        ("vampire_conversions", "Most conversions"),
        ("jester_wins", "Most Jester wins"),
    ]
    rows = []
    for column, label in definitions:
        attr = getattr(PlayerStatistic, column)
        stat = PlayerStatistic.query.filter(attr > 0).order_by(attr.desc()).first()
        if stat:
            rows.append([label, stat.profile.display_name, getattr(stat, column)])
    streak = PlayerProfile.query.order_by(PlayerProfile.longest_win_streak.desc()).first()
    if streak and streak.longest_win_streak:
        rows.append(["Longest win streak", streak.display_name, streak.longest_win_streak])
    return ["Category", "Holder", "Value"], rows


def _label_for(cat: str) -> str:
    return next((label for key, label in CATEGORIES if key == cat), CATEGORIES[0][1])


@profile_bp.get("/leaderboard")
def leaderboard():
    cat = request.args.get("cat", "overall_wins")
    builders = {
        "overall_wins": _profile_rows,
        "highest_win_rate": _win_rate_rows,
        "best_mafia": lambda: _role_rows("mafia"),
        "best_godfather": lambda: _role_rows("godfather"),
        "best_vampire": lambda: _role_rows("vampire"),
        "best_detective": lambda: _role_rows("detective"),
        "best_doctor": lambda: _role_rows("doctor"),
        "best_jester": lambda: _role_rows("jester"),
        "fun_stats": _fun_rows,
    }
    headers, rows = builders.get(cat, _profile_rows)()
    return render_template(
        "leaderboard.html",
        categories=CATEGORIES,
        active=cat if cat in builders else "overall_wins",
        active_label=_label_for(cat if cat in builders else "overall_wins"),
        headers=headers,
        rows=rows,
    )


@profile_bp.get("/history")
def history():
    games = GameRecord.query.order_by(GameRecord.ended_at.desc()).limit(50).all()
    return render_template("history.html", games=games)


@profile_bp.get("/history/<int:game_id>")
def history_detail(game_id):
    game = GameRecord.query.get_or_404(game_id)
    return render_template("history_detail.html", game=game)


@profile_bp.get("/profile/<name>")
def profile(name):
    profile_obj = PlayerProfile.query.filter_by(display_name=name).first()
    stats = sorted(profile_obj.role_stats, key=lambda s: s.games, reverse=True) if profile_obj else []
    earned = {}
    if profile_obj:
        for grant in profile_obj.achievements:
            earned[grant.achievement.key] = grant
    achievement_items = [
        {
            "key": key,
            "name": achievement_name,
            "description": description,
            "earned": key in earned,
            "awarded_at": earned[key].awarded_at if key in earned else None,
        }
        for key, achievement_name, description in ACHIEVEMENTS
    ]
    return render_template("profile.html", profile=profile_obj, name=name, stats=stats, achievements=achievement_items)
