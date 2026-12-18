
# Sunset Heights Parking Prevalence Dashboard (SHPA)
  
An interactive urban planning dashboard analyzing the prevalence and commonness of off-street parking configurations within the historic **Sunset Heights Neighborhood** in El Paso, Texas.

🚀 **[👉 Click Here to Open the Interactive Dashboard](https://hoffmanap.github.io/SHPA/)**

---

## 📊 Project Overview

This tool maps, filters, and visualizes urban parcel metrics to evaluate how off-street parking capacity intersects with architectural eras, residential unit density, and underlying zoning regulations. Understanding these patterns is key to assessing local development feasibility and auditing municipal zoning constraints (such as parking minimums).

The dynamic client-side application integrates a spatial geospatial interface with responsive charting elements, providing a unified platform to splice architectural and parking data metrics.
 
---

## 🛠️ Key Dashboard Features

* **Interactive Spatial Layer (Leaflet.js):** Custom polygon-rendered map mapping historic Sunset Heights parcels. Features are explicitly color-coded via conditional logic:
    * 🟢 **Emerald Green:** Properties with verified Off-Street Parking (`OffStreet: Y`).
    * 🔴 **Rose Red:** Properties missing dedicated Off-Street Parking (`OffStreet: N`).
* **Dynamic Yield KPI Card:** An analytical engine tracks and updates a major metric card revealing the exact **percentage of selected properties that have off-street parking**, allowing instant context when changing criteria.
* **Clustered Multi-Series Bar Charts (Chart.js):** Three baseline charts calculate the percentage breakdown of parking availability (`Y` vs `N`) across:
    1.  **Zoning District** configurations (e.g., `R-4-H`, `A-3-H`).
    2.  **Decade Built** structural timelines.
    3.  **Building Use Descriptions** (LBCS Structure Classifications).
* **Advanced Multi-Attribute Sidepanel Filters:** Granular client-side data cascading logic across:
    * *Property Address* (Instant text lookup string matching).
    * *Unit Count / Residential Scale* (Segmented into Single Unit `1`, Missing/Middle Multi-family `2-4`, or High-Density Multi-family `5+` options).
    * *Parking Configuration Type* (Surface lot, detached/attached garage, hybrid).
    * *Curb Cut Presence* (`Y`/`N` options indicating structural right-of-way infrastructure).

---

## 🗂️ Data Dictionary & Filter Attributes

The underlying spatial layer parses the following specific schema metrics extracted directly from neighborhood structural surveys:

1.  `address`: The physical siting address of the property parcel.
2.  `ll_address_count`: The total unit load/density on site (crucial for evaluating multifamily trends).
3.  `lbcs_structure_desc`: The Land Based Classification Standards (LBCS) structural descriptions for building use.
4.  `zoning`: The base City of El Paso zoning district classification (with `-H` historical designations).
5.  `yearbuilt`: The baseline structural year of construction.
6.  `OffStreet`: Binary marker (`Y`/`N`) confirming off-street asset presence.
7.  `Type`: Explanatory configuration type (`Surface`, `Garage`, `Garage/Surface`, etc.).
8.  `CurbCut`: Operational flag (`Y`/`N`) assessing physical access connectivity.

---

## ⛰️ Terrain Layer & Topography Metrics

Added to test whether steep ground limits off-street parking.

* **1-ft contour layer** (`contours_1ft.geojson`): generated from the USGS 3DEP 1 m bare-earth LiDAR DEM (2014 Rio Grande / Fort Bliss project, tile `x35y352`), lightly smoothed (2 m Gaussian) and clipped to the parcel footprint. The footprint is the union of all parcels with street/alley gaps closed (25 m), so contours also run through the rights-of-way. 5-ft index contours are drawn heavier and labeled at zoom 17+. Use the **Terrain Layer** control to show all contours, index contours only, or none. Contours are terrain, so the parcel filters do not affect them.
* **Per-parcel LiDAR metrics** (`parcel_topography.json`, keyed by `OBJECTID`):
    * `slope_pct`: mean ground slope inside the parcel.
    * `relief_ft`: 98th minus 2nd percentile elevation inside the parcel.
    * `row_slope_pct`: mean ground slope in the 8 m strip just outside the parcel that is not part of another parcel (street, sidewalk, alley). This is a proxy for frontage grade, and it blends street grade with cross-slope.
    * `lot_above_row_ft`: lot-edge elevation minus adjacent street-edge elevation (positive = lot sits above the street).
    * `elev_ft`: mean parcel elevation (NAVD88, feet).
* **New dashboard controls:** Parcel Slope and Street-Strip Slope filters, a "Color by Mean Parcel Slope" map mode, and a **Parking Rate by Terrain** chart showing the share of parcels with off-street parking within each terrain bin (faded bars have fewer than 10 parcels).
* **Rebuild:** `python build_topography.py path/to/DEM.tif` (needs numpy, scipy, scikit-image, shapely, pyproj, tifffile, imagecodecs).
* **Units note:** `highest_parcel_elevation` / `lowest_parcel_elevation` in the parcel file are in **meters** (they match the DEM's mean elevation of ~1,163 m). The dashboard converts the elevation delta to feet before binning.

---

## 💻 Tech Stack & Performance

* **Frontend Interface:** Pure HTML5, Tailwind CSS framework.
* **Mapping API:** Leaflet.js with keyless basemaps (OpenStreetMap, desaturated so parcel colors dominate; optional Esri aerial imagery and light gray), switchable from the map's layer control.
* **Data Aggregation Engine:** Chart.js for canvas-rendered relational data matrices.
* **Data Footprint:** Optimized and minified GeoJSON geometry records baked directly into the document container to bypass asynchronous CORS request blockers, ensuring ultra-fast load times when hosted as static pages.

---
