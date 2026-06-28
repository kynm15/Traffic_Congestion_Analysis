import pandas as pd
from sqlalchemy import create_engine, text
from src.config.settings import settings

CERT_PATH = r"C:\Users\Raghu\Downloads\Traffic_Analysis_Agent\TIA_Compliance\assets\global-bundle.pem"

def get_engine(url):
    return create_engine(
        url,
        connect_args={
            "sslmode": "verify-full",
            "sslrootcert": CERT_PATH
        }
    )

    migrate_metadata()

def migrate_raw():
    BATCH_SIZE = 10000
    print("Connecting to databases for RAW migration...")
    dev_engine = create_engine(settings.DATABASE_URL_DEV)
    prod_engine = get_engine(settings.DATABASE_URL_PROD)
    
    print("Counting rows in DEV station_raw...")
    try:
        with dev_engine.connect() as conn:
            total_rows = conn.execute(text("SELECT COUNT(*) FROM station_raw")).scalar()
        print(f"Total rows to migrate: {total_rows}")
    except Exception as e:
        print(f"Error counting rows: {e}")
        return

    print("Starting chunked migration of station_raw...")
    
    # Use server-side cursor to avoid loading all data into memory
    try:
        with dev_engine.connect().execution_options(stream_results=True) as conn:
            chunks = pd.read_sql("SELECT * FROM station_raw", conn, chunksize=BATCH_SIZE)
            
            chunk_idx = 0
            total_migrated = 0
            
            for df in chunks:
                chunk_idx += 1
                if df.empty:
                    continue
                    
                try:
                    with prod_engine.begin() as prod_conn:
                        # Create temp table for this chunk
                        df.to_sql('temp_migration_raw', prod_conn, if_exists='replace', index=False)
                        
                        columns = list(df.columns)
                        cols_quoted = [f'"{c}"' for c in columns]
                        update_clauses = [f'"{c}" = EXCLUDED."{c}"' for c in columns if c != 'id']
                        
                        query = f"""
                        INSERT INTO station_raw ({', '.join(cols_quoted)})
                        SELECT {', '.join(cols_quoted)} FROM temp_migration_raw
                        ON CONFLICT (id) DO UPDATE SET
                        {', '.join(update_clauses)};
                        """
                        
                        prod_conn.execute(text(query))
                        prod_conn.execute(text("DROP TABLE temp_migration_raw"))
                
                except Exception as e:
                    print(f"Error processing chunk {chunk_idx}: {e}")
                    continue
                
                total_migrated += len(df)
                print(f"Processed chunk {chunk_idx}: {total_migrated}/{total_rows} rows ({(total_migrated/total_rows)*100:.2f}%)")
            
    except Exception as e:
        print(f"Error during migration loop: {e}")

if __name__ == "__main__":
    # migrate_metadata()
    migrate_raw()
