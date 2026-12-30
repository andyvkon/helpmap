"""Local microbenchmark, not live app/browser latency."""
import asyncio,json,os,statistics,time
from privacy_metrics_mvp_check import TestPrivacy,v,s
from unittest.mock import patch
N=4000
def measure(fn,n):
    rows=[]
    for i in range(n):
        start=time.perf_counter_ns();fn(i);rows.append((time.perf_counter_ns()-start)/1000)
    return {"n":n,"median_us":round(statistics.median(rows),2),"p95_us":round(sorted(rows)[int(n*.95)-1],2)}
async def bench_asgi(app):
    scope={"type":"http","path":"/api/v2/resources/nearby","method":"GET","client":("1.1.1.1",12345),"headers":[]}
    async def recv():return {"type":"http.request","body":b""}
    async def send(m):pass
    data=[]
    await app(scope,recv,send)
    for _ in range(N):
        t=time.perf_counter_ns();await app(scope,recv,send);data.append((time.perf_counter_ns()-t)/1000)
    return {"n":N,"median_us":round(statistics.median(data),2),"p95_us":round(sorted(data)[int(N*.95)-1],2)}
async def main():
    async def base(scope,recv,send):await send({"type":"http.response.start","status":200,"headers":[]})
    baseline=await bench_asgi(base)
    with patch.dict(os.environ,{"HELPMAP_PRIVACY_STAGE_ONLY":""}):
        disabled=await bench_asgi(s.SecurityControlMiddleware(base))
    enabled=await bench_asgi(s.SecurityControlMiddleware(base))
    b=v.Batch(counts=[{"event":"page_view","bucket":"map","count":1},{"event":"cost_filter","bucket":"free","count":1}])
    db_batch=measure(lambda i:v.ingest(b),150)
    db_pulse=measure(lambda i:v.pulse(v.Heartbeat(token=f"{i:032x}",active=True)),150)
    print(json.dumps({"environment":"local synthetic ASGI, temporary WAL DB; not Staging browser performance","baseline":baseline,"disabled":disabled,"enabled_cached":enabled,"sqlite_batch":db_batch,"sqlite_new_session":db_pulse},indent=2))
if __name__=="__main__":
    case=TestPrivacy();case.setUp()
    try:asyncio.run(main())
    finally:case.doCleanups()
