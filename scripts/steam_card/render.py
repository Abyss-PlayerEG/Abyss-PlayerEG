#!/usr/bin/env python3
"""Render the Steam games panel as a Catppuccin Macchiato SVG card."""

import math
from datetime import datetime, timedelta, timezone

from stats_card.font import FONT_B64, FONT_FORMAT
from stats_card.icons import ICONS, UPM
from stats_card.render import (  # shared palette + helpers
    BASE,
    CRUST,
    GREEN,
    LAVENDER,
    MANTLE,
    OVERLAY0,
    PAD,
    PEACH,
    SKY,
    SUBTEXT0,
    SUBTEXT1,
    SURFACE0,
    SURFACE1,
    TEAL,
    TEXT,
    TITLE_H,
    W,
    YELLOW,
    _icon,
    _line,
    _text,
    _truncate,
    esc,
)

# 东八区 (Asia/Shanghai)
CST = timezone(timedelta(hours=8))

FONT_FACE = (
    "<style>"
    "@font-face{"
    "font-family:'JetBrainsMono Nerd Font';"
    f"src:url(data:font/{FONT_FORMAT};base64,{FONT_B64}) format('{FONT_FORMAT}');"
    "font-weight:400;font-style:normal;"
    "}"
    "</style>"
)

MONO = "'JetBrainsMono Nerd Font', Menlo, Monaco, monospace"

IC_CALENDAR = "calendar"
IC_STAR = "star"
IC_USERS = "users"

# Special (non-game) badgeid → name, scraped from the public badges page.
# Game badges are resolved via appid → GetOwnedGames name instead.
SPECIAL_BADGES = {
    1: "Years of Service",
    2: "Community Leader",
    13: "Power Player",
    48: "Community Contributor - Legacy",
    64: "Steam Replay 2022",
    66: "Steam Replay 2023",
    67: "Steam Awards Nomination Committee 2024",
    68: "Steam Replay 2024",
}

ROW_H = 26      # game row pitch
ICON_SZ = 18    # inline game icon size
NAME_W = 210    # name column width (icon excluded)
PCT_W = 60      # hours column width
PITCH = 9       # block bar pitch (block 7 + gap 2)


def _fit(s, avail_px: int, size: int = 12) -> str:
    """Truncate to what fits in avail_px pixels (monospace), with an ellipsis."""
    s = str(s)
    max_chars = max(4, int((avail_px - 6) / (size * 0.6)))
    return s if len(s) <= max_chars else s[: max_chars - 1] + "…"


def _fmt_hours(minutes: int) -> str:
    """Steam playtime is minutes → human friendly hours."""
    if minutes >= 60:
        return f"{minutes / 60:,.1f} h"
    return f"{minutes} m"


def _hours_text(x, y, minutes, anchor="end"):
    return _text(x, y, _fmt_hours(minutes), SUBTEXT1, 11, anchor=anchor)


def _block_bar(x, y, pct, color, avail_w):
    """Block-character bar (same style as the language bars on the stats card)."""
    n_blocks = max(10, int(avail_w / PITCH))
    filled = max(1, round(pct / 100 * n_blocks)) if pct > 0 else 0
    parts = []
    for b in range(n_blocks):
        bx = x + b * PITCH
        fill = color if b < filled else SURFACE0
        parts.append(f'<rect x="{bx:.1f}" y="{y - 9}" width="7" height="11" rx="1" fill="{fill}"/>')
    return parts


def _section(y, icon, title, total):
    """Section header: icon + title on the left, total on the right."""
    parts = [_line(PAD, y, W - PAD)]
    y += 22
    parts.append(_icon(PAD, y, icon, 12, SUBTEXT0))
    parts.append(_text(PAD + 22, y, esc(title), SUBTEXT0, 12))
    if total:
        parts.append(_text(W - PAD, y, esc(total), GREEN, 12, weight="700", anchor="end"))
    return y + 6, parts


