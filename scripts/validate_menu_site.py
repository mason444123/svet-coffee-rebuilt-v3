#!/usr/bin/env python3
"""Fast structural checks for the Svet coffee site."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
CSS = ROOT / "assets" / "styles.css"
APP = ROOT / "assets" / "app.js"
CONFIG = ROOT / "assets" / "config.js"
MENU = ROOT / "data" / "menu.json"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def validate_files() -> None:
    for path in (INDEX, CSS, APP, CONFIG, MENU):
        require(path.is_file(), f"missing {path.relative_to(ROOT)}")


def validate_menu() -> tuple[int, int]:
    try:
        data = json.loads(MENU.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"invalid data/menu.json: {error}")

    categories = data.get("categories")
    require(isinstance(categories, list) and categories, "categories must be a non-empty list")
    seen: set[str] = set()
    item_count = 0

    for category in categories:
        require(isinstance(category, dict), "every category must be an object")
        category_id = category.get("id")
        require(isinstance(category_id, str) and category_id, "category id is required")
        require(category_id not in seen, f"duplicate category id: {category_id}")
        seen.add(category_id)
        require(isinstance(category.get("name"), str) and category["name"], f"{category_id}: name is required")
        items = category.get("items")
        require(isinstance(items, list) and items, f"{category_id}: items must be a non-empty list")
        item_count += len(items)
        for item in items:
            require(isinstance(item.get("name"), str) and item["name"], f"{category_id}: item name is required")
            has_price = isinstance(item.get("price"), (int, float)) and item["price"] > 0
            prices = item.get("prices")
            has_prices = isinstance(prices, list) and bool(prices) and all(isinstance(value, (int, float)) and value > 0 for value in prices)
            require(has_price ^ has_prices, f"{category_id}/{item['name']}: use price or prices")

    extras = data.get("extras", [])
    require(isinstance(extras, list), "extras must be a list")
    contest = data.get("contest")
    require(isinstance(contest, dict), "contest data is required")
    contest_items = contest.get("items")
    require(isinstance(contest_items, list) and len(contest_items) == 3, "contest must contain three drinks")
    require(contest.get("mechanicsKnown") is True, "contest mechanics must be confirmed")
    require(isinstance(contest.get("rules"), list) and len(contest["rules"]) == 3, "contest must contain three rules")
    for item in contest_items:
        require(isinstance(item.get("name"), str) and item["name"], "contest item name is required")
        require(isinstance(item.get("price"), (int, float)) and item["price"] > 0, "contest item price is required")
    return len(categories), item_count


def validate_markup() -> None:
    html = INDEX.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    app = APP.read_text(encoding="utf-8")

    for fragment in ("assets/styles.css", "assets/config.js", "assets/app.js", "data-site-intro", "data-menu-rail", "data-quick-form", "data-open-contest", "contestDialog", "cartDialog", "successDialog"):
        require(fragment in html, f"index.html is missing {fragment}")

    for forbidden in ("cdn.tailwindcss.com", "fonts.googleapis.com", "material-symbols"):
        require(forbidden not in html.lower(), f"external dependency remains: {forbidden}")

    for contract in ("fetch('data/menu.json'", "localStorage", "showModal", "SVET_CONFIG", "prefers-reduced-motion", "initScrollMedia", "pointerdown", "size-picker", "extra-toggle", "attachBackdropClose"):
        require(contract in app or contract in css, f"interface contract missing: {contract}")

    require(".innerHTML" not in app, "app.js must not assign menu data through innerHTML")

    local_refs = set(re.findall(r'(?:src|href)=["\']((?:assets|data)/[^"\'?#]+)', html))
    local_refs.update(re.findall(r"(?:image|src):\s*['\"]((?:assets|data)/[^'\"]+)", app))
    local_refs.update({
        "assets/contest-blueberry.webp",
        "assets/contest-raspberry-pistachio.webp",
        "assets/contest-peach-passionfruit.webp",
    })
    for ref in sorted(local_refs):
        require((ROOT / ref).is_file(), f"broken local reference: {ref}")


def main() -> int:
    validate_files()
    categories, items = validate_menu()
    validate_markup()
    print(f"PASS: {categories} categories, {items} products, static contracts valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
