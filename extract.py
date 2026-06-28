import gzip
import shutil
from pathlib import Path

# Base directory containing the .gz files (assuming structure: Station_raw/2025/D{i})
BASE_INPUT_DIR = Path(r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Station_raw\2025")

# Base Output directory
BASE_OUTPUT_DIR = Path(r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Station_raw\2025_extracted")

# Valid districts
DISTRICTS = [3, 4, 5, 6, 7, 8, 10, 11, 12]

for d in DISTRICTS:
    district_name = f"D{d}"
    input_dir = BASE_INPUT_DIR / district_name
    output_dir = BASE_OUTPUT_DIR / district_name

    # Check if input directory exists
    if not input_dir.exists():
        print(f"Skipping {district_name}: Input directory not found at {input_dir}")
        continue
    
    # Create valid output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all .gz files in the district folder
    gz_files = list(input_dir.glob("*.gz"))
    
    if not gz_files:
        print(f"Skipping {district_name}: No .gz files found in {input_dir}")
        continue

    print(f"Processing {district_name} ({len(gz_files)} files)...")

    for gz_file in gz_files:
        output_file = output_dir / gz_file.stem  # removes .gz extension to get .txt (assuming .txt.gz)
        
        # Optional: Skip if already extracted
        if output_file.exists():
            continue

        print(f"  Extracting {gz_file.name} -> {output_file.name}")
        
        try:
            with gzip.open(gz_file, "rb") as f_in:
                with open(output_file, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
        except Exception as e:
            print(f"  Error extracting {gz_file.name}: {e}")

print("✅ All district files extracted successfully.")
