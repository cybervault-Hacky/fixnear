"""Private container readiness check; fixed failure output, no credentials/URLs."""

import os
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

try:
    host = urlsplit(os.environ["BACKEND_URL"]).netloc
    request = Request("http://127.0.0.1:8000/api/v1/ready", headers={"Host": host})
    with urlopen(request, timeout=4) as response:
        healthy = response.status == 200
except (KeyError, ValueError, OSError):
    healthy = False
sys.exit(0 if healthy else 1)
