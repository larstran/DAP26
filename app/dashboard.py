"""Interactive, offline-first rental analytics desk for Ho Chi Minh City."""

from __future__ import annotations

import copy
import importlib.util
import html
import json
import re
import sys
import textwrap
import unicodedata
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit_shadcn_ui as ui

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
from url_valuator import CafeLandError, fetch_cafeland_listing


ROOT = APP_DIR.parent
DATA_PATH = ROOT / "DAP26_BT3_Dataset_Cleaned.csv"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
GEOJSON_PATH = ASSETS_DIR / "hcmc_districts.geojson"
MODEL_DIR = ROOT / "model_gia_thue"
EVALUATION_DIR = MODEL_DIR / "evaluation"
EXAMPLE_PATH = MODEL_DIR / "example_compare.json"
MODEL_NAMES = {
    "LightGBM": "lightgbm_existing",
    "ExtraTrees": "extratrees_new",
}
PROPERTY_TYPES = ["phong_tro_ktx", "can_ho", "nha_nguyen_can"]
FEATURES = [
    "dien_tich_m2",
    "property_type",
    "quan_huyen",
    "title_raw",
    "so_phong_ngu",
    "so_toilet",
    "has_gac_lung",
    "has_may_lanh",
    "is_full_furniture",
]
DESK_VIEWS = [
    "Market Map",
    "Valuation & URL",
    "Evaluation",
]
MAP_METRICS = {
    "Unit rent (median, thousand VND/m²)": "don_gia_nghin_m2",
    "Monthly rent (median, million VND)": "gia_thue_trieu_thang",
    "Listing count": "listing_count",
}
THEMES = {
    "dark": {
        "app_bg": "#1C2329",
        "card": "#262F36",
        "elevated": "#2E3942",
        "border": "#38444D",
        "map_bg": "#161C21",
        "text": "#E8F0EE",
        "muted": "#9FB2AE",
        "accent": "#79BD9A",
        "secondary": "#3B8686",
        "highlight": "#CFF09E",
        "chart_colors": ["#CFF09E", "#A8DBA8", "#79BD9A", "#3B8686", "#0B486B"],
        "choropleth_colors": ["#0B486B", "#3B8686", "#79BD9A", "#A8DBA8", "#CFF09E"],
        "map_stroke": "#4F616C",
        "neutral": "#313B42",
        "selected": "#CFF09E",
        "selected_width": 2.8,
        "grid": "#38444D",
    },
    "light": {
        "app_bg": "#F4F7F6",
        "card": "#FFFFFF",
        "elevated": "#F8FBFA",
        "border": "#D7E2DF",
        "map_bg": "#E7EEEC",
        "text": "#0B2938",
        "muted": "#4D666A",
        "accent": "#0B486B",
        "secondary": "#3B8686",
        "highlight": "#CFF09E",
        "chart_colors": ["#0B486B", "#3B8686", "#79BD9A", "#A8DBA8", "#CFF09E"],
        "choropleth_colors": ["#CFF09E", "#A8DBA8", "#79BD9A", "#3B8686", "#0B486B"],
        "map_stroke": "#4B5F66",
        "neutral": "#CBD5D1",
        "selected": "#0B486B",
        "selected_width": 2.8,
        "grid": "#D7E2DF",
    },
}

# Each value is a set of names commonly used by local HCMC district GeoJSONs.
# The source labels are the 22 non-"Khác" values emitted by standardize_data.py.
DISTRICT_KEY_NORMALIZATION = {
    "Quận 1": ("Quận 1", "District 1", "Q1", "1"),
    "Quận 3": ("Quận 3", "District 3", "Q3", "3"),
    "Quận 4": ("Quận 4", "District 4", "Q4", "4"),
    "Quận 5": ("Quận 5", "District 5", "Q5", "5"),
    "Quận 6": ("Quận 6", "District 6", "Q6", "6"),
    "Quận 7": ("Quận 7", "District 7", "Q7", "7"),
    "Quận 8": ("Quận 8", "District 8", "Q8", "8"),
    "Quận 10": ("Quận 10", "District 10", "Q10", "10"),
    "Quận 11": ("Quận 11", "District 11", "Q11", "11"),
    "Quận 12": ("Quận 12", "District 12", "Q12", "12"),
    "Bình Thạnh": ("Bình Thạnh", "Binh Thanh", "Binh Thanh District", "Quận Bình Thạnh"),
    "Gò Vấp": ("Gò Vấp", "Go Vap", "Go Vap District", "Quận Gò Vấp"),
    "Phú Nhuận": ("Phú Nhuận", "Phu Nhuan", "Phu Nhuan District", "Quận Phú Nhuận"),
    "Tân Bình": ("Tân Bình", "Tan Binh", "Tan Binh District", "Quận Tân Bình"),
    "Tân Phú": ("Tân Phú", "Tan Phu", "Tan Phu District", "Quận Tân Phú"),
    "Bình Tân": ("Bình Tân", "Binh Tan", "Binh Tan District", "Quận Bình Tân"),
    "TP. Thủ Đức": (
        "TP. Thủ Đức",
        "Thành phố Thủ Đức",
        "Thủ Đức",
        "Thu Duc City",
        "Thu Duc",
        "Quận 2",
        "Quận 9",
        "District 2",
        "District 9",
    ),
    "Nhà Bè": ("Nhà Bè", "Nha Be", "Nha Be District", "Huyện Nhà Bè"),
    "Hóc Môn": ("Hóc Môn", "Hoc Mon", "Hoc Mon District", "Huyện Hóc Môn"),
    "Bình Chánh": ("Bình Chánh", "Binh Chanh", "Binh Chanh District", "Huyện Bình Chánh"),
    "Củ Chi": ("Củ Chi", "Cu Chi", "Cu Chi District", "Huyện Củ Chi"),
    "Cần Giờ": ("Cần Giờ", "Can Gio", "Can Gio District", "Huyện Cần Giờ"),
}

# Exact source `name` values mapped to the 22 cleaned-dataset labels.
GEOJSON_NAME_TO_DISTRICT = {
    "QUẬN 1": "Quận 1",
    "QUẬN 3": "Quận 3",
    "QUẬN 4": "Quận 4",
    "QUẬN 5": "Quận 5",
    "QUẬN 6": "Quận 6",
    "QUẬN 7": "Quận 7",
    "QUẬN 8": "Quận 8",
    "QUẬN 10": "Quận 10",
    "QUẬN 11": "Quận 11",
    "QUẬN 12": "Quận 12",
    "QUẬN GÒ VẤP": "Gò Vấp",
    "QUẬN PHÚ NHUẬN": "Phú Nhuận",
    "QUẬN TÂN BÌNH": "Tân Bình",
    "QUẬN TÂN PHÚ": "Tân Phú",
    "QUẬN BÌNH THẠNH": "Bình Thạnh",
    "QUẬN BÌNH TÂN": "Bình Tân",
    "THÀNH PHỐ THỦ ĐỨC": "TP. Thủ Đức",
    "HUYỆN HÓC MÔN": "Hóc Môn",
    "HUYỆN CỦ CHI": "Củ Chi",
    "HUYỆN BÌNH CHÁNH": "Bình Chánh",
    "HUYỆN NHÀ BÈ": "Nhà Bè",
    "HUYỆN CẦN GIỜ": "Cần Giờ",
}

# Approximate district centroids for the no-GeoJSON fallback only. These are
# district-level reference locations, never per-listing coordinates.
DISTRICT_CENTROIDS = {
    "Quận 1": (10.7769, 106.7009),
    "Quận 3": (10.7844, 106.6844),
    "Quận 4": (10.7578, 106.7043),
    "Quận 5": (10.7540, 106.6630),
    "Quận 6": (10.7460, 106.6350),
    "Quận 7": (10.7340, 106.7210),
    "Quận 8": (10.7240, 106.6280),
    "Quận 10": (10.7730, 106.6670),
    "Quận 11": (10.7650, 106.6500),
    "Quận 12": (10.8670, 106.6410),
    "Bình Thạnh": (10.8030, 106.7070),
    "Gò Vấp": (10.8370, 106.6650),
    "Phú Nhuận": (10.7990, 106.6770),
    "Tân Bình": (10.8010, 106.6520),
    "Tân Phú": (10.7900, 106.6270),
    "Bình Tân": (10.7650, 106.6030),
    "TP. Thủ Đức": (10.8510, 106.7530),
    "Nhà Bè": (10.6950, 106.7340),
    "Hóc Môn": (10.8830, 106.5900),
    "Bình Chánh": (10.6880, 106.5770),
    "Củ Chi": (11.0060, 106.5130),
    "Cần Giờ": (10.4110, 106.9540),
}

AMENITY_DEFAULTS_NOTE = (
    "The source standardization rules default missing room/gac/AC/furniture values "
    "to 1 bedroom and 0 for gac, AC, and full furniture; private WC defaults to 1 "
    "for rooms, apartments, and whole homes; missing free-hours/cooking flags default "
    "to 1. The cleaned CSV has no row-level imputation markers, so the dashboard "
    "cannot identify which individual values were imputed."
)


def _normalized_key(value: object) -> str:
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "", value.lower())


_NORMALIZED_DISTRICT_ALIASES = {
    district: {_normalized_key(alias) for alias in aliases}
    for district, aliases in DISTRICT_KEY_NORMALIZATION.items()
}
_NORMALIZED_GEOJSON_NAME_TO_DISTRICT = {
    _normalized_key(source_name): district
    for source_name, district in GEOJSON_NAME_TO_DISTRICT.items()
}


def _district_from_geojson_name(value: object) -> str | None:
    normalized = _normalized_key(value)
    if normalized in _NORMALIZED_GEOJSON_NAME_TO_DISTRICT:
        return _NORMALIZED_GEOJSON_NAME_TO_DISTRICT[normalized]
    for district, aliases in _NORMALIZED_DISTRICT_ALIASES.items():
        if normalized in aliases:
            return district
    return None


