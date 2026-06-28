import pandas as pd
import os
import glob
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config
BASE_DIR = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Preprocessed_data"
DISTRICTS = [3, 4, 5, 6, 7, 8, 10, 11, 12]
OUTPUT_FILE = os.path.join(BASE_DIR, "Combined_Traffic_Data_2024_2025.csv")

def normalize_df(df, year, district):
    """Standardize column names and add metadata."""
    # Standardize column headers
    # We want: 'Timestamp', 'Station Number', 'Av. Speed'
    
    # Map common variations to standard names
    col_map = {
        'Station ID': 'Station Number',
        'Station_ID': 'Station Number',
        'Speed': 'Av. Speed',
        'Avg Speed': 'Av. Speed',
        'Instant_Avg': 'Av. Speed',
        'Av. Speed': 'Av. Speed',
        'Timestamp': 'Timestamp'
    }
    df = df.rename(columns=col_map)
    
    # If headers are missing or implicit (e.g. index), careful handling needed.
    # Assuming the Preprocessed_data files have headers.
    
    # Add metadata
    df['Year'] = year
    df['District'] = district
    
    # Select and reorder columns
    target_cols = ['Year', 'District', 'Station Number', 'Timestamp', 'Av. Speed']
    
    # Verify all target columns exist
    missing_cols = [c for c in target_cols if c not in df.columns]
    if missing_cols:
        # Fallback for 2024 if helpful (sometimes 'Station Number' is index?)
        pass
        
    # Return only the relevant columns
    existing_cols = [c for c in target_cols if c in df.columns]
    return df[existing_cols]

def process_year_2024():
    dfs = []
    logger.info("--- Processing 2024 Data ---")
    for dist in DISTRICTS:
        folder = os.path.join(BASE_DIR, "2024", f"D{dist}")
        files = sorted(glob.glob(os.path.join(folder, "*.xlsx")))
        
        for f in files:
            logger.info(f"Reading: {os.path.basename(f)}")
            try:
                # Try reading as Excel
                try:
                    df = pd.read_excel(f, engine='openpyxl')
                except Exception:
                    # If extension is xlsx but content is csv/text
                    df = pd.read_csv(f)
                
                df = normalize_df(df, 2024, dist)
                dfs.append(df)
            except Exception as e:
                logger.error(f"Failed to read {f}: {e}")
    return dfs

def process_year_2025():
    dfs = []
    logger.info("--- Processing 2025 Data ---")
    for dist in DISTRICTS:
        folder = os.path.join(BASE_DIR, "2025", f"D{dist}")
        files =  sorted(glob.glob(os.path.join(folder, "*.csv")))
        
        for f in files:
            logger.info(f"Reading: {os.path.basename(f)}")
            try:
                df = pd.read_csv(f)
                df = normalize_df(df, 2025, dist)
                dfs.append(df)
            except Exception as e:
                logger.error(f"Failed to read {f}: {e}")
    return dfs

def main():
    all_dfs = []
    
    # 1. Gather 2024
    all_dfs.extend(process_year_2024())
    
    # 2. Gather 2025
    all_dfs.extend(process_year_2025())
    
    if not all_dfs:
        logger.warning("No data found to combine!")
        return

    logger.info("Concatenating all dataframes...")
    final_df = pd.concat(all_dfs, ignore_index=True)
    
    # Sort
    logger.info("Sorting skipped to preserve file append order...")
    # sort_cols = [c for c in ['Year', 'District', 'Timestamp'] if c in final_df.columns]
    # if sort_cols:
    #     final_df.sort_values(by=sort_cols, inplace=True)

    logger.info(f"Saving to {OUTPUT_FILE}...")
    final_df.to_csv(OUTPUT_FILE, index=False)
    
    logger.info("SUCCESS!")
    logger.info(f"Total Rows: {len(final_df)}")
    logger.info(f"Columns: {final_df.columns.tolist()}")

if __name__ == "__main__":
    main()
