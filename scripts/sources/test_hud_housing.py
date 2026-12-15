import csv,json,os,unittest
from pathlib import Path
from collect_hud_housing import choose_geocode,normalized_address

class HudTests(unittest.TestCase):
    def test_address_normalization(self):
        self.assertEqual(normalized_address('271 North Albany Avenue'),normalized_address('271 N. Albany Ave'))
    def test_reject_wrong_street_and_zip(self):
        candidate={'OBJECTID':1,'LVL2KX':'R','STD_ADDR':'271 N Albany Ave','ADDRESS_LINE1_TEXT':'271 N Albany Avenue',
                   'STD_ST':'IL','STD_ZIP5':'60612','coords':('41.886012','-87.703575')}
        self.assertIsNotNone(choose_geocode(('271 N. Albany Avenue','IL','60612'),[candidate]))
        self.assertIsNone(choose_geocode(('291 N. Albany Avenue','IL','60612'),[candidate]))
        self.assertIsNone(choose_geocode(('271 N. Albany Avenue','IL','60004'),[candidate]))
    def test_conflicting_coordinates_do_not_map(self):
        a={'OBJECTID':1,'LVL2KX':'R','STD_ADDR':'271 N Albany Ave','ADDRESS_LINE1_TEXT':'271 N Albany Avenue',
           'STD_ST':'IL','STD_ZIP5':'60612','coords':('41.886012','-87.703575')}
        b=dict(a,OBJECTID=2,coords=('42.0','-87.7'))
        self.assertIsNone(choose_geocode(('271 N. Albany Avenue','IL','60612'),[a,b]))
    @unittest.skipUnless(os.environ.get('HELPMAP_HUD_SNAPSHOT_DIR'), 'requires actual HUD snapshot; set HELPMAP_HUD_SNAPSHOT_DIR')
    def test_output_matches_manifest_and_status(self):
        d=Path(os.environ['HELPMAP_HUD_SNAPSHOT_DIR'])
        report=json.loads((d/'coverage_hud.json').read_text())
        with (d/'hud_assisted_rental.csv').open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),report['retained'])
        self.assertEqual(len({r['source_record_id'] for r in rows}),len(rows))
        self.assertEqual(sum(bool(r['lat']) for r in rows),report['points'])
        for r in rows:
            self.assertEqual(r['category'],'affordable-housing')
            self.assertEqual(r['detail_type'],'hud_assisted_rental')
            self.assertEqual(r['source_updated'],report['workbooks_snapshot'])
            self.assertEqual(r['record_status'],'review_required')
            self.assertIn('availability unknown',r['source_status'])
            self.assertEqual(bool(r['lat']),bool(r['lng']))
            self.assertEqual(bool(r['lat']),r['geo_precision']=='interpolated_rooftop')
            for k,v in r.items():
                if k not in ('lat','lng') and v.startswith(('=','+','-','@')):
                    self.fail(f'Excel-sensitive prefix in {k}, ID {r["source_record_id"]}')
if __name__=='__main__':unittest.main(verbosity=2)
