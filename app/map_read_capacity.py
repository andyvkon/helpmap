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

    @staticmethod
    async def _watch_queued_get(receive, buffered):
        """Observe an empty GET's disconnect while waiting, replaying consumed
        ASGI events if admitted. Never drain a body or watch concurrent with app.
        """
        message=await receive()
        buffered.append(message)
        if message["type"]=="http.disconnect":
            return
        if message["type"]!="http.request" or message.get("body") or message.get("more_body"):
            return
        # One empty request event is complete; the server now waits for disconnect.
        # Stop on any other event too, preserving it for the admitted application.
        buffered.append(await receive())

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
        acquire_task=watch_task=None
        buffered=[]
        timed_out=False
        try:
            state.waiting+=1
            try:
                async with asyncio.timeout(self.wait_seconds):
                    if state.slots.locked():
                        # Schedule all already-queued acquisitions alike; only
                        # GETs observe disconnects. POST Favorites body receive
                        # is untouched. Immediate requests retain direct acquire.
                        acquire_task=asyncio.create_task(state.slots.acquire())
                        if method=="GET":
                            watch_task=asyncio.create_task(self._watch_queued_get(receive,buffered))
                            done,_=await asyncio.wait((acquire_task,watch_task),
                                                     return_when=asyncio.FIRST_COMPLETED)
                            if watch_task in done:
                                watch_task.result()  # propagate actual transport failure
                        if not any(m["type"]=="http.disconnect" for m in buffered):
                            await acquire_task
                    else:
                        await state.slots.acquire()
                        acquired=True
            except TimeoutError:
                timed_out=True
            finally:
                state.waiting-=1
                # No observer may run alongside the admitted ASGI app. If the
                # semaphore and disconnect complete simultaneously, return its
                # slot in the outer finally even when we never run the app.
                tasks=tuple(t for t in (acquire_task,watch_task) if t is not None)
                for task in tasks:
                    if not task.done():task.cancel()
                if tasks:
                    await asyncio.gather(*tasks,return_exceptions=True)
            if any(m["type"]=="http.disconnect" for m in buffered):
                return  # client is gone; no work and no synthetic response
            if timed_out:
                return await self._busy(scope,receive,send)
            async def replay_receive():
                if buffered:return buffered.pop(0)
                return await receive()
            return await self.app(scope,replay_receive if watch_task is not None else receive,send)
        finally:
            if acquired or (acquire_task is not None and acquire_task.done()
                            and not acquire_task.cancelled() and acquire_task.exception() is None
                            and acquire_task.result()):
                state.slots.release()
