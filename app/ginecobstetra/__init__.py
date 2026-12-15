"""Perinatology / Maternal-Fetal Clinical Blueprint (`ginecobstetra_bp`)."""
from flask import Blueprint

ginecobstetra_bp = Blueprint("ginecobstetra", __name__)

from . import routes  # noqa: E402, F401
