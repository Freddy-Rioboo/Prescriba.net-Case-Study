"""Patient Portal Blueprint (`patient_portal_bp`)."""
from flask import Blueprint

patient_portal_bp = Blueprint("patient_portal", __name__)

from . import routes  # noqa: E402, F401
