"""Storage Port & Sandbox Adapters (Clean-Room abstraction of Cloudflare R2 / S3).

In production (`www.prescriba.net`), Prescriba uses `boto3` against Cloudflare R2 with
zero-egress pre-signed URLs and object cleanup on patient deletion ([SEC-05]).
In this public Case Study & Sandbox, `LocalSandboxStorage` stores ephemeral artifacts in memory
so zero external cloud credentials or buckets are required.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class StoragePort(ABC):
    """Abstract storage contract decouples clinical routes from cloud providers."""

    @abstractmethod
    def put_bytes(self, key: str, payload: bytes, content_type: str = "application/pdf") -> str:
        """Persist binary object and return its canonical storage key."""

    @abstractmethod
    def get_bytes(self, key: str) -> Optional[bytes]:
        """Retrieve binary object by key, or None if missing."""

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete an object by key (used for GDPR right-to-erasure cleanup [SEC-05])."""


class LocalSandboxStorage(StoragePort):
    """Ephemeral in-memory storage adapter for local SQLite and `demo.prescriba.net`."""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str]] = {}

    def put_bytes(self, key: str, payload: bytes, content_type: str = "application/pdf") -> str:
        self._objects[key] = (bytes(payload), content_type)
        return key

    def get_bytes(self, key: str) -> Optional[bytes]:
        item = self._objects.get(key)
        return item[0] if item else None

    def delete(self, key: str) -> bool:
        return self._objects.pop(key, None) is not None

    def clear(self) -> None:
        self._objects.clear()


class S3CompatibleR2Storage(StoragePort):
    """Reference adapter skeleton documenting how production injects Cloudflare R2 via `boto3`."""

    def __init__(self, bucket_name: str, endpoint_url: str) -> None:
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url

    def put_bytes(self, key: str, payload: bytes, content_type: str = "application/pdf") -> str:
        raise NotImplementedError("Cloudflare R2 adapter is disabled in Public Sandbox Mode.")

    def get_bytes(self, key: str) -> Optional[bytes]:
        raise NotImplementedError("Cloudflare R2 adapter is disabled in Public Sandbox Mode.")

    def delete(self, key: str) -> bool:
        raise NotImplementedError("Cloudflare R2 adapter is disabled in Public Sandbox Mode.")


default_storage = LocalSandboxStorage()
