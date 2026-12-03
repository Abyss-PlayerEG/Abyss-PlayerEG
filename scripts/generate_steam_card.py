#!/usr/bin/env python3
"""Generate the Steam games panel (workflow entry point).

Pipeline: fetch Steam Web API data → render SVG.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from steam_card.fetch import fetch
from steam_card.render import render


def main():
    steam_id = os.environ.get("STEAM_ID") or "76561199212492626"
    output_dir = os.environ.get("OUTPUT_DIR", "img")
    title = os.environ.get("GITHUB_USERNAME", "Abyss-PlayerEG")

    print(f"🎮 Generating Steam panel for {steam_id}...")

    data = fetch(steam_id)
    svg = render(title, data)

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "steam.svg")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"  ✅ {output_path}")
    print("🎉 Done!")


if __name__ == "__main__":
    main()
