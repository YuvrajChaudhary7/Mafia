from flask import Blueprint, render_template


lobby_bp = Blueprint("lobby", __name__)


@lobby_bp.get("/")
def index():
    return render_template("index.html")


@lobby_bp.get("/room/<code>")
def lobby(code):
    return render_template("lobby.html", code=code.upper())
