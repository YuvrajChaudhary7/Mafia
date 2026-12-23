from models.player import PlayerProfile, PlayerStatistic


def leaderboard_query(db_session, category="overall_wins"):
    if category == "highest_win_rate":
        return PlayerProfile.query.filter(PlayerProfile.games_played >= 10).order_by((PlayerProfile.games_won * 1.0 / PlayerProfile.games_played).desc()).all()
    if category == "best_jester":
        # Jester fun-stat: total Jester victories matter more than win rate.
        return PlayerStatistic.query.filter(PlayerStatistic.role == "jester", PlayerStatistic.games > 0).order_by(PlayerStatistic.wins.desc()).all()
    if category.startswith("best_"):
        role = category.replace("best_", "")
        return PlayerStatistic.query.filter(PlayerStatistic.role == role, PlayerStatistic.games > 0).order_by((PlayerStatistic.wins * 1.0 / PlayerStatistic.games).desc()).all()
    return PlayerProfile.query.order_by(PlayerProfile.games_won.desc()).all()
