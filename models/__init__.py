from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()

from .player import PlayerProfile, PlayerStatistic, Achievement, PlayerAchievement  # noqa: E402,F401
from .game import GameRecord, GamePlayerRecord  # noqa: E402,F401
from .actions import GameActionRecord, VoteRecord  # noqa: E402,F401
from .history import GameEventRecord, PlayerJournalRecord, PlayerNoteRecord, LastWillRecord, SecretObjectiveRecord  # noqa: E402,F401
