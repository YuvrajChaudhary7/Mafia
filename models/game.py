from datetime import datetime, timezone
from . import db


class GameRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_code = db.Column(db.String(12), index=True)
    started_at = db.Column(db.DateTime)
    ended_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    duration_seconds = db.Column(db.Integer, default=0)
    player_count = db.Column(db.Integer, default=0)
    winner = db.Column(db.String(120))
    winning_faction = db.Column(db.String(80))
    settings_json = db.Column(db.JSON)


class GamePlayerRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"), nullable=False)
    player_name = db.Column(db.String(80), nullable=False)
    role = db.Column(db.String(80), nullable=False)
    faction = db.Column(db.String(80), nullable=False)
    outcome = db.Column(db.String(40), nullable=False)
    objective_complete = db.Column(db.Boolean, default=False)
    game = db.relationship("GameRecord", backref="players")
