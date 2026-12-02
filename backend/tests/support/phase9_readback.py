"""Guarded independent PostgreSQL/filesystem evidence, no private paths or values."""

import hashlib
import json
import os
import sys
from pathlib import Path
from uuid import UUID
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.models import ApplianceDocument, ApplianceServiceHistory, Booking

url = make_url(os.environ["FIXNEAR_PHASE9_DATABASE_URL"])
if (
    url.host
    or not (url.database or "").startswith("fixnear_test_")
    or not str(url.query.get("host", "")).startswith("/tmp/fixnear-")
):
    raise RuntimeError("Disposable socket DB only")
with Session(create_engine(url)) as session:
    booking = session.get(Booking, UUID(sys.argv[1]))
    document = session.get(ApplianceDocument, UUID(sys.argv[2]))
    history = session.scalar(
        select(ApplianceServiceHistory).where(
            ApplianceServiceHistory.booking_id == booking.id
        )
    )
    root = Path(os.environ["FIXNEAR_PHASE9_OBJECT_DIRECTORY"]).resolve()
    if not str(root).startswith("/tmp/fixnear-"):
        raise RuntimeError("Disposable object directory only")
    path = root / document.storage_key
    assert path.parent == root and path.is_file() and not path.is_symlink()
    content = path.read_bytes()
    print(
        json.dumps(
            dict(
                booking_id=str(booking.id),
                booking_status=booking.status,
                appliance_id=str(booking.appliance_id),
                history_booking_id=str(history.booking_id),
                history_appliance_id=str(history.appliance_id),
                history_source=history.source,
                document_id=str(document.id),
                document_appliance_id=str(document.appliance_id),
                document_warranty_id=str(document.warranty_id),
                document_status=document.status,
                provider=document.storage_provider,
                stored_bytes=len(content),
                stored_sha256=hashlib.sha256(content).hexdigest(),
                private_file_mode=oct(path.stat().st_mode & 0o777),
            )
        )
    )
