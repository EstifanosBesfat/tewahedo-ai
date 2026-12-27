"""Keep tests away from the real list of testers: every run gets its own empty folder."""

import os
import tempfile

os.environ["TEWAHEDO_STATE_DIR"] = tempfile.mkdtemp(prefix="tewahedo-tests-")
for name in ("TEWAHEDO_REQUIRE_INVITE", "TEWAHEDO_DATABASE_URL"):
    os.environ.pop(name, None)
