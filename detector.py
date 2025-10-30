# backend/app/detector.py

import time
from shapely.geometry import Point, LineString
from models import Vehicle, VehicleState
from storage import get_previous_vehicle_state

# --- Constants for Detection Logic ---
# These values should be tuned based on real-world data [cite: 270]
STALE_THRESHOLD_SECONDS = 90  # A bus is stale if no update for 90s [cite: 107]
OFF_ROUTE_THRESHOLD_METERS = 200 # Off-route if > 200m from its path [cite: 108, 194]
STATIONARY_THRESHOLD_SPEED_MPS = 0.5 # Considered stationary if speed < 0.5 m/s [cite: 109]
STATIONARY_THRESHOLD_SECONDS = 180 # And has been stationary for > 180s
STOP_BUFFER_METERS = 25 # Buffer around a designated stop [cite: 109]

# --- Ghost Scoring Weights --- [cite: 110]
WEIGHT_STALE = 0.4
WEIGHT_OFF_ROUTE = 0.35
WEIGHT_STATIONARY_NON_STOP = 0.25
GHOST_SCORE_THRESHOLD = 0.6 # A score of 0.6 or higher flags a bus as a ghost [cite: 111]

# --- Dummy GTFS Static Data ---

DUMMY_ROUTE_SHAPE = LineString([
    (77.5945, 12.9715), (77.5955, 12.9725), (77.5965, 12.9735),
    (77.5975, 12.9745), (77.5985, 12.9755), (77.5995, 12.9765)
])
DUMMY_STOPS = [Point(77.5950, 12.9720), Point(77.5980, 12.9750)]


async def analyze_vehicle(vehicle: Vehicle) -> VehicleState:
    """Analyzes a vehicle's data to detect anomalies and calculate a ghost score."""
    flags = []
    score = 0.0
    
    # 1. Stale Data Check [cite: 107]
    if time.time() - vehicle.timestamp > STALE_THRESHOLD_SECONDS:
        flags.append("stale")
        score += WEIGHT_STALE

    # 2. Off-Route Check [cite: 108]
    vehicle_point = Point(vehicle.lon, vehicle.lat)
    # Note: For accurate meter distance, project to a metric CRS like EPSG:3857 [cite: 193]
    distance_to_route = vehicle_point.distance(DUMMY_ROUTE_SHAPE) * 111320 # Approx meters per degree
    if distance_to_route > OFF_ROUTE_THRESHOLD_METERS:
        flags.append("off_route")
        score += WEIGHT_OFF_ROUTE

    # 3. Non-Moving at Non-Stop Check [cite: 109]
    is_at_stop = any(vehicle_point.distance(stop) * 111320 < STOP_BUFFER_METERS for stop in DUMMY_STOPS)
    
    if vehicle.speed is not None and vehicle.speed < STATIONARY_THRESHOLD_SPEED_MPS and not is_at_stop:
        # To check if it's been stationary for a while, we need historical data.
        # We can approximate by checking if a previous state was also stationary.
        prev_state = await get_previous_vehicle_state(vehicle.vehicle_id)
        if prev_state and "stationary_nonstop" in prev_state.flags:
            flags.append("stationary_nonstop")
            score += WEIGHT_STATIONARY_NON_STOP

    vehicle_state = VehicleState(
        **vehicle.model_dump(),
        is_ghost=(score >= GHOST_SCORE_THRESHOLD),
        ghost_score=round(score, 2),
        flags=flags
    )
    
    return vehicle_state