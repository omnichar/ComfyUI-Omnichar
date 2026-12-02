# SPDX-License-Identifier: GPL-3.0-or-later
"""A .char's character sheet: Cloud's template filled from what the file carries, nothing invented."""

from __future__ import annotations

import io
import re
import wave
from collections.abc import Sequence
from datetime import datetime, timezone

from omnichar_sdk import ROLE_FACE, Character, CharError, Reference
from PIL import Image, ImageOps

from .sheet_template import BIG_TILES, PROFILE_KEYS, SMALL_TILES, License, SheetSpec, Tile, render

# Cloud's labels for each payload, so a sheet reads the same wherever it was made.
ARCH_LABEL = {
    "flux2-klein": "FLUX.2 Klein",
    "minimax-h3": "MiniMax H3",
    "fal-ref": "fal reference",
    "z-image": "Z-Image Turbo",
}
ROLE_LABEL = {"face": "Face", "body": "Body", "cloth": "Outfit"}

# Ported from Cloud's builds/profile.ts; most specific first, so "short dark hair" is hair.
_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Hair", re.compile(r"\b(hair|bangs|braids?|bald|ponytail|curls?|bob|bun|fringe)\b", re.I)),
    ("Eyes", re.compile(r"\b(eyes?|eyeliner|kohl|lashes)\b", re.I)),
    (
        "Outfit",
        re.compile(
            r"\b(wear(s|ing)?|dress|gown|robe|tunic|toga|jacket|shirt|suit|outfit|streetwear|coat|"
            r"skirt|jeans|hoodie|cloak|cape|armou?r|uniform|kimono|sar(i|ee)|necklace|earrings|"
            r"headpiece|crown|hat|helmet|boots)\b",
            re.I,
        ),
    ),
    (
        "Age range",
        re.compile(
            r"\b(\d0s|mid-?\d0s|early \d0s|late \d0s|(early |mid-?|late )?(twenties|thirties|"
            r"forties|fifties|sixties)|teens?|teenager|young|old|aged?|years?)\b",
            re.I,
        ),
    ),
    ("Height / build", re.compile(r"\b(tall|petite|slim|athletic|muscular|build|height|lean)\b", re.I)),
    (
        "Personality",
        re.compile(r"\b(curious|playful|calm|shy|bold|warm|confident|serious|cheerful|smile)\b", re.I),
    ),
)


def profile_from_description(description: str) -> dict[str, str]:
    """Each comma-separated phrase goes to the first field it names; the rest becomes Features."""
    fields: dict[str, list[str]] = {}
    for phrase in (p.strip() for p in re.split(r"[,.;\n]", description)):
        if not phrase:
            continue
        name = next((key for key, rule in _RULES if rule.search(phrase)), "Features")
        fields.setdefault(name, []).append(phrase)
    return {key: ", ".join(value) for key, value in fields.items()}


