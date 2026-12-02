# SPDX-License-Identifier: GPL-3.0-or-later
"""The 1920x1080 character sheet Omnichar Cloud renders, ported from its worker so both look alike."""

from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1920, 1080
PAD_X, PAD_Y = 56, 40
BG, CARD, BORDER, INSET = "#0b0b0c", "#141414", "#262626", "#1b1b1b"
TEXT, MUTED, FAINT = "#ededed", "#a3a3a3", "#8a8a8a"
ACCENT, LOGO = "#ff8a4c", "#d9f24a"
REF_LABEL, LORA_LABEL = "#7fdc9a", "#ff9a66"
PROFILE_KEYS = ("Age range", "Height / build", "Hair", "Eyes", "Features", "Outfit", "Personality")
BIG_TILES, SMALL_TILES = 4, 6

# DejaVu by name first (PIL searches the system font dirs), then Windows' own, then PIL's built-in.
_FONTS = {
    "regular": ("DejaVuSans.ttf", "arial.ttf"),
    "bold": ("DejaVuSans-Bold.ttf", "arialbd.ttf"),
    "mono": ("DejaVuSansMono.ttf", "consola.ttf"),
}
_font_cache: dict[tuple[int, str], ImageFont.ImageFont | ImageFont.FreeTypeFont] = {}


@dataclass(frozen=True)
class License:
    partner: str
    terms: str
    license_id: str


@dataclass(frozen=True)
class Tile:
    image: Image.Image | None
    label: str


@dataclass(frozen=True)
class SheetSpec:
    name: str
    trigger: str
    version: str
    char_id: str
    date: str
    profile: tuple[tuple[str, str], ...]
    palette: tuple[tuple[str, str], ...]
    ref_models: tuple[str, ...]
    lora_models: tuple[str, ...]
    voice_seconds: float | None
    voice_peaks: tuple[float, ...] = field(default=())
    has_voice: bool = False
    license: License | None = None
    big_title: str = "Turnaround"
    small_title: str = "Expressions"


def _font(size: int, *, bold: bool = False, mono: bool = False):
    style = "mono" if mono else ("bold" if bold else "regular")
    hit = _font_cache.get((size, style))
    if hit is not None:
        return hit
    found = None
    for name in _FONTS[style]:
        try:
            found = ImageFont.truetype(name, size)
            break
        except OSError:
            continue
    if found is None:
        try:
            found = ImageFont.load_default(size)
        except TypeError:  # Pillow before 10.1 has only the fixed bitmap font
            found = ImageFont.load_default()
    _font_cache[(size, style)] = found
    return found


def _card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], title: str) -> int:
    draw.rounded_rectangle(box, radius=14, fill=CARD, outline=BORDER, width=1)
    draw.text((box[0] + 22, box[1] + 20), title, font=_font(18, bold=True), fill=TEXT)
    return box[1] + 56


def _paste(sheet: Image.Image, image: Image.Image | None, box: tuple[int, int, int, int]) -> None:
    """Cover-fit into a rounded tile; a missing image leaves the empty tile, not a broken sheet."""
    w, h = box[2] - box[0], box[3] - box[1]
    tile = Image.new("RGB", (w, h), INSET)
    if image is not None:
        tile = ImageOps.fit(image.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=10, fill=255)
    sheet.paste(tile, box[:2], mask)


