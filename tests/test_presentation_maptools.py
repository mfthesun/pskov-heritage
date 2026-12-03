from matplotlib.text import Annotation
from PIL import Image

from scripts.presentation_maptools import finish_map, marker, new_map


def test_transparent_presentation_has_grid_north_and_lower_right_legend(tmp_path):
    out = tmp_path / "atlas.png"
    f, a = new_map("00", "Контроль макета", "Условная область",
                   (500000, 6400000, 501000, 6401000))
    a.axhspan(6399500, 6401500, color="#efefef")
    finish_map(f, a, [marker("Объект", "#345d8b")], "Пояснение", "Источники", out)
    assert len(f.legends) == 1
    assert f.legends[0].get_title().get_text() == "Условные обозначения"
    assert f.legends[0].get_window_extent().y1 < a.get_window_extent().y0
    marks=[r for r in f.artists if hasattr(r,"get_width")]
    ground_width=a.get_xlim()[1]-a.get_xlim()[0]
    expected_width=200/ground_width*a.get_window_extent().width
    assert abs(sum(r.get_window_extent().width for r in marks)-expected_width)<1e-6
    assert all(not r.get_window_extent().overlaps(a.get_window_extent()) for r in marks)
    arrow = next(t for t in a.texts if isinstance(t, Annotation))
    assert arrow.xy[0] == arrow.get_position()[0]
    assert arrow.xy[1] > arrow.get_position()[1]
    with Image.open(out) as image:
        assert image.mode == "RGBA" and image.size == (2400, 1800)
        assert all(image.getpixel(p)[3] == 0 for p in [(0, 0), (2399, 0), (0, 1799), (2399, 1799)])
        assert image.getpixel((850, 700))[3] == 255
