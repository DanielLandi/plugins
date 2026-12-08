#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "rasterio>=1.4", "pillow>=10", "certifi"]
# ///
"""Build a north-up vegetation study and a Y-up terrain OBJ around a WGS84 point."""

import argparse
import hashlib
import json
import math
import ssl
import tempfile
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

import certifi
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform

SERVICE = "https://ic.imagery1.arcgis.com/arcgis/rest/services/MapBiomas/ImageServer"
# The only hosts a catalogue (STAC) asset may point at. A spoofed or altered search response must not steer GDAL to
# /vsi… paths, local files, cloud metadata addresses or other hosts. GDAL 3.12 has no host allowlist option of its
# own, so every catalogue href goes through trusted_asset_href() before it is opened.
STAC_ASSET_HOSTS = ("e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com",)
# Internal study legend. WorldCover tree cover includes orchards and plantations.
LEGEND = {
    0: ("unknown", "#999699"),
    1: ("woody_cover_unresolved", "#658664"),
    2: ("woodland", "#254d37"),
    3: ("shrub", "#889746"),
    4: ("grass", "#adc474"),
    5: ("crop_unspecified", "#cbb878"),
    6: ("coffee", "#387349"),
    7: ("sugarcane", "#a7ad48"),
    8: ("other_perennial", "#699c59"),
    9: ("planted_forest", "#456f64"),
    10: ("built", "#9c8380"),
    11: ("bare", "#ba9878"),
    12: ("water", "#427d9c"),
    13: ("wetland", "#619c8f"),
    14: ("snow_ice", "#e6ede9"),
    15: ("moss_lichen", "#b3ae83"),
}
WORLDCOVER = {
    10: 1,
    20: 3,
    30: 4,
    40: 5,
    50: 10,
    60: 11,
    70: 14,
    80: 12,
    90: 13,
    95: 13,
    100: 15,
}
# Only explicitly identified classes override global cover. Mosaic of uses (21) is ambiguous.
BRAZIL = {
    3: 2,
    9: 9,
    11: 13,
    12: 4,
    15: 4,
    20: 7,
    24: 10,
    33: 12,
    39: 5,
    40: 5,
    41: 5,
    46: 6,
    47: 8,
    48: 8,
}
CREDITS = {
    "canopy": "Meta and World Resources Institute (WRI), 2026. Version 2 High Resolution Canopy Height Maps (CHMv2). Source imagery for CHM © 2016 Vantor. Clipped and reprojected under CC BY 4.0. https://registry.opendata.aws/dataforgood-fb-forestsv2/",
    "worldcover": "© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. CC BY 4.0. https://esa-worldcover.org/en/data-access",
    "dem": "Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Modified local grid. https://registry.opendata.aws/copernicus-dem/",
    "brazil": "MapBiomas Project – Collection 7.1 of the Annual Series of Land Cover and Land Use Maps of Brazil, 2021. CC BY 4.0. "
    + SERVICE,
}


class UntrustedSource(ValueError):
    """A catalogue asset outside STAC_ASSET_HOSTS."""


def trusted_asset_href(href):
    """Return `href` if it is https on an allowed catalogue host (default port, no credentials); refuse anything else."""
    parts = urlsplit(href) if isinstance(href, str) else None
    if (
        parts is None
        or parts.scheme != "https"
        or parts.hostname not in STAC_ASSET_HOSTS
        or parts.username is not None
        or parts.password is not None
        or parts.port not in (None, 443)
    ):
        raise UntrustedSource(
            f"Refusing catalogue asset {href!r}: only https on {', '.join(STAC_ASSET_HOSTS)} is read"
        )
    return href


def tile_sources(lon, lat, step, kind):
    origins = sorted(
        {
            (math.floor(x / step) * step, math.floor(y / step) * step)
            for x, y in zip(lon, lat)
        }
    )
    for west, south in origins:
        ew = f"{'E' if west >= 0 else 'W'}{abs(west):03d}"
        ns = f"{'N' if south >= 0 else 'S'}{abs(south):02d}"
        if kind == "worldcover":
            yield f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{ns}{ew}_Map.tif"
        else:
            tile = f"Copernicus_DSM_COG_10_{ns}_00_{ew}_00_DEM"
            yield f"https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"


