"""Core Blueprint: Authentication, 1-Click Recruiter Demo, Dashboard, Patients, Sandbox Controls."""
from flask import Blueprint

core_bp = Blueprint("core", __name__)

from . import routes  # noqa: E402, F401