@st.cache_data(show_spinner=False)
def load_listings() -> pd.DataFrame:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(f"Rental dataset not found: {DATA_PATH}")
    frame = pd.read_csv(DATA_PATH)
    required = {
        "quan_huyen",
        "property_type",
        "gia_thue_trieu_thang",
        "dien_tich_m2",
        "don_gia_nghin_m2",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Rental dataset is missing columns: {sorted(missing)}")
    return frame


@st.cache_data(show_spinner=False)
def load_geojson(path: str) -> dict:
    with open(path, encoding="utf-8") as file:
        document = json.load(file)
    if document.get("type") != "FeatureCollection" or not isinstance(document.get("features"), list):
        raise ValueError(f"{path} must be a GeoJSON FeatureCollection")
    if len(document["features"]) != 22:
        raise ValueError(f"{path} must contain exactly 22 district features")
    coordinates = []
    for feature in document["features"]:
        geometry = feature.get("geometry") or {}
        if geometry.get("type") not in {"Polygon", "MultiPolygon"}:
            raise ValueError(f"{path} contains a non-polygon geometry")
        stack = [geometry.get("coordinates", [])]
        while stack:
            value = stack.pop()
            if (
                isinstance(value, list)
                and len(value) >= 2
                and all(isinstance(item, (int, float)) for item in value[:2])
            ):
                coordinates.append(value[:2])
            elif isinstance(value, list):
                stack.extend(value)
    if not coordinates:
        raise ValueError(f"{path} contains no polygon coordinates")
    longitudes, latitudes = zip(*coordinates)
    if not (
        min(longitudes) >= 106.3
        and max(longitudes) <= 107.1
        and min(latitudes) >= 10.3
        and max(latitudes) <= 11.2
    ):
        raise ValueError(f"{path} coordinates are outside the expected HCMC bounds")
    return document


@st.cache_data(show_spinner=False)
def load_evaluation_csv(name: str) -> pd.DataFrame:
    path = EVALUATION_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation file not found: {path}")
    return pd.read_csv(path)


@st.cache_data(show_spinner=False)
def load_evaluation_report() -> dict:
    path = EVALUATION_DIR / "report.json"
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation report not found: {path}")
    with open(path, encoding="utf-8") as file:
        return json.load(file)


@st.cache_resource(show_spinner="Loading rental models…")
def load_models():
    if str(MODEL_DIR) not in sys.path:
        sys.path.insert(0, str(MODEL_DIR))
    import joblib
    from rental_models import predict, validate

    bundles = {
        key: joblib.load(MODEL_DIR / "models" / f"{name}.joblib")
        for key, name in MODEL_NAMES.items()
    }
    return bundles, predict, validate


def _apply_filters(
    frame: pd.DataFrame,
    property_types: list[str],
    rent_range: tuple[float, float],
    area_range: tuple[float, float],
) -> pd.DataFrame:
    return frame.loc[
        frame["property_type"].isin(property_types)
        & frame["gia_thue_trieu_thang"].between(*rent_range)
        & frame["dien_tich_m2"].between(*area_range)
    ].copy()


def _display_value(value: float, metric: str) -> str:
    if pd.isna(value):
        return "—"
    if metric == "gia_thue_trieu_thang":
        return f"{value:,.2f} M"
    if metric == "don_gia_nghin_m2":
        return f"{value:,.0f}"
    return f"{value:,.0f}"


def _metric_card(
    title: str,
    value: str,
    delta: str | None,
    description: str,
    *,
    delay: float = 0.0,
    card_class: str = "",
) -> None:
    safe_title = html.escape(str(title))
    safe_value = html.escape(str(value))
    safe_description = html.escape(str(description))
    safe_delta = html.escape(str(delta)) if delta else ""
    classes = f"desk-card metric-card {card_class}".strip()
    delta_markup = (
        f'<div class="metric-delta">{safe_delta}</div>' if safe_delta else ""
    )
    markup = (
        f'<article class="{classes}" style="animation-delay:{max(0.0, delay):.2f}s">'
        f'<div class="metric-title">{safe_title}</div>'
        f'<div class="metric-value">{safe_value}</div>'
        f"{delta_markup}"
        f'<div class="metric-description">{safe_description}</div>'
        "</article>"
    )
    st.markdown(
        markup,
        unsafe_allow_html=True,
    )


def _theme_tokens() -> dict[str, object]:
    mode = st.session_state.get("theme_mode", "dark")
    return THEMES[mode if mode in THEMES else "dark"]


def _plotly_colorscale(colors: list[str]) -> list[list[object]]:
    return [[index / (len(colors) - 1), color] for index, color in enumerate(colors)]


def _rgba(color: str, alpha: float) -> str:
    red, green, blue = (int(color[index : index + 2], 16) for index in (1, 3, 5))
    return f"rgba({red},{green},{blue},{alpha})"


def _apply_plotly_theme(fig: go.Figure) -> go.Figure:
    theme = _theme_tokens()
    transparent = "rgba(0,0,0,0)"
    fig.update_layout(
        template="plotly_dark" if st.session_state.get("theme_mode") == "dark" else "plotly_white",
        font={"family": '"Plus Jakarta Sans", sans-serif', "color": theme["text"]},
        colorway=theme["chart_colors"],
        paper_bgcolor=transparent,
        plot_bgcolor=transparent,
        legend={
            "font": {"color": theme["muted"]},
            "title": {"font": {"color": theme["text"]}},
            "bgcolor": transparent,
        },
    )
    if fig.layout.title.text:
        fig.layout.title.font.color = theme["text"]
    else:
        fig.layout.title.text = ""
    if "coloraxis" in fig.layout and fig.layout.coloraxis.colorbar.title.text:
        fig.layout.coloraxis.colorbar.title.font.color = theme["text"]
        fig.layout.coloraxis.colorbar.tickfont.color = theme["muted"]
        fig.layout.coloraxis.colorbar.bgcolor = transparent
    for axis_name in ("xaxis", "yaxis"):
        if axis_name in fig.layout:
            axis = fig.layout[axis_name]
            axis.update(
                tickfont={"color": theme["muted"]},
                gridcolor=theme["grid"],
                zerolinecolor=theme["border"],
            )
            if axis.title.text:
                axis.title.font.color = theme["text"]
    for trace in fig.data:
        if trace.type == "choropleth":
            colorbar_title = trace.colorbar.title.text or ""
            trace.colorbar.update(
                tickfont={"color": theme["muted"]},
                bgcolor=transparent,
            )
            if colorbar_title:
                trace.colorbar.title.font.color = theme["text"]
        elif trace.type == "scattergeo" and trace.marker.showscale:
            colorbar_title = trace.marker.colorbar.title.text or ""
            trace.marker.colorbar.update(
                tickfont={"color": theme["muted"]},
                bgcolor=transparent,
            )
            if colorbar_title:
                trace.marker.colorbar.title.font.color = theme["text"]
    return fig


def _district_statistics(frame: pd.DataFrame) -> pd.DataFrame:
    known = frame.loc[frame["quan_huyen"].isin(DISTRICT_KEY_NORMALIZATION)]
    stats = known.groupby("quan_huyen").agg(
        n=("quan_huyen", "size"),
        gia_thue_trieu_thang=("gia_thue_trieu_thang", "median"),
        rent_p25=("gia_thue_trieu_thang", lambda values: values.quantile(0.25)),
        rent_p75=("gia_thue_trieu_thang", lambda values: values.quantile(0.75)),
        don_gia_nghin_m2=("don_gia_nghin_m2", "median"),
    )
    stats["listing_count"] = stats["n"]
    stats = stats.reindex(DISTRICT_KEY_NORMALIZATION.keys())
    stats["n"] = stats["n"].fillna(0).astype(int)
    return stats


def _geojson_match(geojson: dict) -> tuple[str | None, dict[str, list[tuple[str, str]]]]:
    features = geojson["features"]
    property_names = []
    for feature in features:
        properties = feature.get("properties") or {}
        for name in properties:
            if name not in property_names:
                property_names.append(name)
    preferred = [
        "quan_huyen",
        "district",
        "name",
        "NAME_2",
        "NAME_1",
        "ten_quan",
        "ten",
    ]
    ordered = [name for name in preferred if name in property_names]
    ordered.extend(name for name in property_names if name not in ordered)
    best_key = None
    best_matches: dict[str, list[tuple[str, str]]] = {}
    for name in ordered:
        matches: dict[str, list[tuple[str, str]]] = {}
        for feature in features:
            properties = feature.get("properties") or {}
            raw_value = properties.get(name)
            district = _district_from_geojson_name(raw_value)
            if district is not None:
                matches.setdefault(district, []).append((str(raw_value), district))
        if sum(map(len, matches.values())) > sum(map(len, best_matches.values())):
            best_key, best_matches = name, matches
    return best_key, best_matches


def _map_event_district(event: object) -> str | None:
    selection = getattr(event, "selection", None)
    points = getattr(selection, "points", []) if selection is not None else []
    if not points and isinstance(event, dict):
        points = event.get("selection", {}).get("points", [])
    for point in points:
        if isinstance(point, dict):
            custom = point.get("customdata")
            location = point.get("location")
        else:
            custom = getattr(point, "customdata", None)
            location = getattr(point, "location", None)
        if isinstance(custom, (list, tuple, np.ndarray)) and len(custom):
            label = str(custom[0])
            if label in DISTRICT_KEY_NORMALIZATION:
                return label
        if location is not None:
            district = _district_from_geojson_name(location)
            if district is not None:
                return district
    return None


def _metric_from_stats(stats: pd.DataFrame, district: str, metric: str) -> float:
    if district not in stats.index or pd.isna(stats.loc[district, metric]):
        return float("nan")
    return float(stats.loc[district, metric])


def _color_scale_value(value: float, minimum: float, maximum: float) -> str:
    theme = _theme_tokens()
    colors = theme["chart_colors"]
    if pd.isna(value):
        return str(theme["neutral"])
    if maximum <= minimum:
        return str(colors[0])
    fraction = min(1.0, max(0.0, (value - minimum) / (maximum - minimum)))
    index = min(len(colors) - 1, round(fraction * (len(colors) - 1)))
    return str(colors[index])


def _geojson_for_plotly(geojson: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(geojson)
    for feature in normalized.get("features", []):
        geometry = feature.get("geometry") or {}
        geometry_type = geometry.get("type")
        coordinates = geometry.get("coordinates")
        polygons = (
            [coordinates]
            if geometry_type == "Polygon" and isinstance(coordinates, list)
            else coordinates
            if geometry_type == "MultiPolygon" and isinstance(coordinates, list)
            else []
        )
        for polygon in polygons or []:
            if not isinstance(polygon, list):
                continue
            for ring_index, ring in enumerate(polygon):
                if not isinstance(ring, list) or len(ring) < 4:
                    continue
                signed_area = sum(
                    point[0] * next_point[1] - next_point[0] * point[1]
                    for point, next_point in zip(ring, ring[1:])
                ) / 2
                # Plotly's D3 geo projection expects clockwise exterior rings.
                should_reverse = (
                    signed_area > 0 if ring_index == 0 else signed_area < 0
                )
                if should_reverse:
                    ring.reverse()
    return normalized


def _render_folium_map(
    stats: pd.DataFrame, metric: str, threshold: int, selected_district: str
) -> str | None:
    import folium
    from streamlit_folium import st_folium

    theme = _theme_tokens()
    metric_values = [
        float(stats.loc[name, metric])
        for name in DISTRICT_CENTROIDS
        if not pd.isna(stats.loc[name, metric]) and stats.loc[name, "n"] >= threshold
    ]
    minimum = min(metric_values, default=0.0)
    maximum = max(metric_values, default=1.0)
    map_view = folium.Map(
        location=[10.78, 106.70],
        zoom_start=10,
        tiles="CartoDB positron",
        control_scale=True,
    )
    for district, (latitude, longitude) in DISTRICT_CENTROIDS.items():
        row = stats.loc[district]
        value = row[metric]
        eligible = row["n"] >= threshold and not pd.isna(value)
        color = (
            _color_scale_value(float(value), minimum, maximum)
            if eligible
            else theme["neutral"]
        )
        radius = 8 if district == selected_district else 6
        folium.CircleMarker(
            location=[latitude, longitude],
            radius=radius,
            color=theme["selected"] if district == selected_district else theme["map_stroke"],
            weight=theme["selected_width"] if district == selected_district else 1,
            fill=True,
            fill_color=color,
            fill_opacity=0.92,
            tooltip=district,
            popup=f"{district} · n={int(row['n'])} · {_display_value(value, metric)}",
        ).add_to(map_view)
    clicked = st_folium(
        map_view,
        height=520,
        use_container_width=True,
        returned_objects=["last_object_clicked_tooltip"],
        key="leaflet_district_map",
    )
    label = clicked.get("last_object_clicked_tooltip") if clicked else None
    return label if label in DISTRICT_KEY_NORMALIZATION else None


def _render_choropleth(
    geojson: dict,
    property_key: str,
    matched_features: dict[str, list[tuple[str, str]]],
    stats: pd.DataFrame,
    metric: str,
    threshold: int,
    selected_district: str,
) -> go.Figure:
    theme = _theme_tokens()
    geojson = _geojson_for_plotly(geojson)
    feature_locations = [
        (raw_name, district)
        for district, matches in matched_features.items()
        for raw_name, _ in matches
    ]
    eligible = [
        (raw_name, district)
        for raw_name, district in feature_locations
        if stats.loc[district, "n"] >= threshold
        and not pd.isna(stats.loc[district, metric])
    ]
    neutral = [item for item in feature_locations if item not in eligible]
    fig = go.Figure()

    def hover_data(district: str) -> list[object]:
        row = stats.loc[district]
        return [
            district,
            int(row["n"]),
            row["gia_thue_trieu_thang"],
            row["rent_p25"],
            row["rent_p75"],
            row["don_gia_nghin_m2"],
        ]

    if neutral:
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                featureidkey=f"properties.{property_key}",
                locations=[raw for raw, _ in neutral],
                z=[1] * len(neutral),
                zmin=0,
                zmax=1,
                colorscale=[[0, theme["neutral"]], [1, theme["neutral"]]],
                showscale=False,
                marker_line_color=theme["map_stroke"],
                marker_line_width=1.1,
                customdata=[hover_data(district) for _, district in neutral],
                hovertemplate=(
                    "%{customdata[0]}<br>n=%{customdata[1]}"
                    "<br>Median rent=%{customdata[2]:.2f} M"
                    "<br>P25–P75=%{customdata[3]:.2f}–%{customdata[4]:.2f} M"
                    "<br>Median unit rent=%{customdata[5]:.0f} thousand VND/m²"
                    "<br>Below threshold / no filtered sample<extra></extra>"
                ),
                name="Below sample threshold",
            )
        )
    if eligible:
        values = [float(stats.loc[district, metric]) for _, district in eligible]
        metric_label = next(label for label, key in MAP_METRICS.items() if key == metric)
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                featureidkey=f"properties.{property_key}",
                locations=[raw for raw, _ in eligible],
                z=values,
                zmin=min(values),
                zmax=max(values) if max(values) > min(values) else min(values) + 1,
                colorscale=_plotly_colorscale(theme["choropleth_colors"]),
                colorbar={
                    "orientation": "h",
                    "thickness": 10,
                    "len": 0.88,
                    "x": 0.5,
                    "xanchor": "center",
                    "y": -0.07,
                    "yanchor": "top",
                    "title": {
                        "text": metric_label,
                        "side": "top",
                        "font": {"color": theme["text"], "size": 10},
                    },
                    "tickfont": {"color": theme["muted"], "size": 9},
                    "bgcolor": "rgba(0,0,0,0)",
                },
                marker_line_color=theme["map_stroke"],
                marker_line_width=1.1,
                customdata=[hover_data(district) for _, district in eligible],
                hovertemplate=(
                    "%{customdata[0]}<br>n=%{customdata[1]}"
                    "<br>Median rent=%{customdata[2]:.2f} M"
                    "<br>P25–P75=%{customdata[3]:.2f}–%{customdata[4]:.2f} M"
                    "<br>Median unit rent=%{customdata[5]:.0f} thousand VND/m²"
                    "<br>Map metric=%{z:,.2f}<extra></extra>"
                ),
                name="District metric",
            )
        )
    selected_locations = [
        raw_name
        for raw_name, district in feature_locations
        if district == selected_district
    ]
    if selected_locations:
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                featureidkey=f"properties.{property_key}",
                locations=selected_locations,
                z=[0] * len(selected_locations),
                zmin=0,
                zmax=1,
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                showscale=False,
                marker_line_color=theme["selected"],
                marker_line_width=theme["selected_width"],
                hoverinfo="skip",
                name="Selected district",
            )
        )
    fig.update_geos(
        fitbounds="locations",
        visible=True,
        projection_type="mercator",
        bgcolor=theme["map_bg"],
        showland=True,
        landcolor=theme["map_bg"],
        showocean=True,
        oceancolor=theme["map_bg"],
        showlakes=True,
        lakecolor=theme["map_bg"],
        showcoastlines=False,
        showframe=False,
        showcountries=False,
        showrivers=False,
    )
    fig.update_layout(
        height=390,
        margin={"l": 0, "r": 0, "t": 4, "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme["map_bg"],
        geo={"fitbounds": "locations"},
        showlegend=False,
    )
    return _apply_plotly_theme(fig)


def _render_centroid_bubbles(
    stats: pd.DataFrame,
    metric: str,
    threshold: int,
    metric_label: str,
    selected_district: str,
) -> go.Figure:
    theme = _theme_tokens()
    rows = []
    for district, (latitude, longitude) in DISTRICT_CENTROIDS.items():
        row = stats.loc[district]
        value = row[metric]
        eligible = row["n"] >= threshold and not pd.isna(value)
        rows.append(
            {
                "district": district,
                "lat": latitude,
                "lon": longitude,
                "n": int(row["n"]),
                "value": float(value) if not pd.isna(value) else None,
                "eligible": eligible,
            }
        )
    data = pd.DataFrame(rows)
    fig = go.Figure()
    eligible = data.loc[data["eligible"]]
    neutral = data.loc[~data["eligible"]]
    if not eligible.empty:
        values = eligible["value"].astype(float)
        fig.add_trace(
            go.Scattergeo(
                lat=eligible["lat"],
                lon=eligible["lon"],
                text=eligible["district"],
                customdata=eligible[["district", "n", "value"]],
                mode="markers+text",
                textposition="top center",
                marker={
                    "size": np.clip(np.sqrt(eligible["n"]) * 1.6, 8, 34),
                    "color": values,
                    "colorscale": _plotly_colorscale(theme["choropleth_colors"]),
                    "cmin": float(values.min()),
                    "cmax": float(values.max()) if values.max() > values.min() else float(values.min() + 1),
                    "showscale": True,
                    "opacity": 0.92,
                    "colorbar": {
                        "title": {"text": metric_label, "side": "top"},
                        "orientation": "h",
                        "thickness": 10,
                        "len": 0.88,
                        "x": 0.5,
                        "xanchor": "center",
                        "y": -0.07,
                        "yanchor": "top",
                    },
                    "line": {"color": theme["map_stroke"], "width": 1.2},
                },
                hovertemplate=(
                    "%{customdata[0]}<br>n=%{customdata[1]}"
                    "<br>Metric=%{customdata[2]:,.2f}<extra></extra>"
                ),
                name="District centroid",
            )
        )
    if not neutral.empty:
        fig.add_trace(
            go.Scattergeo(
                lat=neutral["lat"],
                lon=neutral["lon"],
                text=neutral["district"],
                customdata=neutral[["district", "n", "value"]],
                mode="markers+text",
                textposition="top center",
                marker={
                    "size": np.clip(np.sqrt(neutral["n"]) * 1.6, 8, 34),
                    "color": theme["neutral"],
                    "opacity": 0.92,
                    "line": {"color": theme["map_stroke"], "width": 1.2},
                },
                hovertemplate=(
                    "%{customdata[0]}<br>n=%{customdata[1]}"
                    "<br>Below threshold / no filtered sample<extra></extra>"
                ),
                name="Below sample threshold",
            )
        )
    selected_centroid = DISTRICT_CENTROIDS.get(selected_district)
    if selected_centroid:
        fig.add_trace(
            go.Scattergeo(
                lat=[selected_centroid[0]],
                lon=[selected_centroid[1]],
                mode="markers",
                marker={
                    "size": 20,
                    "color": "rgba(0,0,0,0)",
                    "line": {
                        "color": theme["selected"],
                        "width": theme["selected_width"],
                    },
                },
                hoverinfo="skip",
                showlegend=False,
                name="Selected district",
            )
        )
    fig.update_layout(
        height=390,
        margin={"l": 0, "r": 0, "t": 4, "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme["map_bg"],
        geo={
            "projection_type": "mercator",
            "showland": True,
            "landcolor": theme["map_canvas"],
            "showocean": True,
            "oceancolor": theme["map_bg"],
            "showlakes": True,
            "lakecolor": theme["map_bg"],
            "showcoastlines": True,
            "coastlinecolor": theme["map_stroke"],
            "lonaxis_range": [106.35, 107.05],
            "lataxis_range": [10.25, 11.15],
        },
        showlegend=False,
    )
    return _apply_plotly_theme(fig)


def _render_map(
    frame: pd.DataFrame,
    metric_label: str,
    metric: str,
    threshold: int,
    selected_district: str,
) -> str | None:
    stats = _district_statistics(frame)
    geojson_exists = GEOJSON_PATH.is_file()
    geojson = None
    property_key = None
    matched_features = {}
    geojson_problem = ""
    if geojson_exists:
        try:
            geojson = load_geojson(str(GEOJSON_PATH))
            property_key, matched_features = _geojson_match(geojson)
            has_polygons = (
                property_key is not None
                and set(matched_features) == set(DISTRICT_KEY_NORMALIZATION)
            )
            if not has_polygons:
                geojson_problem = (
                    f"Matched {len(matched_features)}/22 district labels from "
                    f"properties.{property_key or 'name'}."
                )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            has_polygons = False
            geojson_problem = str(error)
    else:
        has_polygons = False

    folium_available = (
        importlib.util.find_spec("folium") is not None
        and importlib.util.find_spec("streamlit_folium") is not None
    )
    use_leaflet = False
    if folium_available:
        use_leaflet = st.toggle(
            "Use Leaflet tiles (requires internet)",
            value=False,
            key="use_leaflet_tiles",
        )
    if use_leaflet:
        st.info("Leaflet tiles are a network-backed 2D option; the default map is offline-safe.")
        return _render_folium_map(
            stats,
            metric,
            threshold,
            st.session_state.get("selected_district", "Quận 1"),
        )

    if has_polygons:
        fig = _render_choropleth(
            geojson, property_key, matched_features, stats, metric, threshold,
            selected_district,
        )
        event = st.plotly_chart(
            fig,
            theme=None,
            width="stretch",
            height=390,
            config={"displayModeBar": False},
            key="district_choropleth",
            on_select="rerun",
            selection_mode="points",
        )
        return _map_event_district(event)

    st.markdown(
        textwrap.dedent(f"""
        <div class="map-data-warning" role="alert">
            <strong>District polygons unavailable.</strong>
            Showing approximate district centroids only—not listing locations.
            {html.escape(geojson_problem)}
            To enable the offline SVG choropleth, add a local GeoJSON FeatureCollection
            at <code>{GEOJSON_PATH.relative_to(ROOT)}</code> with district names in a
            feature property such as <code>name</code>, <code>district</code>, or
            <code>quan_huyen</code>.
        </div>
        """).strip(),
        unsafe_allow_html=True,
    )
    fig = _render_centroid_bubbles(
        stats, metric, threshold, metric_label, selected_district
    )
    event = st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        height=390,
        config={"displayModeBar": False},
        key="district_centroid_map",
        on_select="rerun",
        selection_mode="points",
    )
    return _map_event_district(event)


def _render_global_sidebar(frame: pd.DataFrame) -> tuple[pd.DataFrame, bool, int]:
    with st.sidebar:
        st.markdown("## Desk controls")
        if ui.button("Reset filters", key="reset_desk_filters", variant="outline"):
            defaults = {
                "filter_property_type": PROPERTY_TYPES.copy(),
                "filter_rent_range": (0.5, 40.0),
                "filter_area_range": (5.0, 350.0),
                "filter_map_metric": next(iter(MAP_METRICS)),
                "filter_min_sample": 30,
                "filter_include_other": False,
                "selected_district": "Quận 1",
            }
            st.session_state.update(defaults)
            st.rerun()

        property_types = st.multiselect(
            "Property type",
            options=PROPERTY_TYPES,
            default=PROPERTY_TYPES,
            key="filter_property_type",
        )
        rent_range = st.slider(
            "Monthly rent (million VND)",
            min_value=0.5,
            max_value=40.0,
            value=(0.5, 40.0),
            step=0.5,
            key="filter_rent_range",
        )
        area_range = st.slider(
            "Area (m²)",
            min_value=5.0,
            max_value=350.0,
            value=(5.0, 350.0),
            step=5.0,
            key="filter_area_range",
        )
        max_threshold = max(500, min(5000, int(len(frame) / 2)))
        min_sample = st.slider(
            "Minimum district sample (n ≥)",
            min_value=1,
            max_value=max_threshold,
            value=30,
            key="filter_min_sample",
        )
        include_other = st.toggle(
            'Include "Khác" in aggregate KPIs / histograms',
            value=False,
            key="filter_include_other",
        )

        filtered = _apply_filters(frame, property_types, rent_range, area_range)
        download_frame = filtered.drop(columns=["url"], errors="ignore")
        st.download_button(
            "Download filtered CSV (URL removed)",
            data=download_frame.to_csv(index=False).encode("utf-8-sig"),
            file_name="hcmc_rentals_filtered.csv",
            mime="text/csv",
            width="stretch",
            key="filtered_csv_download",
        )
        st.caption("Map polygons / centroids show districts only. No listing coordinates exist.")
    return filtered, include_other, min_sample


def _render_market_header(
    filtered: pd.DataFrame, include_other: bool
) -> pd.DataFrame:
    aggregate = filtered.copy()
    if not include_other:
        aggregate = aggregate.loc[aggregate["quan_huyen"] != "Khác"]
    med_rent = aggregate["gia_thue_trieu_thang"].median() if not aggregate.empty else float("nan")
    med_unit = aggregate["don_gia_nghin_m2"].median() if not aggregate.empty else float("nan")
    known_count = int(filtered["quan_huyen"].isin(DISTRICT_KEY_NORMALIZATION).sum())
    coverage = known_count / len(filtered) * 100 if len(filtered) else 0.0
    rent_range = st.session_state.get("filter_rent_range", (0.5, 40.0))
    area_range = st.session_state.get("filter_area_range", (5.0, 350.0))
    values = [
        ("Filtered listings", f"{len(aggregate):,}", "Current KPI scope"),
        ("District coverage", f"{coverage:.1f}%", "Known districts only; no listing coordinates"),
        ("Median rent", _display_value(med_rent, "gia_thue_trieu_thang"), "Million VND / month"),
        ("Median unit rent", _display_value(med_unit, "don_gia_nghin_m2"), "Thousand VND / m²"),
        (
            "Active price / area",
            f"{rent_range[0]:.1f}–{rent_range[1]:.1f} M · {area_range[0]:.0f}–{area_range[1]:.0f} m²",
            "Live global filter",
        ),
    ]
    with st.container(key="desk-kpi-row"):
        cards = st.columns(5, gap="small")
        for index, (column, (title, value, description)) in enumerate(
            zip(cards, values)
        ):
            with column:
                _metric_card(
                    title,
                    value,
                    None,
                    description,
                    delay=index * 0.045,
                    card_class="kpi-card",
                )
    return aggregate


def _render_percentile_range(
    aggregate: pd.DataFrame, district_median: float, district: str
) -> go.Figure | None:
    rents = aggregate["gia_thue_trieu_thang"].dropna()
    if rents.empty or pd.isna(district_median):
        return None
    theme = _theme_tokens()
    p25, p50, p75 = (float(rents.quantile(q)) for q in (0.25, 0.5, 0.75))
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[p75 - p25],
            y=[0],
            base=[p25],
            orientation="h",
            width=0.34,
            marker={"color": theme["secondary"]},
            customdata=[[p25, p75]],
            name="P25–P75",
            hovertemplate=(
                "HCMC P25–P75: %{customdata[0]:.2f}–"
                "%{customdata[1]:.2f} M VND<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[p25, p50, p75, district_median],
            y=[0, 0, 0, 0],
            mode="markers",
            marker={
                "color": [
                    theme["secondary"],
                    theme["highlight"],
                    theme["secondary"],
                    theme["accent"],
                ],
                "size": [7, 7, 7, 10],
                "line": {"color": theme["card"], "width": 1},
            },
            customdata=[
                ["HCMC P25", p25],
                ["HCMC P50", p50],
                ["HCMC P75", p75],
                [f"{district} median", district_median],
            ],
            name="HCMC percentiles and district",
            hovertemplate="%{customdata[0]} %{customdata[1]:.2f} M VND<extra></extra>",
        )
    )
    low = min(p25, float(district_median))
    high = max(p75, float(district_median))
    span = max(high - low, 0.5)
    fig.update_layout(
        height=72,
        margin={"l": 2, "r": 5, "t": 3, "b": 3},
        showlegend=False,
        bargap=0,
        xaxis={
            "range": [max(0, low - span * 0.08), high + span * 0.08],
            "showticklabels": False,
            "ticks": "",
            "showgrid": False,
            "title": None,
        },
        yaxis={"visible": False, "range": [-0.6, 0.6]},
    )
    return _apply_plotly_theme(fig)