def canopy_sources(lons, lats):
    """CHMv2 uses zoom-10 Web Mercator quadkeys. Several may cross one study."""
    keys = set()
    for lon, lat in zip(lons, lats):
        if abs(lat) > 85.0511:
            continue
        x = int((lon + 180) / 360 * 1024) % 1024
        y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 1024)
        keys.add(
            "".join(str(((x >> b) & 1) + 2 * ((y >> b) & 1)) for b in range(9, -1, -1))
        )
    for key in sorted(keys):
        yield (
            "https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/chm/"
            + key
            + ".tif"
        )


def canopy_window(folder, lons, lats, crs, affine, n, step):
    # Preserve small crown groups and woody corridors before summarising each cell.
    factor = max(1, min(2000 // n, step // 2))
    fine_transform = affine * rasterio.Affine.scale(1 / factor)
    data, used = aligned(
        canopy_sources(lons, lats), crs, fine_transform, n * factor, False
    )
    if not used:
        return None, []
    with rasterio.open(
        folder / "canopy-height.tif",
        "w",
        driver="GTiff",
        width=n * factor,
        height=n * factor,
        count=1,
        dtype="float32",
        crs=crs,
        transform=fine_transform,
        nodata=np.nan,
        compress="deflate",
    ) as dst:
        dst.write(data, 1)
    blocks = data.reshape(n, factor, n, factor).transpose(0, 2, 1, 3).reshape(n, n, -1)
    canopy = np.full((n, n), np.nan, dtype="float32")
    valid = np.isfinite(blocks).sum(axis=-1) >= factor * factor / 2
    if valid.any():
        canopy[valid] = np.nanpercentile(blocks[valid], 75, axis=-1)
    return canopy, used


def aligned(sources, crs, affine, n, categorical):
    dtype = "uint8" if categorical else "float32"
    missing = 0 if categorical else np.nan
    output = np.full((n, n), missing, dtype=dtype)
    used = []
    for source in sources:
        try:
            ds = rasterio.open(source)
        except rasterio.errors.RasterioIOError as exc:
            if str(source).startswith("https://") and "404" in str(exc):
                continue  # Ocean tiles can be absent. Leave them missing.
            raise
        with (
            ds,
            WarpedVRT(
                ds,
                crs=crs,
                transform=affine,
                width=n,
                height=n,
                dtype=dtype,
                nodata=missing,
                resampling=Resampling.nearest if categorical else Resampling.bilinear,
            ) as vrt,
        ):
            if ds.count != 1 or ds.crs is None:
                raise ValueError(
                    f"Expected a georeferenced single-band raster: {source}"
                )
            a = vrt.read(1, masked=True)
            valid = ~np.ma.getmaskarray(a)
            output[valid] = a.data[valid]
            if valid.any():
                used.append(str(source))
    return output, used


def download_brazil(bounds, epsg, n, destination):
    params = {
        "bbox": ",".join(map(str, bounds)),
        "bboxSR": epsg,
        "imageSR": epsg,
        "size": f"{n},{n}",
        "format": "tiff",
        "pixelType": "U8",
        "interpolation": "RSP_NearestNeighbor",
        "adjustAspectRatio": "false",
        "f": "image",
        "mosaicRule": json.dumps(
            {"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": [37]}
        ),
        "renderingRule": json.dumps({"rasterFunction": "None"}),
    }
    url = SERVICE + "/exportImage?" + urlencode(params)
    with urlopen(
        url, timeout=60, context=ssl.create_default_context(cafile=certifi.where())
    ) as response:
        data = response.read()
    destination.write_bytes(data)
    with rasterio.open(destination) as ds:
        if (
            ds.crs.to_epsg() != epsg
            or ds.shape != (n, n)
            or ds.count != 1
            or not np.allclose(ds.bounds, bounds, rtol=0, atol=0.02)
        ):
            raise ValueError("MapBiomas export returned a different grid")
    return url


def material_codes(cover, brazil):
    codes = np.zeros_like(cover)
    for source, target in WORLDCOVER.items():
        codes[cover == source] = target
    for source, target in BRAZIL.items():
        # Keep finer-scale mapped water and built areas within coarse crop pixels.
        mask = (brazil == source) & ~np.isin(cover, (50, 80))
        codes[mask] = target
    return codes


def regional_classes(source, legend_path, folder, classes, cover, crs, affine, n):
    """Overlay a licensed regional inventory with explicitly mapped, documented classes."""
    names = {name: code for code, (name, _) in LEGEND.items()}
    mapping = json.loads(Path(legend_path).read_text(encoding="utf-8"))
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError(
            "Provide a JSON object mapping source codes to study class names"
        )
    with rasterio.open(source) as ds:
        if ds.count != 1 or ds.crs is None or ds.dtypes[0] != "uint8":
            raise ValueError(
                "Regional inventory must be a georeferenced single-band uint8 raster"
            )
        with WarpedVRT(
            ds,
            crs=crs,
            transform=affine,
            width=n,
            height=n,
            dtype="int16",
            nodata=-1,
            resampling=Resampling.nearest,
        ) as vrt:
            data = vrt.read(1)
    interpreted = np.zeros((n, n), dtype=bool)
    for raw, name in mapping.items():
        if name not in names or not 0 <= int(raw) <= 255:
            raise ValueError(f"Invalid regional mapping: {raw} to {name}")
        mask = (data == int(raw)) & ~np.isin(cover, (50, 80))
        classes[mask] = names[name]
        interpreted |= mask
    if not interpreted.any():
        raise ValueError("No mapped regional inventory cells in this footprint")
    with rasterio.open(
        folder / "regional-classes.tif",
        "w",
        driver="GTiff",
        width=n,
        height=n,
        count=1,
        dtype="int16",
        crs=crs,
        transform=affine,
        nodata=-1,
        compress="deflate",
    ) as dst:
        dst.write(data, 1)
    return mapping


def find_sentinel(lon, lat, when, crs, affine, n):
    """Choose a dated, locally clear RGB observation, or retain categorical ground."""
    params = {
        "collections": "sentinel-2-c1-l2a",
        "limit": 60,
        "intersects": json.dumps({"type": "Point", "coordinates": [lon, lat]}),
        "datetime": f"{when - timedelta(days=90)}T00:00:00Z/{when}T23:59:59Z",
    }
    search = "https://earth-search.aws.element84.com/v1/search?" + urlencode(params)
    with urlopen(
        search, timeout=35, context=ssl.create_default_context(cafile=certifi.where())
    ) as response:
        features = json.load(response)["features"]
    # Try the most recent plausible granules first. Scene-wide cloud percentages
    # only prioritize requests; selection depends on SCL inside the footprint.
    candidates = sorted(
        features, key=lambda f: f["properties"]["datetime"], reverse=True
    )
    candidates = [
        f for f in candidates if f["properties"].get("eo:cloud_cover", 100) < 65
    ]
    for item in candidates[:12]:
        assets = item["assets"]
        if "visual" not in assets or "scl" not in assets:
            continue
        url = trusted_asset_href(assets["scl"]["href"])
        visual = trusted_asset_href(assets["visual"]["href"])
        scl, _ = aligned([url], crs, affine, n, True)
        clear = np.isin(scl, (2, 4, 5, 6, 11))
        if clear.mean() >= 0.98:
            stamp = item["properties"]["datetime"]
            credit = f"Contains modified Copernicus Sentinel data {stamp[:4]}, Sentinel-2 L2A {item['id']}, acquired {stamp}."
            info = {
                "item": item["id"],
                "acquired": stamp,
                "clear_fraction": float(clear.mean()),
                "scl_url": url,
                "terrain_shadow_fraction": float((scl == 2).mean()),
            }
            return visual, credit, info, scl
    return (
        None,
        None,
        {
            "status": "No candidate met 98% local clear coverage in the 90-day search window."
        },
        None,
    )


def optical_window(source, folder, crs, affine, n, step):
    """Clip declared RGB data and estimate directional texture on the study grid."""
    from PIL import Image

    # At most 2,500 pixels per side. Never upsample the optical input for analysis.
    with rasterio.open(source) as ds:
        if ds.count < 3 or ds.crs is None or ds.dtypes[:3] != ("uint8",) * 3:
            raise ValueError(
                "Optical input must have three georeferenced 8-bit RGB bands in order"
            )
        from rasterio.warp import calculate_default_transform

        projected, _, _ = calculate_default_transform(
            ds.crs, crs, ds.width, ds.height, *ds.bounds
        )
        native = max(abs(projected.a), abs(projected.e))
        factor = max(1, min(2500 // n, int(step / native + 0.02)))
        transform_hi = affine * rasterio.Affine.scale(1 / factor)
        with WarpedVRT(
            ds,
            crs=crs,
            transform=transform_hi,
            width=n * factor,
            height=n * factor,
            resampling=Resampling.bilinear,
        ) as vrt:
            bands = vrt.read([1, 2, 3], masked=True)
    valid = ~np.any(np.ma.getmaskarray(bands), axis=0)
    if not valid.any():
        raise ValueError("Optical image has no valid pixels on the requested grid")
    rgb = bands.filled(0)
    with rasterio.open(
        folder / "optical.tif",
        "w",
        driver="GTiff",
        width=n * factor,
        height=n * factor,
        count=3,
        dtype="uint8",
        crs=crs,
        transform=transform_hi,
        compress="deflate",
    ) as out:
        out.write(rgb)
        out.write_mask(valid)
    Image.fromarray(rgb.transpose(1, 2, 0)).save(folder / "optical.jpg", quality=94)

    def cell_mean(a):
        return a.reshape(n, factor, n, factor).mean(axis=(1, 3))

    cell_valid = cell_mean(valid) == 1
    # East and south gradients, axial direction in radians. At coarse resolution
    # no within-cell orientation can be estimated.
    direction = np.full((n, n), np.nan, dtype="float32")
    if factor >= 4:
        south, east = np.gradient(rgb.astype("float32").mean(axis=0))
        a, b, c = (
            cell_mean(east * east),
            cell_mean(south * south),
            cell_mean(east * south),
        )
        strength = np.hypot(a - b, 2 * c) / np.maximum(a + b, 0.0001)
        coherent = cell_valid & (strength >= 0.5) & (a + b >= 1)
        direction[coherent] = (
            0.5 * np.arctan2(2 * c[coherent], a[coherent] - b[coherent]) + np.pi / 2
        )
    return cell_valid, direction, step / factor


def write_obj(
    folder, height, classes, step, optical=None, directions=None, canopy=None
):
    n = len(height)
    origin = float(np.nanmin(height))
    colors = {name: tuple(bytes.fromhex(rgb[1:])) for name, rgb in LEGEND.values()}
    colors.update(crown=(52, 96, 55), bush=(85, 116, 57), coffee_hedge=(45, 89, 48))
    with (folder / "terrain.mtl").open("w", encoding="utf-8", newline="\n") as f:
        for name, rgb in colors.items():
            f.write(
                f"newmtl {name}\nKd " + " ".join(f"{v / 255:.4f}" for v in rgb) + "\n\n"
            )
        if optical is not None:
            f.write("newmtl optical_ground\nKd 1 1 1\nmap_Kd optical.jpg\n")
    # A sample is at a cell centre. Interpolate the surrounding four samples
    # at each shared corner and keep missing source cells as holes.
    padded = np.pad(height, 1, mode="edge")
    values = np.stack(
        [padded[dy : dy + n + 1, dx : dx + n + 1] for dy in (0, 1) for dx in (0, 1)]
    )
    usable = np.isfinite(values)
    nodes = np.nansum(values, axis=0) / np.maximum(1, usable.sum(axis=0))
    stride = n + 1
    counts = Counter()
    rng = np.random.default_rng(13579)
    with (folder / "terrain.obj").open("w", encoding="utf-8", newline="\n") as f:
        f.write("mtllib terrain.mtl\no terrain\n")
        for r, c in np.ndindex(nodes.shape):
            y = nodes[r, c] - origin if usable[:, r, c].any() else 0
            f.write(f"v {(c - n / 2) * step:.2f} {y:.2f} {(r - n / 2) * step:.2f}\n")
        if optical is not None:
            for r, c in np.ndindex(nodes.shape):
                f.write(f"vt {c / n:.7f} {1 - r / n:.7f}\n")
        last = None
        for r, c in np.ndindex(height.shape):
            if not np.isfinite(height[r, c]):
                continue
            textured = optical is not None and optical[r, c]
            mat = "optical_ground" if textured else LEGEND[classes[r, c]][0]
            if mat != last:
                f.write("usemtl " + mat + "\n")
                last = mat
            i = r * stride + c + 1
            for triangle in [
                (i, i + stride, i + 1),
                (i + 1, i + stride, i + stride + 1),
            ]:
                f.write(
                    "f "
                    + " ".join(f"{k}/{k}" if textured else str(k) for k in triangle)
                    + "\n"
                )
        idx = stride * stride + 1
        f.write("o representative_vegetation\n")
        for r, c in np.ndindex(height.shape):
            cls = classes[r, c]
            patch = nodes[r : r + 2, c : c + 2]
            if cls not in (1, 2, 3, 6, 8, 9) or not np.isfinite(height[r, c]):
                continue
            # A study proxy at land-cover scale; crop hedges summarize rows within a cell.
            rx, rz, h = {
                1: (2, 2, 4),
                2: (3.5, 3.5, 9),
                3: (1.6, 1.6, 1.8),
                6: (1, step * 0.38, 2.2),
                8: (2, 2, 3),
                9: (2.5, 2.5, 8),
            }[cls]
            u, v = rng.uniform(0.32, 0.68, 2) if cls in (1, 2, 3) else (0.5, 0.5)
            x, z = (c + u - n / 2) * step, (r + v - n / 2) * step
            # Interpolate on the same triangle split as the terrain faces.
            nw, ne, sw, se = patch.ravel()
            y = (
                nw + (ne - nw) * u + (sw - nw) * v
                if u + v <= 1
                else se + (sw - se) * (1 - u) + (ne - se) * (1 - v)
            ) - origin
            h *= rng.uniform(0.84, 1.15)
            if canopy is not None and np.isfinite(canopy[r, c]) and cls in (1, 2, 3, 9):
                h = float(canopy[r, c])
                if h < 0.8:
                    continue
                rx = rz = min(rx, max(0.5, h * 0.45))
            rx, rz = min(rx, step * 0.4), min(rz, step * 0.4)
            angle = 0.0
            if cls == 6 and directions is not None and np.isfinite(directions[r, c]):
                angle = directions[r, c] - np.pi / 2
            cs, sn = np.cos(angle), np.sin(angle)
            for dx, dy, dz in [
                (0, 0, 0),
                (-rx, h * 0.48, 0),
                (0, h * 0.48, rz),
                (rx, h * 0.48, 0),
                (0, h * 0.48, -rz),
                (0, h, 0),
            ]:
                f.write(
                    f"v {x + dx * cs - dz * sn:.2f} {y + dy:.2f} {z + dx * sn + dz * cs:.2f}\n"
                )
            f.write(
                "usemtl "
                + ("coffee_hedge" if cls == 6 else "bush" if cls in (3, 8) else "crown")
                + "\n"
            )
            for j in range(4):
                a, b = idx + 1 + j, idx + 1 + (j + 1) % 4
                f.write(f"f {idx} {b} {a}\nf {idx + 5} {a} {b}\n")
            counts[LEGEND[cls][0]] += 1
            idx += 6
    return origin, counts


def add_arguments(parser):
    """The study options, shared by this script and the plugin's `region` command."""
    parser.add_argument("latitude", type=float)
    parser.add_argument("longitude", type=float)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--no-canopy",
        action="store_true",
        help="Skip the optional WRI/Meta canopy-height layer",
    )
    parser.add_argument("--width-m", type=int, default=2000)
    parser.add_argument("--cell-m", type=int, default=20)
    parser.add_argument(
        "--brazil-2021",
        action="store_true",
        help="Use the Brazil MapBiomas Collection 7.1 crop layer",
    )
    parser.add_argument(
        "--land-use", help="Regional single-band uint8 land-use GeoTIFF or COG"
    )
    parser.add_argument(
        "--land-use-legend",
        type=Path,
        help="JSON mapping source codes to study class names",
    )
    parser.add_argument(
        "--land-use-credit",
        help="Regional inventory provider, date, licence and source",
    )
    parser.add_argument(
        "--imagery-date",
        type=date.fromisoformat,
        default=None,
        help="End date YYYY-MM-DD for the automatic Sentinel-2 search (default today UTC)",
    )
    parser.add_argument(
        "--class-only", action="store_true", help="Skip optical imagery"
    )
    parser.add_argument(
        "--imagery",
        help="Licensed, cloud-reviewed georeferenced 8-bit RGB file or COG URL",
    )
    parser.add_argument(
        "--imagery-credit",
        help="Optical provider, collection, acquisition date, licence and source",
    )
    return parser


def main(argv=None):
    parser = add_arguments(argparse.ArgumentParser(description=__doc__))
    run(parser.parse_args(argv), parser)


def run(args, parser):
    """Build the study described by parsed `args`; `parser.error` reports bad combinations."""
    regional = (args.land_use, args.land_use_legend, args.land_use_credit)
    if any(regional) and not all(regional):
        parser.error(
            "Supply --land-use, --land-use-legend and --land-use-credit together"
        )
    if args.land_use and args.brazil_2021:
        parser.error("Choose one regional land-use inventory")
    if bool(args.imagery) != bool(args.imagery_credit):
        parser.error("Supply both --imagery and --imagery-credit")
    if (
        args.class_only
        and (args.imagery or args.imagery_date)
        or args.imagery
        and args.imagery_date
    ):
        parser.error(
            "Choose one optical mode: supplied RGB, automatic date search, or class-only"
        )
    lat, lon, width, step = args.latitude, args.longitude, args.width_m, args.cell_m
    if not (-90 < lat < 90 and -180 <= lon < 180):
        parser.error("Latitude must be between the poles and longitude in [-180, 180)")
    if (
        step <= 0
        or width <= 0
        or width % step
        or not 2 <= width // step <= 500
        or width > 20000
    ):
        parser.error(
            "Use a width up to 20 km, divisible by cell size, with 2–500 cells across"
        )
    if args.output.exists():
        parser.error("Choose a new output directory")
    epsg = (
        32661
        if lat >= 84
        else 32761
        if lat <= -80
        else (32600 if lat >= 0 else 32700) + min(60, math.floor((lon + 180) / 6) + 1)
    )
    crs = f"EPSG:{epsg}"
    xx, yy = transform("EPSG:4326", crs, [lon], [lat])
    x, y = xx[0], yy[0]
    bounds = x - width / 2, y - width / 2, x + width / 2, y + width / 2
    affine = from_origin(bounds[0], bounds[3], step, step)
    n = width // step
    # Sample a grid across the footprint so tile seams (including longitude wrap) are included.
    gx, gy = np.meshgrid(
        np.linspace(bounds[0], bounds[2], 17), np.linspace(bounds[1], bounds[3], 17)
    )
    lon_grid, lat_grid = transform(crs, "EPSG:4326", gx.ravel(), gy.ravel())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        folder = Path(tmp) / "study"
        folder.mkdir()
        with rasterio.Env(
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            CURL_CA_BUNDLE=certifi.where(),
            GDAL_HTTP_TIMEOUT="45",
            GDAL_HTTP_MAX_RETRY="2",
        ):
            wc, cover_sources = aligned(
                tile_sources(lon_grid, lat_grid, 3, "worldcover"), crs, affine, n, True
            )
            height, dem_sources = aligned(
                tile_sources(lon_grid, lat_grid, 1, "dem"), crs, affine, n, False
            )
        if not np.isfinite(height).any() or not wc.any():
            raise ValueError(
                "No usable land-cover or elevation data across this footprint"
            )
        crops = np.zeros_like(wc)
        sources = {"dem": dem_sources, "worldcover": cover_sources}
        canopy = None
        canopy_status = "Disabled by caller"
        if not args.no_canopy:
            try:
                with rasterio.Env(
                    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                    CURL_CA_BUNDLE=certifi.where(),
                    GDAL_HTTP_TIMEOUT="35",
                ):
                    canopy, used = canopy_window(
                        folder, lon_grid, lat_grid, crs, affine, n, step
                    )
                canopy_status = "No usable canopy-height tile"
                if used:
                    sources["canopy"] = used
                    canopy_status = (
                        "75th percentile estimated canopy height per study cell"
                    )
            except rasterio.errors.RasterioIOError as exc:
                canopy_status = f"Canopy unavailable: {exc}"
        if args.brazil_2021:
            file = folder / "mapbiomas-2021.tif"
            sources["brazil"] = download_brazil(bounds, epsg, n, file)
            with rasterio.open(file) as ds:
                crops = ds.read(1, masked=True).filled(0)
            if not np.isin(crops, list(BRAZIL) + [21]).any():
                raise ValueError("No classified Brazil observations in this footprint")
        classes = material_codes(wc, crops)
        regional_legend = None
        if args.land_use:
            with rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CURL_CA_BUNDLE=certifi.where()
            ):
                regional_legend = regional_classes(
                    args.land_use,
                    args.land_use_legend,
                    folder,
                    classes,
                    wc,
                    crs,
                    affine,
                    n,
                )
        for name, data, nodata in [
            ("height", height, np.nan),
            ("worldcover", wc, 0),
            ("vegetation", classes, 0),
        ]:
            with rasterio.open(
                folder / (name + ".tif"),
                "w",
                driver="GTiff",
                width=n,
                height=n,
                count=1,
                dtype=data.dtype,
                crs=crs,
                transform=affine,
                nodata=nodata,
                compress="deflate",
            ) as dst:
                dst.write(data, 1)
        optical = direction = None
        optical_m = None
        credits = {key: CREDITS[key] for key in sources}
        if args.land_use:
            sources["regional"] = args.land_use
            credits["regional"] = args.land_use_credit
        imagery, credit = args.imagery, args.imagery_credit
        qa = {
            "status": "Optical disabled by caller"
            if args.class_only
            else "User supplied licensed optical window"
        }
        clear = None
        with rasterio.Env(
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            CURL_CA_BUNDLE=certifi.where(),
            GDAL_HTTP_TIMEOUT="45",
            GDAL_HTTP_MAX_RETRY="2",
            CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF,.tiff,.TIFF",
        ):
            if not imagery and not args.class_only:
                when = args.imagery_date or datetime.now(UTC).date()
                try:
                    imagery, credit, qa, clear = find_sentinel(
                        lon, lat, when, crs, affine, n
                    )
                except (URLError, TimeoutError, rasterio.errors.RasterioIOError) as exc:
                    qa = {"status": f"Sentinel lookup unavailable: {exc}"}
                qa["search_end"] = when.isoformat()
            if imagery:
                optical, direction, optical_m = optical_window(
                    imagery, folder, crs, affine, n, step
                )
                if clear is not None:
                    optical &= np.isin(clear, (2, 4, 5, 6, 11))
                    direction[~np.isin(clear, (4, 5))] = np.nan
                sources["optical"] = imagery
                credits["optical"] = credit
        if not imagery:
            print(qa["status"])
        origin, proxies = write_obj(
            folder, height, classes, step, optical, direction, canopy
        )
        meta = {
            "center_wgs84_lat_lon": [lat, lon],
            "visual_review": {
                "google_maps": "https://www.google.com/maps/@"
                + "?"
                + urlencode(
                    {
                        "api": 1,
                        "map_action": "map",
                        "center": f"{lat},{lon}",
                        "zoom": 17,
                        "basemap": "satellite",
                    }
                ),
                "google_earth": f"https://earth.google.com/web/search/{lat},{lon}",
            },
            "crs": crs,
            "bounds_wsen_m": bounds,
            "cell_m": step,
            "axes": "OBJ X east, Y up, Z south; north is at the top of each raster",
            "vertical_origin_egm2008_m": origin,
            "source_urls": sources,
            "credits": credits,
            "canopy_status": canopy_status,
            "regional_class_mapping": regional_legend,
            "optical_qa": qa,
            "optical_sample_m": optical_m,
            "retrieved_utc": datetime.now(UTC).isoformat(),
            "class_legend": LEGEND,
            "class_counts": {
                LEGEND[k][0]: int((classes == k).sum()) for k in np.unique(classes)
            },
            "missing_height_cells": int(np.isnan(height).sum()),
            "proxy_counts": proxies,
            "interpretation": "DSM includes canopy and structures. Plant heights and densities are illustrative. Where directional texture resolves, the optical study uses its dominant axis for hedge orientation; elsewhere the proxy orientation is illustrative.",
            "sha256": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(folder.iterdir())
            },
        }
        (folder / "study.json").write_text(
            json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        folder.rename(args.output)
    print(args.output / "terrain.obj")


if __name__ == "__main__":
    main()
