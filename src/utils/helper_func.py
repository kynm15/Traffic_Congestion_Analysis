import math
import requests
import pandas as pd
import numpy as np
from pathlib import Path
import json

from src.config.settings import settings
from src.utils.logger import logger

OPENROUTE_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode"

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great-circle distance between two points on Earth.

    Parameters:
    lat1, lon1 : latitude and longitude of point 1 (in radians)
    lat2, lon2 : latitude and longitude of point 2 (in radians)

    """
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    R = 6_371_000  # Earth mean radius in meters

    delta_phi = lat2 - lat1
    delta_lambda = lon2 - lon1

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(delta_lambda / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    d = R * c
    return d

def geocoding_helper_function(textual_address: str):
    logger.info(f"Geocoding {textual_address}")
    url = "https://maps.googleapis.com/maps/api/geocode/json"

    params = {
        "address": f"{textual_address}, California, USA",
        "key": settings.GOOGLE_API_KEY,
    }

    try:
        response = requests.get(url, params=params, timeout=10)

        if response.status_code != 200:
            logger.error(
                f"Google Geocoding API error | Status: {response.status_code} | Reason: {response.reason}"
            )
            logger.error(response.text)
            response.raise_for_status()

        data = response.json()

        status = data.get("status")
        if status != "OK":
            logger.warning(f"Geocoding failed | Status: {status} | Query: {textual_address}")
            return None

        results = data.get("results", [])
        if not results:
            logger.warning("No geocoding results found")
            return None

        location = results[0]["geometry"]["location"]
        lat = location["lat"]
        lon = location["lng"]

        return lat, lon

    except requests.RequestException as e:
        logger.exception("Google Geocoding request failed")
        raise e

def calculate_bearing(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2 - lon1

    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1)*math.sin(lat2) - math.sin(lat1)*math.cos(lat2)*math.cos(dlon)

    brng = math.degrees(math.atan2(x, y))
    return (brng + 360) % 360

def get_compass_direction(bearing):
    """
    Converts a degree bearing into N, S, E, or W.
    """
    # 4-point compass logic:
    # 315 to 45 = N, 45 to 135 = E, 135 to 225 = S, 225 to 315 = W
    if bearing >= 315 or bearing < 45: return 'N'
    if 45 <= bearing < 135: return 'E'
    if 135 <= bearing < 225: return 'S'
    if 225 <= bearing < 315: return 'W'
    return 'N'

def order_station_names_by_dir_auto(
    df,
    name_col="name",
    dir_col="dir",
    lat_col="latitude",
    lon_col="longitude",
):
    def haversine_m(lat1, lon1, lat2, lon2):
        R = 6371000.0
        lat1 = np.deg2rad(lat1); lon1 = np.deg2rad(lon1)
        lat2 = np.deg2rad(lat2); lon2 = np.deg2rad(lon2)
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat/2.0)**2 + np.cos(lat1)*np.cos(lat2)*np.sin(dlon/2.0)**2
        return 2.0 * R * np.arcsin(np.sqrt(a))

    # 1) unique station per (dir, name) with representative lat/lon
    st = (df.groupby([dir_col, name_col], as_index=False)
            .agg(**{lat_col: (lat_col, "mean"),
                    lon_col: (lon_col, "mean")}))

    out = []
    for d, g in st.groupby(dir_col, sort=False):
        g = g.copy()

        # 2) infer orientation within this direction
        lat_span = float(g[lat_col].max() - g[lat_col].min())
        lon_span = float(g[lon_col].max() - g[lon_col].min())

        if lat_span >= lon_span:
            orient = "N-S"
            sort_by = lat_col      # S -> N
        else:
            orient = "E-W"
            sort_by = lon_col      # W -> E

        g = g.sort_values(sort_by, ascending=True).reset_index(drop=True)
        g["orientation"] = orient

        # 3) rank
        g["rank"] = np.arange(1, len(g) + 1)

        # 4) distances
        g["prev_lat"] = g[lat_col].shift(1)
        g["prev_lon"] = g[lon_col].shift(1)

        g["dist_to_prev_m"] = haversine_m(g["prev_lat"], g["prev_lon"], g[lat_col], g[lon_col])
        g.loc[g["rank"] == 1, "dist_to_prev_m"] = 0.0
        g["dist_to_prev_m"] = g["dist_to_prev_m"].fillna(0.0)
        g["cum_dist_m"] = g["dist_to_prev_m"].cumsum()

        g = g.drop(columns=["prev_lat", "prev_lon"])
        out.append(g)

    ordered_df = pd.concat(out, ignore_index=True)

    # Optional: wide names per dir as columns
    wide = (ordered_df.pivot(index="rank", columns=dir_col, values=name_col)
                     .sort_index())

    ordered_lists = (ordered_df.sort_values([dir_col, "rank"])
                               .groupby(dir_col)[name_col]
                               .apply(list)
                               .to_dict())

    return wide, ordered_df, ordered_lists    

if __name__ == "__main__":
    import asyncio
    print(asyncio.run(geocoding_helper_function("50WB to NB 65TH ST")))
    