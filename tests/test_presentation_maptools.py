from matplotlib.text import Annotation
from PIL import Image

from scripts.presentation_maptools import finish_map, marker, new_map


def test_transparent_presentation_has_grid_north_and_lower_right_legend(tmp_path):
    out = tmp_path / "atlas.png"
    f, a = new_map((500000, 6400000, 501000, 6401000))
    a.axhspan(6399500, 6401500, color="#efefef")
    finish_map(f, a, [marker("Объект", "#345d8b")], out)
    assert a.get_window_extent().height >= 1600
    assert {t.get_text() for t in f.texts} == {"0", "100", "200 м", "С"}
    assert len(f.legends) == 1
    assert f.legends[0].get_title().get_text() == "Условные обозначения"
    assert f.legends[0].get_window_extent().x0 > a.get_window_extent().x1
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
        assert "Esri" in image.info["Description"]


def test_detail_extents_use_native_detail_without_upscaling():
    from scripts.plot_presentation_details import CENTER, NORTH, SOUTH
    from scripts.presentation_maptools import source_pixel_counts

    for extent in (CENTER, NORTH, SOUTH):
        assert min(source_pixel_counts(extent, 16)) >= 1660
        assert min(source_pixel_counts(extent, 15)) < 1660
