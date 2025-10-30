import asyncio
import time
import random
import json
import redis.asyncio as redis
from models import Vehicle

redis_client = redis.Redis(host='redis', port=6379, db=0)

buses = {
    "bus_001": {"lat": 12.9715, "lon": 77.5945, "status": "healthy"},
    "bus_002": {"lat": 12.9725, "lon": 77.5955, "status": "healthy"},
    "bus_003": {"lat": 12.9735, "lon": 77.5965, "status": "will_go_stale"},
    "bus_004": {"lat": 12.9745, "lon": 77.5975, "status": "will_go_offroute"},
}

async def simulate_bus_updates():
    """Generates and publishes simulated bus data."""
    print("Starting bus simulator...")
    while True:
        for bus_id, data in buses.items():
            # Healthy bus: keeps moving along the route
            if data["status"] == "healthy":
                data["lat"] += random.uniform(-0.0001, 0.0001)
                data["lon"] += random.uniform(0.0001, 0.0002)
            
            # Off-route bus: veers away from the route
            elif data["status"] == "will_go_offroute":
                data["lat"] += random.uniform(0.0005, 0.001) # Moves away
                data["lon"] += random.uniform(0.0005, 0.001)

            # Stale bus: we just stop sending updates for it after a while
            elif data["status"] == "will_go_stale":
                if time.time() % 100 < 50: # Send updates for first 50 seconds of a cycle
                     data["lat"] += random.uniform(-0.0001, 0.0001)
                     data["lon"] += 0.0001
                else:
                    continue # Skip publishing to make it stale
            
            vehicle_data = Vehicle(
                vehicle_id=bus_id,
                route_id="R12",
                trip_id="T456",
                lat=data["lat"],
                lon=data["lon"],
                timestamp=int(time.time()),
                speed=random.uniform(1.0, 15.0) if data["status"] != "will_be_stationary" else 0.1
            )
            
            # This channel is read by the main FastAPI app's ingester logic
            await redis_client.publish("raw_vehicles:updates", vehicle_data.model_dump_json())
        
        await asyncio.sleep(5) # Publish updates every 5 seconds

if __name__ == "__main__":
    asyncio.run(simulate_bus_updates())