def _game_row(y, game, bar_x, bar_avail, max_minutes, color, key="playtime_forever"):
    """One game row: icon + name (pixel-fitted) + block bar + hours."""
    parts = []
    minutes = game.get(key, 0)
    pct = minutes / max_minutes * 100

    icon_uri = game.get("icon_uri")
    if icon_uri:
        parts.append(
            f'<image href="{icon_uri}" x="{PAD}" y="{y - 14}" width="{ICON_SZ}" '
            f'height="{ICON_SZ}" preserveAspectRatio="xMidYMid slice"/>'
        )
    else:
        parts.append(
            f'<rect x="{PAD}" y="{y - 14}" width="{ICON_SZ}" height="{ICON_SZ}" '
            f'rx="3" fill="{SURFACE1}"/>'
        )

    nx = PAD + ICON_SZ + 8
    name = _fit(game.get("name", ""), bar_x - nx - 8)
    parts.append(_text(nx, y, esc(name), TEXT, 12))
    parts += _block_bar(bar_x, y, pct, color, bar_avail)
    parts.append(_hours_text(W - PAD, y, minutes))
    return y, parts


def _xp_pct(level, to_level_up):
    """Progress % toward the next Steam level.

    Steam charges 100 XP per level for 1-10, +100 every 10 levels after,
    i.e. advancing from L to L+1 costs 100 * ceil((L+1)/10). Verified against
    the profile page: L37 → 400 XP needed, 154 remaining → 62%.
    """
    if level is None or to_level_up is None or to_level_up < 0:
        return None
    need = 100 * math.ceil((level + 1) / 10)
    pct = (need - to_level_up) / need * 100
    return max(0.0, min(100.0, pct))


def _badge_name(badge, game_names):
    """Resolve a display name: game badge → app name, special badge → map."""
    appid = badge.get("appid")
    if appid:
        return game_names.get(appid) or f"App {appid}"
    return SPECIAL_BADGES.get(badge.get("badgeid"), f"Badge #{badge.get('badgeid')}")


