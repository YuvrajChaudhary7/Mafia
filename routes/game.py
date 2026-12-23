from flask import Blueprint, render_template


game_bp = Blueprint("game", __name__)


@game_bp.get("/game/<code>")
def game_screen(code):
    return render_template("game.html", code=code.upper())