def _render_district_rankings(
    stats: pd.DataFrame, threshold: int
) -> tuple[go.Figure, go.Figure]:
    theme = _theme_tokens()
    eligible = stats.loc[
        (stats["n"] >= threshold) & stats["don_gia_nghin_m2"].notna()
    ]
    high = eligible.sort_values("don_gia_nghin_m2", ascending=False).head(5)
    low = eligible.sort_values("don_gia_nghin_m2", ascending=True).head(5)
    figures = []
    for rows, title, color in (
        (high, "Highest unit rent", theme["chart_colors"][0]),
        (low, "Lowest unit rent", theme["chart_colors"][2]),
    ):
        figure = go.Figure(
            go.Bar(
                x=rows["don_gia_nghin_m2"],
                y=rows.index,
                orientation="h",
                marker_color=color,
                customdata=rows["n"],
                hovertemplate="%{y}<br>%{x:,.0f} thousand VND/m²<br>n=%{customdata}<extra></extra>",
            )
        )
        figure.update_layout(
            title=title,
            height=300,
            margin={"l": 5, "r": 8, "t": 35, "b": 10},
            xaxis_title="Thousand VND / m²",
            yaxis={"autorange": "reversed"},
        )
        _apply_plotly_theme(figure)
        figures.append(figure)
    return figures[0], figures[1]


