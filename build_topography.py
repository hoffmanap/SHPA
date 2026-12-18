"""
build_topography.py  --  SHPA topography layers

Inputs
  sunsetparking.GEOjson          parcel polygons (WGS84)
  <DEM.tif>                      USGS 3DEP 1 m bare-earth DEM, NAD83 / UTM 13N (EPSG:26913), meters

Outputs
  contours_1ft.geojson           1-foot contours, clipped to the parcel footprint (WGS84)
  parcel_topography.json         per-parcel DEM metrics keyed by OBJECTID

Usage
  python build_topography.py path/to/USGS_1M_13_x35y352_NM_SouthCentral_2018_D19.tif

Requires: numpy, scipy, scikit-image, shapely>=2, pyproj, tifffile, imagecodecs
"""
import json
import sys

import numpy as np
import tifffile
from pyproj import Transformer
from scipy.ndimage import gaussian_filter
from shapely import contains_xy
from shapely.geometry import LineString, MultiLineString, Polygon, mapping, shape
from shapely.ops import transform, unary_union
from skimage.measure import find_contours

PARCELS = "sunsetparking.GEOjson"
OUT_CONTOURS = "contours_1ft.geojson"
OUT_METRICS = "parcel_topography.json"

M_PER_FT = 0.3048
CLOSE_RADIUS_M = 25.0     # bridges street/alley gaps so the footprint is one contiguous neighborhood shape
CONTOUR_SIGMA_PX = 2.0    # gaussian smoothing before contouring (1 m pixels) -- removes lidar micro-noise
METRIC_SIGMA_PX = 1.0     # lighter smoothing before computing slope
SIMPLIFY_M = 0.25
ROW_RING_M = 8.0          # width of the right-of-way strip sampled outside each parcel
EDGE_IN_M = 2.0           # strip inside the parcel boundary used for lot-vs-ROW comparison
EDGE_OUT_M = 4.0

to_utm = Transformer.from_crs(4326, 26913, always_xy=True).transform
to_wgs = Transformer.from_crs(26913, 4326, always_xy=True).transform


def load_dem(path):
    with tifffile.TiffFile(path) as t:
        page = t.pages[0]
        arr = page.asarray().astype("float32")
        scale = page.tags["ModelPixelScaleTag"].value
        tie = page.tags["ModelTiepointTag"].value
    assert abs(scale[0] - 1.0) < 1e-6 and abs(scale[1] - 1.0) < 1e-6, "expected 1 m pixels"
    # nodata is -999999 in some USGS projects and float32-min in others; real terrain is nowhere near either
    arr[~np.isfinite(arr) | (arr < -1.0e4)] = np.nan
    return arr, tie[3], tie[4]  # array, x of left edge, y of top edge


