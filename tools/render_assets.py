"""Render action-list icons and preview images with Pillow.

Key faces live in ``tile_art.py``; this module draws page icons, the plugin
icon copies and the two preview images. The build script imports both.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from tile_art import font, gradient_bg, hx, mix, rgba, render_key

ROOT = Path(__file__).resolve().parent.parent


def render_icon(page_id: str, accent_hex: str, glyph: str, out_size: int = 64) -> Image.Image:
    """Draw a 64x64 action-list icon."""
    S = 256
    accent = hx(accent_hex)
    img = gradient_bg(S, S, (28, 36, 52), (11, 16, 26))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle([8, 8, S - 8, S - 8], radius=58, fill=(16, 22, 34, 255),
                           outline=rgba(mix(accent, (255, 255, 255), 0.15), 170), width=6)
    lw = 15
    stroke = rgba(accent, 255)
    soft = rgba(accent, 70)

    if glyph == "compass":
        draw.ellipse([62, 62, 194, 194], outline=stroke, width=lw)
        draw.polygon([(128, 66), (156, 128), (128, 190), (100, 128)], fill=soft, outline=stroke)
        draw.line([(128, 66), (156, 128), (128, 190), (100, 128), (128, 66)], fill=stroke, width=10, joint="curve")
        draw.ellipse([116, 116, 140, 140], fill=stroke)
    elif glyph == "folder":
        draw.polygon([(46, 98), (104, 98), (122, 116), (210, 116), (210, 188), (46, 188)], fill=soft, outline=stroke)
        draw.line([(46, 98), (104, 98), (122, 116), (210, 116), (210, 188), (46, 188), (46, 98)], fill=stroke, width=lw, joint="curve")
        draw.polygon([(116, 132), (116, 172), (154, 152)], fill=stroke)
    elif glyph == "scissors":
        draw.ellipse([46, 142, 94, 190], outline=stroke, width=lw)
        draw.ellipse([46, 66, 94, 114], outline=stroke, width=lw)
        draw.line([(86, 144), (202, 74)], fill=stroke, width=lw)
        draw.line([(86, 112), (202, 182)], fill=stroke, width=lw)
        draw.ellipse([119, 119, 137, 137], fill=stroke)
    elif glyph == "timeline":
        draw.rounded_rectangle([44, 56, 212, 84], radius=12, fill=soft)
        draw.rounded_rectangle([44, 102, 212, 134], radius=14, fill=soft)
        draw.rounded_rectangle([108, 108, 160, 128], radius=8, fill=stroke)
        draw.rounded_rectangle([44, 156, 212, 184], radius=12, fill=soft)
        draw.rounded_rectangle([44, 156, 118, 184], radius=12, fill=rgba(accent, 170))
        draw.rounded_rectangle([154, 46, 170, 210], radius=8, fill=(240, 246, 255, 235))
        draw.polygon([(140, 46), (184, 46), (162, 72)], fill=(240, 246, 255, 235))
    elif glyph == "nodes":
        draw.line([(82, 88), (164, 124)], fill=stroke, width=12)
        draw.line([(164, 132), (92, 174)], fill=stroke, width=12)
        for cx, cy in ((74, 76), (176, 128), (78, 186)):
            draw.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=soft, outline=stroke, width=lw)
    elif glyph == "wheel":
        palette = [(246, 181, 69), (255, 122, 102), (190, 140, 255), (57, 217, 154), (53, 213, 232), (255, 162, 74)]
        for i, color in enumerate(palette):
            draw.pieslice([42, 42, 214, 214], start=i * 60 - 90, end=(i + 1) * 60 - 90, fill=rgba(color, 255))
        draw.ellipse([82, 82, 174, 174], fill=(15, 21, 33, 255))
        draw.ellipse([112, 112, 144, 144], fill=(245, 249, 255, 255))
    elif glyph == "wave":
        bars = [(56, 96, 76), (90, 64, 128), (124, 38, 180), (158, 74, 108), (192, 98, 60)]
        for i, (x, y, h) in enumerate(bars):
            draw.rounded_rectangle([x, y, x + 18, y + h], radius=9, fill=rgba(accent, 255 if i == 2 else 190))
    elif glyph == "render":
        draw.polygon([(128, 52), (190, 116), (154, 116), (154, 168), (102, 168), (102, 116), (66, 116)], fill=soft, outline=stroke)
        draw.line([(128, 52), (190, 116), (154, 116), (154, 168), (102, 168), (102, 116), (66, 116), (128, 52)], fill=stroke, width=12, joint="curve")
        draw.rounded_rectangle([62, 190, 194, 206], radius=8, fill=stroke)
    elif glyph == "keyboard":
        draw.rounded_rectangle([36, 86, 220, 178], radius=24, fill=(20, 28, 42, 255), outline=stroke, width=lw)
        for row, count in ((0, 5), (1, 4)):
            y = 120 + row * 28
            for c in range(count):
                x = 62 + c * 32 + row * 12
                draw.rounded_rectangle([x, y, x + 16, y + 14], radius=4, fill=stroke)
        draw.ellipse([174, 44, 222, 92], fill=(255, 92, 102, 255), outline=(255, 255, 255, 90), width=5)
    else:
        draw.ellipse([68, 68, 188, 188], outline=stroke, width=lw)

    return img.resize((out_size, out_size), Image.LANCZOS)


def render_custom_icon(out_size: int = 64) -> Image.Image:
    return render_icon("custom", "#E6708E", "keyboard", out_size)


def make_plugin_icons(master: Path, static_dir: Path):
    static_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(master).convert("RGB")
    im.resize((256, 256), Image.LANCZOS).save(static_dir / "plugin-icon.png", optimize=True)
    im.resize((128, 128), Image.LANCZOS).save(static_dir / "category-icon.png", optimize=True)


def render_device_preview(meta, pages, entries, custom, summary, ordered_pages, out_path: Path):
    W, H = 1680, 1100
    img = gradient_bg(W, H, (24, 31, 47), (8, 11, 18)).convert("RGBA")
    # Coloured background glows.
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-240, -260, 620, 480], fill=(246, 181, 69, 42))
    gd.ellipse([1280, -220, 1980, 420], fill=(53, 213, 232, 36))
    gd.ellipse([-200, 760, 560, 1360], fill=(190, 140, 255, 32))
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    img = Image.alpha_composite(img, glow).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    text_white = (247, 250, 252, 255)
    text_muted = (160, 173, 194, 255)
    draw.text((64, 44), "DaVinci Resolve Shortcuts", font=font(58), fill=text_white)
    draw.text((68, 122), "One-touch shortcut keys for Soomfon CN001 and all Stream Dock 15-key decks",
              font=font(23, "regular"), fill=text_muted)
    total = len(entries)
    pill = f"{total} shortcut tiles  +  custom key recorder"
    pf = font(18)
    pw = draw.textlength(pill, font=pf) + 32
    draw.rounded_rectangle([68, 166, 68 + pw, 202], radius=18, fill=(246, 181, 69, 28), outline=(246, 181, 69, 130), width=2)
    draw.text((84, 184), pill, font=pf, fill=(255, 217, 145, 255), anchor="lm")

    # Plugin icon in the top right.
    icon = Image.open(ROOT / "assets" / "icon-master.jpg").convert("RGB").resize((104, 104), Image.LANCZOS)
    pm = Image.new("L", (104, 104), 0)
    ImageDraw.Draw(pm).rounded_rectangle([0, 0, 103, 103], radius=24, fill=255)
    img.paste(icon, (W - 168, 58), pm)

    # Device body with soft shadow.
    bx, by, bw, bh = 64, 248, 946, 596
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([bx + 10, by + 24, bx + bw + 10, by + bh + 24], radius=44, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(img.convert("RGBA"), shadow).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=42, fill=(7, 10, 17, 255),
                           outline=(64, 78, 102, 255), width=3)
    draw.rounded_rectangle([bx + 9, by + 9, bx + bw - 9, by + bh - 9], radius=34,
                           outline=(255, 255, 255, 18), width=2)
    draw.ellipse([bx + bw - 34, by + 22, bx + bw - 24, by + 32], fill=(57, 217, 154, 255))

    by_slug = {e["slug"]: e for e in entries}
    starter = [
        "global-page-edit", "global-page-color", "global-page-fairlight", "global-page-deliver", "global-save-project",
        "global-mark-in", "global-mark-out", "edit-razor", "edit-ripple-delete", "global-undo",
        "edit-switch-viewer", "global-play-stop", "edit-add-edit", "edit-insert-edit", "edit-append-end",
    ]
    tile, gap, pad = 160, 14, 36
    for i, slug in enumerate(starter):
        row, col = divmod(i, 5)
        x = bx + pad + col * (tile + gap)
        y = by + pad + 8 + row * (tile + gap)
        entry = by_slug[slug]
        tile_img = render_key(entry)
        draw.rounded_rectangle([x - 2, y - 2, x + tile + 2, y + tile + 2], radius=19, fill=(0, 0, 0, 110))
        tile_img = tile_img.resize((tile, tile), Image.LANCZOS)
        mask = Image.new("L", (tile, tile), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1], radius=17, fill=255)
        img.paste(tile_img, (x, y), mask)

    draw.text((bx + 8, by + bh + 20), "Starter 15-key layout \u2014 drag these tiles from the plugin's action list.",
              font=font(20, "regular"), fill=text_muted)

    # Page list on the right.
    px, py = 1060, 252
    draw.text((px, py - 4), "Shortcut pages", font=font(25), fill=text_white)
    row_y = py + 52
    for page_id in ordered_pages:
        page = pages[page_id]
        accent = hx(page["accent"])
        draw.ellipse([px, row_y + 13, px + 16, row_y + 29], fill=rgba(accent, 255))
        draw.text((px + 30, row_y + 2), page["label"], font=font(23), fill=text_white)
        draw.text((px + 30, row_y + 33), page["summary"], font=font(15.5, "regular"), fill=text_muted)
        count = f"{summary[page_id]} keys"
        draw.text((W - 68, row_y + 14), count, font=font(21), fill=rgba(mix(accent, (255, 255, 255), 0.2), 255), anchor="ra")
        draw.line([(px, row_y + 62), (W - 68, row_y + 62)], fill=(255, 255, 255, 20), width=1)
        row_y += 68

    # Custom shortcut row.
    accent = hx(custom["accent"])
    draw.ellipse([px, row_y + 13, px + 16, row_y + 29], fill=rgba(accent, 255))
    draw.text((px + 30, row_y + 2), "Custom Shortcut", font=font(23), fill=text_white)
    draw.text((px + 30, row_y + 33), "Record any key combination and name the tile", font=font(15.5, "regular"), fill=text_muted)
    draw.text((W - 68, row_y + 14), "1 key", font=font(21), fill=(220, 228, 242, 255), anchor="ra")

    # Tip card.
    ty = row_y + 82
    draw.rounded_rectangle([px, ty, W - 68, ty + 136], radius=20, fill=(255, 255, 255, 14),
                           outline=(255, 255, 255, 30), width=2)
    draw.text((px + 24, ty + 20), "Built for a real workflow", font=font(21), fill=text_white)
    tips = [
        "Each key brings DaVinci Resolve to the front first.",
        "Turn that off per key in the small settings panel.",
        "With focus on, no Resolve window means a warning flash.",
    ]
    for i, line in enumerate(tips):
        draw.ellipse([px + 26, ty + 65 + i * 24, px + 32, ty + 71 + i * 24], fill=(246, 181, 69, 255))
        draw.text((px + 42, ty + 57 + i * 24), line, font=font(15.5, "regular"), fill=text_muted)

    draw.text((64, 1034), "Key pictures show Windows keys. On macOS the plugin sends Cmd / Option, and key labels match the Mac keyboard.",
              font=font(17.5, "regular"), fill=(140, 154, 176, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, optimize=True)


def render_sample_sheet(entries, custom, out_path: Path):
    chosen = [
        "global-play-stop", "global-undo", "global-loop-playback", "global-mark-in",
        "media-import-media", "cut-razor", "cut-add-dissolve", "edit-add-edit",
        "edit-ripple-delete", "edit-trim-mode", "edit-snapping", "edit-lock-audio-1",
        "fusion-add-tool", "fusion-spline-smooth", "color-add-serial", "color-grab-still",
        "color-save-memory-1", "fairlight-add-crossfade", "deliver-export-timeline", None,
    ]
    by_slug = {e["slug"]: e for e in entries}
    all_entries = [by_slug[s] if s else custom for s in chosen]
    cols, tile, gap = 4, 288, 22
    rows = (len(all_entries) + cols - 1) // cols
    W = 64 * 2 + cols * tile + (cols - 1) * gap
    H = 118 + rows * tile + (rows - 1) * gap + 64
    img = gradient_bg(W, H, (21, 28, 43), (8, 11, 18))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.text((64, 40), "Key tile samples", font=font(38), fill=(247, 250, 252, 255))
    draw.text((66, 88), "Every tile has its own icon, background pattern, glow and page colour. Windows key labels; macOS uses Cmd / Option.",
              font=font(17, "regular"), fill=(160, 173, 194, 255))
    for i, entry in enumerate(all_entries):
        r, c = divmod(i, cols)
        x = 64 + c * (tile + gap)
        y = 128 + r * (tile + gap)
        tile_img = render_key(entry).resize((tile, tile), Image.LANCZOS)
        mask = Image.new("L", (tile, tile), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1], radius=26, fill=255)
        img.paste(tile_img, (x, y), mask)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, optimize=True)
