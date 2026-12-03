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


def _game_icon_urls(game: dict) -> list[str]:
    """Resolve candidate icon URLs for a game.

    Steam's img_icon_url has appeared as an absolute URL, a root-relative path
    (/steam/apps/<appid>/<hash>.jpg) or missing — handle all three, falling
    back to the app's header capsule on the Steam CDN.
    """
    appid = game.get("appid")
    candidates = []

    raw = (game.get("img_icon_url") or "").strip()
    if raw.startswith(("http://", "https://")):
        candidates.append(raw)
    elif raw.startswith("/") and appid:
        candidates.append(f"https://cdn.cloudflare.steamstatic.com{raw}")
    elif raw and appid:
        candidates.append(f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/{raw}")
    if appid:
        candidates.append(
            f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"
        )
    return candidates


def _embed_game_icon(game: dict) -> str | None:
    """Try each candidate URL for a game icon until one downloads."""
    for url in _game_icon_urls(game):
        uri = _embed_image(url)
        if uri:
            return uri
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

    # Account level, XP progress and badges (incl. rarity/scarcity)
    try:
        resp = _get("IPlayerService/GetBadges/v1/",
                    steamid=steam_id).get("response", {})
        level = resp.get("player_level")
        badge_list = resp.get("badges", [])
        badge_count = len(badge_list)
        xp = {
            "total": resp.get("player_xp"),
            "level_need": resp.get("player_xp_needed_current_level"),
            "to_level_up": resp.get("player_xp_needed_to_level_up"),
        }
        print(f"  → Level {level}, {badge_count} badges, XP {xp['total']}")
    except Exception as e:
        print(f"  ⚠️  Badges unavailable ({e})", file=sys.stderr)
        level = None
        badge_count = None
        badge_list = []
        xp = {}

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
    game_names = {g.get("appid"): g.get("name") for g in games if g.get("appid")}
    top = sorted((g for g in games if g.get("playtime_forever", 0) > 0),
                 key=lambda g: -g["playtime_forever"])[:15]
    print(f"  → Owned games: {game_count}, top: {len(top)}")

    # Inline images (avatars / game icons) as base64 data URIs
    profile["avatar_uri"] = _embed_image(profile.get("avatarfull"))
    icon_cache: dict = {}
    for g in recent + top:
        appid = g.get("appid")
        if appid not in icon_cache:
            icon_cache[appid] = _embed_game_icon(g)
        g["icon_uri"] = icon_cache[appid]

    return {
        "profile": profile,
        "level": level,
        "badge_count": badge_count,
        "badges": badge_list,
        "xp": xp,
        "game_names": game_names,
        "game_count": game_count,
        "recent": recent,
        "top": top,
    }
