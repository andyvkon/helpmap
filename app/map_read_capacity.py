"""Bound the per-worker concurrent cost of map reads without limiting results."""
import asyncio
import os
from threading import Lock
from fastapi.responses import JSONResponse

# Exact GET map routes and the explicit read-only Favorites POST share a bounded queue;
# authentication, writes, feedback/imports, static assets and health stay out.
HEAVY_READS=frozenset((
    "/api/v2/resources/nearby","/api/v2/resources/viewport",
    "/api/v2/resources/viewport-counts","/api/v2/resources/state-coverage",
    "/api/v2/statistics","/api/v2/grants",
))
MAX_WAITERS=256
WAIT_SECONDS=30.0

def configured_capacity():
    value=os.environ.get("HELPMAP_MAP_READ_CONCURRENCY","4")
    if not value.isascii() or not value.isdigit() or not 1<=int(value)<=16:
        raise ValueError("HELPMAP_MAP_READ_CONCURRENCY must be an integer 1–16")
    return int(value)

class _LoopState:
    def __init__(self,capacity):
        self.slots=asyncio.Semaphore(capacity)
        self.waiting=0

class MapReadCapacity:
    def __init__(self,app,capacity=None,max_waiters=MAX_WAITERS,wait_seconds=WAIT_SECONDS):
        self.app=app
        self.capacity=configured_capacity() if capacity is None else capacity
        if type(self.capacity) is not int or not 1<=self.capacity<=16 or max_waiters<1 or wait_seconds<=0:
            raise ValueError("Invalid map read capacity")
        self.max_waiters=max_waiters;self.wait_seconds=wait_seconds
        self._loops={};self._lock=Lock()

    def _state(self):
        loop=asyncio.get_running_loop()
        with self._lock:
            for old in tuple(self._loops):
                if old.is_closed():del self._loops[old]
            if loop not in self._loops:self._loops[loop]=_LoopState(self.capacity)
            return self._loops[loop]

    @staticmethod
    async def _busy(scope,receive,send):
        response=JSONResponse({"detail":"Map is busy; please retry shortly."},status_code=429,
                              headers={"Retry-After":"2","Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
        return await response(scope,receive,send)

    async def __call__(self,scope,receive,send):
        path=scope.get("path","").rstrip("/")
        method=scope.get("method")
        is_read=(method=="GET" and path in HEAVY_READS) or (method=="POST" and path=="/api/v2/resources/favorites-map")
        if scope["type"]!="http" or not is_read:
            return await self.app(scope,receive,send)
        state=self._state()
        if state.waiting>=self.max_waiters:
            return await self._busy(scope,receive,send)
        acquired=False
        try:
            state.waiting+=1
            try:
                async with asyncio.timeout(self.wait_seconds):
                    await state.slots.acquire()
                    acquired=True
            except TimeoutError:
                return await self._busy(scope,receive,send)
            finally:
                state.waiting-=1
            return await self.app(scope,receive,send)
        finally:
            if acquired:state.slots.release()
