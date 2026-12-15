"""Ports & Adapters isolating external infrastructure (Storage, Mail, Sandbox Reset)."""
from .mail import MailMessage, MailPort, SandboxOutboxAdapter, sandbox_outbox
from .storage import LocalSandboxStorage, S3CompatibleR2Storage, StoragePort, default_storage

__all__ = [
    "MailMessage",
    "MailPort",
    "SandboxOutboxAdapter",
    "sandbox_outbox",
    "StoragePort",
    "LocalSandboxStorage",
    "S3CompatibleR2Storage",
    "default_storage",
]
