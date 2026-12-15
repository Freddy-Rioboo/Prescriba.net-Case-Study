"""Mail Port & Simulated Sandbox Outbox Adapter.

Replaces live SMTP delivery in the public demo so recruiters can test Patient Portal
token generation and inspect outgoing clinical notifications right inside the browser.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading


@dataclass
class MailMessage:
    recipient: str
    subject: str
    body_text: str
    action_url: str = ""
    token_preview: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class MailPort(ABC):
    @abstractmethod
    def send(self, message: MailMessage) -> None:
        """Deliver or capture an outgoing notification."""


class SandboxOutboxAdapter(MailPort):
    """Thread-safe in-memory outbox viewable in the Demo Sandbox UI."""

    def __init__(self, max_items: int = 30) -> None:
        self._lock = threading.Lock()
        self._messages: list[MailMessage] = []
        self._max_items = max_items

    def send(self, message: MailMessage) -> None:
        with self._lock:
            self._messages.insert(0, message)
            del self._messages[self._max_items :]

    def list_messages(self) -> list[MailMessage]:
        with self._lock:
            return list(self._messages)

    def clear(self) -> None:
        with self._lock:
            self._messages.clear()


sandbox_outbox = SandboxOutboxAdapter()