def render(username: str, data: dict) -> str:
    profile = data["profile"]
    level = data.get("level")
    game_count = data.get("game_count", 0)
    recent = data.get("recent", [])
    top = data.get("top", [])
    now = datetime.now(CST)

    name = profile.get("personaname") or username
    steam_id = profile.get("steamid", "")
    created = profile.get("timecreated")
    joined = datetime.fromtimestamp(created, CST).strftime("%Y-%m-%d") if created else None

    # ── Header: avatar + identity (online state intentionally omitted) ──
    parts = []
    av_size = 56
    av_x, av_y = PAD, TITLE_H + 14
    avatar_uri = profile.get("avatar_uri")
    if avatar_uri:
        cid = "steamAvatar"
        parts.append(
            f'<clipPath id="{cid}"><rect x="{av_x}" y="{av_y}" '
            f'width="{av_size}" height="{av_size}" rx="8"/></clipPath>'
        )
        parts.append(
            f'<image href="{avatar_uri}" x="{av_x}" y="{av_y}" width="{av_size}" '
            f'height="{av_size}" preserveAspectRatio="xMidYMid slice" '
            f'clip-path="url(#{cid})"/>'
        )
    else:
        parts.append(
            f'<rect x="{av_x}" y="{av_y}" width="{av_size}" height="{av_size}" '
            f'rx="8" fill="{SURFACE1}"/>'
        )

    tx = av_x + av_size + 16
    parts.append(_text(tx, av_y + 24, esc(name), GREEN, 17, weight="700"))
    meta = f"Steam · {steam_id}"
    if level is not None:
        meta += f" · Level {level}"
    if game_count:
        meta += f" · {game_count} games"
    if data.get("badge_count") is not None:
        meta += f" · {data['badge_count']} badges"
    if joined:
        meta += f" · Since {joined}"
    parts.append(_text(tx, av_y + 46, esc(_truncate(meta, 80)), SUBTEXT0, 11))

    # Top-right timestamp (UTC+8)
    parts.append(_text(W - PAD, TITLE_H + 30, "UTC+8 · LAST UPDATED", OVERLAY0, 10, anchor="end"))
    parts.append(_text(W - PAD, TITLE_H + 50, now.strftime("%Y-%m-%d %H:%M:%S"), SKY, 14,
                       weight="700", anchor="end"))

    # ── Steam level + XP progress bar (full width, under the header) ──
    xp = data.get("xp") or {}
    pct = _xp_pct(level, xp.get("to_level_up"))
    if pct is not None:
        xp_y = av_y + av_size + 26
        parts.append(_text(PAD, xp_y, f"Level {level}", LAVENDER, 12, weight="700"))
        xp_bar_x = PAD + 76
        xp_avail = W - PAD - 210 - xp_bar_x
        parts += _block_bar(xp_bar_x, xp_y, pct, LAVENDER, xp_avail)
        n_blocks = max(10, int(xp_avail / PITCH))
        parts.append(_text(xp_bar_x + n_blocks * PITCH + 10, xp_y, f"{pct:.0f}%",
                           SUBTEXT1, 11, weight="700"))
        bits = []
        if xp.get("total") is not None:
            bits.append(f"XP {xp['total']:,}")
        if xp.get("to_level_up") is not None:
            bits.append(f"{xp['to_level_up']} to Level {level + 1}")
        if bits:
            parts.append(_text(W - PAD, xp_y, esc(" · ".join(bits)), SUBTEXT0, 11,
                               anchor="end"))
        y = xp_y + 26
    else:
        y = TITLE_H + 84

    # ── Recently Played · Last 2 Weeks ──
    recent_total = sum(g.get("playtime_2weeks", 0) for g in recent)
    y, hdr = _section(y, IC_CALENDAR, "Recently Played · Last 2 Weeks",
                      _fmt_hours(recent_total) if recent else None)
    parts += hdr

    # Bar height = 2-week hours of each recently played game
    max_recent = max((g.get("playtime_2weeks", 0) for g in recent), default=0) or 1
    bar_x = PAD + ICON_SZ + 8 + NAME_W
    bar_avail = W - PAD - PCT_W - bar_x
    for g in recent:
        y += ROW_H
        y, row = _game_row(y, g, bar_x, bar_avail, max_recent, TEAL,
                           key="playtime_2weeks")
        parts += row

    # ── All-Time Favorites ──
    y += 12
    top_total = sum(g.get("playtime_forever", 0) for g in top)
    y, hdr = _section(y, IC_STAR, "All-Time Favorites · Top 15",
                      _fmt_hours(top_total) if top else None)
    parts += hdr

    max_all = max((g.get("playtime_forever", 0) for g in top), default=0) or 1
    for g in top:
        y += ROW_H
        y, row = _game_row(y, g, bar_x, bar_avail, max_all, PEACH)
        parts += row

    # ── Rarest Badges (by scarcity = global holders, ascending) ──
    badges = data.get("badges") or []
    game_names = data.get("game_names") or {}
    rare = sorted((b for b in badges if b.get("scarcity")),
                  key=lambda b: b["scarcity"])[:5]
    if rare:
        y += 12
        y, hdr = _section(y, IC_USERS, "Rarest Badges",
                          f"{data.get('badge_count') or len(badges)} badges")
        parts += hdr
        for b in rare:
            y += ROW_H
            bname = _badge_name(b, game_names)
            lvl = b.get("level") or 0
            label = f"{bname} · Lv.{lvl}" if lvl else bname
            parts.append(_text(PAD, y, esc(_fit(label, W - 2 * PAD - 170)), TEXT, 12))
            holders = f"{b['scarcity']:,} holders"
            parts.append(_text(W - PAD, y, esc(holders), SUBTEXT1, 11, anchor="end"))

    # ── Footer ──
    y += 16
    parts.append(_line(PAD, y, W - PAD))
    y += 20
    footer = f"{game_count} games owned · data from Steam Web API"
    parts.append(_text(PAD, y, esc(footer), SUBTEXT0, 10))
    parts.append(_text(W - PAD, y, "steamcommunity.com", OVERLAY0, 10, anchor="end"))

    h = int(y + 16)

    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" '
        f'aria-label="Steam games panel for {esc(name)}">',
        FONT_FACE,
        f'<rect width="{W}" height="{h}" rx="10" fill="{BASE}"/>',
        f'<path d="M0,10 A10,10 0 0 1 10,0 H{W - 10} A10,10 0 0 1 {W},10 '
        f'V{TITLE_H} H0 Z" fill="{MANTLE}"/>',
        f'<line x1="0" y1="{TITLE_H}" x2="{W}" y2="{TITLE_H}" stroke="{CRUST}" stroke-width="1"/>',
        f'<circle cx="16" cy="15" r="5" fill="#ed8796"/>',
        f'<circle cx="34" cy="15" r="5" fill="#eed49f"/>',
        f'<circle cx="52" cy="15" r="5" fill="#a6da95"/>',
        _text(W // 2, 19, f"{username} — steam", SUBTEXT1, 11, weight="600", anchor="middle"),
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="10" fill="none" '
        f'stroke="{CRUST}" stroke-width="1"/>',
    ]

    return "\n".join(head + parts + ["</svg>"])
