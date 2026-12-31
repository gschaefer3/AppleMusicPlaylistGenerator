#!/usr/bin/env python3
"""Print an Apple Music developer token. Needs APPLE_TEAM_ID and APPLE_KEY_ID (env or .env)."""
# pip install -r requirements.txt
import jwt, os, time
from playlist import load_env

load_env()
team, kid = os.getenv("APPLE_TEAM_ID"), os.getenv("APPLE_KEY_ID")
if not (team and kid):
    raise SystemExit("Set APPLE_TEAM_ID and APPLE_KEY_ID in .env")
key = open(f"AuthKey_{kid}.p8").read()
now = int(time.time())
print(jwt.encode(
    {"iss": team, "iat": now, "exp": now + 15777000},  # max ~6 months
    key, algorithm="ES256", headers={"kid": kid},
))
