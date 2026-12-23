"""Synthetic ASGI concurrency contract: bound work, no user identity or row cap."""
import asyncio
import os
import unittest
from unittest.mock import patch
import httpx
from fastapi import FastAPI
from app.map_read_capacity import MapReadCapacity, configured_capacity

class MapReadCapacityTests(unittest.IsolatedAsyncioTestCase):
    async def test_four_slots_preserve_success_and_unrelated_paths(self):
        app=FastAPI();app.add_middleware(MapReadCapacity,capacity=4,max_waiters=20,wait_seconds=1)
        running=peak=0
        release=asyncio.Event();started=asyncio.Event()
        @app.get("/api/v2/resources/nearby")
        async def nearby():
            nonlocal running,peak
            running+=1;peak=max(peak,running)
            if running==4:started.set()
            try:await release.wait();return {"total":12345}
            finally:running-=1
        @app.post("/api/v2/staging/review-import/apply")
        async def fixture_other():return {"fixture":True}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://fixture") as c:
            tasks=[asyncio.create_task(c.get("/api/v2/resources/nearby")) for _ in range(12)]
            await asyncio.wait_for(started.wait(),1)
            self.assertEqual(running,4)
            other=await asyncio.wait_for(c.post("/api/v2/staging/review-import/apply"),.5)
            self.assertEqual(other.status_code,200)
            release.set();results=await asyncio.gather(*tasks)
            self.assertEqual([x.status_code for x in results],[200]*12)
            self.assertTrue(all(x.json()=={"total":12345} for x in results))
            self.assertEqual(peak,4)

    async def test_bounded_queue_timeout_and_cancellation_release(self):
        app=FastAPI();app.add_middleware(MapReadCapacity,capacity=1,max_waiters=1,wait_seconds=.12)
        active=asyncio.Event();release=asyncio.Event()
        @app.get("/api/v2/resources/state-coverage")
        async def coverage():
            active.set();await release.wait();return {"total":1}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://fixture") as c:
            first=asyncio.create_task(c.get("/api/v2/resources/state-coverage"));await active.wait()
            second=asyncio.create_task(c.get("/api/v2/resources/state-coverage"));await asyncio.sleep(.02)
            overflow=await c.get("/api/v2/resources/state-coverage")
            self.assertEqual(overflow.status_code,429);self.assertEqual(overflow.headers["retry-after"],"2")
            self.assertEqual(overflow.headers["cache-control"],"no-store")
            second.cancel()
            with self.assertRaises(asyncio.CancelledError):await second
            queued=await c.get("/api/v2/resources/state-coverage")
            self.assertEqual(queued.status_code,429)
            release.set();self.assertEqual((await first).status_code,200)
            self.assertEqual((await c.get("/api/v2/resources/state-coverage")).status_code,200)
    async def test_invalid_capacity_fails_closed(self):
        for value in ("0","17","broken","4.5"):
            with patch.dict(os.environ,{"HELPMAP_MAP_READ_CONCURRENCY":value}):
                with self.assertRaises(ValueError):configured_capacity()
        with patch.dict(os.environ,{"HELPMAP_MAP_READ_CONCURRENCY":"4"}):self.assertEqual(configured_capacity(),4)
