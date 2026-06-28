import pandas as pd
import glob
import os

METADATA_DIR = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Station_metadata"
OUTPUT_DIR = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Station_metadata_final"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Find all .txt metadata files
metadata_files = glob.glob(os.path.join(METADATA_DIR, "*.txt"))

if not metadata_files:
    print(f"No .txt files found in {METADATA_DIR}")
else:
    print(f"Found {len(metadata_files)} metadata files.")

for path in metadata_files:
    try:
        print(f"Processing {os.path.basename(path)}...")
        # Read the file
        df = pd.read_csv(path, sep='\t', low_memory=False)
        
        # Keep specific columns if they exist
        columns_to_keep = ["ID", "Fwy", "Latitude", "Longitude", "Name","Dir"]
        # Filter only existing columns to avoid KeyErrors
        existing_cols = [c for c in columns_to_keep if c in df.columns]
        
        if not existing_cols:
            print(f"  -> Skipping {os.path.basename(path)} (No matching columns found)")
            continue
            
        final_df = df[existing_cols]
        
        # Create output filename (same name but .csv extension)
        input_filename = os.path.basename(path)
        output_filename = os.path.splitext(input_filename)[0] + ".csv"
        output_path = os.path.join(OUTPUT_DIR, output_filename)
        
        final_df.to_csv(output_path, index=False)
        print(f"  -> Saved to {output_path}")
        
    except Exception as e:
        print(f"Error processing {path}: {e}")

print("Done.")