def main(dem_path):
    # ---- parcels -> UTM, footprint ------------------------------------------------
    fc = json.load(open(PARCELS, encoding="utf-8"))
    parcels = []
    for f in fc["features"]:
        if not f.get("geometry"):
            continue
        geom = transform(to_utm, shape(f["geometry"]))
        parcels.append((f["properties"]["OBJECTID"], geom))
    ids = [p[0] for p in parcels]
    assert len(ids) == len(set(ids)), "OBJECTID is not unique"
    all_union = unary_union([g for _, g in parcels])

    closed = all_union.buffer(CLOSE_RADIUS_M).buffer(-CLOSE_RADIUS_M)
    parts = list(closed.geoms) if closed.geom_type == "MultiPolygon" else [closed]
    footprint = unary_union([Polygon(p.exterior) for p in parts])  # fill interior holes
    print(f"parcels: {len(parcels)}  union area: {all_union.area/1e4:.1f} ha  "
          f"footprint area: {footprint.area/1e4:.1f} ha  parts: {len(parts)}")

    # ---- DEM window ---------------------------------------------------------------
    dem, x0, y0 = load_dem(dem_path)
    minx, miny, maxx, maxy = footprint.buffer(30).bounds
    c0, c1 = int(np.floor(minx - x0)), int(np.ceil(maxx - x0))
    r0, r1 = int(np.floor(y0 - maxy)), int(np.ceil(y0 - miny))
    assert c0 >= 0 and r0 >= 0 and c1 <= dem.shape[1] and r1 <= dem.shape[0], "DEM does not cover parcels"
    win = dem[r0:r1, c0:c1]
    del dem
    print("window", win.shape, "nan cells:", int(np.isnan(win).sum()))
    # fill any nodata by nearest valid so filters do not spread NaN
    if np.isnan(win).any():
        from scipy.ndimage import distance_transform_edt
        idx = distance_transform_edt(np.isnan(win), return_distances=False, return_indices=True)
        win = win[tuple(idx)]
    wx0 = x0 + c0                  # window left edge (UTM x)
    wy0 = y0 - r0                  # window top edge (UTM y)

    z_ft = win / M_PER_FT
    z_c = gaussian_filter(z_ft, CONTOUR_SIGMA_PX)
    z_m = gaussian_filter(win, METRIC_SIGMA_PX)

    # ---- contours -----------------------------------------------------------------
    rr, cc = np.mgrid[0:win.shape[0], 0:win.shape[1]]
    xs = wx0 + cc + 0.5
    ys = wy0 - rr - 0.5
    inside_fp = contains_xy(footprint, xs, ys)
    lo = int(np.ceil(z_c[inside_fp].min()))
    hi = int(np.floor(z_c[inside_fp].max()))
    print(f"elevation within footprint: {z_c[inside_fp].min():.1f} - {z_c[inside_fp].max():.1f} ft")

    feats = []
    nverts = 0
    for level in range(lo, hi + 1):
        lines = []
        for ln in find_contours(z_c, level):
            if len(ln) < 4:
                continue
            pts = [(wx0 + c + 0.5, wy0 - r - 0.5) for r, c in ln]
            lines.append(LineString(pts))
        if not lines:
            continue
        clipped = MultiLineString(lines).intersection(footprint)
        if clipped.is_empty:
            continue
        geoms = []
        for g in (clipped.geoms if hasattr(clipped, "geoms") else [clipped]):
            if g.geom_type == "LineString" and g.length > 2.0:
                geoms.append(g.simplify(SIMPLIFY_M))
            elif g.geom_type == "MultiLineString":
                geoms.extend(h.simplify(SIMPLIFY_M) for h in g.geoms if h.length > 2.0)
        if not geoms:
            continue
        mls = transform(to_wgs, MultiLineString(geoms))
        coords = [[[round(x, 6), round(y, 6)] for x, y in g.coords] for g in mls.geoms]
        nverts += sum(len(c) for c in coords)
        feats.append({
            "type": "Feature",
            "properties": {"ft": level, "index": level % 5 == 0},
            "geometry": {"type": "MultiLineString", "coordinates": coords},
        })
    json.dump({"type": "FeatureCollection", "features": feats}, open(OUT_CONTOURS, "w"),
              separators=(",", ":"))
    print(f"contour levels: {len(feats)}  vertices: {nverts}")

    # ---- per-parcel metrics -------------------------------------------------------
    gy, gx = np.gradient(z_m, 1.0, 1.0)             # meters per meter
    slope_pct = 100.0 * np.hypot(gx, gy)
    z_m_ft = z_m / M_PER_FT

    def mask_for(geom):
        b = geom.bounds
        ca, cb = max(int(np.floor(b[0] - wx0)), 0), min(int(np.ceil(b[2] - wx0)), win.shape[1])
        ra, rb = max(int(np.floor(wy0 - b[3])), 0), min(int(np.ceil(wy0 - b[1])), win.shape[0])
        sub_x, sub_y = xs[ra:rb, ca:cb], ys[ra:rb, ca:cb]
        m = contains_xy(geom, sub_x, sub_y)
        return (slice(ra, rb), slice(ca, cb)), m

    metrics = {}
    for oid, geom in parcels:
        sl, m = mask_for(geom)
        if m.sum() < 4:
            continue
        zz = z_m_ft[sl][m]
        ss = slope_pct[sl][m]
        rec = {
            "elev_ft": round(float(zz.mean()), 2),
            "relief_ft": round(float(np.percentile(zz, 98) - np.percentile(zz, 2)), 2),
            "slope_pct": round(float(ss.mean()), 2),
        }
        # right-of-way strip: outside this parcel, not inside any other parcel
        ring = geom.buffer(ROW_RING_M).difference(all_union)
        if not ring.is_empty and ring.area > 5.0:
            rsl, rm = mask_for(ring)
            if rm.sum() >= 4:
                rec["row_slope_pct"] = round(float(slope_pct[rsl][rm].mean()), 2)
                # lot-edge vs street-edge elevation (positive = lot sits above the street)
                edge_in = geom.difference(geom.buffer(-EDGE_IN_M))
                near_out = geom.buffer(EDGE_OUT_M).difference(all_union)
                if not near_out.is_empty and not edge_in.is_empty:
                    isl, im = mask_for(edge_in)
                    osl, om = mask_for(near_out)
                    if im.sum() >= 4 and om.sum() >= 4:
                        rec["lot_above_row_ft"] = round(
                            float(z_m_ft[isl][im].mean() - z_m_ft[osl][om].mean()), 2)
        metrics[str(oid)] = rec
    json.dump(metrics, open(OUT_METRICS, "w"), separators=(",", ":"))
    print(f"parcel metrics: {len(metrics)} parcels  "
          f"with ROW strip: {sum('row_slope_pct' in v for v in metrics.values())}")


if __name__ == "__main__":
    main(sys.argv[1])
