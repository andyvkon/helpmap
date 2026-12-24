"""Synthetic ASGI queue disconnects: no real traffic or database."""
import asyncio
import unittest
from app.map_read_capacity import MapReadCapacity

PATH="/api/v2/resources/nearby"
def scope(name,method="GET"):
    return {"type":"http","path":PATH if method=="GET" else "/api/v2/resources/favorites-map",
            "method":method,"client":None,"test_name":name}
def request(body=b"",more=False):
    return {"type":"http.request","body":body,"more_body":more}
def peer(*events):
    q=asyncio.Queue()
    for e in events:q.put_nowait(e)
    sent=[]
    async def send(msg):sent.append(msg)
    return q,sent,send

class DisconnectTests(unittest.IsolatedAsyncioTestCase):
    async def test_abandoned_get_waiters_release_without_running_application(self):
        running=[]; entered=asyncio.Event(); release=asyncio.Event()
        async def app(s,receive,send):
            running.append(s["test_name"])
            if s["test_name"]=="first":entered.set();await release.wait()
            await send({"type":"http.response.start","status":200,"headers":[]})
            await send({"type":"http.response.body","body":b"ok"})
        guard=MapReadCapacity(app,capacity=1,max_waiters=32,wait_seconds=2)
        q,first_sent,send=peer(request())
        first=asyncio.create_task(guard(scope("first"),q.get,send))
        await entered.wait()
        abandoned=[]
        for i in range(20):
            q,sent,send=peer(request())
            t=asyncio.create_task(guard(scope(f"abort-{i}"),q.get,send))
            abandoned.append((q,sent,t))
        for _ in range(20):await asyncio.sleep(0)
        self.assertEqual(guard._state().waiting,20)
        for q,_,_ in abandoned:q.put_nowait({"type":"http.disconnect"})
        await asyncio.wait_for(asyncio.gather(*(t for _,_,t in abandoned)),.7)
        self.assertEqual(guard._state().waiting,0)
        self.assertEqual(running,["first"])
        self.assertTrue(all(not sent for _,sent,_ in abandoned))
        q,sent,send=peer(request())
        live=asyncio.create_task(guard(scope("live"),q.get,send))
        await asyncio.sleep(0);release.set()
        await asyncio.wait_for(asyncio.gather(first,live),1)
        self.assertEqual(running,["first","live"])
        self.assertEqual(sent[0]["status"],200)
        self.assertFalse(guard._state().slots.locked())

    async def test_queued_get_body_replayed_and_favorites_post_unchanged(self):
        entered=asyncio.Event();release=asyncio.Event();received=[]
        async def app(s,receive,send):
            if s["test_name"]=="first":entered.set();await release.wait()
            else:received.append((s["test_name"],await receive(),await receive()))
            await send({"type":"http.response.start","status":200,"headers":[]})
        guard=MapReadCapacity(app,capacity=1,max_waiters=5,wait_seconds=1)
        q,sent,send=peer(request());first=asyncio.create_task(guard(scope("first"),q.get,send));await entered.wait()
        tasks=[]
        for name,method in (("get-body","GET"),("favorites","POST")):
            q,sent,send=peer(request(b"a",True),request(b"b"))
            tasks.append(asyncio.create_task(guard(scope(name,method),q.get,send)))
        for _ in range(8):await asyncio.sleep(0)
        release.set();await asyncio.wait_for(asyncio.gather(first,*tasks),1)
        self.assertEqual(received,[("get-body",request(b"a",True),request(b"b")),("favorites",request(b"a",True),request(b"b"))])
        self.assertEqual(guard._state().waiting,0)
        self.assertFalse(guard._state().slots.locked())

    async def test_disconnect_and_slot_release_race_and_task_cancel(self):
        for _ in range(20):
            entered=asyncio.Event();release=asyncio.Event();called=[]
            async def app(s,receive,send):
                called.append(s["test_name"])
                if s["test_name"]=="first":entered.set();await release.wait()
                await send({"type":"http.response.start","status":200,"headers":[]})
            guard=MapReadCapacity(app,capacity=1,max_waiters=5,wait_seconds=1)
            q,_,send=peer(request());first=asyncio.create_task(guard(scope("first"),q.get,send));await entered.wait()
            q,sent,send=peer(request());waiter=asyncio.create_task(guard(scope("race"),q.get,send))
            for __ in range(5):await asyncio.sleep(0)
            # Disconnect and release in the same event-loop turn. Cancel a
            # separate queued task to exercise ASGI server task cancellation.
            q2,_,send2=peer(request());cancelled=asyncio.create_task(guard(scope("cancelled"),q2.get,send2))
            await asyncio.sleep(0);cancelled.cancel()
            with self.assertRaises(asyncio.CancelledError):await cancelled
            q.put_nowait({"type":"http.disconnect"});release.set()
            await asyncio.wait_for(asyncio.gather(first,waiter),1)
            self.assertEqual(called,["first"])
            self.assertEqual(guard._state().waiting,0)
            self.assertFalse(guard._state().slots.locked())
