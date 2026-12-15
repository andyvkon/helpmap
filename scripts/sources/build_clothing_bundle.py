#!/usr/bin/env python3
import csv,json,re
from collections import Counter
from pathlib import Path
from parse_dress_for_success import FIELDS,STATES
root=Path(__file__).resolve().parent
regional=[
('AK','Anchorage','1420 Cordova St','99501','Helping Hands Clothing Closet at Central Lutheran Church','https://www.centluth.org/connect-serve','Community clothes and winter gear. Provider lists Tuesdays and selected Thursdays and Saturdays; confirm current hours before going.',''),
('AL','Mobile','126 Mobile St','36607','Dumas Wesley Community Center Clothing Closet','https://www.dumaswesley.org/clothingcloset/','Free items for program participants. Local community clothing assistance is by appointment only; call before visiting.','+12514790649'),
('DE','Wilmington','1624 Jessup St','19802','Northeast State Service Center Clothing Closet','https://dhss.delaware.gov/dss/locations/northeast-state-service-center/','Delaware DHSS lists walk-in clothing closet access and no referral requirement; photo ID is required. Check current hours.',''),
('ME','Waldoboro','124 Friendship Rd','04572','Medomak Exchange Free Clothing Closet','https://medomakexchange.org/free-clothing-closet/','Free clothing for adults and children, without income or residency restrictions. Follow signs at the Medomak House property; check current hours.',''),
('ND','Bismarck','2306 E Broadway Ave','58501','Heavens Helpers Closet (701)','https://www.heavenshelperscloset701.org/shopping-closet','Free walk-in shopping during posted hours, once per 60 days; bring ID for yourself and children you plan to shop for. Check holiday/school closures.','+17017511468'),
('NE','Omaha','3260 Davenport St','68131','MOMentum Free Clothing Closet at Yates Illuminates','https://www.momswithmomentum.org/clothingcloset','Free clothing across age groups and sizes. Check current hours and availability before visiting.',''),
('NH','Concord','224 Bog Rd','03303','Friends of Forgotten Children Clothing Closet','https://www.fofcnh.org/clothing-closet','Seasonal clothing, footwear and accessories for clients in need. Clothing shopping listed on Thursdays; check hours and eligibility.',''),
('NM','Albuquerque','4301 Bryn Mawr Dr NE','87107','Salvation Army Albuquerque Family Services Emergency Clothing','https://www.salvationarmyalbuquerque.org/family-services','Emergency clothing voucher for qualifying need. Bring a referral letter from a medical provider or caseworker; call to confirm instructions and availability.','+15058814292'),
('UT','Salt Lake City','1151 S Redwood Rd Ste 106','84104','Salt Lake City Mission Clothing Room','https://saltlakecitymission.org/services/program-services/food-pantry-clothing-room/','Clothing and other necessities. The provider requests calling or stopping by the main office for assistance; call to confirm access and current hours.','+18013556310'),
('VT','Brattleboro','193 Main St','05301','Carry Me Home Free Shop at Centre Congregational Church','https://www.carrymehome.org/','Free clothing and footwear for anyone in need. Public shop hours may change when staffing is limited, so call ahead.','+18023552256'),
]
OUT_FIELDS=FIELDS+('phone','secondary_source_url','geo_source_url','geo_quality')
second={
 'AL':'https://www.dumaswesley.org/directions/',
 'ND':'https://www.heavenshelperscloset701.org/contact',
 'UT':'https://jobs.utah.gov/refugee/resources/refugeeresourceguide.pdf',
}
def load_dfs():
 with (root/'helpmap_clothing_dfs_referrals.csv').open() as f:
  return list(csv.DictReader(f))
def local_rows():
 for state,city,address,zipc,name,url,note,phone in regional:
  assert re.fullmatch(r'[0-9]{5}',zipc)
  yield dict(source_id='clothing-local-'+state.lower(),source_name=name,name=name,category='clothing',category_label='Clothing assistance',service_area=city,country='US',state=state,
      address=address,city=city,zip=zipc,lat='',lon='',url=url,source_url=url,program_source_url=url,source_retrieved_at='2026-12-15',
      verification_status='provider_page_reviewed',location_type='public_client_address_needs_geocode',service_note=note,phone=phone,secondary_source_url=second.get(state,''))
def write(rows,name):
 with (root/name).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=OUT_FIELDS)
  w.writeheader()
  w.writerows(rows)
def create(local=None):
 dfs=load_dfs()
 loc=local if local is not None else list(local_rows())
 full=sorted(dfs+loc,key=lambda r:(r['state'],r['name']))
 by_state=Counter(r['state'] for r in full)
 assert len({r['source_id'] for r in full})==len(full)
 assert set(by_state)==set(STATES.values())
 write(loc,'helpmap_clothing_regional_provider_reviewed.csv')
 write(full,'helpmap_clothing_us_candidates.csv')
 (root/'helpmap_clothing_us_summary.json').write_text(json.dumps(dict(
  candidate_rows=len(full),states_with_at_least_one_candidate=len(set(by_state)-{'DC'}),district_of_columbia_candidates=by_state['DC'],
  directory_web_referrals=len(dfs),local_provider_pages_reviewed=len(loc),
  provider_reviewed_client_street_addresses=sum(bool(r['address']) for r in loc),map_points=sum(bool(r['lat'] and r['lon']) for r in loc),
  states_missing=[],coverage=dict(sorted(by_state.items())),note='At least one candidate per state, not comprehensive clothing assistance. Dress for Success referrals serve professional clothing needs, are not point locations, and need individual intake confirmation. Local records are based on provider pages; no calls made or public uploads.'),indent=2)+'\n')
if __name__=='__main__':
 create()
