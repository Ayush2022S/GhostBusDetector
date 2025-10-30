import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import List, Set

from storage import redis_client, store_vehicle_state, publish_vehicle_update
from detector import analyze_vehicle
from models import Vehicle

app = FastAPI()

# A set to keep track of active WebSocket connections [cite: 208]
active_connections: Set[WebSocket] = set()

async def connection_manager(websocket: WebSocket):
    """Handles accepting, tracking, and removing WebSocket connections."""
    await websocket.accept()
    active_connections.add(websocket)
    try:
        while True:
            # Keep the connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        active_connections.remove(websocket)

async def broadcast_vehicle_updates():
    """Listens to the final 'vehicles:updates' channel and sends data to all clients."""
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("vehicles:updates")
    async for message in pubsub.listen():
        if message and message["type"] == "message":
            # Forward the message to all connected clients
            for connection in active_connections:
                await connection.send_text(message["data"])

async def process_raw_vehicle_data():
    """Listens for raw data, processes it, and publishes the analyzed result."""
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("raw_vehicles:updates")
    print("Listening for raw vehicle data...")
    async for message in pubsub.listen():
        if message and message["type"] == "message":
            raw_data = json.loads(message["data"])
            vehicle = Vehicle(**raw_data)
            
            # Analyze the data to get the vehicle's state (including ghost status)
            vehicle_state = await analyze_vehicle(vehicle)
            
            # Store the latest analyzed state in Redis
            await store_vehicle_state(vehicle_state)
            
            # Publish the analyzed state for the WebSocket to broadcast
            await publish_vehicle_update(vehicle_state)


@app.on_event("startup")
async def startup_event():
    """On app startup, create background tasks for listeners."""
    asyncio.create_task(broadcast_vehicle_updates())
    asyncio.create_task(process_raw_vehicle_data())

@app.websocket("/ws/vehicles")
async def websocket_endpoint(websocket: WebSocket):
    """The main WebSocket endpoint for frontend clients to connect to."""
    await connection_manager(websocket)