def dominant_colours(image: Image.Image, k: int = 5, rounds: int = 10) -> list[str]:
    """Cloud's palette: k-means seeded along luminance, so one photo always gives one palette."""
    import numpy as np

    small = ImageOps.fit(image.convert("RGB"), (48, 48), Image.Resampling.BICUBIC)
    pixels = np.asarray(small, dtype=np.float64).reshape(-1, 3)
    luma = pixels @ np.array([0.2126, 0.7152, 0.0722])
    ordered = pixels[np.argsort(luma, kind="stable")]
    k = min(k, len(pixels))
    centres = np.array([ordered[int((i + 0.5) / k * len(ordered))] for i in range(k)])
    owner = np.zeros(len(pixels), dtype=int)
    for _ in range(rounds):
        owner = ((pixels[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        for c in range(k):
            mine = pixels[owner == c]
            if len(mine):
                centres[c] = mine.mean(axis=0)
    sizes = np.bincount(owner, minlength=k)
    order = sorted((c for c in range(k) if sizes[c] > 0), key=lambda c: -sizes[c])
    return ["#" + "".join(f"{round(v):02X}" for v in centres[c]) for c in order]


def _peaks(wav: bytes, bars: int = 60) -> tuple[float, ...]:
    import numpy as np

    with wave.open(io.BytesIO(wav), "rb") as handle:
        channels, width = handle.getnchannels(), handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    if width != 2 or not frames:
        return ()
    pcm = np.frombuffer(frames[: len(frames) - len(frames) % (2 * channels)], dtype=np.int16)
    mono = np.abs(pcm.reshape(-1, channels).astype(np.float64)).mean(axis=1)
    if len(mono) < bars:
        return ()
    loud = np.array([chunk.max() for chunk in np.array_split(mono, bars)])
    top = loud.max()
    return tuple(float(v / top) for v in loud) if top > 0 else ()


def _date(stamp: int) -> str:
    # Studio writes milliseconds, the SDK seconds; anything this large is milliseconds.
    seconds = stamp / 1000 if stamp > 10**11 else stamp
    try:
        when = datetime.fromtimestamp(seconds, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return "-"
    return f"{when.day} {when:%b} {when.year}"


def _tiles(refs: Sequence[Reference]) -> tuple[str, list[Tile], str, list[Tile]]:
    """Body and outfit in the large tiles, faces in the small; each tile keeps its prompt number."""
    numbered = list(enumerate(refs, start=1))
    faces = [(n, r) for n, r in numbered if r.role == ROLE_FACE]
    rest = [(n, r) for n, r in numbered if r.role != ROLE_FACE]
    big_title, small_title = "Body & outfit", "Face"
    if not rest:
        rest, faces = faces[:BIG_TILES], faces[BIG_TILES:]
        big_title, small_title = "Face", "More references"
    shown = rest[:BIG_TILES] + faces[:SMALL_TILES]
    hidden = len(refs) - len(shown)
    if hidden > 0:
        small_title += f" · {hidden} more not shown"

    def tile(n: int, ref: Reference) -> Tile:
        try:
            image = ref.open()
        except (CharError, OSError, ValueError):
            image = None
        return Tile(image, f"Image {n} · {ROLE_LABEL.get(ref.role, ref.role.title())}")

    big = [tile(n, r) for n, r in rest[:BIG_TILES]]
    small = [tile(n, r) for n, r in faces[:SMALL_TILES]]
    return big_title, big, small_title, small


def character_sheet(char: Character, refs: Sequence[Reference], license: License | None) -> Image.Image:
    """Built from the resolved reference list, so a tile's number is the one the prompt uses."""
    big_title, big, small_title, small = _tiles(refs)
    profile = profile_from_description(char.get_description())
    front = next((t.image for t in (*small, *big) if t.image is not None), None)
    palette = dominant_colours(front) if front is not None else []
    voice = char.get_voice()
    peaks: tuple[float, ...] = ()
    if voice is not None:
        try:
            peaks = _peaks(voice.read_wav())
        except (CharError, OSError, EOFError, wave.Error):
            peaks = ()
    spec = SheetSpec(
        name=char.name,
        trigger=char.name,
        version="v1",
        char_id=f"chr_{char.char_id[:8]}",
        date=_date(char.modified_at or char.created_at),
        profile=tuple((key, profile.get(key) or "-") for key in PROFILE_KEYS),
        palette=tuple(("Main" if i == 0 else f"Tone {i + 1}", hex_) for i, hex_ in enumerate(palette)),
        ref_models=tuple(ARCH_LABEL.get(a, a) for a in char.get_ref_archs()),
        lora_models=tuple(ARCH_LABEL.get(a, a) for a in char.get_lora_archs()),
        voice_seconds=voice.seconds if voice is not None else None,
        voice_peaks=peaks,
        has_voice=voice is not None,
        license=license,
        big_title=big_title,
        small_title=small_title,
    )
    return render(spec, big, small)
