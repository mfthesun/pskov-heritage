import geopandas as gpd
import pytest
from shapely.geometry import LineString, box

from scripts.measure_planning_samples import WINDOWS, measure


def test_window_metrics_clip_coverage_but_measure_whole_counted_footprints():
    name, x, y = WINDOWS[0]
    buildings = gpd.GeoDataFrame(geometry=[
        box(x - 5, y - 5, x + 5, y + 5),
        box(x + 298, y, x + 308, y + 10),
    ], crs=32635)
    roads = gpd.GeoDataFrame({"highway": ["residential", "footway"]},
        geometry=[LineString([(x - 400, y), (x + 400, y)]),
                  LineString([(x, y - 400), (x, y + 400)])], crs=32635)

    label, count, share, median, length = measure(buildings, roads)[0]
    assert label == name and count == 1
    assert share == pytest.approx((100 + 20) / 480_000 * 100)
    assert median == pytest.approx(100)
    assert length == pytest.approx(0.6)
