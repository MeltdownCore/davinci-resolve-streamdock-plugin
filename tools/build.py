"""Build the installable Stream Controller / Stream Dock plugin bundle."""
from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_assets import (  # noqa: E402
    make_plugin_icons,
    render_custom_icon,
    render_device_preview,
    render_icon,
    render_sample_sheet,
)
from shortcut_model import load_catalog  # noqa: E402
from tile_art import render_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "plugin"
PREVIEW = ROOT / "preview"
RELEASE = ROOT / "release"


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build():
    meta, pages, entries, custom, summary, ordered_pages = load_catalog()
    plugin = meta["plugin"]
    name = f"{plugin['id']}.sdPlugin"
    bundle = ROOT / name

    if bundle.exists():
        shutil.rmtree(bundle)
    bundle.mkdir(parents=True)
    (bundle / "images" / "keys").mkdir(parents=True)
    (bundle / "images" / "icons").mkdir(parents=True)
    (bundle / "static").mkdir(parents=True)

    # Copy the hand-written runtime, helpers and property inspectors first.
    for item in SRC.iterdir():
        target = bundle / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)

    # Artwork.
    make_plugin_icons(ROOT / "assets" / "icon-master.jpg", bundle / "static")
    for page_id in ordered_pages:
        page = pages[page_id]
        render_icon(page_id, page["accent"], page["glyph"]).save(bundle / "images" / "icons" / f"{page_id}.png", optimize=True)
    render_custom_icon().save(bundle / "images" / "icons" / "custom.png", optimize=True)

    print(f"Rendering {len(entries)} key faces ...", flush=True)
    for entry in entries:
        render_key(entry).save(bundle / "images" / "keys" / f"{entry['slug']}.png", optimize=True)
    render_key(custom).save(bundle / "images" / "keys" / f"{custom['slug']}.png", optimize=True)

    # Manifest.
    actions = []
    for e in entries:
        tooltip = f"{e['pageLabel']} page \u00b7 {e['winLabel']} on Windows, {e['macLabel']} on macOS."
        if e["note"]:
            tooltip += f" {e['note']}"
        actions.append({
            "UUID": e["uuid"],
            "Name": f"{e['pageLabel']} \u00b7 {e['name']}",
            "Tooltip": tooltip,
            "Icon": f"images/icons/{e['page']}.png",
            "PropertyInspectorPath": "propertyInspector/shortcut/index.html",
            "Controllers": ["Keypad"],
            "UserTitleEnabled": False,
            "SupportedInMultiActions": True,
            "Settings": {"focus": True},
            "States": [{
                "Image": f"images/keys/{e['slug']}.png",
                "ShowTitle": False,
                "TitleAlignment": "bottom",
                "FontSize": "8",
            }],
        })
    actions.append({
        "UUID": custom["uuid"],
        "Name": custom["name"],
        "Tooltip": "Record any keyboard shortcut and give the key a short label. Open the key settings panel to capture keys.",
        "Icon": "images/icons/custom.png",
        "PropertyInspectorPath": "propertyInspector/custom/index.html",
        "Controllers": ["Keypad"],
        "UserTitleEnabled": False,
        "SupportedInMultiActions": True,
        "Settings": {"focus": True, "keys": [], "label": "Custom"},
        "States": [{
            "Image": f"images/keys/{custom['slug']}.png",
            "ShowTitle": False,
            "TitleAlignment": "bottom",
            "FontSize": "8",
        }],
    })
    manifest = {
        "SDKVersion": 3,
        "Author": plugin["author"],
        "Name": plugin["name"],
        "Description": plugin["description"],
        "Category": plugin["category"],
        "Icon": "static/plugin-icon.png",
        "CategoryIcon": "static/category-icon.png",
        "Version": plugin["version"],
        "CodePathWin": "plugin/index.js",
        "CodePathMac": "plugin/index.js",
        "OS": [
            {"Platform": "windows", "MinimumVersion": "10"},
            {"Platform": "mac", "MinimumVersion": "11.0"},
        ],
        "Software": {"MinimumVersion": "3.10.188.226"},
        "Nodejs": {"Version": "20"},
        "Actions": actions,
    }
    write_json(bundle / "manifest.json", manifest)

    # Runtime catalogue (read by plugin/index.js).
    runtime_catalog = {
        "pluginId": plugin["id"],
        "customUuid": custom["uuid"],
        "actions": {
            e["uuid"]: {
                "slug": e["slug"],
                "page": e["page"],
                "pageLabel": e["pageLabel"],
                "name": e["name"],
                "short": e["short"],
                "keys": e["winTokens"],
                "macKeys": e["macTokens"],
                "winLabel": e["winLabel"],
                "macLabel": e["macLabel"],
                "note": e["note"],
                "accent": e["accent"],
                "badge": e["badge"],
            }
            for e in entries
        },
    }
    write_json(bundle / "catalog.json", runtime_catalog)

    # Property Inspector catalogue (plain script so it loads from file://).
    pi_catalog = {
        "actions": {
            e["uuid"]: {
                "slug": e["slug"],
                "pageLabel": e["pageLabel"],
                "badge": e["badge"],
                "accent": e["accent"],
                "name": e["name"],
                "winTokens": e["winTokens"],
                "macTokens": e["macTokens"],
                "note": e["note"],
            }
            for e in entries
        },
    }
    pi_dir = bundle / "propertyInspector"
    pi_dir.mkdir(parents=True, exist_ok=True)
    (pi_dir / "catalog.js").write_text(
        "// Generated by tools/build.py. Do not edit by hand.\nwindow.DAVINCI_CATALOG = "
        + json.dumps(pi_catalog, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )

    # Previews.
    print("Rendering preview images ...", flush=True)
    render_device_preview(meta, pages, entries, custom, summary, ordered_pages, PREVIEW / "device-preview.png")
    render_sample_sheet(entries, custom, PREVIEW / "key-tiles.png")

    # Validate the manifest and its asset references.
    validate_manifest(bundle, manifest, entries)

    # Remove build noise if present.
    for junk in bundle.rglob("__pycache__"):
        shutil.rmtree(junk, ignore_errors=True)

    # Release archives: a normal .zip and the official no-extension .sdPlugin archive.
    RELEASE.mkdir(exist_ok=True)
    archive_main = RELEASE / "DaVinci-Resolve-Shortcuts.zip"
    archive_official = RELEASE / name
    for archive in (archive_main, archive_official):
        if archive.exists():
            archive.unlink()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            files = sorted(p for p in bundle.rglob("*") if p.is_file())
            for path in files:
                zf.write(path, f"{name}/{path.relative_to(bundle).as_posix()}")
    verify_archive(archive_main, name, manifest)
    verify_archive(archive_official, name, manifest)
    if archive_main.read_bytes() != archive_official.read_bytes():
        raise ValueError("Release archives are not identical")

    print(f"Built {name}: {len(actions)} actions, {len(entries)} shortcut tiles")
    print(f"  bundle : {bundle}")
    print(f"  release: {archive_main}")
    print(f"  release: {archive_official}")


def validate_manifest(bundle: Path, manifest: dict, entries):
    required_top = ["Actions", "Author", "Description", "Icon", "Name", "OS", "SDKVersion", "Version", "CodePathWin", "CodePathMac"]
    for key in required_top:
        if key not in manifest:
            raise ValueError(f"Manifest missing {key}")
    uuids = [a["UUID"] for a in manifest["Actions"]]
    if len(uuids) != len(set(uuids)):
        raise ValueError("Duplicate action UUID in manifest")
    if len(manifest["Actions"]) != len(entries) + 1:
        raise ValueError("Unexpected action count")
    for a in manifest["Actions"]:
        if not re.fullmatch(r"[a-z0-9._-]+", a["UUID"]):
            raise ValueError(f"Bad UUID: {a['UUID']}")
        for field in ("Icon", "PropertyInspectorPath"):
            if not (bundle / a[field]).is_file():
                raise FileNotFoundError(f"{a['UUID']}: missing {a[field]}")
        if not a["States"]:
            raise ValueError(f"{a['UUID']}: no state")
        for state in a["States"]:
            if not (bundle / state["Image"]).is_file():
                raise FileNotFoundError(f"{a['UUID']}: missing state image {state['Image']}")
    for field in ("Icon", "CategoryIcon", "CodePathWin", "CodePathMac"):
        if not (bundle / manifest[field]).is_file():
            raise FileNotFoundError(f"Manifest {field} missing: {manifest[field]}")
    # Every rendered key file must be referenced and every reference must exist.
    referenced = {a["States"][0]["Image"] for a in manifest["Actions"]}
    on_disk = {f"images/keys/{p.name}" for p in (bundle / "images" / "keys").glob("*.png")}
    if referenced != on_disk:
        raise ValueError(f"Key image mismatch: extra={on_disk - referenced}, missing={referenced - on_disk}")
    # Public catalog sanity.
    cat = json.loads((bundle / "catalog.json").read_text(encoding="utf-8"))
    if len(cat["actions"]) != len(entries):
        raise ValueError("catalog.json count does not match manifest")
    for e in entries:
        if e["uuid"] not in cat["actions"]:
            raise ValueError(f"Missing catalogue entry for {e['uuid']}")


def verify_archive(archive: Path, name: str, manifest: dict):
    with zipfile.ZipFile(archive) as zf:
        bad = zf.testzip()
        if bad:
            raise ValueError(f"Corrupt archive member: {bad}")
        names = zf.namelist()
        top = {n.split("/", 1)[0] for n in names}
        if top != {name}:
            raise ValueError(f"Archive must contain exactly one wrapper folder: {top}")
        if f"{name}/manifest.json" not in names:
            raise ValueError("manifest.json missing from archive root")
        if f"{name}/plugin/index.js" not in names or f"{name}/plugin/keybridge.ps1" not in names:
            raise ValueError("Backend files missing from archive")
        for a in manifest["Actions"]:
            for rel in [a["Icon"], a["PropertyInspectorPath"], a["States"][0]["Image"]]:
                if f"{name}/{rel}" not in names:
                    raise ValueError(f"Archive missing {rel}")
        forbidden = [n for n in names if "/logs/" in n or n.endswith("plugin.log") or "node_modules" in n or ".dev-restarts" in n]
        if forbidden:
            raise ValueError(f"Archive has unwanted files: {forbidden[:5]}")


if __name__ == "__main__":
    build()
