"""The study builder offline: class conflicts, regional inventories, and raster/OBJ alignment."""
import json

import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")
from rasterio.transform import from_origin  # noqa: E402

from model_region import canopy_sources, material_codes, regional_classes, write_obj  # noqa: E402


def test_crop_inventory_keeps_open_water_and_built_ground():
    world = np.array([[10, 50, 80, 10]], dtype="uint8")
    inventory = np.array([[46, 46, 46, 21]], dtype="uint8")
    assert material_codes(world, inventory).tolist() == [[6, 10, 12, 1]]


def test_regional_inventory_preserves_nodata_and_unmapped_values(tmp_path):
    grid = from_origin(400000, 6000000, 20, 20)
    path = tmp_path / "source.tif"
    with rasterio.open(path, "w", driver="GTiff", width=2, height=2, count=1, dtype="uint8", transform=grid,
                       crs="EPSG:32631", nodata=255) as ds:
        ds.write(np.array([[3, 3], [12, 255]], dtype="uint8"), 1)
    legend = tmp_path / "legend.json"
    legend.write_text(json.dumps({"3": "coffee"}), encoding="utf-8")
    world = np.array([[10, 80], [10, 10]], dtype="uint8")
    classes = material_codes(world, np.zeros_like(world))
    regional_classes(path, legend, tmp_path, classes, world, "EPSG:32631", grid, 2)
    assert classes.tolist() == [[6, 12], [1, 1]]
    with rasterio.open(tmp_path / "regional-classes.tif") as result:
        assert result.read(1).tolist() == [[3, 3], [12, -1]]


def test_regional_inventory_rejects_unknown_class_names(tmp_path):
    grid = from_origin(400000, 6000000, 20, 20)
    path = tmp_path / "source.tif"
    with rasterio.open(path, "w", driver="GTiff", width=1, height=1, count=1, dtype="uint8", transform=grid,
                       crs="EPSG:32631") as ds:
        ds.write(np.array([[3]], dtype="uint8"), 1)
    legend = tmp_path / "legend.json"
    legend.write_text(json.dumps({"3": "cofee"}), encoding="utf-8")
    world = np.array([[10]], dtype="uint8")
    with pytest.raises(ValueError, match="Invalid regional mapping"):
        regional_classes(path, legend, tmp_path, material_codes(world, world * 0), world, "EPSG:32631", grid, 1)


def test_face_cell_alignment_and_missing_height(tmp_path):
    height = np.array([[10, 12], [14, np.nan]], dtype="float32")
    classes = np.array([[6, 4], [12, 6]], dtype="uint8")
    mask = np.array([[False, True], [False, False]])
    origin, proxies = write_obj(tmp_path, height, classes, 20, mask)
    assert origin == 10
    assert dict(proxies) == {"coffee": 1}
    terrain = (tmp_path / "terrain.obj").read_text(encoding="utf-8").split("o representative_vegetation")[0]
    vertices = [list(map(float, line.split()[1:])) for line in terrain.splitlines() if line.startswith("v ")]
    assert len(vertices) == 9
    assert vertices[0] == [-20, 0, -20] and vertices[-1] == [20, 0, 20]
    faces = [line for line in terrain.splitlines() if line.startswith("f ")]
    assert faces == ["f 1 4 2", "f 2 4 5", "f 2/2 5/5 3/3", "f 3/3 5/5 6/6", "f 4 7 5", "f 5 7 8"]
    assert b"\r\n" not in (tmp_path / "terrain.obj").read_bytes()


def test_canopy_height_suppresses_unresolved_tree_on_open_ground(tmp_path):
    classes = np.array([[1, 1], [4, 6]], dtype="uint8")
    canopy = np.array([[0, 12], [np.nan, 0]], dtype="float32")
    _, proxies = write_obj(tmp_path, np.zeros((2, 2)), classes, 20, canopy=canopy)
    assert dict(proxies) == {"woody_cover_unresolved": 1, "coffee": 1}


def test_canopy_tiles_cover_a_footprint_across_a_tile_edge():
    # Zoom-10 tiles are 360/1024 degrees wide; 45° W is a tile edge.
    urls = list(canopy_sources([-45.01, -44.99], [-21.37, -21.37]))
    assert len(urls) == 2 and all(u.endswith(".tif") for u in urls)


SENTINEL = "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/sentinel-2-c1-l2a/x/SCL.tif"


def test_catalogue_href_on_the_allowlist_passes():
    from model_region import STAC_ASSET_HOSTS, trusted_asset_href
    assert trusted_asset_href(SENTINEL) == SENTINEL
    assert all(not h.startswith(("http", "/")) for h in STAC_ASSET_HOSTS)


@pytest.mark.parametrize("href", [
    "/vsicurl/http://169.254.169.254/latest/meta-data/",
    "/vsis3/bucket/key.tif",
    "/etc/passwd",
    "file:///etc/passwd",
    "http://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/x/SCL.tif",
    "https://example.org/SCL.tif",
    "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com.evil.test/SCL.tif",
    "https://user" + "@" + "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/SCL.tif",  # credentials
    "https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com:8443/SCL.tif",
    "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com/SCL.tif",
    "",
    None,
])
def test_catalogue_href_elsewhere_is_refused(href):
    from model_region import UntrustedSource, trusted_asset_href
    with pytest.raises(UntrustedSource, match="catalogue"):
        trusted_asset_href(href)


def test_sentinel_search_checks_every_href_before_opening(monkeypatch):
    import io
    import model_region
    item = {"id": "S2X", "properties": {"datetime": "2025-08-31T13:00:00Z", "eo:cloud_cover": 1},
            "assets": {"visual": {"href": SENTINEL}, "scl": {"href": "/vsicurl/http://169.254.169.254/"}}}
    body = json.dumps({"features": [item]}).encode()
    monkeypatch.setattr(model_region, "urlopen", lambda *a, **k: io.BytesIO(body))
    opened = []
    monkeypatch.setattr(model_region, "aligned", lambda sources, *a: opened.append(sources))
    import datetime
    with pytest.raises(model_region.UntrustedSource):
        model_region.find_sentinel(-45.51, -21.37, datetime.date(2025, 8, 31), "EPSG:32723", None, 2)
    assert opened == []
