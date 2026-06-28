from langgraph.store.base import Op
from pydantic import BaseModel, Field,ConfigDict
from typing import Optional,List

from pydantic.v1.types import OptionalDate

class TrafficRecord(BaseModel):
    # Map the Uppercase DB keys to the Agent's expected names

    station_id: int = Field(..., alias="ID")
    fwy: int = Field(..., alias="Fwy")
    name: str = Field(..., alias="Name")
    direction: str = Field(..., alias="Dir")
    latitude: float = Field(..., alias="Latitude")
    longitude: float = Field(..., alias="Longitude")
    bearing_dir: Optional[str] = Field(None, description="Compass sector")
    distance: float = Field(..., description="Distance from start")
    
    # --- ENSURE THIS FIELD EXISTS ---
    time_bucket: str = Field(..., description="15-min interval HH:MM")
    avg_speed: float = Field(..., description="Average speed")
    traffic_count: int = Field(..., description="Number of days averaged for this slot")
    model_config = ConfigDict(populate_by_name=True)

class GetCongestionHeatMapsSchema(BaseModel):
    user_query:str = Field(...,description="The query asked by the user")
    hwy_num: int = Field(..., description="Highway number")
    start_cross_street_name:str = Field(None, description="Start cross street name")
    end_cross_street_name: Optional[str] = Field(None, description="End cross street name")
    start_timestamp: Optional[str] = Field(None, description="Start timestamp")
    end_timestamp: Optional[str] = Field(None, description="End timestamp")

class GetCongestionHeatMapsResponseSchema(BaseModel):
    data: List[TrafficRecord] = Field(..., description="List of traffic congestion records")