def _render_market_view(
    filtered: pd.DataFrame,
    aggregate: pd.DataFrame,
    min_sample: int,
) -> str:
    known_scope = filtered.loc[filtered["quan_huyen"] != "Khác"]
    st.session_state.setdefault("selected_district", "Quận 1")
    map_column, detail_column = st.columns([1.22, 1], gap="small")

    with map_column:
        with st.container(border=True, height=500, key="market-map-panel"):
            map_header, metric_control = st.columns(
                [1.1, 1], vertical_alignment="center"
            )
            with map_header:
                st.markdown("#### District choropleth")
            with metric_control:
                metric_label = st.selectbox(
                    "Map metric",
                    options=list(MAP_METRICS),
                    key="filter_map_metric",
                    label_visibility="collapsed",
                )
            st.caption("District aggregates · gray = below minimum sample")
            map_selected = _render_map(
                filtered,
                metric_label,
                MAP_METRICS[metric_label],
                min_sample,
                st.session_state["selected_district"],
            )
    if map_selected in DISTRICT_KEY_NORMALIZATION:
        st.session_state["selected_district"] = map_selected

    with detail_column:
        with st.container(border=True, height=500, key="market-detail-panel"):
            selected_district = st.selectbox(
                "Select district",
                list(DISTRICT_KEY_NORMALIZATION),
                key="selected_district",
            )
            district_rows = known_scope.loc[
                known_scope["quan_huyen"] == selected_district
            ]
            district_median = district_rows["gia_thue_trieu_thang"].median()
            hcmc_median = (
                aggregate["gia_thue_trieu_thang"].median()
                if not aggregate.empty
                else float("nan")
            )
            unit_median = district_rows["don_gia_nghin_m2"].median()
            hcmc_unit_median = (
                aggregate["don_gia_nghin_m2"].median()
                if not aggregate.empty
                else float("nan")
            )
            rent_delta = (
                district_median - hcmc_median
                if not pd.isna(district_median) and not pd.isna(hcmc_median)
                else float("nan")
            )
            unit_delta = (
                unit_median - hcmc_unit_median
                if not pd.isna(unit_median) and not pd.isna(hcmc_unit_median)
                else float("nan")
            )
            metric_cards = st.columns(2, gap="small")
            with metric_cards[0]:
                _metric_card(
                    "District median rent",
                    _display_value(district_median, "gia_thue_trieu_thang"),
                    f"{rent_delta:+.2f} M vs HCMC"
                    if not pd.isna(rent_delta)
                    else None,
                    f"n={len(district_rows):,} filtered listings",
                    card_class="district-card",
                )
            with metric_cards[1]:
                _metric_card(
                    "Median unit rent",
                    _display_value(unit_median, "don_gia_nghin_m2"),
                    f"{unit_delta:+,.0f} vs HCMC"
                    if not pd.isna(unit_delta)
                    else None,
                    "Thousand VND / m²",
                    card_class="district-card",
                )

            st.markdown("##### Segment pulse")
            segments = (
                ("phong_tro_ktx", "Phòng trọ / KTX"),
                ("can_ho", "Căn hộ"),
                ("nha_nguyen_can", "Nhà nguyên căn"),
            )
            segment_cards = st.columns(3, gap="small")
            for index, (segment, label) in enumerate(segments):
                segment_rows = district_rows.loc[
                    district_rows["property_type"] == segment
                ]
                with segment_cards[index]:
                    _metric_card(
                        label,
                        _display_value(
                            segment_rows["gia_thue_trieu_thang"].median(),
                            "gia_thue_trieu_thang",
                        ),
                        None,
                        f"n={len(segment_rows):,}",
                        delay=index * 0.04,
                        card_class="pulse-card",
                    )

            st.markdown("##### District rent percentile")
            percentile = _render_percentile_range(
                aggregate,
                float(district_median)
                if not pd.isna(district_median)
                else float("nan"),
                selected_district,
            )
            if percentile is None:
                st.caption("No filtered HCMC rent range is available.")
            else:
                rent_values = aggregate["gia_thue_trieu_thang"].dropna()
                st.caption(
                    f"HCMC P25/P50/P75: {rent_values.quantile(.25):.1f} / "
                    f"{rent_values.median():.1f} / {rent_values.quantile(.75):.1f} M · "
                    f"{selected_district}: {district_median:.1f} M"
                )
                st.plotly_chart(
                    percentile,
                    theme=None,
                    width="stretch",
                    height=72,
                    config={"displayModeBar": False},
                    key="district_percentile_range",
                )

    distribution_tab, comparable_tab, eda_tab = st.tabs(
        ["Distribution & Rankings", "Comparable Listings", "EDA Charts"]
    )
    with distribution_tab:
        distribution_column, high_rank_column, low_rank_column = st.columns(
            [1.2, 1, 1], gap="small"
        )
        with distribution_column:
            st.markdown("#### Filtered rent distribution")
            rent_rows = aggregate.dropna(subset=["gia_thue_trieu_thang"])
            if rent_rows.empty:
                st.caption("No rentals match the current filters.")
            else:
                rent_histogram = px.histogram(
                    rent_rows,
                    x="gia_thue_trieu_thang",
                    nbins=24,
                    color="property_type",
                    labels={
                        "gia_thue_trieu_thang": "Monthly rent (million VND)",
                        "property_type": "Property type",
                    },
                    color_discrete_sequence=_theme_tokens()["chart_colors"],
                )
                rent_histogram.update_layout(
                    height=320,
                    margin={"l": 8, "r": 8, "t": 30, "b": 8},
                    legend={
                        "orientation": "h",
                        "x": 0,
                        "xanchor": "left",
                        "y": 1.12,
                    },
                )
                _apply_plotly_theme(rent_histogram)
                st.plotly_chart(
                    rent_histogram,
                    theme=None,
                    width="stretch",
                    key="aggregate_rent_histogram",
                )
        high_figure, low_figure = _render_district_rankings(
            _district_statistics(known_scope), min_sample
        )
        with high_rank_column:
            st.plotly_chart(
                high_figure,
                theme=None,
                width="stretch",
                config={"displayModeBar": False},
                key="rank_high",
            )
        with low_rank_column:
            st.plotly_chart(
                low_figure,
                theme=None,
                width="stretch",
                config={"displayModeBar": False},
                key="rank_low",
            )

    with comparable_tab:
        st.markdown(f"#### Comparables · {selected_district}")
        if district_rows.empty:
            st.info("No comparable listings are available for this district and filter scope.")
        else:
            table = district_rows.head(1000).copy()
            table["_row_key"] = table.index.astype(str)
            table_columns = [
                {"key": "id", "label": "ID"},
                {"key": "title_raw", "label": "Listing title"},
                {"key": "property_type", "label": "Property type"},
                {"key": "gia_thue_trieu_thang", "label": "Rent (M VND)"},
                {"key": "dien_tich_m2", "label": "Area (m²)"},
                {"key": "don_gia_nghin_m2", "label": "Unit rent (thousand VND/m²)"},
                {"key": "so_phong_ngu", "label": "Bedrooms"},
                {"key": "so_toilet", "label": "Bathrooms"},
            ]
            ui.data_table(
                table.drop(columns=["url"], errors="ignore"),
                columns=table_columns,
                key="comparable_listings",
                row_id="_row_key",
                page_size=10,
                selection_mode="none",
            )
            if len(district_rows) > len(table):
                st.caption("Showing the first 1,000 filtered comparables.")

    with eda_tab:
        st.caption(
            "The cleaned CSV has no row-level imputation markers; amenity and room defaults "
            "follow the source standardization rules. “Khác” inclusion follows the aggregate toggle."
        )
        st.info(AMENITY_DEFAULTS_NOTE)
        if aggregate.empty:
            st.info("No rows match the aggregate filters.")
            return selected_district

        heat_column, box_column = st.columns(2, gap="medium")
        with heat_column:
            numeric_columns = aggregate.select_dtypes(include="number").columns
            correlation = aggregate[numeric_columns].corr(method="spearman")
            heatmap = px.imshow(
                correlation,
                text_auto=".2f",
                zmin=-1,
                zmax=1,
                color_continuous_scale=_theme_tokens()["choropleth_colors"],
                title="Spearman rank correlations",
                aspect="auto",
            )
            heatmap.update_layout(
                height=420, margin={"l": 5, "r": 5, "t": 40, "b": 5}
            )
            _apply_plotly_theme(heatmap)
            st.plotly_chart(
                heatmap, theme=None, width="stretch", key="spearman_heatmap"
            )
        with box_column:
            boxplot = px.box(
                aggregate,
                x="property_type",
                y="gia_thue_trieu_thang",
                color="property_type",
                points=False,
                labels={
                    "property_type": "Property type",
                    "gia_thue_trieu_thang": "Monthly rent (million VND)",
                },
                color_discrete_sequence=_theme_tokens()["chart_colors"],
                title="Monthly rent by property segment",
            )
            boxplot.update_layout(height=420, showlegend=False)
            _apply_plotly_theme(boxplot)
            st.plotly_chart(
                boxplot, theme=None, width="stretch", key="segment_rent_boxplot"
            )

        treemap_rows = aggregate.groupby(
            ["property_type", "quan_huyen"], as_index=False
        ).agg(
            listing_count=("quan_huyen", "size"),
            median_rent=("gia_thue_trieu_thang", "median"),
        )
        treemap = px.treemap(
            treemap_rows,
            path=["property_type", "quan_huyen"],
            values="listing_count",
            color="median_rent",
            color_continuous_scale=_theme_tokens()["choropleth_colors"],
            color_continuous_midpoint=treemap_rows["median_rent"].median(),
            title="Listing count and median rent by segment / district",
        )
        treemap.update_layout(
            height=420, margin={"l": 5, "r": 5, "t": 40, "b": 5}
        )
        _apply_plotly_theme(treemap)
        st.plotly_chart(treemap, theme=None, width="stretch", key="rental_treemap")
    return selected_district


