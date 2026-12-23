from datetime import datetime, timezone
from . import db


class GameActionRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    night = db.Column(db.Integer)
    phase = db.Column(db.String(80))
    actor_name = db.Column(db.String(80))
    target_name = db.Column(db.String(80))
    action_type = db.Column(db.String(80))
    result = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class VoteRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game_record.id"))
    day = db.Column(db.Integer)
    voter_name = db.Column(db.String(80))
    target_name = db.Column(db.String(80))
    secret = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
