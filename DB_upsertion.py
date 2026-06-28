"""
FASTEST METHOD: PostgreSQL COPY with Staging Table
Expected: 50,000-100,000 records/second (47M records in ~15-30 min)
"""

import pandas as pd
import psycopg2
from sqlalchemy.engine.url import make_url
from io import StringIO
import sys
import time

# Add your project to path
sys.path.append(r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent")
from src.config.settings import settings

# Configuration
CSV_PATH = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\Preprocessed_data\Combined_Traffic_Data_2024_2025.csv"
CERT_PATH = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\traffic_congestion\assets\global-bundle.pem"
CHUNK_SIZE = 100000  # 100k records per chunk

# Parse database URL
url = make_url(settings.DATABASE_URL_PROD)

# Get connection
conn = psycopg2.connect(
    host=url.host,
    port=url.port,
    database=url.database,
    user=url.username,
    password=url.password,
    sslmode='verify-full',
    sslrootcert=CERT_PATH
)

print("Creating staging table...")
with conn.cursor() as cur:
    # Drop and recreate staging table
    cur.execute("DROP TABLE IF EXISTS station_raw_staging;")
    cur.execute("""
        CREATE TABLE station_raw_staging (
            year INTEGER,
            district VARCHAR(255),
            station_number VARCHAR(100),
            timestamp TIMESTAMP,
            av_speed NUMERIC(10, 2)
        );
    """)
    conn.commit()

print(f"Starting COPY-based upsert...")
print(f"Chunk size: {CHUNK_SIZE:,}")
print("="*70)

start_time = time.time()
total_processed = 0

# Process CSV in chunks
chunk_iterator = pd.read_csv(
    CSV_PATH, 
    chunksize=CHUNK_SIZE,
    parse_dates=['Timestamp']
)

for chunk_num, chunk in enumerate(chunk_iterator, 1):
    chunk_start = time.time()
    
    # Rename columns
    chunk = chunk.rename(columns={
        'Year': 'year',
        'District': 'district',
        'Station Number': 'station_number',
        'Timestamp': 'timestamp',
        'Av. Speed': 'av_speed'
    })
    
    # Select only needed columns
    chunk = chunk[['year', 'district', 'station_number', 'timestamp', 'av_speed']]
    
    # Convert to CSV in memory
    buffer = StringIO()
    chunk.to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    
    # COPY into staging table (super fast!)
    with conn.cursor() as cur:
        cur.copy_from(
            buffer,
            'station_raw_staging',
            sep=',',
            null='',
            columns=('year', 'district', 'station_number', 'timestamp', 'av_speed')
        )
    
    # Upsert from staging to main table
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO station_raw (year, district, station_number, timestamp, av_speed)
            SELECT year, CAST(district AS INTEGER), CAST(station_number AS INTEGER), timestamp, av_speed
            FROM station_raw_staging
            ON CONFLICT (year, district, station_number, timestamp)
            DO UPDATE SET
                av_speed = EXCLUDED.av_speed;
            
            TRUNCATE station_raw_staging;
        """)
    
    conn.commit()
    
    total_processed += len(chunk)
    chunk_time = time.time() - chunk_start
    elapsed = time.time() - start_time
    rate = total_processed / elapsed if elapsed > 0 else 0
    eta = (47000000 - total_processed) / rate / 60 if rate > 0 else 0
    
    print(f"Chunk {chunk_num}: {len(chunk):,} in {chunk_time:.2f}s | "
          f"Total: {total_processed:,} | Rate: {rate:,.0f} rec/s | ETA: {eta:.1f} min")

# Drop staging table
with conn.cursor() as cur:
    cur.execute("DROP TABLE station_raw_staging;")
    conn.commit()

conn.close()

# Final stats
elapsed = time.time() - start_time
print("="*70)
print(f"✅ Complete! Total: {total_processed:,} records")
print(f"⏱️  Time: {elapsed/60:.2f} minutes ({elapsed/3600:.2f} hours)")
print(f"🚀 Average rate: {total_processed/elapsed:,.0f} records/second")
print("="*70)