def _set_valuation_preset() -> None:
    if not EXAMPLE_PATH.is_file():
        raise FileNotFoundError(f"Model preset not found: {EXAMPLE_PATH}")
    with open(EXAMPLE_PATH, encoding="utf-8") as file:
        preset = json.load(file)
    state_mapping = {
        "valuation_area": "dien_tich_m2",
        "valuation_property_type": "property_type",
        "valuation_district": "quan_huyen",
        "valuation_title": "title_raw",
        "valuation_bedrooms": "so_phong_ngu",
        "valuation_bathrooms": "so_toilet",
        "valuation_gac": "has_gac_lung",
        "valuation_ac": "has_may_lanh",
        "valuation_furnished": "is_full_furniture",
        "valuation_asking_rent": "gia_thue_trieu_thang",
    }
    for widget_key, source_key in state_mapping.items():
        if source_key in preset:
            st.session_state[widget_key] = preset[source_key]
    st.session_state["valuation_use_asking_rent"] = "gia_thue_trieu_thang" in preset


def _apply_cafeland_result(result: dict) -> None:
    feature_to_widget = {
        "dien_tich_m2": "valuation_area",
        "property_type": "valuation_property_type",
        "quan_huyen": "valuation_district",
        "title_raw": "valuation_title",
        "so_phong_ngu": "valuation_bedrooms",
        "so_toilet": "valuation_bathrooms",
        "has_gac_lung": "valuation_gac",
        "has_may_lanh": "valuation_ac",
        "is_full_furniture": "valuation_furnished",
    }
    features = result["features"]
    for feature, widget_key in feature_to_widget.items():
        value = features.get(feature)
        if value is None:
            continue
        if feature == "dien_tich_m2" and not 5 <= float(value) <= 350:
            continue
        if feature in {"so_phong_ngu", "so_toilet"} and not 0 <= int(value) <= 10:
            continue
        if feature in {"has_gac_lung", "has_may_lanh", "is_full_furniture"}:
            value = bool(value)
        st.session_state[widget_key] = value

    asking_rent = result.get("gia_rao")
    in_range = asking_rent is not None and 0.5 <= float(asking_rent) <= 40.0
    if in_range:
        st.session_state["valuation_asking_rent"] = float(asking_rent)
    st.session_state["valuation_use_asking_rent"] = bool(
        in_range and result["auto_valuation_ready"]
    )


def _render_cafeland_checker() -> None:
    st.markdown(
        textwrap.dedent("""
        <section class="desk-card url-check-card">
          <div class="url-check-kicker">URL CHECK &amp; AUTO-VALUATION</div>
          <strong>Kiểm tra một tin CafeLand</strong>
          <p>Chỉ tải một trang tin HTTPS từ nhadat.cafeland.vn; không gửi thông tin liên hệ.</p>
        </section>
        """).strip(),
        unsafe_allow_html=True,
    )
    url_column, fetch_column, preset_column = st.columns([3.2, 1.35, 1.15])
    with url_column:
        listing_url = st.text_input(
            "URL tin CafeLand",
            placeholder="https://nhadat.cafeland.vn/...",
            key="cafeland_listing_url",
        )
    with fetch_column:
        fetch_clicked = ui.button(
            "Lấy dữ liệu & Định giá",
            key="cafeland_fetch_listing",
            variant="default",
        )
    with preset_column:
        preset_clicked = ui.button(
            "Mẫu offline",
            key="cafeland_offline_preset",
            variant="outline",
        )

    if preset_clicked:
        _set_valuation_preset()
        st.session_state["cafeland_result"] = None
        st.session_state["cafeland_error"] = None
    elif fetch_clicked:
        try:
            result = fetch_cafeland_listing(listing_url)
        except CafeLandError as error:
            st.session_state["cafeland_result"] = None
            st.session_state["cafeland_error"] = str(error)
        else:
            st.session_state["cafeland_result"] = result
            st.session_state["cafeland_error"] = None
            _apply_cafeland_result(result)

    error_message = st.session_state.get("cafeland_error")
    if error_message:
        st.markdown(
            f'<div class="url-check-warning">{html.escape(str(error_message))}</div>',
            unsafe_allow_html=True,
        )

    result = st.session_state.get("cafeland_result")
    if not result:
        return

    summary = result["listing_summary"]
    summary_items = [
        ("Mã tin", summary.get("listing_id")),
        ("Ngày đăng", summary.get("date_raw")),
        ("Khu vực", summary.get("location_raw")),
        ("Loại hình", summary.get("property_type")),
    ]
    summary_markup = " · ".join(
        f"<span><b>{label}:</b> {html.escape(str(value))}</span>"
        for label, value in summary_items
        if value
    )
    st.markdown(
        '<div class="url-check-summary"><strong>'
        + html.escape(result["title_raw"])
        + "</strong><div>"
        + summary_markup
        + "</div></div>",
        unsafe_allow_html=True,
    )

    labels = {
        "dien_tich_m2": "Diện tích",
        "property_type": "Loại hình",
        "quan_huyen": "Quận/huyện",
        "title_raw": "Tiêu đề",
        "so_phong_ngu": "Phòng ngủ",
        "so_toilet": "WC",
        "has_gac_lung": "Gác lửng",
        "has_may_lanh": "Máy lạnh",
        "is_full_furniture": "Nội thất",
        "gia_rao": "Giá rao",
        "has_wc_rieng": "WC riêng",
        "gio_tu_do": "Giờ tự do",
        "cho_nau_an": "Nấu ăn",
    }
    status_labels = {
        "extracted": ("Trích xuất", "provenance-extracted"),
        "default_imputed": ("Mặc định", "provenance-default"),
        "missing": ("Thiếu", "provenance-missing"),
    }
    provenance_markup = []
    for field, label in labels.items():
        provenance = result["provenance"].get(field)
        if not provenance:
            continue
        status_label, css_class = status_labels[provenance["status"]]
        note = provenance.get("note")
        title_attr = f' title="{html.escape(note)}"' if note else ""
        provenance_markup.append(
            f'<span class="provenance-badge {css_class}"{title_attr}>'
            f"{html.escape(label)} · {status_label}</span>"
        )
    st.markdown(
        '<div class="url-provenance-list">'
        + "".join(provenance_markup)
        + "</div>",
        unsafe_allow_html=True,
    )

    if result["warnings"]:
        warning_lines = "".join(
            f"<li>{html.escape(item['message'])}</li>"
            for item in result["warnings"]
        )
        st.markdown(
            f'<div class="url-check-warning"><ul>{warning_lines}</ul></div>',
            unsafe_allow_html=True,
        )
    if not result["auto_valuation_ready"]:
        st.caption(
            "Tin ngoài phạm vi hoặc thiếu trường bắt buộc; các trường bên dưới vẫn có thể sửa thủ công."
        )
    elif result.get("gia_rao") is None:
        st.caption(
            "Đã nạp đặc trưng để ước tính; chưa có giá rao để tạo verdict."
        )


def _render_range_chart(
    predictions: dict[str, pd.DataFrame],
    asking_rent: float | None = None,
) -> go.Figure:
    theme = _theme_tokens()
    fig = go.Figure()
    colors = {
        "LightGBM": theme["chart_colors"][0],
        "ExtraTrees": theme["chart_colors"][2],
    }
    for index, (model_name, result) in enumerate(predictions.items()):
        row = result.iloc[0]
        color = colors.get(model_name, theme["accent"])
        fig.add_trace(
            go.Scatter(
                name=f"{model_name} 90% interval",
                x=[row["lower_90"], row["upper_90"]],
                y=[model_name, model_name],
                mode="lines",
                line={"color": color, "width": 12},
                customdata=[[row["lower_90"], row["upper_90"]]] * 2,
                hovertemplate=(
                    "%{y}<br>90% range: %{customdata[0]:.2f}–%{customdata[1]:.2f} M VND"
                    "<extra></extra>"
                ),
            )
        )
        fig.add_trace(
            go.Scatter(
                name=f"{model_name} prediction",
                x=[row["prediction"]],
                y=[model_name],
                mode="markers",
                marker={"color": theme["card"], "line": {"color": color, "width": 3}, "size": 12},
                customdata=[[row["prediction"]]],
                hovertemplate="%{y} prediction %{customdata[0]:.2f} M VND<extra></extra>",
                showlegend=False,
            )
        )
        if asking_rent is not None:
            fig.add_trace(
                go.Scatter(
                    name="Asking rent",
                    x=[asking_rent],
                    y=[model_name],
                    mode="markers",
                    marker={
                        "color": theme["highlight"],
                        "line": {"color": theme["accent"], "width": 1.5},
                        "symbol": "triangle-down",
                        "size": 13,
                    },
                    hovertemplate="Asking rent %{x:.2f} M VND<extra></extra>",
                    showlegend=index == 0,
                )
            )
    fig.update_layout(
        height=220,
        xaxis_title="Estimated asking rent (million VND / month)",
        yaxis_title="",
        margin={"l": 10, "r": 10, "t": 20, "b": 35},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=asking_rent is not None,
        legend={"orientation": "h", "y": 1.15},
    )
    return _apply_plotly_theme(fig)


