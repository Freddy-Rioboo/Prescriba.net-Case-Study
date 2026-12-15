"""Waiting Room Blueprint (`waiting_room_bp`)."""
from flask import Blueprint

waiting_room_bp = Blueprint("waiting_room", __name__)

from . import routes  # noqa: E402, F401
