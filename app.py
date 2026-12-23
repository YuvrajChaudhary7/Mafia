import os

from flask import Flask
from flask_socketio import SocketIO

from config import Config
from models import db
from routes.lobby import lobby_bp
from routes.game import game_bp
from routes.profile import profile_bp
from sockets.lobby import register_lobby_sockets
from sockets.game import register_game_sockets


async_mode = os.environ.get("SOCKETIO_ASYNC_MODE")
if not async_mode:
    try:
        import eventlet  # noqa: F401
        async_mode = "eventlet"
    except ImportError:
        async_mode = "threading"


socketio = SocketIO(cors_allowed_origins="*", async_mode=async_mode)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    socketio.init_app(app)

    app.register_blueprint(lobby_bp)
    app.register_blueprint(game_bp)
    app.register_blueprint(profile_bp)

    with app.app_context():
        db.create_all()

    register_lobby_sockets(socketio)
    register_game_sockets(socketio)
    return app


app = create_app()


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