def _verdict_for_ratio(ratio: float) -> str:
    if ratio <= 0.80:
        return "Thấp hơn dự báo"
    if ratio >= 1.25:
        return "Cao hơn dự báo"
    return "Quanh mức dự báo"


def _asking_interval_status(asking_rent: float, lower: float, upper: float) -> str:
    if asking_rent < lower:
        return "Dưới cận dưới"
    if asking_rent > upper:
        return "Trên cận trên"
    return "Trong khoảng 90%"


def _format_percent(value: float) -> str:
    return f"{value:+.1f}%" if np.isfinite(value) else "Không xác định"


def _render_verdict_hero(
    predictions: dict[str, pd.DataFrame],
    asking_rent: float,
    district: str,
    district_median: float,
    district_sample: int,
) -> None:
    model_rows = {}
    for model_name, result in predictions.items():
        row = result.iloc[0]
        estimate = float(row["prediction"])
        delta = asking_rent - estimate
        ratio = asking_rent / estimate if estimate > 0 else (float("inf") if asking_rent > 0 else 0.0)
        verdict = _verdict_for_ratio(ratio)
        pct_diff = delta / estimate * 100 if estimate > 0 else float("inf")
        status = _asking_interval_status(
            asking_rent,
            float(row["lower_90"]),
            float(row["upper_90"]),
        )
        model_rows[model_name] = {
            "estimate": estimate,
            "delta": delta,
            "ratio": ratio,
            "verdict": verdict,
            "pct_diff": pct_diff,
            "interval_status": status,
        }

    names = list(model_rows)
    if len(names) >= 2:
        first, second = (model_rows[name] for name in names[:2])
        mean_estimate = (first["estimate"] + second["estimate"]) / 2
        model_gap = (
            abs(first["estimate"] - second["estimate"]) / mean_estimate * 100
            if mean_estimate > 0
            else 0.0
        )
        opposite = {
            first["verdict"],
            second["verdict"],
        } == {"Thấp hơn dự báo", "Cao hơn dự báo"}
        divergent = model_gap > 15 or opposite
    else:
        model_gap = 0.0
        divergent = False
    consensus_class = "consensus-alert" if divergent else "consensus-ok"
    consensus_title = "Mô hình phân kỳ" if divergent else "Mô hình đồng thuận"
    consensus_detail = (
        f"Chênh lệch dự báo {model_gap:.1f}%"
        + (" · hai mô hình cho verdict đối nghịch." if opposite else "")
        if len(names) >= 2
        else "Chỉ có một mô hình trả kết quả."
    )
    district_delta = asking_rent - district_median if np.isfinite(district_median) else float("nan")
    district_text = (
        f"{district_delta:+.2f} M so với trung vị {district} "
        f"({district_median:.2f} M, n={district_sample:,})"
        if np.isfinite(district_median)
        else f"Chưa có trung vị tin lọc phù hợp cho {district}."
    )
    cards = []
    for model_name, data in model_rows.items():
        verdict_class = (
            "verdict-low"
            if data["verdict"] == "Thấp hơn dự báo"
            else "verdict-high"
            if data["verdict"] == "Cao hơn dự báo"
            else "verdict-fair"
        )
        cards.append(
            '<div class="verdict-model">'
            f'<div class="verdict-model-name">{html.escape(model_name)}</div>'
            f'<div class="verdict-label {verdict_class}">{html.escape(data["verdict"])}</div>'
            '<div class="verdict-numbers">'
            f'<div><small>Giá rao − dự báo</small><strong>{data["delta"]:+.2f} M/tháng</strong></div>'
            f'<div><small>Chênh lệch</small><strong>{_format_percent(data["pct_diff"])}</strong></div>'
            f'<div><small>Tỷ lệ r</small><strong>{data["ratio"]:.3f}</strong></div>'
            "</div>"
            f'<div class="interval-pill">{html.escape(data["interval_status"])}</div>'
            "</div>"
        )
    st.markdown(
        f"""
        <section class="desk-card verdict-hero">
            <div class="verdict-kicker">PRICE VERDICT · GIÁ RAO {asking_rent:.2f} M VND / THÁNG</div>
            <div class="consensus-banner {consensus_class}">
                <strong>{consensus_title}</strong><span>{consensus_detail}</span>
            </div>
            <div class="verdict-model-grid">{''.join(cards)}</div>
            <div class="district-delta-line">{html.escape(district_text)}</div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.caption(
        "Đây là ước tính giá thuê rao, không phải giá hợp đồng. Hãy xác minh phí điện/nước, "
        "nội thất và đơn vị cho thuê (nguyên phòng hay giường)."
    )


def _render_what_if_curve(
    bundles: dict, predict, validate, features: dict[str, object]
) -> go.Figure:
    theme = _theme_tokens()
    current_area = float(features["dien_tich_m2"])
    lower_area = max(5.0, current_area * 0.5)
    upper_area = min(350.0, current_area * 1.5)
    if upper_area <= lower_area:
        lower_area = max(5.0, upper_area - 20.0)
    areas = np.linspace(lower_area, upper_area, 15)
    scenarios = pd.DataFrame([{**features, "dien_tich_m2": area} for area in areas])
    fig = go.Figure()
    colors = {
        "LightGBM": theme["chart_colors"][0],
        "ExtraTrees": theme["chart_colors"][2],
    }
    for model_name, bundle in bundles.items():
        result = predict(bundle, validate(scenarios[FEATURES]))
        color = colors[model_name]
        fig.add_trace(
            go.Scatter(
                x=areas,
                y=result["upper_90"],
                mode="lines",
                line={"width": 0},
                showlegend=False,
                hoverinfo="skip",
                name=f"{model_name} upper 90%",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=areas,
                y=result["lower_90"],
                mode="lines",
                line={"width": 0},
                fill="tonexty",
                fillcolor=_rgba(color, 0.2),
                showlegend=False,
                hoverinfo="skip",
                name=f"{model_name} 90% interval",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=areas,
                y=result["prediction"],
                mode="lines+markers",
                line={"color": color, "width": 2},
                marker={"size": 5},
                name=model_name,
                customdata=np.column_stack([result["lower_90"], result["upper_90"]]),
                hovertemplate=(
                    "Area %{x:.1f} m²<br>Estimate %{y:.2f} M VND"
                    "<br>90% range %{customdata[0]:.2f}–%{customdata[1]:.2f}"
                    "<extra>%{fullData.name}</extra>"
                ),
            )
        )
    fig.update_layout(
        height=390,
        xaxis_title="Area (m²)",
        yaxis_title="Estimated monthly asking rent (million VND)",
        margin={"l": 10, "r": 10, "t": 10, "b": 35},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": 1.08},
    )
    return _apply_plotly_theme(fig)


def _render_valuation_view(selected_district: str, filtered: pd.DataFrame) -> None:
    st.subheader("Valuation & What-If Sandbox")
    st.caption("Estimates are for asking rent, not transaction prices.")
    if st.session_state.get("_valuation_source_district") != selected_district:
        st.session_state["valuation_district"] = selected_district
        st.session_state["_valuation_source_district"] = selected_district
    for key, default in {
        "valuation_area": 25.0,
        "valuation_property_type": PROPERTY_TYPES[0],
        "valuation_district": selected_district,
        "valuation_title": "",
        "valuation_bedrooms": 1,
        "valuation_bathrooms": 1,
        "valuation_gac": False,
        "valuation_ac": False,
        "valuation_furnished": False,
        "valuation_use_asking_rent": False,
    }.items():
        st.session_state.setdefault(key, default)

    _render_cafeland_checker()

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        area = st.number_input(
            "Area (m²)", min_value=5.0, max_value=350.0, step=1.0,
            key="valuation_area",
        )
        property_type = st.selectbox(
            "Property type", PROPERTY_TYPES, key="valuation_property_type"
        )
        district = st.selectbox(
            "District", list(DISTRICT_KEY_NORMALIZATION), key="valuation_district"
        )
        title = st.text_input(
            "Listing title", key="valuation_title"
        )
    with col_b:
        bedrooms = st.number_input(
            "Bedrooms", min_value=0, max_value=10, step=1,
            key="valuation_bedrooms",
        )
        bathrooms = st.number_input(
            "Bathrooms", min_value=0, max_value=10, step=1,
            key="valuation_bathrooms",
        )
        has_gac = st.checkbox("Mezzanine / gác lửng", key="valuation_gac")
        has_ac = st.checkbox("Air conditioning", key="valuation_ac")
        furnished = st.checkbox("Fully furnished", key="valuation_furnished")
    with col_c:
        use_asking_rent = st.checkbox(
            "Compare with an asking rent", key="valuation_use_asking_rent"
        )
        asking_rent = None
        if use_asking_rent:
            asking_rent = st.number_input(
                "Asking rent (million VND / month)",
                min_value=0.1,
                max_value=100.0,
                step=0.1,
                key="valuation_asking_rent",
            )
        st.caption(
            "Model inputs: area, property type, district, title, bedrooms, bathrooms, "
            "mezzanine, AC, and furniture."
        )

    features = {
        "dien_tich_m2": float(area),
        "property_type": property_type,
        "quan_huyen": district,
        "title_raw": title,
        "so_phong_ngu": int(bedrooms),
        "so_toilet": int(bathrooms),
        "has_gac_lung": int(has_gac),
        "has_may_lanh": int(has_ac),
        "is_full_furniture": int(furnished),
    }
    bundles, predict, validate = load_models()
    st.markdown(
        '<div class="model-status"><span class="pulse-dot"></span>'
        "Two rental models loaded · validated input</div>",
        unsafe_allow_html=True,
    )
    validated_input = validate(pd.DataFrame([features]))
    predictions = {
        model_name: predict(bundle, validated_input)
        for model_name, bundle in bundles.items()
    }

    st.markdown("#### Model 90% asking-rent ranges")
    st.plotly_chart(
        _render_range_chart(
            predictions,
            float(asking_rent) if use_asking_rent and asking_rent is not None else None,
        ),
        theme=None,
        width="stretch",
        key="valuation_range_chart",
    )

    matching = filtered.loc[
        (filtered["quan_huyen"] == district)
        & (filtered["property_type"] == property_type)
    ]
    matching_rents = matching["gia_thue_trieu_thang"].dropna()
    district_median = matching_rents.median()
    if use_asking_rent and asking_rent is not None:
        _render_verdict_hero(
            predictions,
            float(asking_rent),
            district,
            float(district_median) if not pd.isna(district_median) else float("nan"),
            len(matching_rents),
        )
    if pd.isna(district_median):
        st.info("No filtered CSV median exists for this district / property type.")
    else:
        delta_columns = st.columns(2)
        for column, (model_name, result) in zip(delta_columns, predictions.items()):
            estimate = float(result.iloc[0]["prediction"])
            with column:
                _metric_card(
                    f"{model_name} vs filtered district median",
                    f"{estimate - district_median:+.2f} M VND",
                    "",
                    f"Filtered median: {district_median:.2f} M VND · n={len(matching):,}",
                )

    percentile_columns = st.columns(2)
    with percentile_columns[0]:
        if not matching_rents.empty:
            benchmark = (
                float(asking_rent)
                if use_asking_rent and asking_rent is not None
                else float(np.mean([result.iloc[0]["prediction"] for result in predictions.values()]))
            )
            percentile = float((matching_rents <= benchmark).mean() * 100)
            _metric_card(
                "District rent percentile",
                f"P{percentile:.0f}",
                None,
                f"{'Asking rent' if use_asking_rent and asking_rent is not None else 'Mean model estimate'} "
                f"within filtered district sample · n={len(matching_rents):,}",
                card_class="verdict-card",
            )
        else:
            _metric_card(
                "District rent percentile",
                "—",
                None,
                "No filtered rent observations for this district / property type.",
                card_class="verdict-card",
            )
    segments = load_evaluation_csv("segments.csv")
    history = segments.loc[segments["property_type"] == property_type]
    with percentile_columns[1]:
        if history.empty:
            _metric_card(
                f"Model reliability · {property_type}",
                "0",
                None,
                "No historical rows for this property type.",
                card_class="verdict-card",
            )
        else:
            reliability = " · ".join(
                f"{row.model}: MAE {row.MAE:.2f}, R² {row.R2:.2f}, "
                f"≤20% {row.within_20_percent:.1%}"
                for row in history.itertuples(index=False)
            )
            _metric_card(
                f"Historical model reliability · {property_type}",
                f"{len(history)}",
                None,
                f"Models evaluated · {reliability}",
                card_class="verdict-card",
            )

    if ui.button("Open historical segment metrics", key="open_segment_sheet", variant="outline"):
        st.session_state["segment_sheet_request"] = str(uuid.uuid4())
    request_id = st.session_state.get("segment_sheet_request")
    with ui.elements(key="segment-history-panel") as element:
        with element.sheet(
            "Historical evaluation metrics",
            key="segment-history-sheet",
            description=f"Previously evaluated holdout results for {property_type}.",
            trigger_label=None,
            open_request=request_id,
            side="right",
        ):
            element.heading(f"Segment: {property_type}")
            element.text("Historical evaluation/holdout metrics; not a current-market guarantee.")
            if history.empty:
                element.text("No historical segment rows are available.")
            else:
                for row in history.itertuples(index=False):
                    element.text(
                        f"{row.model} · n={row.n:,} · MAE {row.MAE:.2f} · "
                        f"RMSE {row.RMSE:.2f} · R² {row.R2:.2f} · "
                        f"MAPE {row.MAPE_percent:.1f}% · within 20% "
                        f"{row.within_20_percent:.1%}"
                    )

    st.markdown("#### Live Price vs Area curve")
    st.plotly_chart(
        _render_what_if_curve(bundles, predict, validate, features),
        theme=None,
        width="stretch",
        key="what_if_price_area",
    )
    st.caption(
        "The curve batches 15 area scenarios using the same listing features. "
        "Shaded bands are model-specific nominal 90% intervals; they are not individual guarantees."
    )


def _render_evaluation_view() -> None:
    st.subheader("Model Evaluation Desk")
    st.info(
        "Feature-set caveat: the preserved LightGBM pipeline includes title TF-IDF; "
        "ExtraTrees is tabular-only (`rental_models.py`). This is not a controlled "
        "TF-IDF ablation, so score differences cannot be attributed to text features alone."
    )
    st.caption(
        "Coverage is shown at both listing-row and grouped-listing levels. Group coverage "
        "requires every row in a held-out group to be covered; neither is an individual guarantee."
    )
    comparison = load_evaluation_csv("comparison.csv")
    segments = load_evaluation_csv("segments.csv")
    new_cv = load_evaluation_csv("new_cv.csv")
    report = load_evaluation_report()
    report_models = report.get("comparison", [])

    st.markdown("#### Holdout metric tiles")
    for model_row in report_models:
        model_name = str(model_row.get("model", "Model"))
        st.markdown(f"**{html.escape(model_name)}**")
        metric_columns = st.columns(3)
        metrics = [
            ("MAE", f"{model_row.get('MAE', float('nan')):.2f} M", "Lower is better"),
            ("R²", f"{model_row.get('R2', float('nan')):.3f}", "Holdout fit"),
            (
                "Within 20%",
                f"{model_row.get('within_20_percent', float('nan')):.1%}",
                "Relative error ≤20%",
            ),
        ]
        for column, (title, value, description) in zip(metric_columns, metrics):
            with column:
                _metric_card(
                    title,
                    value,
                    None,
                    description,
                    card_class="evaluation-card",
                )

    st.markdown("#### Nominal 90% interval coverage")
    coverage_columns = st.columns(4)
    for index, (column, model_row, coverage_key, label) in enumerate(
        (
            (coverage_columns[0], report_models[0], "coverage_90_rows", "LightGBM · rows"),
            (coverage_columns[1], report_models[0], "coverage_90_groups", "LightGBM · groups"),
            (coverage_columns[2], report_models[1], "coverage_90_rows", "ExtraTrees · rows"),
            (coverage_columns[3], report_models[1], "coverage_90_groups", "ExtraTrees · groups"),
        )
    ):
        with column:
            _metric_card(
                label,
                f"{model_row[coverage_key]:.1%}",
                None,
                "Held-out 90% interval coverage",
                delay=index * 0.045,
                card_class="evaluation-card",
            )

    tab_comparison, tab_segments, tab_cv, tab_report = st.tabs(
        ["Model comparison", "Segment filter", "New-model CV", "Report"]
    )
    with tab_comparison:
        st.dataframe(comparison, width="stretch", hide_index=True)
        metric_column = "MAE"
        chart = px.bar(
            comparison,
            x="model",
            y=metric_column,
            color="model",
            title="Holdout MAE (million VND / month)",
            labels={"model": "Model", metric_column: "MAE (million VND)"},
        )
        chart.update_layout(height=360, showlegend=False)
        _apply_plotly_theme(chart)
        st.plotly_chart(
            chart, theme=None, width="stretch", key="model_comparison_mae"
        )
    with tab_segments:
        segment_options = ["All"] + sorted(segments["property_type"].unique().tolist())
        segment_filter = st.selectbox(
            "Filter by property segment",
            segment_options,
            key="evaluation_segment_filter",
        )
        selected_segments = (
            segments
            if segment_filter == "All"
            else segments.loc[segments["property_type"] == segment_filter]
        )
        st.dataframe(selected_segments, width="stretch", hide_index=True)
    with tab_cv:
        st.caption(
            "new_cv.csv contains grouped 5-fold cross-validation MAE for ExtraTrees leaf-size candidates."
        )
        st.dataframe(new_cv, width="stretch", hide_index=True)
        chart = px.bar(
            new_cv,
            x="candidate",
            y="CV_MAE",
            error_y="CV_sd",
            title="Grouped CV MAE (million VND / month)",
            labels={"candidate": "Candidate", "CV_MAE": "CV MAE"},
        )
        chart.update_layout(height=360)
        _apply_plotly_theme(chart)
        st.plotly_chart(chart, theme=None, width="stretch", key="new_model_cv")
    with tab_report:
        selected_cv = report.get("selected_cv", {})
        st.json(
            {
                "partitions": report.get("partitions"),
                "selected_cv": selected_cv,
                "new_interval_log_radius": report.get("new_interval_log_radius"),
                "limitations": report.get("limitations"),
            },
            expanded=True,
        )


def _inject_theme_css(mode: str) -> None:
    theme = THEMES[mode]
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
        :root {{
          color-scheme: {mode} !important;
          --desk-bg: {theme["app_bg"]};
          --desk-card: {theme["card"]};
          --desk-elevated: {theme["elevated"]};
          --desk-border: {theme["border"]};
          --desk-map-bg: {theme["map_bg"]};
          --desk-text: {theme["text"]};
          --desk-muted: {theme["muted"]};
          --desk-accent: {theme["accent"]};
          --desk-secondary: {theme["secondary"]};
          --desk-highlight: {theme["highlight"]};
        }}
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        [data-testid="stMainBlockContainer"] {{
          background: var(--desk-bg);
          color: var(--desk-text);
        }}
        [data-testid="stHeader"] {{ background: var(--desk-bg); }}
        [data-testid="stSidebar"] {{
          background: var(--desk-card);
          border-right: 1px solid var(--desk-border);
          color: var(--desk-text);
        }}
        [data-testid="stBidiComponentIsolated"] {{
          color-scheme: {mode} !important;
          color: var(--desk-text) !important;
          --background: var(--desk-card);
          --foreground: var(--desk-text);
          --card: var(--desk-card);
          --card-foreground: var(--desk-text);
          --popover: var(--desk-elevated);
          --popover-foreground: var(--desk-text);
          --primary: var(--desk-accent);
          --primary-foreground: var(--desk-card);
          --secondary: var(--desk-elevated);
          --secondary-foreground: var(--desk-text);
          --muted: var(--desk-elevated);
          --muted-foreground: var(--desk-muted);
          --accent: var(--desk-elevated);
          --accent-foreground: var(--desk-text);
          --border: var(--desk-border);
          --input: var(--desk-border);
          --ring: var(--desk-accent);
        }}
        [data-testid="stMarkdownContainer"] h1,
        [data-testid="stMarkdownContainer"] h2,
        [data-testid="stMarkdownContainer"] h3,
        [data-testid="stMarkdownContainer"] h4,
        [data-testid="stMarkdownContainer"] h5,
        [data-testid="stMarkdownContainer"] h6,
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stCaptionContainer"] p,
        [data-testid="stWidgetLabel"],
        [data-testid="stCheckbox"] label,
        [data-testid="stToggle"] label {{
          color: var(--desk-text);
          font-family: "Plus Jakarta Sans", sans-serif;
        }}
        [data-testid="stCaptionContainer"] p {{ color: var(--desk-muted); }}
        input, textarea,
        [data-baseweb="select"] > div,
        [data-testid="stNumberInput"] button,
        [data-testid="stDateInput"] input,
        [role="listbox"],
        [role="option"] {{
          background: var(--desk-elevated);
          color: var(--desk-text);
          border-color: var(--desk-border);
          color-scheme: {mode};
        }}
        [data-testid="stSelectbox"] [role="group"],
        [data-testid="stMultiSelect"] [role="group"] {{
          background: var(--desk-elevated) !important;
          color: var(--desk-text) !important;
          border-color: var(--desk-border) !important;
          color-scheme: {mode};
        }}
        [data-testid="stSelectbox"] input[role="combobox"],
        [data-testid="stMultiSelect"] input[role="combobox"] {{
          background: transparent !important;
          color: var(--desk-text) !important;
        }}
        [data-testid="stSelectbox"] [role="group"] button,
        [data-testid="stMultiSelect"] [role="group"] button {{
          background: transparent !important;
          color: var(--desk-text) !important;
          opacity: 1 !important;
        }}
        [role="listbox"],[role="option"] {{
          background: var(--desk-elevated) !important;
          color: var(--desk-text) !important;
        }}
        [data-testid="stButton"] > button,
        [data-testid="stDownloadButton"] > button {{
          border-color: var(--desk-border);
          background: var(--desk-elevated);
          color: var(--desk-text);
        }}
        [data-testid="stButton"] > button:hover,
        [data-testid="stDownloadButton"] > button:hover {{
          border-color: var(--desk-accent);
          color: var(--desk-text);
        }}
        [data-testid="stButton"] > button:disabled,
        [data-testid="stDownloadButton"] > button:disabled {{
          color: var(--desk-muted) !important;
          opacity: 1 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stButton"] > button {{
          background: var(--desk-card);
        }}
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {{
          color: var(--desk-text);
          border-color: var(--desk-border);
        }}
        [data-theme="{mode}"] {{
          color: var(--desk-text);
          color-scheme: {mode};
        }}
        [data-theme="{mode}"] button,
        [data-theme="{mode}"] [role="combobox"],
        [data-theme="{mode}"] [role="option"] {{
          background: var(--desk-elevated);
          color: var(--desk-text);
          border-color: var(--desk-border);
        }}
        .desk-topbar {{
          display: flex;
          min-height: 54px;
          flex-direction: column;
          justify-content: center;
          gap: 5px;
        }}
        .desk-title {{
          color: var(--desk-text);
          font-family: "Plus Jakarta Sans", sans-serif;
          font-size: 1.24rem;
          font-weight: 700;
          line-height: 1.2;
        }}
        .other-pill {{
          display: inline-flex;
          align-items: center;
          gap: 7px;
          width: fit-content;
          padding: 4px 9px;
          border: 1px solid var(--desk-border);
          border-radius: 999px;
          background: var(--desk-elevated);
          color: var(--desk-text);
          font-size: .68rem;
          font-weight: 600;
        }}
        .desk-card {{
          box-sizing: border-box;
          height: 100%;
          padding: 12px;
          border: 1px solid var(--desk-border);
          border-radius: 12px;
          background: var(--desk-card);
          color: var(--desk-text);
          box-shadow: 0 2px 9px rgba(0,0,0,.12);
          animation: fadeSlideUp .35s ease-out both;
          transition: transform .18s ease-out, border-color .18s ease-out, box-shadow .18s ease-out;
        }}
        .metric-card:hover,
        .verdict-hero:hover,
        .ranking-card:hover {{
          transform: translateY(-2px);
          border-color: var(--desk-accent);
          box-shadow: 0 6px 16px rgba(0,0,0,.18);
        }}
        .metric-title,.metric-description,.verdict-model-name,
        .verdict-kicker,.verdict-label,.consensus-banner,
        .verdict-numbers small,.district-delta-line,.interval-pill,
        .rank-line,.rank-empty,.model-status,.other-pill {{
          color: var(--desk-muted);
          font-family: "Plus Jakarta Sans", sans-serif;
        }}
        .metric-value,.metric-delta,.rank-index,.rank-value,.rank-count,
        .verdict-numbers strong {{
          color: var(--desk-text);
          font-family: "JetBrains Mono", monospace;
          font-variant-numeric: tabular-nums;
        }}
        .metric-title {{ font-size: .72rem; font-weight: 600; }}
        .metric-value {{ margin-top: 5px; font-size: 1.05rem; font-weight: 650; line-height: 1.2; overflow-wrap: anywhere; }}
        .metric-description {{ margin-top: 6px; font-size: .64rem; line-height: 1.3; }}
        .metric-delta {{ margin-top: 5px; color: var(--desk-accent); font-size: .68rem; font-weight: 600; }}
        .kpi-card {{ min-height: 92px; padding: 10px 11px; }}
        .kpi-card .metric-value {{ font-size: .96rem; }}
        .district-card {{ min-height: 88px; padding: 9px; }}
        .district-card .metric-value {{ font-size: .92rem; }}
        .pulse-card {{ min-height: 75px; padding: 8px; }}
        .pulse-card .metric-title {{ font-size: .61rem; line-height: 1.2; }}
        .pulse-card .metric-value {{ font-size: .8rem; }}
        .pulse-card .metric-description {{ margin-top: 3px; font-size: .57rem; }}
        .pulse-card:hover {{ transform: translateY(-2px); border-color: var(--desk-accent); }}
        .desk-kpi-row [data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
        .desk-kpi-row [data-testid="column"] {{ display: flex; }}
        .desk-kpi-row [data-testid="stMarkdownContainer"] {{ width: 100%; }}
        .st-key-market-map-panel,.st-key-market-detail-panel {{
          border-color: var(--desk-border);
          background: var(--desk-card);
        }}
        .st-key-desk_view_selector button[role="radio"] {{
          background: var(--desk-elevated) !important;
          color: var(--desk-text) !important;
          border-color: var(--desk-border) !important;
        }}
        .st-key-desk_view_selector button[role="radio"][aria-checked="true"] {{
          background: var(--desk-accent) !important;
          color: var(--desk-card) !important;
          border-color: var(--desk-accent) !important;
        }}
        .st-key-market-map-panel [data-testid="stCaptionContainer"] p {{
          margin-bottom: .15rem;
        }}
        .ranking-card {{ background: var(--desk-card); border-color: var(--desk-border); }}
        .url-check-card,.url-check-summary,.verdict-model {{
          border-color: var(--desk-border);
          background: var(--desk-elevated);
          color: var(--desk-text);
        }}
        .url-check-card {{ margin: 6px 0 9px; padding: 11px 13px; }}
        .url-check-card strong {{ color: var(--desk-text); font-size: .9rem; }}
        .url-check-card p {{ margin: 3px 0 0; color: var(--desk-muted); font-size: .72rem; }}
        .url-check-kicker {{ color: var(--desk-accent); font-size: .62rem; font-weight: 700; letter-spacing: .08em; }}
        .url-check-summary {{ margin: 7px 0; padding: 9px 11px; border: 1px solid var(--desk-border); border-radius: 9px; }}
        .url-check-card p,.url-check-summary > div {{ color: var(--desk-muted); }}
        .url-check-kicker {{ color: var(--desk-accent); }}
        .url-check-summary > div {{ display: flex; flex-wrap: wrap; gap: 4px 11px; margin-top: 5px; font-size: .68rem; }}
        .url-provenance-list {{ display: flex; flex-wrap: wrap; gap: 5px; margin: 6px 0; }}
        .provenance-badge {{
          display: inline-flex;
          border: 1px solid var(--desk-border);
          border-radius: 999px;
          padding: 4px 8px;
          background: var(--desk-elevated);
          color: var(--desk-text);
          font-size: .64rem;
        }}
        .provenance-extracted {{ border-color: var(--desk-secondary); color: var(--desk-text); }}
        .provenance-default {{ border-color: var(--desk-highlight); color: var(--desk-text); }}
        .provenance-missing {{ border-color: var(--desk-muted); color: var(--desk-muted); }}
        .url-check-warning,.map-data-warning,.consensus-alert {{
          border: 1px solid var(--desk-highlight);
          border-radius: 9px;
          background: var(--desk-elevated);
          color: var(--desk-text);
        }}
        .url-check-warning {{ margin: 6px 0; padding: 8px 11px; font-size: .72rem; line-height: 1.45; }}
        .url-check-warning ul {{ margin: 0; padding-left: 18px; }}
        .pulse-dot {{
          display: inline-block;
          width: 7px;
          height: 7px;
          border-radius: 50%;
          background: var(--desk-highlight);
          animation: pulseDot 1.8s ease-in-out infinite;
        }}
        .map-data-warning {{ padding: 10px 12px; margin-bottom: 6px; font-size: .74rem; }}
        .map-data-warning code {{ color: var(--desk-highlight); }}
        .verdict-hero {{ position: relative; overflow: hidden; border-color: var(--desk-border); }}
        .verdict-hero {{ margin: 9px 0; padding: 14px; }}
        .verdict-kicker {{ color: var(--desk-muted); font-size: .68rem; font-weight: 700; letter-spacing: .08em; }}
        .consensus-banner {{ display: flex; flex-wrap: wrap; gap: 5px 10px; align-items: center; margin: 9px 0; padding: 8px 10px; border-radius: 8px; font-size: .76rem; }}
        .consensus-ok {{ background: var(--desk-elevated); color: var(--desk-text); }}
        .verdict-model {{ padding: 11px; border: 1px solid var(--desk-border); border-radius: 9px; }}
        .verdict-model-name {{ color: var(--desk-muted); font-size: .72rem; font-weight: 600; }}
        .verdict-label {{ display: inline-block; margin: 6px 0 8px; padding: 4px 8px; border-radius: 999px; font-size: .77rem; font-weight: 700; }}
        .verdict-numbers {{ display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 7px; }}
        .verdict-numbers div {{ display: grid; gap: 3px; }}
        .verdict-numbers small {{ color: var(--desk-muted); font-size: .61rem; }}
        .verdict-numbers strong {{ color: var(--desk-text); font-size: .72rem; overflow-wrap: anywhere; }}
        .interval-pill {{ display: inline-block; margin-top: 8px; padding: 4px 7px; border: 1px solid var(--desk-border); border-radius: 999px; color: var(--desk-text); font-size: .66rem; }}
        .district-delta-line {{ margin-top: 9px; color: var(--desk-muted); font-size: .72rem; font-weight: 600; }}
        .verdict-hero::before {{
          content: "";
          position: absolute;
          inset: 0 auto 0 -35%;
          width: 30%;
          pointer-events: none;
          background: linear-gradient(110deg, transparent, rgba(255,255,255,.12), transparent);
          animation: verdictSheen .95s ease-out .15s 1 both;
        }}
        .verdict-model-grid {{ display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 10px; }}
        .consensus-ok,.verdict-fair {{ background: var(--desk-elevated); color: var(--desk-text); }}
        .verdict-low {{ background: var(--desk-elevated); color: var(--desk-highlight); }}
        .verdict-high {{ background: var(--desk-elevated); color: var(--desk-accent); }}
        .interval-pill {{ border: 1px solid var(--desk-border); background: var(--desk-elevated); }}
        .rank-line {{ border-color: var(--desk-border); }}
        @keyframes fadeSlideUp {{ from {{ opacity: 0; transform: translateY(7px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        @keyframes pulseDot {{ 0%,100% {{ opacity: .58; transform: scale(.88); }} 50% {{ opacity: 1; transform: scale(1.08); }} }}
        @keyframes verdictSheen {{ 0% {{ opacity: 0; transform: translateX(-140%); }} 22% {{ opacity: .45; }} 100% {{ opacity: 0; transform: translateX(420%); }} }}
        @media (max-width: 900px) {{
          .desk-title {{ font-size: 1rem; }}
          .kpi-card {{ min-height: 84px; }}
        }}
        @media (max-width: 760px) {{
          .verdict-model-grid {{ grid-template-columns: 1fr; }}
        }}
        @media (prefers-reduced-motion: reduce) {{
          .desk-card,.pulse-dot,.verdict-hero::before {{ animation: none; transition: none; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_desk_header(source_total: int, source_other: int) -> str:
    header_column, view_column, mode_column = st.columns(
        [1.35, 1.4, 0.48], gap="small", vertical_alignment="center"
    )
    with header_column:
        excluded_percent = 100 * source_other / source_total if source_total else 0
        st.markdown(
            '<div class="desk-topbar"><div class="desk-title">HCMC Rental Analytics Desk</div>'
            f'<div class="other-pill">Khác excluded · {source_other:,} / '
            f'{source_total:,} ({excluded_percent:.1f}%)</div></div>',
            unsafe_allow_html=True,
        )
    with view_column:
        options = ["Market Map", "Valuation & URL", "Evaluation"]
        if st.session_state.get("desk_view_selector") not in options:
            st.session_state["desk_view_selector"] = "Market Map"
        selected = st.segmented_control(
            "Desk view",
            options,
            key="desk_view_selector",
            label_visibility="collapsed",
            width="stretch",
        )
    with mode_column:
        st.toggle(
            "Dark mode",
            key="theme_dark_toggle",
            help="Switch the dashboard surfaces and charts between dark and light.",
            width="stretch",
        )
    return selected or "Market Map"


def main() -> None:
    st.set_page_config(
        page_title="HCMC Rental Analytics Desk",
        page_icon=":material/maps_home_work:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.session_state.setdefault("theme_mode", "light")
    st.session_state.setdefault(
        "theme_dark_toggle", st.session_state["theme_mode"] == "dark"
    )
    st.session_state["theme_mode"] = (
        "dark" if st.session_state["theme_dark_toggle"] else "light"
    )
    _inject_theme_css(st.session_state["theme_mode"])

    listings = load_listings()
    filtered, include_other, min_sample = _render_global_sidebar(listings)
    source_other = int(listings["quan_huyen"].eq("Khác").sum())
    selected_view = _render_desk_header(len(listings), source_other)
    aggregate = _render_market_header(filtered, include_other)

    if selected_view == "Market Map":
        _render_market_view(
            filtered,
            aggregate,
            min_sample,
        )
    elif selected_view == "Valuation & URL":
        st.subheader("Valuation & URL")
        selected_district = st.session_state.setdefault("selected_district", "Quận 1")
        _render_valuation_view(selected_district, filtered)
    else:
        st.subheader("Model evaluation")
        _render_evaluation_view()


if __name__ == "__main__":
    main()
