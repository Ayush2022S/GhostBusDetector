import asyncio
import os
import time
import json
import aiohttp
import redis.asyncio as redis
from google.transit import gtfs_realtime_pb2
from models import Vehicle

# --- Configuration ---
API_KEY = os.getenv("API_KEY")
API_BASE_URL = os.getenv("API_BASE_URL")
POLL_INTERVAL_SECONDS = 15

redis_client = redis.Redis(host='redis', port=6379, db=0)

async def fetch_gtfs_realtime_feed():
    """Fetches the GTFS-Realtime data using the new endpoint method."""
    if not API_KEY or not API_BASE_URL:
        print("Error: API_KEY and API_BASE_URL must be set in .env file.")
        return None

    # Construct the URL and parameters based on the new documentation
    endpoint = f"{API_BASE_URL}/api/realtime/VehiclePositions.pb"
    params = {'key': API_KEY}

    async with aiohttp.ClientSession() as session:
        try:
            # The API key is now passed as a URL parameter, not a header
            async with session.get(endpoint, params=params) as response:
                response.raise_for_status()
                print(f"Successfully fetched data. Status: {response.status}")
                return await response.read()
        except aiohttp.ClientError as e:
            print(f"Error fetching GTFS-Realtime feed: {e}")
            return None

async def parse_and_publish(feed_bytes):
    """Parses the protobuf feed and publishes vehicle data to Redis."""
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(feed_bytes)
    
    vehicles_processed = 0
    for entity in feed.entity:
        if entity.HasField('vehicle'):
            v = entity.vehicle
            
            vehicle_data = Vehicle(
                vehicle_id=v.vehicle.id,
                trip_id=v.trip.trip_id,
                route_id=v.trip.route_id,
                lat=v.position.latitude,
                lon=v.position.longitude,
                timestamp=v.timestamp or int(time.time()),
                speed=getattr(v.position, 'speed', None),
                bearing=getattr(v.position, 'bearing', None),
            )
            
            await redis_client.publish("raw_vehicles:updates", vehicle_data.model_dump_json())
            vehicles_processed += 1
            
    print(f"Processed and published {vehicles_processed} vehicle updates.")

async def main_loop():
    """The main loop that periodically fetches, parses, and publishes data."""
    print("Starting real-time GTFS ingester...")
    while True:
        feed_data = await fetch_gtfs_realtime_feed()
        if feed_data:
            await parse_and_publish(feed_data)
        
        print(f"Waiting for {POLL_INTERVAL_SECONDS} seconds before next fetch.")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)

if __name__ == "__main__":
    if not os.getenv("API_KEY"):
        raise ValueError("API_KEY not found. Please set it in the .env file.")
    asyncio.run(main_loop())