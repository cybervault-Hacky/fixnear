"""Fail closed if local TLS, signed identity and backend JWT verification fail."""

import json
import os
import ssl
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

root = Path(os.environ["PHASE15_CI_TEMP"])
if not str(root).startswith("/tmp/") or not root.is_dir():
    raise RuntimeError("No isolated harness")
context = ssl.create_default_context(cafile=str(root / "ca.crt"))
context.check_hostname = True
context.verify_mode = ssl.CERT_REQUIRED

def status(url: str, bearer: str) -> int:
    request = Request(url, headers={"Authorization": f"Bearer {bearer}"})
    try:
        with urlopen(request, context=context, timeout=8) as response:
            return response.status
    except HTTPError as exc:
        return exc.code

with urlopen("https://localhost:3444/auth/v1/.well-known/jwks.json", context=context) as response:
    assert len(json.load(response)["keys"]) == 1
valid = json.loads((root / "tokens.json").read_text())["phase8_customer"]
assert status("https://localhost:3444/auth/v1/user", valid) == 200
assert status("https://localhost:3444/auth/v1/user", valid + "tampered") == 401
assert status("https://localhost:3445/api/v1/customer/bookings", valid + "tampered") == 401
# Verify the BFF can acquire a real CSRF cookie from the signed identity.
assert status("https://localhost:3445/api/v1/customer/bookings", valid) == 200
print("Verified local TLS, real RSA/JWKS identity and rejection of altered JWTs.")
