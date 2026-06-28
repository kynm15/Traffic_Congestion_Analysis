import pandas as pd
import numpy as np
import json
import re 
import os
import tempfile
from pathlib import Path
from sqlalchemy import text
import boto3
from langchain_google_genai import ChatGoogleGenerativeAI
from google import genai
from google.genai import types
from langchain_core.prompts import ChatPromptTemplate
from src.config.settings import settings
import traceback

from src.db.postgresql_driver import get_engine
from src.utils.helper_func import (
    haversine_distance, 
    calculate_bearing, 
    get_compass_direction, 
    geocoding_helper_function,
    order_station_names_by_dir_auto
)
from src.utils.logger import logger

s3_bucket = boto3.client("s3")

def extract_json_dict(text_or_msg) -> dict:
    # If you accidentally pass an AIMessage, use .content
    s = getattr(text_or_msg, "content", text_or_msg)
    if not isinstance(s, str):
        raise TypeError(f"Expected str or message with .content, got {type(text_or_msg)}")

    s = s.strip()

    # Remove common wrappers
    s = re.sub(r"^</think>\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = s.replace("", "").strip()

    # IMPORTANT: DeepSeek sometimes outputs Python literals inside the JSON-looking dict
    # Convert them to JSON equivalents
    s = re.sub(r"\bNone\b", "null", s)
    s = re.sub(r"\bTrue\b", "true", s)
    s = re.sub(r"\bFalse\b", "false", s)

    decoder = json.JSONDecoder()

    # Scan for the first JSON object starting at any "{"
    for m in re.finditer(r"\{", s):
        try:
            obj, _ = decoder.raw_decode(s[m.start():])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue

    raise ValueError("No valid JSON dictionary found in model output.")

def get_embeddings_model():
    """Initialize Google Generative AI Embeddings"""
    logger.info("Initializing Google Generative AI Embeddings")
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    return client

def get_llm():
    return ChatGoogleGenerativeAI(model="gemini-2.5-pro", api_key=settings.GOOGLE_API_KEY)

async def resolve_congestion_logic(
    user_query:str,
    hwy_num: int, 
    start_timestamp: str = None, 
    end_timestamp: str = None, 
    start_street: str = None, 
    end_street: str = None,
    session_id: str = None
):
    from src.utils.context import session_id_ctx
    if session_id is None:
        session_id = session_id_ctx.get()

    # Default Timestamps to March 2024 if not provided
    # if not start_timestamp: 
    #     start_timestamp = "2024-03-01 00:00:00"
    # if not end_timestamp: 
    #     end_timestamp = "2024-03-01 23:59:59" 

    # 2. IDENTIFY THE ANCHOR (Semantic Search)
    # Since metadata is clean, we use pgvector to find the best physical point
    if start_street is None:
        start_street = ""
    if end_street is None:
        end_street = ""

    logger.info(f"end street : {end_street}")
    local_embeddings = get_embeddings_model()
    start_street_vector = local_embeddings.models.embed_content(
    model="gemini-embedding-001",
    contents=start_street,
    config=types.EmbedContentConfig(output_dimensionality=768)
)   
    if end_street != "":
        end_street_vector = local_embeddings.models.embed_content(
        model="gemini-embedding-001",
        contents=end_street,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    else: 
        end_street_vector = None
    if start_street_vector and end_street_vector:
        start_street_vector = start_street_vector.embeddings[0].values
        end_street_vector   = end_street_vector.embeddings[0].values
    elif start_street_vector:
        start_street_vector = start_street_vector.embeddings[0].values
    elif end_street_vector:
        end_street_vector   = end_street_vector.embeddings[0].values

    start_anchor_query = text("""
        SELECT *, (name_embedding <=> :vector) as sem_dist
        FROM station_metadata
        WHERE "fwy" = :fwy
        ORDER BY sem_dist ASC 
        LIMIT 10 
    """)
    end_anchor_query = text("""
        SELECT *, (name_embedding <=> :vector) as sem_dist
        FROM station_metadata
        WHERE "fwy" = :fwy
        ORDER BY sem_dist ASC 
        LIMIT 10 
    """)
    start_anchor_df = pd.DataFrame()
    end_anchor_df = pd.DataFrame()

    try:
        # Start Street Lookup
        # We need a connection for pandas to execute the query
        with get_engine().connect() as conn:
            start_anchor_df = pd.read_sql(start_anchor_query, conn, params={"fwy": hwy_num, "vector": str(start_street_vector)})
        start_anchor_df.columns = start_anchor_df.columns.str.lower()
        
        start_list = [f"{idx}: {name}" for idx, name in start_anchor_df['name'].items()]
        # Fix: correctly handle singular/plural phrasing if needed, but keeping list format
        start_block = "Start Street Candidates:\n" + "\n".join(start_list)
        logger.info(f"start_block : {start_block}")

        # End Street Lookup (only if provided)
        end_block = ""
        if end_street:
            with get_engine().connect() as conn:
                end_anchor_df = pd.read_sql(end_anchor_query, conn, params={"fwy": hwy_num, "vector": str(end_street_vector)})
            end_anchor_df.columns = end_anchor_df.columns.str.lower()
            end_list = [f"{idx}: {name}" for idx, name in end_anchor_df['name'].items()]
            end_block = "\n\nEnd Street Candidates:\n" + "\n".join(end_list)
            logger.info(f"end_block : {end_block}")
        
        secondary_prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are given indexed street names from a semantic search.
Return ONLY the indices of the best matching streets as a JSON array.
If End Street candidates are provided, return indices for them as well.


Example output:
{{"start_street_indices": [0], "end_street_indices": [2] }}


Rules:
- Output must be valid JSON.
- "start_street_indices" refer to the Start Street Candidates list.
- "end_street_indices" refer to the End Street Candidates list.
- Provide reasoning in the "reasoning" field which keyword matched with the both the  street names.
- If no match is found, return [].

CRITICAL WARNING:
Return indices only if there is an exact match of atleast one keyword from the start and end street names in the given candidates list for both start and end streets. Return [],[] if no exact match is found.
"""),
            ("user", """ Start street candidates : {start_block} \n End street candidates : {end_block} \n Start street : {start_street} \n End street : {end_street}

""")
        ])
        llm = get_llm() 
        prompt = secondary_prompt_template.invoke({
            "start_block": start_block,
            "end_block": end_block,
            "start_street":start_street,
            "end_street":end_street
        })

        results = llm.invoke(prompt)
        content_str = results.content.strip()
        parsed_json = extract_json_dict(content_str)
        logger.info(f"LLM raw output: {parsed_json}")

        fwy_query = text("SELECT * FROM station_metadata WHERE \"fwy\" = :fwy")
        with get_engine().connect() as conn:
            meta_df = pd.read_sql(fwy_query, conn, params={"fwy": hwy_num})
        meta_df.columns = meta_df.columns.str.lower()
       
        
        
        start_indices = parsed_json.get("start_street_indices", [])
        end_indices = parsed_json.get("end_street_indices", [])
        lat_start = []
        long_start = []
        lat_end = []
        long_end = []
        name_start = []
        name_end = []

        logger.info(f"start_indices : {start_indices}")
        logger.info(f"end_indices : {end_indices}")

        if start_indices==[]:
            lat_start,long_start = [geocoding_helper_function(start_street)[0]],[geocoding_helper_function(start_street)[1]]
            geocode_df = meta_df.copy()
            geocode_df['distance'] = geocode_df.apply(lambda x: haversine_distance(lat_start[0],long_start[0],x['latitude'],x['longitude']), axis=1) 
            geocode_df = geocode_df.sort_values(by='distance')
            lat_start,long_start = [geocode_df.iloc[0]['latitude']],[geocode_df.iloc[0]['longitude']]
            name_start = start_anchor_df[(start_anchor_df['latitude']==lat_start[0]) & (start_anchor_df['longitude']==long_start[0])]['name'].tolist()
            logger.info(f"lat start and long start  : {lat_start[0]},{long_start[0]}")
            if end_indices == [] and end_street != "":
           
                lat_end_coord, long_end_coord = geocoding_helper_function(end_street)
                lat_end, long_end = [lat_end_coord], [long_end_coord]
                geocode_end_df = meta_df.copy()
                geocode_end_df['distance'] = geocode_end_df.apply(lambda x: haversine_distance(lat_end[0],long_end[0],x['latitude'],x['longitude']), axis=1) 
                geocode_end_df = geocode_end_df.sort_values(by='distance')
                lat_end,long_end = [geocode_end_df.iloc[0]['latitude']],[geocode_end_df.iloc[0]['longitude']]
                name_end = end_anchor_df[(end_anchor_df['latitude']==lat_end[0]) & (end_anchor_df['longitude']==long_end[0])]['name'].tolist()
                logger.info(f"lat end and long end  : {lat_end[0]},{long_end[0]}")
        
        
        else:
            # Validate and Get Coordinates
            lat_start = []
            long_start = []
            lat_end = []
            long_end = []
            name_start = []
            name_end = []

            if start_indices and not start_anchor_df.empty:
                s_idxs = [int(i) for i in start_indices if i < len(start_anchor_df)]
                if s_idxs:
                    lat_start = start_anchor_df.iloc[s_idxs]['latitude'].tolist()
                    long_start = start_anchor_df.iloc[s_idxs]['longitude'].tolist()
                    name_start = start_anchor_df.iloc[s_idxs]['name'].tolist()
            if end_indices and not end_anchor_df.empty:
                e_idxs = [int(i) for i in end_indices if i < len(end_anchor_df)]
                if e_idxs:
                    lat_end = end_anchor_df.iloc[e_idxs]['latitude'].tolist()
                    long_end = end_anchor_df.iloc[e_idxs]['longitude'].tolist()
                    name_end = end_anchor_df.iloc[e_idxs]['name'].tolist()

            if not lat_start and start_street:
                 return f"Error: No active sensors found on Hwy {hwy_num} for '{start_street}'."

            if not lat_end and end_street:
                 return f"Error: No active sensors found on Hwy {hwy_num} for '{end_street}'."

    except Exception as e:
        logger.error(f"Anchor lookup failed: {e}")
        traceback.print_exc()
        return "Database error during anchor resolution."
    

    max_dist = 8046.72   # 5 miles

    def spatial_filter(row):
        if start_street and end_street=="":
         
            d = haversine_distance(lat_start[0],long_start[0], row['latitude'], row['longitude'])
            return d,None,None,None
        elif start_street and end_street!="":
          
            stretch_length = haversine_distance(lat_start[0],long_start[0], lat_end[0],long_end[0])
            stretch_bearing = get_compass_direction(calculate_bearing(lat_start[0],long_start[0], lat_end[0],long_end[0]))
            
            d = haversine_distance(lat_start[0],long_start[0], row['latitude'], row['longitude'])
            b = get_compass_direction(calculate_bearing(lat_start[0],long_start[0], row['latitude'], row['longitude'])) 
            return d,b,stretch_length,stretch_bearing

    def final_filter(start_timestamp,end_timestamp,meta_df):
        
        tuple_series = meta_df.apply(spatial_filter, axis=1)
        temp_df = tuple_series.apply(pd.Series)
        temp_df.columns = ['distance', 'bearing_dir', 'stretch_length', 'stretch_bearing']

        d = temp_df['distance']
        b = temp_df['bearing_dir']
        # stretch_length/bearing are constant for the whole query, but we take the first row
        stretch_length = temp_df['stretch_length'].iloc[0]
        stretch_bearing = temp_df['stretch_bearing'].iloc[0]
        logger.info(f"d: {d} , b : {b} , stretch_length : {stretch_length} , stretch_bearing : {stretch_bearing}")

        # Branch 1: Single Point (Start Street only)
        # We rely on end_street capture from outer scope, or check stretch_length is None
        if start_street and not end_street:
            meta_df['distance'] = d
            # Assign bearing_dir to None explicitly for Single Point
            meta_df['bearing_dir'] = None
            meta_df = meta_df[meta_df['distance'] <= max_dist]
            logger.info(f"meta_df : {meta_df}")
    
            time_bucket_query = text("""
    SELECT 
        "station_number" AS id,
        TO_CHAR(CAST("timestamp" AS TIMESTAMP), 'HH24:MI:SS') AS time_bucket,
        ROUND(AVG("av_speed")::numeric, 2) AS avg_speed,
        COUNT(*) AS traffic_count
    FROM station_raw
    WHERE CAST("timestamp" AS TIMESTAMP) >= CAST(:start AS TIMESTAMP)
      AND CAST("timestamp" AS TIMESTAMP) <= CAST(:end AS TIMESTAMP)
    GROUP BY 1, 2
    ORDER BY 1, 2
""")        
            with get_engine().connect() as conn:
                station_raw = pd.read_sql(time_bucket_query, conn,params={"start": start_timestamp + " 00:00:00", "end": end_timestamp + " 23:59:59"})
            
        
            station_raw['id'] = station_raw['id'].astype(int)
            final_df = pd.merge(meta_df,station_raw,on='id',how='inner')
            logger.info(f"final_df : {final_df}")
            return final_df

        # Branch 2: Two Points (Start -> End)
        elif start_street and end_street:
            if stretch_length and stretch_length > 2 * max_dist:
                logger.info(f"stretch_length : {stretch_length} , max_dist : {max_dist}")
                logger.error("Error: Segment exceeds 10 miles.")
                return "Error: Segment exceeds 10 miles."
            else:
                meta_df['distance'],meta_df['bearing_dir'] = d,b
                meta_df.loc[meta_df['distance'] == 0, 'bearing_dir'] = stretch_bearing
                meta_df = meta_df[(meta_df['bearing_dir'] == stretch_bearing) & (meta_df['distance'] <= stretch_length)]
                time_bucket_query = text("""
    SELECT 
        "station_number" AS id,
        TO_CHAR(CAST("timestamp" AS TIMESTAMP), 'HH24:MI:SS') AS time_bucket,
        ROUND(AVG("av_speed")::numeric, 2) AS avg_speed,
        COUNT(*) AS traffic_count
    FROM station_raw
    WHERE CAST("timestamp" AS TIMESTAMP) >= CAST(:start AS TIMESTAMP)
      AND CAST("timestamp" AS TIMESTAMP) <= CAST(:end AS TIMESTAMP)
    GROUP BY 1, 2
    ORDER BY 1, 2
""")          
                with get_engine().connect() as conn:
                    station_raw = pd.read_sql(time_bucket_query, conn,params={"start": start_timestamp + " 00:00:00", "end": end_timestamp + " 23:59:59"})
                
                station_raw['id'] = station_raw['id'].astype(int)
                logger.info(f"{station_raw['time_bucket'].unique()}")
                final_df = pd.merge(meta_df,station_raw,on='id',how='inner')
                return final_df

    
    final_aggregated_df = final_filter(start_timestamp,end_timestamp,meta_df)
    
    if isinstance(final_aggregated_df, pd.DataFrame) and not final_aggregated_df.empty:
        # ---- usage from inspect_prod.py ----
        df = final_aggregated_df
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

        # Update final_aggregated_df so it's used for CSV/S3
        final_aggregated_df = df_ranked

        # Update local UI data for dev environment (Skip in Lambda/Read-only environments)
        try:
            out_json = Path(r"C:\Users\Raghu\Downloads\NextLegacyAI\traffic-congestion-ui\public\heatmap_data.json")
            # Only attempt write if we are on a local-like environment where this path might exist and be writable
            if out_json.parent.exists():
                out_json.write_text(json.dumps(records, indent=2))
                logger.info(f"Updated local heatmap_data.json at {out_json}")
        except OSError as e:
            if e.errno == 30:
                logger.info("Skipping local JSON update: Read-only file system (Lambda environment)")
            else:
                logger.warning(f"Could not update local heatmap_data.json: {e}")
        except Exception as e:
            logger.warning(f"Could not update local heatmap_data.json: {e}")


        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            temp_path = tmp.name
        final_aggregated_df.to_csv(temp_path, index=False)

        # Also create a JSON version for the frontend to fetch directly from S3
        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as tmp_json:
            json_temp_path = tmp_json.name
        with open(json_temp_path, 'w') as f:
            json.dump(records, f, indent=2)
        
        # Save a local copy for the Agent Router to pick up immediately
        try:
            router_pickup_path = os.path.join(tempfile.gettempdir(), f"heatmap_{session_id}.csv")
            final_aggregated_df.to_csv(router_pickup_path, index=False)
            logger.info(f"Saved local copy for router at: {router_pickup_path}")
        except Exception as e:
            logger.error(f"Failed to save local router copy: {e}")
        
        try:
            # Upload CSV
            s3_key_csv = f"traffic_data/final_aggregated_{session_id}.csv"
            s3_bucket.upload_file(temp_path, settings.S3_BUCKET_NAME, s3_key_csv)
            
            # Upload JSON (for frontend direct fetch)
            s3_key_json = f"traffic_data/heatmap_{session_id}.json"
            s3_bucket.upload_file(
                json_temp_path, 
                settings.S3_BUCKET_NAME, 
                s3_key_json,
                # ExtraArgs={'ContentType': 'application/json'} # Good practice for browsers
            )
            
            logger.info(f"Successfully uploaded CSV and JSON to S3 bucket: {settings.S3_BUCKET_NAME}")
        except Exception as e:
            logger.error(f"Failed to upload to S3: {e}")
        finally:
            # Clean up temp files
            for p in [temp_path, json_temp_path]:
                if os.path.exists(p):
                    os.remove(p)

            
        current_start_name = name_start[0] if name_start else start_street
        current_end_name = name_end[0] if name_end else end_street
            
        names = set(final_aggregated_df['name']) if 'name' in final_aggregated_df else set()

        start_missing = current_start_name not in names
        if start_missing and end_street == "":
            return (
                "Heatmap generated but no data found for start cross street name. "
                "Please select a different time period to generate for missing street names"
            )
            
        if end_street != "":
            end_missing = current_end_name not in names
            if start_missing and not end_missing:
                return (
                "Heatmap generated but no data found for start cross street name. "
                "Please select a different time period to generate for missing street names"
            )

            if not start_missing and end_missing:
                return (
                "Heatmap generated but no data found for end cross street name. "
                "Please select a different time period to generate for missing street names"
            )

        if start_missing and end_missing:
            return (
                "Heatmap generated but no data found for both start and end cross street names. "
                "Please select a different time period to generate for missing street names"
            )
            
        else:
            return "Heatmap table successfully generated"
    return final_aggregated_df