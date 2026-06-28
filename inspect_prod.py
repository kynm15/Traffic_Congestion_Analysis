import pandas as pd
import numpy as np
from pathlib import Path
import json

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

df = pd.read_csv(r"C:\Users\Raghu\Downloads\NextLegacyAI\traffic_congestion\final_aggregated_df.csv")

# ---- usage ----
wide, ordered_df, ordered_lists = order_station_names_by_dir_auto(df)

df = (
    df.sort_values(["name", "time_bucket","dir"])   # optional, just to make "first" deterministic
      .groupby(["name", "time_bucket", "dir"], as_index=False)
      .agg(
          avg_speed=("avg_speed", "mean"),
          **{c: (c, "first") for c in df.columns if c not in ["name", "time_bucket", "avg_speed", "dir"]}
      )
)[['id', 'district', 'fwy', 'latitude', 'longitude', 'name', 'dir',
       'time_bucket', 'avg_speed']]

# join rank + distances back to original df
df_ranked = df.merge(
    ordered_df[['dir', "name", "rank", "dist_to_prev_m", "cum_dist_m", "orientation"]],
    on=['dir', "name"],
    how="left"
)

records = df_ranked.to_dict(orient="records") ### this goes to frontend -> df_ranked

final_df = df_ranked[['id', 'district', 'fwy', 'latitude', 'longitude', 'name', 'dir',
       'time_bucket', 'avg_speed']] ### this should appear as downloadable


out = Path(r"C:\Users\Raghu\Downloads\NextLegacyAI\traffic-congestion-ui\public\heatmap_data.json")
out.write_text(json.dumps(records, indent=2))
