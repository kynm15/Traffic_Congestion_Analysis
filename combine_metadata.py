import pandas as pd
import os
import glob
import re
from sqlalchemy import text
from src.db.postgresql_driver import get_engine # Import your existing DB engine

# Config
BASE_DIR = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Station_metadata_final"
OUTPUT_FILE = os.path.join(BASE_DIR, "Combined_Active_Station_Metadata.csv")

def extract_district(filename):
    """Extract district number from filename like 'd03_text_meta_...'"""
    match = re.search(r'd(\d+)_', filename, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None

def get_active_station_ids():
    """Fetch the unique list of station IDs that actually have data in Postgres."""
    print("Fetching active station IDs from 'station_raw' database...")
    query = text("SELECT DISTINCT station_number FROM station_raw")
    with get_engine().connect() as conn:
        active_df = pd.read_sql(query, conn)
    
    # Return as a set for O(1) lookup speed
    return set(active_df['station_number'].tolist())

def main():
    # 1. Get the 'Reality' check from the database
    try:
        active_ids = get_active_station_ids()
        print(f"Found {len(active_ids)} unique active stations in raw data.")
    except Exception as e:
        print(f"FAILED to connect to database: {e}")
        return

    print(f"Searching for CSV files in {BASE_DIR}...")
    files = glob.glob(os.path.join(BASE_DIR, "*.csv"))
    
    # Exclude output files
    files = [f for f in files if "Combined" not in f]
    
    if not files:
        print("No metadata CSV files found.")
        return

    combined_dfs = []
    total_raw_rows = 0
    
    for f in files:
        filename = os.path.basename(f)
        district = extract_district(filename)
        
        if district is None:
            continue
            
        try:
            df = pd.read_csv(f)
            total_raw_rows += len(df)
            
            # --- THE FILTERING STEP ---
            # Keep only rows where the 'ID' exists in our 'active_ids' set
            # We ensure 'ID' is treated as integer for comparison
            df = df[df['ID'].isin(active_ids)].copy()
            
            if not df.empty:
                df['District'] = district
                # Reorder columns
                cols = ['District'] + [c for c in df.columns if c != 'District']
                df = df[cols]
                combined_dfs.append(df)
                print(f"Processed District {district}: Found {len(df)} active stations.")
            else:
                print(f"District {district}: No active stations found.")
            
        except Exception as e:
            print(f"Error reading {filename}: {e}")

    # 2. Finalize and Save
    if combined_dfs:
        final_df = pd.concat(combined_dfs, ignore_index=True)
        
        # Final Sort
        final_df.sort_values(by=['District', 'ID'], inplace=True)
            
        final_df.to_csv(OUTPUT_FILE, index=False)
        
        print("-" * 30)
        print(f"COMPLETED.")
        print(f"Total rows in source files: {total_raw_rows}")
        print(f"Total rows after reality check: {len(final_df)}")
        print(f"Dropped {total_raw_rows - len(final_df)} inactive stations.")
        print(f"Saved to: {OUTPUT_FILE}")
    else:
        print("No data matched the active station list.")

if __name__ == "__main__":
    main()