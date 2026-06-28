import pandas as pd 
from src.utils.helper_func import calculate_bearing, get_compass_direction
import numpy as np

def heatmap_ui_data_formatter(traffic_data_input):
    """
    Formats traffic data for the Heatmap UI.
    args:
        traffic_data_input: pd.DataFrame or str (path to csv)
    returns:
        list of dicts
    """
    if isinstance(traffic_data_input, str):
        traffic_data = pd.read_csv(traffic_data_input)
    elif isinstance(traffic_data_input, pd.DataFrame):
        traffic_data = traffic_data_input.copy()
    else:
        raise ValueError("Input must be dataframe or path string")
        
    if traffic_data.empty:
        return []

    # Map distance column fallbacks
    if 'distance' not in traffic_data.columns:
        if 'cum_dist_m' in traffic_data.columns:
            traffic_data['distance'] = traffic_data['cum_dist_m']
        elif 'rank' in traffic_data.columns:
            traffic_data['distance'] = traffic_data['rank']
        else:
            # Fallback to coordinate-based distance if possible, or just index
            traffic_data['distance'] = np.arange(len(traffic_data))

    # 1. Determine Global Segment Bearing
    unique_locs = traffic_data.drop_duplicates(subset=['latitude', 'longitude', 'distance']).copy()
    
    if len(unique_locs) < 2:
        segment_bearing = 'N' # Default
    else:
        try:
            min_dist_idx = unique_locs['distance'].idxmin()
            max_dist_idx = unique_locs['distance'].idxmax()
            
            min_row = unique_locs.loc[min_dist_idx]
            max_row = unique_locs.loc[max_dist_idx]
            
            bearing_deg = calculate_bearing(
                min_row['latitude'], min_row['longitude'], 
                max_row['latitude'], max_row['longitude']
            )
            segment_bearing = get_compass_direction(bearing_deg)
        except:
            segment_bearing = 'N'

    # 2. Add Segment Bearing to all rows (for UI header)
    traffic_data['segment_bearing'] = segment_bearing

    # 3. Calculate Relative Scale for Y-Axis
    min_dist = traffic_data['distance'].min()
    max_dist = traffic_data['distance'].max()
    dist_range = max_dist - min_dist
    
    if dist_range == 0 or pd.isna(dist_range):
        traffic_data['scaled_distance'] = 0
    else:
        traffic_data['scaled_distance'] = (traffic_data['distance'] - min_dist) / dist_range

    # Replace NaNs with None/Null for JSON compatibility
    traffic_data = traffic_data.replace({np.nan: None})

    return traffic_data.to_dict(orient='records')

if __name__ == "__main__":
    # Test
    data = heatmap_ui_data_formatter(r"C:\Users\Raghu\Downloads\NextLegacyAI\traffic_congestion\final_aggregated_df.csv")
    print(f"Processed {len(data)} records")
    if len(data) > 0:
        print(data[0])