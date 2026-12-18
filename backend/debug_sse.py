import asyncio
from app.database import SessionLocal
from app.models import BatchJob, BatchStatus

async def debug_sse():
    async for event in _batch_event_generator(1):
        print("EVENT:", event)
        break

# Run the debug
asyncio.run(debug_sse())