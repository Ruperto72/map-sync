import pytest
from PIL import Image


def _dominant_channel(img: Image.Image, channel: int) -> float:
    """Returnerar andelen pixlar där 'channel' (0=R,1=G,2=B) är störst."""
    data = list(img.get_flattened_data())
    opaque = [(r, g, b, a) for r, g, b, a in data if a > 10]
    if not opaque:
        return 0.0
    dominant = sum(1 for r, g, b, a in opaque if (r, g, b)[channel] == max(r, g, b))
    return dominant / len(opaque)


def test_icons_import():
    import tray
    assert hasattr(tray, "_ICONS")
    assert set(tray._ICONS.keys()) == {"green", "yellow", "orange", "red"}


def test_each_icon_is_64x64_rgba():
    import tray
    for name, img in tray._ICONS.items():
        assert img.size == (64, 64), f"{name} har fel storlek: {img.size}"
        assert img.mode == "RGBA", f"{name} har fel mode: {img.mode}"


def test_green_icon_is_green():
    import tray
    assert _dominant_channel(tray._ICONS["green"], channel=1) > 0.3


def test_yellow_icon_is_red_green():
    # Gul = hög R och G, låg B
    import tray
    data = [px for px in tray._ICONS["yellow"].get_flattened_data() if px[3] > 10]
    avg_b = sum(px[2] for px in data) / len(data)
    avg_r = sum(px[0] for px in data) / len(data)
    assert avg_r > avg_b * 2, "Gul ikon saknar gult utseende"


def test_orange_icon_has_orange_pixels():
    import tray
    data = [px for px in tray._ICONS["orange"].get_flattened_data() if px[3] > 10]
    avg_r = sum(px[0] for px in data) / len(data)
    avg_b = sum(px[2] for px in data) / len(data)
    assert avg_r > avg_b * 2


def test_red_icon_is_red():
    import tray
    assert _dominant_channel(tray._ICONS["red"], channel=0) > 0.3


def test_icons_have_transparent_background():
    import tray
    for name, img in tray._ICONS.items():
        # Hörnet (0,0) ska vara transparent
        assert img.getpixel((0, 0))[3] == 0, f"{name}: (0,0) ska vara transparent"
