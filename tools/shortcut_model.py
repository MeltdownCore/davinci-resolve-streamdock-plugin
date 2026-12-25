"""Load and normalise the DaVinci Resolve shortcut catalogue."""
from __future__ import annotations

import json
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

PAGE_FILES = [
    "global.json",
    "media.json",
    "cut.json",
    "edit-a.json",
    "edit-b.json",
    "fusion.json",
    "color-a.json",
    "color-b.json",
    "fairlight.json",
    "deliver.json",
]

MODIFIERS = {"Ctrl", "Alt", "Shift", "Win"}
META_KEYS = {"keys", "id", "name", "short", "note", "mac"}

# Every token the key senders understand.
LETTER_KEYS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
DIGIT_KEYS = set("0123456789")
FUNCTION_KEYS = {f"F{i}" for i in range(1, 25)}
PUNCT_KEYS = {",", ".", "/", "\\", ";", "'", "[", "]", "-", "=", "`"}
SPECIAL_KEYS = {
    "Space", "Enter", "Tab", "Backspace", "Delete", "Insert", "Home", "End",
    "PageUp", "PageDown", "Up", "Down", "Left", "Right", "Esc",
    "Numpad0", "Numpad1", "Numpad2", "Numpad3", "Numpad4", "Numpad5",
    "Numpad6", "Numpad7", "Numpad8", "Numpad9", "NumpadMultiply",
    "NumpadAdd", "NumpadSubtract", "NumpadDecimal", "NumpadDivide",
    "NumpadEnter", "MacCtrl",
}
ALLOWED_KEYS = MODIFIERS | LETTER_KEYS | DIGIT_KEYS | FUNCTION_KEYS | PUNCT_KEYS | SPECIAL_KEYS

# Short labels drawn inside the keycaps on the key pictures.
CAP_LABELS = {
    "Backspace": "Bksp",
    "Delete": "Del",
    "FwdDelete": "Fwd Del",
    "PageUp": "PgUp",
    "PageDown": "PgDn",
    "NumpadMultiply": "Num *",
    "NumpadAdd": "Num +",
    "NumpadSubtract": "Num -",
    "NumpadDecimal": "Num .",
    "NumpadDivide": "Num /",
    "NumpadEnter": "Num Enter",
    "Left": "\u2190",
    "Right": "\u2192",
    "Up": "\u2191",
    "Down": "\u2193",
    "Esc": "Esc",
    "Enter": "Enter",
    "Space": "Space",
    "Tab": "Tab",
    "Win": "Win",
}
for _n in range(10):
    CAP_LABELS[f"Numpad{_n}"] = f"Num {_n}"

# Readable key names used in tooltips and the Property Inspector.
DISPLAY_WIN = {"Backspace": "Backspace", "Delete": "Delete"}
DISPLAY_MAC = {"Delete": "Delete", "FwdDelete": "Forward Delete"}

MAC_TOKEN_MAP = {
    "Ctrl": "Cmd",
    "Alt": "Option",
    "Win": "Cmd",
    "Backspace": "Delete",
    "Delete": "FwdDelete",
}


def parse_combo(combo: str) -> list[str]:
    tokens = [part.strip() for part in combo.split("+")]
    if not tokens or any(not t for t in tokens):
        raise ValueError(f"Bad key combination: {combo!r}")
    return tokens


def validate_tokens(tokens: list[str], combo: str) -> None:
    if len(set(tokens)) != len(tokens):
        raise ValueError(f"Duplicate key in combination: {combo!r}")
    for token in tokens:
        if token not in ALLOWED_KEYS:
            raise ValueError(f"Unknown key token {token!r} in {combo!r}")
    if len(tokens) < 1:
        raise ValueError(f"Empty combination: {combo!r}")
    if sum(t not in MODIFIERS for t in tokens) != 1:
        raise ValueError(f"Combination needs exactly one main key: {combo!r}")
    if len(tokens) > 4:
        raise ValueError(f"Too many keys in combination: {combo!r}")


def mac_tokens_for(tokens: list[str], override: str | None = None) -> list[str]:
    if override:
        mac = parse_combo(override)
        validate_tokens(mac, override)
        return mac
    return [MAC_TOKEN_MAP.get(t, t) for t in tokens]


