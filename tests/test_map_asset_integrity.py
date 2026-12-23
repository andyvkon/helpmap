"""Prevent accidental loss of pinned SRI attributes or malformed CI digests."""
import base64
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXPECTED={
    "leaflet@1.9.4/dist/leaflet.css":"a7837102824184820dfa198d1ebcd109ff6d0ff9a2672a074b9a1b4d147d04c6",
    "leaflet@1.9.4/dist/leaflet.js":"db49d009c841f5ca34a888c96511ae936fd9f5533e90d8b2c4d57596f4e5641a",
    "leaflet.markercluster@1.5.3/dist/MarkerCluster.css":"614dea0a98ff3f4ead74f04918f6b1d1b9ba435c25b5fc23b21a394d1e3e4d87",
    "leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js":"1e4e1d22972a3926f48598e0caf14e3fe7049835d428a344fed4f9e3665b3508",
}

class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__();self.assets=[]
    def handle_starttag(self,tag,attrs):
        items=dict(attrs)
        url=items.get("src") if tag=="script" else items.get("href") if tag=="link" else None
        if url and url.startswith("https://unpkg.com/"):
            self.assets.append((url.removeprefix("https://unpkg.com/"),items))

class MapAssetIntegrityTest(unittest.TestCase):
    def test_exact_pinned_runtime_integrity_and_ci_match(self):
        parser=AssetParser();parser.feed((ROOT/"web/helpmap/index.html").read_text())
        self.assertEqual(len(parser.assets),len(EXPECTED))
        self.assertEqual(set(dict(parser.assets)),set(EXPECTED))
        ci=(ROOT/".github/workflows/helpmap-ci.yml").read_text()
        # Independently verify the asset download/checksum blocks in both
        # browser jobs. Counting duplicate hashes globally alone can hide a
        # missing WebKit pin if Chromium accidentally declares it twice.
        jobs_text=ci.split("\njobs:\n",1)[1]
        boundaries=list(re.finditer(r"^  ([\w-]+):[ \t]*$",jobs_text,re.M))
        jobs={m.group(1):jobs_text[m.end():boundaries[i+1].start() if i+1<len(boundaries) else len(jobs_text)]
              for i,m in enumerate(boundaries)}
        browser_jobs=("browser","webkit")
        checks={}
        for job in browser_jobs:
            self.assertIn(job,jobs)
            blocks=re.findall(r"^[ \t]*sha256sum --check <<'HASHES'[ \t]*\n(.*?)^[ \t]*HASHES[ \t]*$",jobs[job],re.M|re.S)
            self.assertEqual(len(blocks),1,f"{job} must independently check its pinned assets")
            checks[job]=blocks[0]
        for url,attrs in parser.assets:
            with self.subTest(url=url):
                digest=EXPECTED[url]
                self.assertEqual(attrs.get("integrity"),"sha256-"+base64.b64encode(bytes.fromhex(digest)).decode())
                self.assertEqual(attrs.get("crossorigin"),"anonymous")
                name=url.rsplit("/",1)[-1]
                lines=re.findall(r"^\s*([0-9a-f]+)  "+re.escape(name)+r"$",ci,re.M)
                self.assertEqual(lines,[digest,digest])
                for job in browser_jobs:
                    with self.subTest(job=job):
                        pins=re.findall(r"^\s*([0-9a-f]+)  "+re.escape(name)+r"$",checks[job],re.M)
                        self.assertEqual(pins,[digest])
                        source=r"^[ \t]*curl\b[^\n]* -o "+re.escape(name)+r" https://unpkg\.com/"+re.escape(url)+r"[ \t]*$"
                        self.assertEqual(len(re.findall(source,jobs[job],re.M)),1,f"{job} source pin differs")
