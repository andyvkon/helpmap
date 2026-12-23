"""Isolated test of Uvicorn's documented no-access-log setting, not server config."""
import os
import socket
import subprocess
import sys
import time
import unittest
from urllib.request import urlopen

APP = """
import uvicorn
async def app(scope, receive, send):
    if scope['type'] == 'http':
        await send({'type':'http.response.start','status':200,'headers':[]})
        await send({'type':'http.response.body','body':b'OK'})
uvicorn.run(app,host='127.0.0.1',port=PORT,access_log=ACCESS,log_level='info',lifespan='off')
"""

class AccessLogPrivacyTest(unittest.TestCase):
    def run_fixture(self, access):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        code=f"PORT={port}\nACCESS={access!r}\n"+APP
        proc=subprocess.Popen([sys.executable,"-c",code],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for _ in range(80):
                try:
                    # These coordinates are synthetic and not a real user's location.
                    with urlopen(f"http://127.0.0.1:{port}/api/v2/resources/nearby?lat=12.345678&lng=-98.765432&redaction_fixture=synthetic",timeout=0.5) as r:
                        self.assertEqual(r.status,200)
                    break
                except OSError:time.sleep(.05)
            else:self.fail("Local test web server unavailable")
        finally:
            proc.terminate();output,_=proc.communicate(timeout=10)
        return output

    def test_no_access_logs_remove_full_query(self):
        on=self.run_fixture(True)
        off=self.run_fixture(False)
        self.assertIn("redaction_fixture=synthetic",on,"positive control must show full query")
        for marker in ("12.345678","98.765432","redaction_fixture","/api/v2/resources/nearby"):
            self.assertNotIn(marker,off)
        self.assertIn("Uvicorn running",off)
