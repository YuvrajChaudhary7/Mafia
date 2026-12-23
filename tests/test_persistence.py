import unittest
from datetime import datetime, timedelta, timezone

from flask import Flask

from models import db
from models.game import GamePlayerRecord, GameRecord
from models.player import PlayerProfile, PlayerStatistic
from sockets.events import persist_completed_game
from game.state import Player, Room


class PersistenceTests(unittest.TestCase):
    def test_completed_game_updates_history_and_player_stats(self):
        test_app = Flask("mafia-persistence-test")
        test_app.config.update(
            SQLALCHEMY_DATABASE_URI="sqlite://",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(test_app)

        with test_app.app_context():
            db.create_all()
            room = Room(code="SAVE1")
            started = datetime.now(timezone.utc) - timedelta(minutes=6)
            ended = datetime.now(timezone.utc)
            player = Player(id="winner", name="Test Winner", sid=None, host=True, role="doctor", faction="Town")
            player.stats["successful_protections"] = 1
            player.journal.append("You protected a player.")
            room.players[player.id] = player
            room.started_at = started.isoformat()
            room.ended_at = ended.isoformat()
            room.winning_faction = "Town"
            room.winners = [player.id]
            room.log("win", "Town wins")

            record = persist_completed_game(room)

            self.assertIsNotNone(record.id)
            self.assertEqual(record.player_count, 1)
            self.assertEqual(GameRecord.query.count(), 1)
            self.assertEqual(GamePlayerRecord.query.count(), 1)
            self.assertEqual(GamePlayerRecord.query.one().outcome, "won")
            profile = PlayerProfile.query.filter_by(display_name="Test Winner").one()
            self.assertEqual((profile.games_played, profile.games_won), (1, 1))
            stat = PlayerStatistic.query.filter_by(profile_id=profile.id, role="doctor").one()
            self.assertEqual(stat.successful_protections, 1)

            db.session.remove()


if __name__ == "__main__":
    unittest.main()
