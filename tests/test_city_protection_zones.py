from pathlib import Path

import pandas as pd

from scripts.build_city_protection_zones import APPROX_982, additional_zones, reconstruct_982


SOURCE = Path(__file__).resolve().parents[1] / "data/raw/city_protection_vertices_msk60.csv"


def test_reconstruction_preserves_source_and_validates_geometry():
    rows = pd.read_csv(SOURCE, dtype={"act": str}).query("act == '982'")
    x204 = rows.query("zone_code == 'ЕЗРЗ-3' and ring == 'outer_1' and vertex == 204")
    assert x204.x_north_m.tolist() == [49497.0]
    repair = reconstruct_982(rows)
    assert set(repair) == APPROX_982
    assert all(g.geom_type in ("Polygon", "MultiPolygon") and g.is_valid and g.area > 0
               for g in repair.values())
    assert 3000 < repair["ЕЗРЗ-3", "outer_2"].area < 3500


def test_reconstructed_parts_have_distinct_evidence():
    parts = [row for row in additional_zones(SOURCE) if row["act"].endswith("№ 982")]
    estimated = [row for row in parts if row["evidence"] == "presentation_approximation"]
    assert len(parts) == 28 and len(estimated) == 4
    assert {(q["zone_code"], q["part"]) for q in estimated} == APPROX_982
    assert all(q["display"] == "polygon" and q["geometry"].is_valid for q in estimated)
