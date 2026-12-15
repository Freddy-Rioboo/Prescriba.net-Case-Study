"""Pediatrics Clinical Blueprint (`pediatria_bp`)."""
from flask import Blueprint

pediatria_bp = Blueprint("pediatria", __name__)

from . import routes  # noqa: E402, F401