def cap_label(token: str) -> str:
    return CAP_LABELS.get(token, token)


def display_combo(tokens: list[str], mac: bool = False) -> str:
    names = DISPLAY_MAC if mac else DISPLAY_WIN
    return "+".join(names.get(t, t) for t in tokens)


def load_catalog():
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    pages = meta["pages"]
    entries: list[dict] = []
    seen_ids: set[str] = set()
    seen_uuids: set[str] = set()
    ordered_pages = list(pages.keys())

    for filename in PAGE_FILES:
        path = DATA / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing catalogue part: {path}")
        part = json.loads(path.read_text(encoding="utf-8"))
        page_id = part["page"]
        if page_id not in pages:
            raise ValueError(f"Unknown page {page_id!r} in {filename}")
        page = pages[page_id]
        for raw in part["shortcuts"]:
            missing = {"id", "name", "keys"} - raw.keys()
            if missing:
                raise ValueError(f"{filename}: missing {missing} in {raw!r}")
            unknown = raw.keys() - META_KEYS
            if unknown:
                raise ValueError(f"{filename}: unknown fields {unknown} in {raw['id']}")
            sid = raw["id"].strip().lower()
            if not sid or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in sid):
                raise ValueError(f"Bad shortcut id {raw['id']!r}")
            slug = f"{page_id}-{sid}"
            if slug in seen_ids:
                raise ValueError(f"Duplicate shortcut id/slug: {slug}")
            seen_ids.add(slug)
            uuid = f"{meta['plugin']['id']}.{slug}"
            if uuid in seen_uuids:
                raise ValueError(f"Duplicate action UUID: {uuid}")
            seen_uuids.add(uuid)

            win_tokens = parse_combo(raw["keys"])
            validate_tokens(win_tokens, raw["keys"])
            mac_tokens = mac_tokens_for(win_tokens, raw.get("mac"))
            mac_modifiers = {"Ctrl", "Alt", "Shift", "Win", "Cmd", "Option", "MacCtrl"}
            if sum(t not in mac_modifiers for t in mac_tokens) != 1:
                raise ValueError(f"macOS combination needs exactly one main key: {raw['keys']!r}")
            entries.append({
                "id": sid,
                "slug": slug,
                "uuid": uuid,
                "page": page_id,
                "pageLabel": page["label"],
                "badge": page["badge"],
                "accent": page["accent"],
                "name": raw["name"],
                "short": raw.get("short") or raw["name"],
                "note": raw.get("note", ""),
                "winTokens": win_tokens,
                "macTokens": mac_tokens,
                "winLabel": display_combo(win_tokens, mac=False),
                "macLabel": display_combo(mac_tokens, mac=True),
                "capLabels": [cap_label(t) for t in win_tokens],
                "capMods": [t in MODIFIERS for t in win_tokens],
            })

    # Keep every page in the manifest even if a future edit leaves one empty.
    counts = Counter(e["page"] for e in entries)
    summary = OrderedDict((p, counts.get(p, 0)) for p in ordered_pages)

    custom_uuid = f"{meta['plugin']['id']}.custom-shortcut"
    custom = {
        "id": "custom-shortcut",
        "slug": "custom-shortcut",
        "uuid": custom_uuid,
        "page": "custom",
        "pageLabel": "Custom",
        "badge": "CUSTOM",
        "accent": "#A7B4CC",
        "name": "Custom Shortcut (Record Keys)",
        "short": "Custom Shortcut",
        "note": "Record any key combination and give the key a short label.",
        "winTokens": [],
        "macTokens": [],
        "winLabel": "Set keys in panel",
        "macLabel": "Set keys in panel",
        "capLabels": ["Record Keys"],
        "capMods": [False],
    }
    return meta, pages, entries, custom, summary, ordered_pages


if __name__ == "__main__":
    meta, pages, entries, custom, summary, ordered_pages = load_catalog()
    print(f"{len(entries)} shortcuts + 1 custom action")
    for page in ordered_pages:
        print(f"  {page:10s} {summary[page]:3d}")
