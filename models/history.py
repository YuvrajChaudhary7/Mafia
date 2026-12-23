from datetime import datetime, timezone
from . import db


class GameEventRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    event_type = db.Column(db.String(80))
    phase = db.Column(db.String(80))
    night = db.Column(db.Integer)
    day = db.Column(db.Integer)
    actor_name = db.Column(db.String(80))
    target_name = db.Column(db.String(80))
    result = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class PlayerJournalRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    player_name = db.Column(db.String(80), nullable=False)
    entry = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class PlayerNoteRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    player_name = db.Column(db.String(80), nullable=False)
    note = db.Column(db.Text)


class LastWillRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    player_name = db.Column(db.String(80), nullable=False)
    will_text = db.Column(db.Text)


class SecretObjectiveRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    player_name = db.Column(db.String(80), nullable=False)
    objective = db.Column(db.Text)
    completed = db.Column(db.Boolean, default=False)
