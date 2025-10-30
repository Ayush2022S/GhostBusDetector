import redis.asyncio as redis
import json
from models import VehicleState

# Connect to the Redis service defined in docker-compose.yml
redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

async def store_vehicle_state(vehicle_state: VehicleState):
    """Stores the latest state of a vehicle in a Redis HASH."""
    key = f"vehicle:{vehicle_state.vehicle_id}"
    
    await redis_client.set(key, vehicle_state.model_dump_json(), ex=180) # TTL of 180 seconds

async def publish_vehicle_update(vehicle_state: VehicleState):
    """Publishes a vehicle update to the Redis pub/sub channel."""
    channel = "vehicles:updates"
    await redis_client.publish(channel, vehicle_state.model_dump_json())

async def get_previous_vehicle_state(vehicle_id: str) -> VehicleState | None:
    """Retrieves the previous state of a vehicle from Redis."""
    key = f"vehicle:{vehicle_id}"
    data = await redis_client.get(key)
    if data:
        return VehicleState(**json.loads(data))
    return None