def _fit(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> str:
    while text and draw.textlength(text, font=font) > width:
        text = text[:-2].rstrip() + "…" if len(text) > 2 else ""
    return text


def _header(draw: ImageDraw.ImageDraw, spec: SheetSpec) -> int:
    draw.text((PAD_X, PAD_Y), "CHARACTER SHEET", font=_font(13, mono=True), fill=ACCENT)
    name_font = _font(60, bold=True)
    name = _fit(draw, spec.name, name_font, W // 2)
    draw.text((PAD_X, PAD_Y + 24), name, font=name_font, fill=TEXT)
    after = PAD_X + int(draw.textlength(name, font=name_font)) + 28
    meta = f"Trigger {spec.trigger} · {spec.version}"
    draw.text((after, PAD_Y + 64), meta, font=_font(13, mono=True), fill=MUTED)
    right = W - PAD_X
    brand = _font(18, bold=True)
    draw.text((right - draw.textlength("OmniChar", font=brand), PAD_Y + 8), "OmniChar", font=brand, fill=TEXT)
    ring_x = right - int(draw.textlength("OmniChar", font=brand)) - 34
    draw.ellipse((ring_x, PAD_Y + 7, ring_x + 24, PAD_Y + 31), outline=LOGO, width=2)
    ident = f"{spec.name}.char · {spec.char_id} · {spec.date}"
    small = _font(12, mono=True)
    ident = _fit(draw, ident, small, W // 2 - PAD_X)
    draw.text((right - draw.textlength(ident, font=small), PAD_Y + 50), ident, font=small, fill=MUTED)
    rule = PAD_Y + 108
    draw.line((PAD_X, rule, W - PAD_X, rule), fill="#2a2a2a", width=1)
    return rule + 20


def _license_band(draw: ImageDraw.ImageDraw, lic: License, band: tuple[int, int, int, int]) -> None:
    draw.rounded_rectangle(band, radius=12, fill="#1f1510", outline="#6b3a26")
    cy = band[1] + 16
    mono, bold = _font(12, mono=True), _font(15, bold=True)
    pill_w = int(draw.textlength("LICENSED", font=mono)) + 24
    draw.rounded_rectangle((band[0] + 18, cy - 4, band[0] + 18 + pill_w, cy + 22), radius=6, fill=ACCENT)
    draw.text((band[0] + 30, cy + 1), "LICENSED", font=mono, fill="#111111")
    x = band[0] + 18 + pill_w + 20
    partner = _fit(draw, lic.partner, bold, 420)
    draw.text((x, cy - 1), partner, font=bold, fill=TEXT)
    x += int(draw.textlength(partner, font=bold)) + 20
    lid = f"License ID {lic.license_id}"
    lid_x = band[2] - 18 - int(draw.textlength(lid, font=mono))
    # Cut to the room left before the id, so a long term never runs under it.
    draw.text((x, cy + 1), _fit(draw, lic.terms, mono, lid_x - 20 - x), font=mono, fill="#cfcfcf")
    draw.text((lid_x, cy + 1), lid, font=mono, fill=MUTED)


def render(spec: SheetSpec, big: list[Tile], small: list[Tile]) -> Image.Image:
    sheet = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(sheet)
    top = _header(draw, spec)
    band_h = 52 if spec.license else 0
    bottom = H - PAD_Y - 24 - (band_h + 16 if band_h else 0)
    inner = W - 2 * PAD_X - 28
    left_w = int(inner * 2.1 / 3.1)
    left_r = PAD_X + left_w
    right_l = left_r + 28

    sq = (left_w - 44 - 5 * 14) // 6
    expr_h = 56 + sq + 40
    turn_bottom = bottom - expr_h - 24
    y = _card(draw, (PAD_X, top, left_r, turn_bottom), spec.big_title)
    col = (left_w - 44 - 3 * 16) // 4
    for i in range(BIG_TILES):
        x = PAD_X + 22 + i * (col + 16)
        tile = big[i] if i < len(big) else Tile(None, "")
        _paste(sheet, tile.image, (x, y, x + col, turn_bottom - 52))
        draw.text((x, turn_bottom - 42), _fit(draw, tile.label, _font(14), col), font=_font(14), fill=TEXT)
    y = _card(draw, (PAD_X, turn_bottom + 24, left_r, bottom), spec.small_title)
    for i in range(SMALL_TILES):
        x = PAD_X + 22 + i * (sq + 14)
        tile = small[i] if i < len(small) else Tile(None, "")
        _paste(sheet, tile.image, (x, y, x + sq, y + sq))
        draw.text((x, y + sq + 8), _fit(draw, tile.label, _font(13), sq), font=_font(13), fill="#cfcfcf")

    right_r = W - PAD_X
    y = _card(draw, (right_l, top, right_r, top + 256), "Profile")
    for key, value in spec.profile:
        draw.text((right_l + 22, y), key, font=_font(13), fill=FAINT)
        draw.text((right_l + 142, y), _fit(draw, value, _font(13), right_r - right_l - 164), font=_font(13), fill=TEXT)
        y += 26
    y0 = top + 272
    y = _card(draw, (right_l, y0, right_r, y0 + 150), "Palette")
    sw = (right_r - right_l - 44 - 4 * 10) // 5
    for i, (label, hex_) in enumerate(spec.palette[:5]):
        x = right_l + 22 + i * (sw + 10)
        draw.rounded_rectangle((x, y, x + sw, y + 44), radius=8, fill=hex_, outline="#2a2a2a")
        draw.text((x, y + 50), label, font=_font(12), fill=TEXT)
        draw.text((x, y + 66), hex_, font=_font(11, mono=True), fill=FAINT)
    y0 += 166
    y = _card(draw, (right_l, y0, right_r, y0 + 118), "Voice")
    if not spec.has_voice:
        draw.text((right_l + 22, y + 8), "No voice", font=_font(12, mono=True), fill=MUTED)
    else:
        peaks = spec.voice_peaks or (0.4,) * 40
        for i, p in enumerate(peaks[:60]):
            bar = max(2, int(28 * p))
            x = right_l + 22 + i * 7
            draw.rounded_rectangle((x, y + 14 - bar // 2, x + 4, y + 14 + bar // 2), radius=2, fill=ACCENT)
        length = f" · {spec.voice_seconds:.0f} s" if spec.voice_seconds else ""
        draw.text((right_l + 22, y + 36), f"Voice clip{length}", font=_font(12, mono=True), fill=MUTED)
    y0 += 134
    y = _card(draw, (right_l, y0, right_r, bottom), "Works with")
    for label, colour, names in (("REF MODE", REF_LABEL, spec.ref_models), ("LORA", LORA_LABEL, spec.lora_models)):
        draw.text((right_l + 22, y), label, font=_font(11, mono=True), fill=colour)
        line = _fit(draw, " · ".join(names) or "-", _font(13), right_r - right_l - 44)
        draw.text((right_l + 22, y + 18), line, font=_font(13), fill=TEXT)
        y += 52

    if spec.license:
        _license_band(draw, spec.license, (PAD_X, bottom + 16, W - PAD_X, bottom + 16 + band_h))

    note = (
        "Licensed identity · use only within the license terms above"
        if spec.license
        else "Private character · not licensed for use by others"
    )
    foot = _font(12, mono=True)
    draw.text((PAD_X, H - PAD_Y - 14), note, font=foot, fill=FAINT)
    credit = "Generated with OmniChar · omnichar.org"
    draw.text((W - PAD_X - draw.textlength(credit, font=foot), H - PAD_Y - 14), credit, font=foot, fill=FAINT)
    return sheet
