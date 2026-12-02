"""The character sheet Decode Character outputs: Cloud's template, filled from the .char alone."""

import importlib.util
import sys
import types
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from conftest import FIXTURES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def sheets():
    """charsheet and sheet_template without the rest of the pack, which needs ComfyUI."""
    saved = sys.modules.get("folder_paths")
    sys.modules.setdefault("folder_paths", types.ModuleType("folder_paths"))
    spec = importlib.util.spec_from_file_location(
        "sheetpack", ROOT / "nodes/__init__.py", submodule_search_locations=[str(ROOT / "nodes")]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["sheetpack"] = package
    spec.loader.exec_module(package)

    charsheet = importlib.import_module("sheetpack.charsheet")
    template = importlib.import_module("sheetpack.sheet_template")
    yield types.SimpleNamespace(charsheet=charsheet, template=template)
    for name in [m for m in sys.modules if m.startswith("sheetpack")]:
        del sys.modules[name]
    if saved is None:
        sys.modules.pop("folder_paths", None)


def ada():
    from omnichar_sdk import Character

    return Character.open(FIXTURES / "ada.char")


# Cloud's builds/profile.test.ts, case for case, so the two sheets file a description the same way.
def test_the_profile_reads_a_costume_description_as_cloud_does(sheets):
    profile = sheets.charsheet.profile_from_description(
        "Woman in her late twenties playing Cleopatra, olive skin, sleek black bob with blunt "
        "bangs, gold cobra headpiece, gold kohl eyeliner, gold collar necklace, white linen gown"
    )
    assert profile["Age range"] == "Woman in her late twenties playing Cleopatra"
    assert profile["Hair"] == "sleek black bob with blunt bangs"
    assert profile["Eyes"] == "gold kohl eyeliner"
    assert profile["Outfit"] == "gold cobra headpiece, gold collar necklace, white linen gown"
    assert profile["Features"] == "olive skin"


def test_short_dark_hair_is_hair_not_build(sheets):
    assert sheets.charsheet.profile_from_description("tall, short dark hair") == {
        "Height / build": "tall",
        "Hair": "short dark hair",
    }


def test_the_sheet_is_cloud_sized_and_the_same_every_time(sheets):
    char = ada()
    first = sheets.charsheet.character_sheet(char, char.get_references(), None)
    second = sheets.charsheet.character_sheet(char, char.get_references(), None)
    assert first.size == (sheets.template.W, sheets.template.H) == (1920, 1080)
    assert first.tobytes() == second.tobytes()


def test_tiles_keep_the_prompt_numbers(sheets):
    char = ada()
    big_title, big, small_title, small = sheets.charsheet._tiles(char.get_references())
    # Ada's refs are face then body: the body tile is image 2, the face tile image 1.
    assert (big_title, [t.label for t in big]) == ("Body & outfit", ["Image 2 · Body"])
    assert (small_title, [t.label for t in small]) == ("Face", ["Image 1 · Face"])
    assert all(t.image is not None for t in big + small)


def test_a_face_only_character_fills_the_large_tiles_and_says_what_is_hidden(sheets):
    char = ada()
    face = char.get_references(role="face")[0]
    big_title, big, small_title, small = sheets.charsheet._tiles([face] * 12)
    assert big_title == "Face" and len(big) == 4
    assert small_title == "More references · 2 more not shown" and len(small) == 6
    assert [t.label for t in big][0] == "Image 1 · Face"
    assert [t.label for t in small][-1] == "Image 10 · Face"


def test_a_licensed_sheet_carries_the_band_and_a_private_one_does_not(sheets):
    char = ada()
    lic = sheets.template.License("Omnicast Talents", "Advertising · image", "lic_live_Q2x8abcdefgh")
    licensed = sheets.charsheet.character_sheet(char, char.get_references(), lic)
    private = sheets.charsheet.character_sheet(char, char.get_references(), None)
    # The LICENSED pill sits at the band's left edge in the accent colour.
    probe = (sheets.template.PAD_X + 24, sheets.template.H - 80)
    assert licensed.getpixel(probe) == (0xFF, 0x8A, 0x4C)
    assert private.getpixel(probe) != (0xFF, 0x8A, 0x4C)


def test_the_palette_is_deterministic_and_largest_first(sheets):
    from PIL import Image

    image = Image.new("RGB", (48, 48), (200, 120, 90))
    image.paste((20, 30, 40), (0, 0, 48, 12))
    colours = sheets.charsheet.dominant_colours(image)
    assert colours[0] == "#C8785A" and "#141E28" in colours
    assert colours == sheets.charsheet.dominant_colours(image)


def test_studio_millisecond_stamps_read_as_dates(sheets):
    assert sheets.charsheet._date(1764547200) == "1 Dec 2025"
    assert sheets.charsheet._date(1764547200000) == "1 Dec 2025"


def test_a_hostile_name_cannot_push_the_header_off_the_sheet(sheets):
    from PIL import Image, ImageDraw

    draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    font = sheets.template._font(60, bold=True)
    fitted = sheets.template._fit(draw, "W" * 500, font, 900)
    assert fitted.endswith("…") and draw.textlength(fitted, font=font) <= 900
