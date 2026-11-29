"""Private byte-store contracts. No cloud SDK or external network calls."""

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4


@dataclass(frozen=True)
class ObjectMetadata:
    size: int
    checksum: str


class PrivateObjectStore(Protocol):
    provider: str

    def store(self, key: str, data: bytes) -> None: ...
    def retrieve(self, key: str) -> bytes: ...
    def inspect(self, key: str) -> ObjectMetadata: ...
    def delete_object(self, *, storage_key: str) -> None: ...
    def quarantine(self, key: str) -> None: ...


class PrivateS3Storage(PrivateObjectStore, Protocol):
    """Interface only: require private ACL, encryption, bounded IO and signed GETs.

    An approved implementation must verify signatures, endpoint policy and no public
    access with its provider before being enabled. No implementation is shipped.
    """

    def authorize_download(self, key: str, expires_seconds: int) -> str: ...


class PrivateCloudinaryImages(PrivateObjectStore, Protocol):
    """Interface only, for authenticated image assets, never general private PDFs."""

    def safe_thumbnail(self, key: str, width: int, height: int) -> bytes: ...


def validate_key(key: str) -> None:
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise ValueError("Invalid private object key")


class MemoryObjectStore:
    """Deterministic isolated test adapter. Never selected by runtime configuration."""

    provider = "test"

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.quarantined: set[str] = set()

    def store(self, key: str, data: bytes) -> None:
        validate_key(key)
        if key in self.objects:
            raise FileExistsError("Object already registered")
        self.objects[key] = data

    def retrieve(self, key: str) -> bytes:
        validate_key(key)
        if key in self.quarantined or key not in self.objects:
            raise FileNotFoundError("Object unavailable")
        return self.objects[key]

    def inspect(self, key: str) -> ObjectMetadata:
        data = self.retrieve(key)
        return ObjectMetadata(len(data), hashlib.sha256(data).hexdigest())

    def delete_object(self, *, storage_key: str) -> None:
        validate_key(storage_key)
        self.objects.pop(storage_key, None)
        self.quarantined.discard(storage_key)

    def quarantine(self, key: str) -> None:
        validate_key(key)
        self.quarantined.add(key)


class LocalObjectStore:
    """Private local directory, opaque keys, exclusive creation and no static mount.

    The directory must be dedicated, outside web roots, owned by the API OS user.
    Reject symlinks with O_NOFOLLOW, including quarantine markers. A malicious OS
    administrator is outside this adapter's trust boundary.
    """

    provider = "local"

    def __init__(self, root: Path):
        if root.is_symlink():
            raise ValueError("Media directory cannot be a symlink")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root = root.resolve()
        os.chmod(self.root, 0o700)

    def _path(self, key: str) -> Path:
        validate_key(key)
        return self.root / key

    def store(self, key: str, data: bytes) -> None:
        path = self._path(key)
        try:
            with os.fdopen(
                os.open(
                    path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
                ),
                "wb",
            ) as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
        except FileExistsError:
            raise
        except OSError:
            path.unlink(missing_ok=True)
            raise

    def retrieve(self, key: str) -> bytes:
        path = self._path(key)
        if path.with_suffix(".quarantine").exists():
            raise FileNotFoundError("Object unavailable")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as source:
            data = source.read(10 * 1024 * 1024 + 1)
            if len(data) > 10 * 1024 * 1024:
                raise OSError("Private object exceeds the safety limit")
            return data

    def inspect(self, key: str) -> ObjectMetadata:
        data = self.retrieve(key)
        return ObjectMetadata(len(data), hashlib.sha256(data).hexdigest())

    def delete_object(self, *, storage_key: str) -> None:
        path = self._path(storage_key)
        path.unlink(missing_ok=True)
        path.with_suffix(".quarantine").unlink(missing_ok=True)

    def quarantine(self, key: str) -> None:
        path = self._path(key).with_suffix(".quarantine")
        with os.fdopen(
            os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "wb"
        ):
            pass


def new_object_key() -> str:
    return uuid4().hex
