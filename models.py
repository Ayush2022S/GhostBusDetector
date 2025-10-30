from pydantic import BaseModel
from typing import Optional, List

class Vehicle(BaseModel):
    vehicle_id: str
    trip_id: Optional[str] = None
    route_id: Optional[str] = None
    lat: float
    lon: float
    timestamp: int
    speed: Optional[float] = None
    bearing: Optional[int] = None
    
class VehicleState(Vehicle):
    is_ghost: bool = False
    ghost_score: float = 0.0
    flags: List[str] = []