from datetime import datetime, timezone

from game.roles import ROLES
from models import db
from models.actions import GameActionRecord, VoteRecord
from models.achievements import ACHIEVEMENTS
from models.game import GamePlayerRecord, GameRecord
from models.history import GameEventRecord, LastWillRecord, PlayerJournalRecord, PlayerNoteRecord, SecretObjectiveRecord
from models.player import Achievement, PlayerAchievement, PlayerProfile, PlayerStatistic


def _ensure_achievement(db_session, key: str) -> Achievement | None:
    name, description = next(((n, d) for k, n, d in ACHIEVEMENTS if k == key), (None, None))
    if not name:
        return None
    achievement = Achievement.query.filter_by(key=key).first()
    if not achievement:
        achievement = Achievement(key=key, name=name, description=description)
        db_session.add(achievement)
        db_session.flush()
    return achievement


def _award_achievements(db_session, profile, player, room, game_id) -> list[str]:
    stats = list(profile.role_stats)
    totals = {}
    for stat in stats:
        for column in ("wins", "kills", "successful_investigations", "successful_protections", "vampire_conversions", "jester_wins"):
            totals[column] = totals.get(column, 0) + getattr(stat, column)

    def has_role(role: str) -> bool:
        return any(stat.role == role for stat in stats)

    earned = []
    if totals.get("vampire_conversions", 0) >= 10:
        earned.append("vampire_lord")
    if totals.get("successful_investigations", 0) >= 5:
        earned.append("sherlock")
    if totals.get("successful_protections", 0) >= 5:
        earned.append("guardian")
    if totals.get("jester_wins", 0) >= 5:
        earned.append("master_troll")
    mafia_wins = sum(stat.wins for stat in stats if stat.faction == "Mafia")
    if mafia_wins >= 10:
        earned.append("crime_lord")
    if has_role("godfather") and any(stat.faction == "Mafia" and stat.wins > 0 for stat in stats):
        earned.append("untouchable")
    if has_role("citizen") and totals.get("wins", 0) >= 3:
        earned.append("survivor")

    if player.id in room.winners:
        accusers = {
            vote.voter_name
            for vote in VoteRecord.query.filter_by(game_id=game_id, target_name=player.name).all()
            if vote.voter_name != player.name
        }
        if len(accusers) >= 3:
            earned.append("big_brain")
        # Documented approximation: "majority correctly identified" means at least
        # half of the other players kept their private suspicion of the winner at 70+.
        others = [p for p in room.players.values() if p.id != player.id and p.suspicion]
        markers = sum(1 for p in others if (p.suspicion or {}).get(player.id, 0) >= 70)
        if others and markers * 2 < len(others):
            earned.append("master_deception")

    awarded = []
    existing = {pa.achievement.key for pa in profile.achievements}
    for key in earned:
        if key in existing:
            continue
        achievement = _ensure_achievement(db_session, key)
        if achievement:
            db_session.add(PlayerAchievement(profile_id=profile.id, achievement_id=achievement.id))
            awarded.append(achievement.name)
    return awarded


def persist_completed_game(room):
    if not room.ended_at:
        return None
    started = datetime.fromisoformat(room.started_at) if room.started_at else datetime.now(timezone.utc)
    ended = datetime.fromisoformat(room.ended_at)
    duration = max(0, int((ended - started).total_seconds()))
    winner_names = ", ".join(room.players[pid].name for pid in room.winners if pid in room.players) or room.winning_faction
    record = GameRecord(
        room_code=room.code,
        started_at=started,
        ended_at=ended,
        duration_seconds=duration,
        player_count=len([p for p in room.players.values() if not p.conductor]),
        winner=winner_names,
        winning_faction=room.winning_faction,
        settings_json=room.settings,
    )
    db.session.add(record)
    db.session.flush()
    # Persist votes/actions before the player loop so achievement checks
    # (e.g. Big Brain's distinct-accuser count) can query them.
    for action in room.action_history:
        db.session.add(GameActionRecord(
            game_id=record.id,
            night=action["night"],
            phase=action["phase"],
            actor_name=room.players[action["actor_id"]].name,
            target_name=room.players[action["target_id"]].name,
            action_type=action["action"],
            result="submitted",
        ))
    for vote in room.vote_history:
        db.session.add(VoteRecord(
            game_id=record.id,
            day=vote["day"],
            voter_name=room.players[vote["voter_id"]].name,
            target_name=room.players[vote["target_id"]].name,
            secret=vote.get("secret", False),
        ))
    db.session.flush()
    for player in room.players.values():
        if player.conductor:
            continue  # the conducting host is not a player; nothing to record
        won = player.id in room.winners
        profile = PlayerProfile.query.filter_by(display_name=player.name).first()
        if not profile:
            profile = PlayerProfile(display_name=player.name)
            db.session.add(profile)
            db.session.flush()
        profile.games_played += 1
        if won:
            profile.games_won += 1
            profile.current_win_streak += 1
            profile.longest_win_streak = max(profile.longest_win_streak, profile.current_win_streak)
        else:
            profile.games_lost += 1
            profile.current_win_streak = 0
        stat = PlayerStatistic.query.filter_by(profile_id=profile.id, role=player.role, faction=player.faction).first()
        if not stat:
            stat = PlayerStatistic(profile_id=profile.id, role=player.role, faction=player.faction,
                                    games=0, wins=0, kills=0, deaths=0, votes_received=0,
                                    successful_investigations=0, successful_protections=0,
                                    vampire_conversions=0, jester_wins=0)
            db.session.add(stat)
        stat.games += 1
        stat.wins += 1 if won else 0
        for key, value in player.stats.items():
            if hasattr(stat, key):
                setattr(stat, key, getattr(stat, key) + value)
        _award_achievements(db.session, profile, player, room, record.id)
        db.session.add(GamePlayerRecord(
            game_id=record.id,
            player_name=player.name,
            role=ROLES[player.role].name if player.role else "Unassigned",
            faction=player.faction or "Unassigned",
            outcome="won" if won else "lost",
            objective_complete=player.objective_complete,
        ))
        for entry in player.journal:
            db.session.add(PlayerJournalRecord(game_id=record.id, player_name=player.name, entry=entry))
        db.session.add(PlayerNoteRecord(game_id=record.id, player_name=player.name, note=player.private_notes))
        db.session.add(LastWillRecord(game_id=record.id, player_name=player.name, will_text=player.last_will))
        db.session.add(SecretObjectiveRecord(game_id=record.id, player_name=player.name, objective=player.objective, completed=player.objective_complete))
    for event in room.history:
        actor = room.players[event.actor].name if event.actor in room.players else None
        target = room.players[event.target].name if event.target in room.players else None
        db.session.add(GameEventRecord(
            game_id=record.id,
            event_type=event.event_type,
            phase=event.phase,
            night=event.night,
            day=event.day,
            actor_name=actor,
            target_name=target,
            result=event.result,
        ))
    db.session.commit()
    return record
