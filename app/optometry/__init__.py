"""Optometry Clinical Blueprint (`optometry_bp`)."""
from flask import Blueprint

optometry_bp = Blueprint("optometry", __name__)

from . import routes  # noqa: E402, F401
