#!/usr/bin/env python3
"""Fetch Steam profile, recent games and all-time top games via Steam Web API."""

import base64
import os
import sys

import requests

API = "https://api.steampowered.com"


def _get(path: str, **params) -> dict:
    key = os.environ.get("STEAM_API_KEY", "")
    if not key:
        sys.exit("❌ STEAM_API_KEY is not set")
    params = {"key": key, **params}
    resp = requests.get(f"{API}/{path}", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _embed_image(url: str) -> str | None:
    """Download an image and return an inline data URI (SVG cannot mix http + img)."""
    if not url:
        return None
    try:
        resp = requests.get(
            url, timeout=30,
            headers={"User-Agent": "Abyss-PlayerEG-profile-readme/1.0"},
        )
        resp.raise_for_status()
        mime = "image/png" if url.lower().endswith(".png") else "image/jpeg"
        b64 = base64.b64encode(resp.content).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception as e:
        print(f"  ⚠️  Image skipped ({url[:80]} → {e})", file=sys.stderr)
        return None


def fetch(steam_id: str) -> dict:
    print(f"🎮 Fetching Steam data for {steam_id}...")

    # Profile: display name, avatar, account creation (online state intentionally unused)
    summaries = _get("ISteamUser/GetPlayerSummaries/v2/", steamids=steam_id)
    players = summaries.get("response", {}).get("players", [])
    if not players:
        sys.exit("❌ Steam profile not found (check STEAM_ID / profile visibility)")
    profile = players[0]
    print("  → Profile OK")

    # Account level
    try:
        badges = _get("IPlayerService/GetBadges/v1/", steamid=steam_id)
        level = badges.get("response", {}).get("player_level")
    except Exception as e:
        print(f"  ⚠️  Level unavailable ({e})", file=sys.stderr)
        level = None

    # Recently played (last 2 weeks, max 5)
    recent_resp = _get("IPlayerService/GetRecentlyPlayedGames/v1/",
                       steamid=steam_id, count=5)
    recent = recent_resp.get("response", {}).get("games", [])
    recent.sort(key=lambda g: -g.get("playtime_2weeks", 0))
    print(f"  → Recent games: {len(recent)}")

    # All-time owned games with playtime
    owned_resp = _get("IPlayerService/GetOwnedGames/v1/",
                      steamid=steam_id, include_appinfo=1,
                      include_played_free_games=1)
    games = owned_resp.get("response", {}).get("games", [])
    game_count = owned_resp.get("response", {}).get("game_count", len(games))
    top = sorted((g for g in games if g.get("playtime_forever", 0) > 0),
                 key=lambda g: -g["playtime_forever"])[:5]
    print(f"  → Owned games: {game_count}, top played: {len(top)}")

    # Inline avatar as a base64 data URI (game icons intentionally omitted)
    profile["avatar_uri"] = _embed_image(profile.get("avatarfull"))

    return {
        "profile": profile,
        "level": level,
        "game_count": game_count,
        "recent": recent,
        "top": top,
    }
