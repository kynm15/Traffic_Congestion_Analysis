from langchain_core.tools import tool
import pandas as pd
from src.models.tool_schema import GetCongestionHeatMapsSchema,GetCongestionHeatMapsResponseSchema,TrafficRecord 
from src.app.agent.logic import resolve_congestion_logic
from src.utils.logger import logger

from typing import Optional


@tool(args_schema=GetCongestionHeatMapsSchema)
async def get_congestion_heat_maps(
    user_query:str,
    hwy_num: int,
    start_timestamp: str = None,
    end_timestamp: str = None,
    start_cross_street_name: str = None,
    end_cross_street_name: Optional[str] = None
):
    """
    Fetches directional traffic congestion data for a specific highway segment and generates a 15-minute aggregated speed profile.

    Use this tool for three primary scenarios:
    1. 'Around' Queries: User asks for congestion near a single street. (Provide start_cross_street_name).
       Logic: Returns stations 2.5 miles upstream and downstream of that street.
    2. 'Between' Queries: User asks for congestion between two points. (Provide start_cross_street_name and end_cross_street_name).
       Logic: Identifies the compass bearing from start to end and returns all intermediate stations along that vector within a 5-mile limit.

    Args:
        user_query(str): The query asked by the user 
        hwy_num (int,Required): The freeway/highway number (e.g., 50, 99).
        start_timestamp (str,Required): Start date for the analysis range (YYYY-MM-DD)  . If not provided , prompt  the user to provide it.
        end_timestamp (str,Required): End date for the analysis range (YYYY-MM-DD) . If not provided , prompt  the user to provide it.
        start_cross_street_name (str,Required): Primary cross-street used as the spatial anchor.
        end_cross_street_name (str): Destination cross-street for defining a highway segment.

    Returns:
        Whatever is the output from the tool , just inform it to the user
        ]
    """
    logger.info(f"Received arguments : {user_query,hwy_num,start_timestamp,end_timestamp,start_cross_street_name,end_cross_street_name}")
    raw_data = await resolve_congestion_logic(
        user_query=user_query,
        hwy_num=hwy_num,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp,
        start_street=start_cross_street_name,
        end_street=end_cross_street_name
    )

    # processed_records = [TrafficRecord(**item) for item in raw_data]

    return raw_data
    
    
if __name__ == "__main__":
    import asyncio
    import pandas as pd

    response = asyncio.run(
        get_congestion_heat_maps.ainvoke({
            "user_query":"Show me the congestion heatmaps along HWY 99 near McConnell State Recreation Area",
            "hwy_num": 99,
            "start_timestamp": "2024-03-01",
            "end_timestamp": "2024-03-01",
            "start_cross_street_name": "McConnell State Recreation Area"
        })
    )
    # print(response.json())
    # Convert Pydantic objects → dicts → DataFrame
    df = pd.DataFrame([record.model_dump() for record in response.data])
    
    # Save as Excel
    df.to_csv("traffic_data.csv ", index=False)

    print("✅ traffic_data.csv saved successfully")

