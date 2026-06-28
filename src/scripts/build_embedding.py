import pandas as pd
from sqlalchemy import text
from google import genai
from google.genai import types
from tqdm import tqdm
from src.db.postgresql_driver import get_engine
from src.config.settings import settings
from src.utils.logger import logger

# Initialize Client
client = genai.Client(api_key=settings.GOOGLE_API_KEY)

def build_metadata_embeddings():
    engine = get_engine()
    
    # 1. Fetch only names that need work
    query = text('SELECT DISTINCT name FROM station_metadata WHERE name_embedding IS NULL')

    logger.info("Fetching names requiring embeddings...")
    try:
        with engine.connect() as conn:
            df_names = pd.read_sql(query, conn)
    except Exception as e:
        logger.error(f"DB Error: {e}")
        return

    if df_names.empty:
        logger.success("✅ All names already have embeddings.")
        return

    total_names = len(df_names)
    logger.info(f"🚀 Processing {total_names} unique names...")

    # 2. Batch Processing
    batch_size = 100 
    for i in tqdm(range(0, total_names, batch_size), desc="Upserting Batches"):
        batch_df = df_names.iloc[i : i + batch_size]
        batch_list = batch_df['name'].tolist()

        try:
            # Generate Embeddings
            response = client.models.embed_content(
                 model="gemini-embedding-001",
                contents=batch_list,
                config=types.EmbedContentConfig(output_dimensionality=768)
            )
            
            # --- FIX: Extract the actual numerical values from the response ---
            # response.embeddings is a list of objects; each object has a 'values' list.
            vector_list = [e.values for e in response.embeddings]

            # 3. FAST BATCH UPSERT
            # Convert to a temp DataFrame for the batch
            # We convert vectors to strings so pgvector handles them correctly
            upsert_df = pd.DataFrame({
                'name': batch_list,
                'vec': [str(v) for v in vector_list] 
            })

            with engine.begin() as conn:
                # A. Create a staging table for this batch
                conn.execute(text("CREATE TEMP TABLE temp_batch_vec (name TEXT, vec vector(768)) ON COMMIT DROP;"))
                
                # B. Load the 100 rows into the temp table
                upsert_df.to_sql('temp_batch_vec', conn, if_exists='append', index=False, method='multi')

                # C. Single command to update the main table
                conn.execute(text("""
                    UPDATE station_metadata 
                    SET name_embedding = temp_batch_vec.vec
                    FROM temp_batch_vec
                    WHERE station_metadata.name = temp_batch_vec.name;
                """))

        except Exception as e:
            logger.error(f"❌ Batch failure at index {i}: {e}")
            continue

    logger.success("✨ All embeddings updated successfully using optimized batching.")

if __name__ == "__main__":
    build_metadata_embeddings()