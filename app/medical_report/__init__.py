"""Medical Reports Blueprint (`medical_report_bp`) with nh3 Stored-XSS protection ([SEC-01])."""
from flask import Blueprint

medical_report_bp = Blueprint("medical_report", __name__)

from . import routes  # noqa: E402, F401
