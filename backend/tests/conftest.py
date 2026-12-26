"""Test-suite setup."""

import os

# Several tests sign in as the demo admin/journalist. A real deployment never seeds them.
os.environ.setdefault("SCAMGUARD_SEED_DEMO_USERS", "true")
