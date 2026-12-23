from datetime import datetime, timezone
from . import db


class PlayerProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    display_name = db.Column(db.String(80), unique=True, nullable=False, index=True)
    games_played = db.Column(db.Integer, default=0)
    games_won = db.Column(db.Integer, default=0)
    games_lost = db.Column(db.Integer, default=0)
    current_win_streak = db.Column(db.Integer, default=0)
    longest_win_streak = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    @property
    def win_rate(self):
        return 0 if self.games_played == 0 else round((self.games_won / self.games_played) * 100, 1)


class PlayerStatistic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("player_profile.id"), nullable=False)
    role = db.Column(db.String(50), nullable=False)
    faction = db.Column(db.String(50), nullable=False)
    games = db.Column(db.Integer, default=0)
    wins = db.Column(db.Integer, default=0)
    kills = db.Column(db.Integer, default=0)
    deaths = db.Column(db.Integer, default=0)
    votes_received = db.Column(db.Integer, default=0)
    successful_investigations = db.Column(db.Integer, default=0)
    successful_protections = db.Column(db.Integer, default=0)
    vampire_conversions = db.Column(db.Integer, default=0)
    jester_wins = db.Column(db.Integer, default=0)
    profile = db.relationship("PlayerProfile", backref="role_stats")


class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)


class PlayerAchievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("player_profile.id"), nullable=False)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievement.id"), nullable=False)
    awarded_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    profile = db.relationship("PlayerProfile", backref="achievements")
    achievement = db.relationship("Achievement")
