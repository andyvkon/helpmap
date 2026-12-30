"""Read-only classification of the exact service being offered, not eligibility/benefits.

There is no structured price in the current grants schema. Unknown stays unknown;
paid and possible co-pay are valid filter choices but have no evidence-backed
cohort yet. New pricing must come from an explicitly reviewed source policy.
"""
import re
from typing import Literal

ServiceCost = Literal["free", "paid", "copay"]
RETAIL = re.compile(r"\b(?:retailer|retail|grocery|supermarket|store|vendor|market|restaurant)\b", re.I | re.ASCII)
SNAP_OFFICE = re.compile(r"^Illinois DHS SNAP application office\b", re.I | re.ASCII)
HEAP = re.compile(r"\b(?:LIHEAP|HEAP|home energy assistance)\b", re.I | re.ASCII)
INTAKE = re.compile(r"\b(?:application|intake|eligibility|enrollment) (?:office|center|centre|site|clinic|agency)\b", re.I | re.ASCII)
IL_SNAP_URL = "https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=5"
MA_HEAP_URL = "https://www.mass.gov/info-details/learn-about-home-energy-assistance-heap"
SSA_URL = "https://www.ssa.gov/data/FO-RS-Address-Open-Close-Time-App-Devs.html"
JOBCORPS_URL = "https://www.jobcorps.gov/api/location-search?query_type=get_all"
NY_WIC_URL = "https://health.data.ny.gov/Health/Women-Infants-and-Children-WIC-Program-Site-Inform/g4i5-r6zx"
AUSTIN_WIC_URL = "https://www.austintexas.gov/health/wic-locations"
HEADSTART_URL = "https://www.arcgis.com/home/item.html?id=ce6b4b99b7644c54b52b70f15c8f9d11"
SSA_TITLE = re.compile(r"^Social Security field office[ \t]*[–-][ \t]*.+$", re.I | re.ASCII)
JOBCORPS_TITLE = re.compile(r"\bJob Corps\b", re.I | re.ASCII)
AUSTIN_WIC_TITLE = re.compile(r"\bWIC (?:Clinic|Center)\b", re.I | re.ASCII)
HEADSTART_TITLE = re.compile(r"\b(?:Early )?Head Start\b", re.I | re.ASCII)

# Exact eight independently operator-checked evidence-backed CA candidates; Simi Valley donation ambiguous.
CA_FREE_CLINIC_URL = 'https://publish.data.ca.gov/dataset/licensed-healthcare-facility-listing'
CA_FREE_CLINIC_SOURCE = 'California HCAI Licensed Healthcare Facility Listing'
CA_FREE_CLINIC_NAMES = {
    '306014245': 'Order of Malta Clinic of Northern California',
    '306190383': 'Hollywood Sunset Free Clinic',
    '306300230': 'Lestonnac Free Clinic – Orange Main Clinic',
    '306384025': 'San Francisco Free Clinic',
    '306384231': 'Clinic by the Bay',
    '306404079': 'SLO Noor Clinic',
    '306414089': 'Samaritan House Free Clinic – San Mateo',
    '306414104': 'Samaritan House Free Clinic – Redwood City',
}

# Operator-confirmed CMS certified assister office identities (2026-12-23).
CMS_ENROLLMENT_SOURCE = 'CMS HealthCare.gov Find Local Help'
CMS_ENROLLMENT_URL = 'https://data.healthcare.gov/dataset/3ddf85bc-f71b-4417-b271-410cbf9e0905'
CMS_ENROLLMENT_OFFICES = {
    'cms-flh-nav:983461': ('TX', 'Health insurance enrollment help – Civic Heart Community Services (Houston)'),
    'cms-flh-nav:1067556': ('TX', 'Health insurance enrollment help – Light & Salt Association (Houston)'),
    'cms-flh-nav:1904174': ('MI', 'Health insurance enrollment help – Arab Community Center for Economic and Social Services (ACCESS) (Dearborn)'),
    'cms-flh-cac:990274': ('MI', 'Health insurance enrollment help – District Health Department #10 (Manistee)'),
    'cms-flh-cac:990275': ('MI', 'Health insurance enrollment help – District Health Department #10 (Ludington)'),
    'cms-flh-cac:990276': ('MI', 'Health insurance enrollment help – District Health Department #10 (Hart)'),
    'cms-flh-cac:990278': ('MI', 'Health insurance enrollment help – District Health Department #10 (Big Rapids)'),
    'cms-flh-cac:990282': ('MI', 'Health insurance enrollment help – District Health Department #10 (Grayling)'),
    'cms-flh-cac:57551': ('MI', 'Health insurance enrollment help – Health Department of Northwest Michigan (Bellaire)'),
}


# Source-backed existing-only fee cohorts, reviewed 2026-12-23. Scoped policy, not mapped status.
ADDITIONAL_FREE_SERVICES = frozenset((
    ('education', 'Arturo Velasquez Institute Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/site/classes-and-locations/', 'arturo'),
    ('education', 'Bismarck Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-bismarck:education'),
    ('education', 'Dawson Technical Institute Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/site/classes-and-locations/', 'dawson'),
    ('education', 'Devils Lake Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-devils:education'),
    ('education', 'Dickinson Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-dickinson:education'),
    ('education', 'Grand Forks Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-grand-forks:education'),
    ('education', 'Harry S Truman College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/site/classes-and-locations/', 'truman'),
    ('education', 'Jamestown Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-jamestown:education'),
    ('education', 'Kennedy-King College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/kennedy/departments/admissions/', 'kennedy'),
    ('education', 'Malcolm X College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/malcolm-x/site/adult-education/', 'malcolm'),
    ('education', 'Malcolm X College West Campus Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/site/classes-and-locations/', 'malcolm-west'),
    ('education', 'Minot Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-minot:education'),
    ('education', 'Olive-Harvey College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/olive-harvey/site/adult-education/', 'olive'),
    ('education', 'Olive-Harvey South Chicago Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/site/classes-and-locations/', 'olive-south'),
    ('education', 'Richard J. Daley College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/daley/site/adult-education/', 'daley'),
    ('education', 'Valley City Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-valley:education'),
    ('education', 'Wahpeton Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-wahpeton:education'),
    ('education', 'Watford City Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-watford:education'),
    ('education', 'Wilbur Wright College Adult Education', 'IL', 'City Colleges of Chicago', 'https://www.ccc.edu/wright/site/Adult-Education/', 'wright'),
    ('education', 'Williston Adult Learning Center', 'ND', 'North Dakota Adult Learning Centers', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-williston:education'),
    ('jobs', 'Bismarck Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/bismarck', 'workforce-nd-bismarck:jobs'),
    ('jobs', 'Devils Lake Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/devils-lake', 'workforce-nd-devils-lake:jobs'),
    ('jobs', 'Dickinson Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/dickinson', 'workforce-nd-dickinson:jobs'),
    ('jobs', 'Fargo Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/fargo', 'workforce-nd-fargo:jobs'),
    ('jobs', 'Grand Forks Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/grand-forks', 'workforce-nd-grand-forks:jobs'),
    ('jobs', 'Jamestown Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/jamestown', 'workforce-nd-jamestown:jobs'),
    ('jobs', 'Minot Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/minot', 'workforce-nd-minot:jobs'),
    ('jobs', 'Wahpeton Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/wahpeton', 'workforce-nd-wahpeton:jobs'),
    ('jobs', 'Williston Workforce Center', 'ND', 'Job Service North Dakota', 'https://www.jobsnd.com/job-seeker/workforce-centers/williston', 'workforce-nd-williston:jobs'),
    ('legal', '603 Legal Aid', 'NH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NH-1'),
    ('legal', 'Acadiana Legal Service Corporation', 'LA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:LA-15'),
    ('legal', 'Alaska Legal Services Corporation', 'AK', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AK-1'),
    ('legal', 'American Samoa Legal Aid', 'AS', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AS-1'),
    ('legal', 'Appalachian Research and Defense Fund of Kentucky', 'KY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:KY-5'),
    ('legal', 'Atlanta Legal Aid Society, Inc.', 'GA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:GA-1'),
    ('legal', 'Bay Area Legal Aid', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-28'),
    ('legal', 'Bay Area Legal Services, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-16'),
    ('legal', 'Blue Ridge Legal Services, Inc.', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-19'),
    ('legal', 'California Indian Legal Services, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-1'),
    ('legal', 'California Rural Legal Assistance, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-31'),
    ('legal', 'Central California Legal Services', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-26'),
    ('legal', 'Central Jersey Legal Services, Inc.', 'NJ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NJ-17'),
    ('legal', 'Central Minnesota Legal Services, Inc.', 'MN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MN-6'),
    ('legal', 'Central Virginia Legal Aid Society, Inc.', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-18'),
    ('legal', 'Coast to Coast Legal Aid of South Florida, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-18'),
    ('legal', 'Colorado Legal Services', 'CO', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CO-6'),
    ('legal', 'Community Law Office, Inc.', 'PR', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PR-2'),
    ('legal', 'Community Legal Aid Services, Inc.', 'OH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OH-20'),
    ('legal', 'Community Legal Aid SoCal', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-19'),
    ('legal', 'Community Legal Aid, Inc.', 'MA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MA-10'),
    ('legal', 'Community Legal Services of Mid-Florida, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-15'),
    ('legal', 'Community Legal Services, Inc.', 'AZ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AZ-3'),
    ('legal', 'DNA-Peoples Legal Services, Inc.', 'AZ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AZ-2'),
    ('legal', 'DNA-Peoples Legal Services, Inc.', 'NM', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NM-1'),
    ('legal', 'Dakota Plains Legal Services, Inc.', 'SD', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:SD-4'),
    ('legal', 'East River Legal Services', 'SD', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:SD-2'),
    ('legal', 'Essex-Newark Legal Services Project, Inc.', 'NJ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NJ-8'),
    ('legal', 'Florida Rural Legal Services, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-17'),
    ('legal', 'Georgia Legal Services Program', 'GA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:GA-2'),
    ('legal', 'Greater Bakersfield Legal Assistance, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-2'),
    ('legal', 'Idaho Legal Aid Services, Inc.', 'ID', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:ID-1'),
    ('legal', 'Indiana Legal Services, Inc.', 'IN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:IN-5'),
    ('legal', 'Inland Counties Legal Services, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-12'),
    ('legal', 'Iowa Legal Aid', 'IA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:IA-3'),
    ('legal', 'Justice North', 'MN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MN-1'),
    ('legal', 'Justice North', 'MN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MN-4'),
    ('legal', 'Kansas Legal Services, Inc.', 'KS', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:KS-1'),
    ('legal', 'Kentucky Legal Aid', 'KY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:KY-9'),
    ('legal', 'Lakeshore Legal Aid', 'MI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MI-13'),
    ('legal', 'Land of Lincoln Legal Aid, Inc.', 'IL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:IL-3'),
    ('legal', 'Legal Action of Wisconsin, Inc.', 'WI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:WI-2'),
    ('legal', 'Legal Action of Wisconsin, Inc.', 'WI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:WI-5'),
    ('legal', 'Legal Aid Chicago', 'IL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:IL-6'),
    ('legal', 'Legal Aid Foundation of Los Angeles', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-29'),
    ('legal', 'Legal Aid Services of Oklahoma, Inc.', 'OK', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OK-3'),
    ('legal', 'Legal Aid Services of Oregon', 'OR', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OR-6'),
    ('legal', 'Legal Aid Society', 'KY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:KY-2'),
    ('legal', 'Legal Aid Society of Eastern Virginia', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-16'),
    ('legal', 'Legal Aid Society of Greater Cincinnati', 'OH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OH-18'),
    ('legal', 'Legal Aid Society of Hawaii', 'HI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:HI-1'),
    ('legal', 'Legal Aid Society of Mid-New York, Inc.', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-22'),
    ('legal', 'Legal Aid Society of Middle Tennessee and the Cumberlands', 'TN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TN-10'),
    ('legal', 'Legal Aid Society of Northeastern New York, Inc.', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-21'),
    ('legal', 'Legal Aid Society of San Diego, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-14'),
    ('legal', 'Legal Aid of Arkansas, Inc.', 'AR', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AR-8'),
    ('legal', 'Legal Aid of East Tennessee', 'TN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TN-9'),
    ('legal', 'Legal Aid of Nebraska', 'NE', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NE-4'),
    ('legal', 'Legal Aid of North Carolina, Inc.', 'NC', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NC-5'),
    ('legal', 'Legal Aid of NorthWest Texas', 'TX', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TX-14'),
    ('legal', 'Legal Aid of Southeast and Central Ohio', 'OH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OH-24'),
    ('legal', 'Legal Aid of Southeastern Pennsylvania', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-23'),
    ('legal', 'Legal Aid of West Virginia, Inc.', 'WV', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:WV-5'),
    ('legal', 'Legal Aid of Western Michigan', 'MI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MI-15'),
    ('legal', 'Legal Aid of Western Missouri', 'MO', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MO-3'),
    ('legal', 'Legal Aid of Western Ohio, Inc.', 'OH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OH-23'),
    ('legal', 'Legal Aid of Wyoming, Inc.', 'WY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:WY-4'),
    ('legal', 'Legal Aid of the Bluegrass', 'KY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:KY-10'),
    ('legal', 'Legal Assistance of Western New York, Inc.', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-23'),
    ('legal', 'Legal Services Alabama, Inc.', 'AL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AL-4'),
    ('legal', 'Legal Services Corporation of Delaware, Inc.', 'DE', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:DE-1'),
    ('legal', 'Legal Services NYC', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-9'),
    ('legal', 'Legal Services Vermont', 'VT', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VT-1'),
    ('legal', 'Legal Services of Eastern Michigan', 'MI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MI-14'),
    ('legal', 'Legal Services of Eastern Missouri, Inc.', 'MO', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MO-4'),
    ('legal', 'Legal Services of Greater Miami, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-5'),
    ('legal', 'Legal Services of Long Island', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-7'),
    ('legal', 'Legal Services of North Dakota', 'ND', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:ND-3'),
    ('legal', 'Legal Services of North Florida, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-13'),
    ('legal', 'Legal Services of Northern California, Inc.', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-27'),
    ('legal', 'Legal Services of Northern Michigan, Inc.', 'MI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MI-9'),
    ('legal', 'Legal Services of Northern Virginia, Inc.', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-20'),
    ('legal', 'Legal Services of Northwest Jersey, Inc.', 'NJ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NJ-15'),
    ('legal', 'Legal Services of Southern Missouri', 'MO', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MO-7'),
    ('legal', 'Legal Services of the Hudson Valley', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-20'),
    ('legal', 'Legal Services of the Virgin Islands, Inc.', 'VI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VI-1'),
    ('legal', 'Lone Star Legal Aid', 'TX', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TX-13'),
    ('legal', 'Maryland Legal Aid', 'MD', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MD-1'),
    ('legal', 'Michigan Advocacy Program', 'MI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MI-12'),
    ('legal', 'Micronesian Legal Services Corporation', 'MP', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MP-2'),
    ('legal', 'Mid-Missouri Legal Services Corporation', 'MO', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MO-5'),
    ('legal', 'MidPenn Legal Services, Inc.', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-25'),
    ('legal', 'Mississippi Center for Legal Services', 'MS', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MS-10'),
    ('legal', 'Montana Legal Services Association', 'MT', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MT-1'),
    ('legal', 'Neighborhood Legal Services Association', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-8'),
    ('legal', 'Neighborhood Legal Services Program of the District of Columbia', 'DC', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:DC-1'),
    ('legal', 'Neighborhood Legal Services of Los Angeles County', 'CA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CA-30'),
    ('legal', 'Neighborhood Legal Services, Inc.', 'NY', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NY-24'),
    ('legal', 'Nevada Legal Services, Inc.', 'NV', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NV-1'),
    ('legal', 'New Mexico Legal Aid', 'NM', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NM-5'),
    ('legal', 'North Mississippi Rural Legal Services, Inc.', 'MS', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MS-9'),
    ('legal', 'North Penn Legal Services, Inc.', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-24'),
    ('legal', 'Northeast Legal Aid, Inc.', 'MA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MA-4'),
    ('legal', 'Northeast New Jersey Legal Services Corporation', 'NJ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NJ-18'),
    ('legal', 'Northwest Justice Project', 'WA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:WA-1'),
    ('legal', 'Northwestern Legal Services', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-26'),
    ('legal', 'Philadelphia Legal Assistance Center', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-1'),
    ('legal', 'Pine Tree Legal Assistance, Inc.', 'ME', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:ME-1'),
    ('legal', 'Prairie State Legal Services, Inc.', 'IL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:IL-7'),
    ('legal', 'Puerto Rico Legal Services, Inc.', 'PR', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PR-1'),
    ('legal', 'Rhode Island Legal Services, Inc.', 'RI', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:RI-1'),
    ('legal', 'South Carolina Legal Services, Inc.', 'SC', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:SC-8'),
    ('legal', 'South Coastal Counties Legal Services', 'MA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MA-12'),
    ('legal', 'South Jersey Legal Services, Inc.', 'NJ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:NJ-20'),
    ('legal', 'Southeast Louisiana Legal Services Corporation', 'LA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:LA-13'),
    ('legal', 'Southern Arizona Legal Aid, Inc.', 'AZ', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:AZ-5'),
    ('legal', 'Southern Minnesota Regional Legal Services, Inc.', 'MN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MN-5'),
    ('legal', 'Southwest Virginia Legal Aid Society, Inc.', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-15'),
    ('legal', 'Statewide Legal Services of Connecticut, Inc.', 'CT', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:CT-1'),
    ('legal', 'Summit Legal Aid', 'PA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:PA-27'),
    ('legal', 'Texas RioGrande Legal Aid, Inc.', 'TX', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TX-15'),
    ('legal', 'The Legal Aid Society of Cleveland', 'OH', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:OH-21'),
    ('legal', 'Three Rivers Legal Services, Inc.', 'FL', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:FL-14'),
    ('legal', 'Utah Legal Services, Inc.', 'UT', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:UT-1'),
    ('legal', 'Virginia Legal Aid Society, Inc.', 'VA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:VA-17'),
    ('legal', 'Volunteer Lawyers Project of the Boston Bar Association', 'MA', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:MA-11'),
    ('legal', 'West Tennessee Legal Services, Inc.', 'TN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TN-4'),
    ('legal', 'West Tennessee Legal Services, Inc.', 'TN', 'Legal Services Corporation', 'https://www.lsc.gov/themes/lsc/scripts/find-legal-aid-leaflet/Programs.json', 'lsc:TN-7'),
    ('utility', 'Addison Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'addison'),
    ('utility', 'Downers Grove Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'downers-grove'),
    ('utility', 'DuPage County Community Services — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'dupage-county'),
    ('utility', 'Lisle Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'lisle'),
    ('utility', 'Loaves & Fishes — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'loaves-and-fishes'),
    ('utility', 'Milton Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'milton'),
    ('utility', 'Naperville Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'naperville'),
    ('utility', 'Palatine Township General Assistance — LIHEAP', 'IL', 'Palatine Township', 'https://palatinetownship-il.gov/services/general-assistance/', 'palatine'),
    ('utility', 'Wayne Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'wayne'),
    ('utility', 'Xilin Association — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'xilin'),
    ('utility', 'York Township — LIHEAP', 'IL', 'DuPage County Community Services — LIHEAP', 'https://www.dupagecounty.gov/liheap', 'york'),
    ('snap', 'CalFresh applications — Alameda County, Hayward', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-2833751c78011f1cdae0'),
    ('snap', 'CalFresh applications — Alameda County, Oakland', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-f99c9a8f3f8762ab5ae4'),
    ('snap', 'CalFresh applications — Calaveras County, San Andreas', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-b111831a84d9835b7fd6'),
    ('snap', 'CalFresh applications — Colusa County, Colusa', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-e85936d74e8d7b744214'),
    ('snap', 'CalFresh applications — Contra Costa County, Pleasant Hill', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-9c6f7340019dc537b3bd'),
    ('snap', 'CalFresh applications — Contra Costa County, Richmond', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-8511359c1a91a34538ef'),
    ('snap', 'CalFresh applications — Glenn County, Orland', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-0baca2626882b3c5fd00'),
    ('snap', 'CalFresh applications — Humboldt County, Eureka', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-cc5b5a66bbcd461a224a'),
    ('snap', 'CalFresh applications — Humboldt County, Garberville', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-63e373df2b5011b33ca9'),
    ('snap', 'CalFresh applications — Humboldt County, Hoopa', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-f4dcb4ac8cd5aa92135b'),
    ('snap', 'CalFresh applications — Inyo County, Bishop', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-7e72b7bcc4cfb279bfca'),
    ('snap', 'CalFresh applications — Kings County, Corcoran', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-e49529ff3b61c87ba7e9'),
    ('snap', 'CalFresh applications — Lake County, Lower Lake', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-59d0c69b73e51e4d9f96'),
    ('snap', 'CalFresh applications — Mendocino County, Ukiah', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-12f83be1c22f05dd5c3e'),
    ('snap', 'CalFresh applications — Mendocino County, Willits', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-1a59a1ff6fa4b42da683'),
    ('snap', 'CalFresh applications — Modoc County, Alturas', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-6c127beaa585246b00be'),
    ('snap', 'CalFresh applications — Mono County, Bridgeport', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-d2d796a4d50764c345c7'),
    ('snap', 'CalFresh applications — Mono County, Mammoth Lakes', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-b410c147e9be4949d524'),
    ('snap', 'CalFresh applications — Nevada County, Nevada City', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-f6ef18df35d8facf7a32'),
    ('snap', 'CalFresh applications — Placer County, Auburn', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-529eebe3b3fd44d675b4'),
    ('snap', 'CalFresh applications — Placer County, Carnelian Bay', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-e45ebcbf650f887bc2db'),
    ('snap', 'CalFresh applications — Placer County, Rocklin', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-50dcc5c2fcbd77addaf9'),
    ('snap', 'CalFresh applications — Plumas County, Quincy', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-1190e9aede6b4b0121d6'),
    ('snap', 'CalFresh applications — Sacramento County, Galt', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-78855dec1f2464f2e875'),
    ('snap', 'CalFresh applications — Sacramento County, North Highlands', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-5e859f1c2c5eaf7df5c9'),
    ('snap', 'CalFresh applications — Sacramento County, Sacramento', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-94b669e4d1868a1b9abe'),
    ('snap', 'CalFresh applications — Sacramento County, Sacramento', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-95d79dc55199a63617f9'),
    ('snap', 'CalFresh applications — Sacramento County, Sacramento', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-fe661bee4c33006b21fa'),
    ('snap', 'CalFresh applications — San Benito County, Hollister', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-d69533c672e89d823739'),
    ('snap', 'CalFresh applications — Santa Cruz County, Santa Cruz', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-0c29522c59f878baa10b'),
    ('snap', 'CalFresh applications — Santa Cruz County, Watsonville', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-d1d1005de38f6a9bf921'),
    ('snap', 'CalFresh applications — Siskiyou County, Yreka', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-dca9cba4629e571994dc'),
    ('snap', 'CalFresh applications — Tehama County, Red Bluff', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-f2eda533d7fdf511cd71'),
    ('snap', 'CalFresh applications — Tulare County, Dinuba', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-c93a170c2b19c9576075'),
    ('snap', 'CalFresh applications — Tulare County, Lindsay', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-65196f9bc1ba33d0a97c'),
    ('snap', 'CalFresh applications — Tulare County, Visalia', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-21867e77a7edb6fb6987'),
    ('snap', 'CalFresh applications — Yolo County, Winters', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-de32b6cd34d223443403'),
    ('snap', 'CalFresh applications — Yolo County, Woodland', 'CA', 'California CDSS County Offices', 'https://www.cdss.ca.gov/county-offices', 'CDSS-CAO-e12a970c5828a7ab4199'),
    ('snap', 'SNAP applications — Alle-Kiski District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:1ea2ef3f7390fefabb0a'),
    ('snap', 'SNAP applications — Armstrong County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:a9647b6d1188c7401291'),
    ('snap', 'SNAP applications — Beaver County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:e25fc7d5faf9d3474e39'),
    ('snap', 'SNAP applications — Bedford County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:550e9119add6b9ce018c'),
    ('snap', 'SNAP applications — Berks County Assistance Office Reading State Office Building', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:6b92d66ad0f2385cf31f'),
    ('snap', 'SNAP applications — Blair County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:276ab2e0f2b655b2d7ba'),
    ('snap', 'SNAP applications — Boulevard District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:3874ba0993d107c40703'),
    ('snap', 'SNAP applications — Bucks County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:a195a2536c48fa0a65df'),
    ('snap', 'SNAP applications — Butler County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:f457469fb9b6e7d2b541'),
    ('snap', 'SNAP applications — Carbon County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:1f03e78c7bdc464d1516'),
    ('snap', 'SNAP applications — Centre County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:87a992303c759a645ea9'),
    ('snap', 'SNAP applications — Chelten District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:3ef076d8434319bb376d'),
    ('snap', 'SNAP applications — Clarion County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:241fd2fe11631a62f468'),
    ('snap', 'SNAP applications — Clearfield County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:8fddf0789916f3a6e8b2'),
    ('snap', 'SNAP applications — Clinton County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:81031e9ccca1343bc11a'),
    ('snap', 'SNAP applications — Crawford County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:a103f738bdf7c4ecf3d9'),
    ('snap', 'SNAP applications — Crosby District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:0e4767518ea55fa95027'),
    ('snap', 'SNAP applications — Cumberland County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:312b195077fb52bac2e0'),
    ('snap', 'SNAP applications — Darby District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:fba2ccb43ac1e67c8063'),
    ('snap', 'SNAP applications — Dauphin County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:a8ea3c54cad03c6b1b4c'),
    ('snap', 'SNAP applications — Delancey District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:8b9605d3f71027ba8020'),
    ('snap', 'SNAP applications — Elk County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:3cd970cc5b6e234a266c'),
    ('snap', 'SNAP applications — Fayette County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:0261c6f5c0f5c4b9d3cf'),
    ('snap', 'SNAP applications — Franklin County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:2f202314135a7ac2084f'),
    ('snap', 'SNAP applications — Greater Pittsburgh East District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:72807dd55b9f5d74da6f'),
    ('snap', 'SNAP applications — Huntingdon County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:02bc191a2976c7e450d5'),
    ('snap', 'SNAP applications — Indiana County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:a4ec426fa9a9056ea4a2'),
    ('snap', 'SNAP applications — Juniata County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:f3f064b2c1c716140653'),
    ('snap', 'SNAP applications — Liberty District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:6314cde658ce6d2784fa'),
    ('snap', 'SNAP applications — McKean County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:0e3a5babc3fa219e691d'),
    ('snap', 'SNAP applications — Mercer County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:01b30fba8bd3d15d02d7'),
    ('snap', 'SNAP applications — Monroe County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:40fb563fcc1e32981eea'),
    ('snap', 'SNAP applications — Montgomery County Assistance Office Norristown District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:60c4960d063a258d7cf0'),
    ('snap', 'SNAP applications — Northumberland County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:843e6f3d24162f376005'),
    ('snap', 'SNAP applications — Perry County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:952caffadff3c93e6cc1'),
    ('snap', 'SNAP applications — Pike County Assistance Office Milford Professional Park Suite 101', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:535eb684d98124984fd6'),
    ('snap', 'SNAP applications — Schuylkill County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:d0fbd95b238fd470d3f8'),
    ('snap', 'SNAP applications — Snyder County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:f3e22e9f99705c77a797'),
    ('snap', 'SNAP applications — Somerset County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:adf2b4eb976b1fff4289'),
    ('snap', 'SNAP applications — Somerset District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:528cfa8646c45057eab4'),
    ('snap', 'SNAP applications — South District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:e5dc125eaf31bbfc19ed'),
    ('snap', 'SNAP applications — Sullivan County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:acb49d59c0a60b753704'),
    ('snap', 'SNAP applications — Unity District', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:8a238648acdbb4846640'),
    ('snap', 'SNAP applications — Venango County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:5432f5d54d1f5361a0d0'),
    ('snap', 'SNAP applications — Wayne County Assistance Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:1c6122d75662fcf8b78f'),
    ('snap', 'SNAP applications — Westmoreland County Assistance Office - Main Office', 'PA', 'PA Open Data DHS County Assistance Offices', 'https://data.pa.gov/Services-Near-You/County-Assistance-Office-Current-Statewide-Human-S/ytxr-yigf', 'ytxr-yigf:5d5aadb9a496990a48cf'),
    ('wic', 'Altura Plaza WIC Clinic (Colfax & Chambers)', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/altura-plaza-wic-clinic-colfax-chambers', 'CDPHE-WIC-301'),
    ('wic', 'Aurora South WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/aurora-south-wic-clinic', 'CDPHE-WIC-305'),
    ('wic', 'Cortez WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/cortez-wic-clinic', 'CDPHE-WIC-4201'),
    ('wic', 'Glenwood Springs WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/glenwood-springs-wic-clinic', 'CDPHE-WIC-2301'),
    ('wic', 'Lamar WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/lamar-wic-clinic', 'CDPHE-WIC-5001'),
    ('wic', 'Las Animas WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/las-animas-wic-clinic', 'CDPHE-WIC-601'),
    ('wic', 'Nucla WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/nucla-wic-clinic', 'CDPHE-WIC-4302'),
    ('wic', 'Pagosa Springs WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/pagosa-springs-wic-clinic', 'CDPHE-WIC-401'),
    ('wic', 'Rangely WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/rangely-wic-clinic', 'CDPHE-WIC-5202'),
    ('wic', 'Sterling WIC Clinic (Logan County)', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/sterling-wic-clinic-logan-county', 'CDPHE-WIC-3801'),
    ('wic', 'WIC clinic — Baytown WIC Center', 'TX', 'Harris County Public Health', 'https://publichealth.harriscountytx.gov/About/Divisions/Community-Health-Wellness-Division/Women-Infants-and-Children/WIC-Center-Locations-Hours', 'h-baytown'),
    ('wic', 'WIC clinic — Bear Creek WIC Center', 'TX', 'Harris County Public Health', 'https://publichealth.harriscountytx.gov/About/Divisions/Community-Health-Wellness-Division/Women-Infants-and-Children/WIC-Center-Locations-Hours', 'h-bear-creek'),
    ('wic', 'WIC clinic — CEDA - Chicago Heights', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1032'),
    ('wic', 'WIC clinic — CEDA - Diversey', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1088'),
    ('wic', 'WIC clinic — CEDA - Howard Street', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1082'),
    ('wic', 'WIC clinic — CEDA - Irving Park', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1090'),
    ('wic', 'WIC clinic — CEDA - Oak Lawn', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1039'),
    ('wic', 'WIC clinic — CEDA - Oak Park', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1028'),
    ('wic', 'WIC clinic — CEDA - Rolling Meadows', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1001'),
    ('wic', 'WIC clinic — CEDA - Summit', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1047'),
    ('wic', 'WIC clinic — Catholic Charities - Henderson', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-802'),
    ('wic', "WIC clinic — Children's at The Big Chair", 'DC', 'DC OCTO WIC Benefits (2022, CC BY 4.0)', 'https://catalog.data.gov/dataset/wic-benefits', 'DC-OCTO-WICPt_26'),
    ('wic', 'WIC clinic — Cook County Health - Robbins Health Center', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-2420'),
    ('wic', 'WIC clinic — DuPage County Health Department - Westmont', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1051'),
    ('wic', 'WIC clinic — Emerald Plaza WIC Center', 'TX', 'Harris County Public Health', 'https://publichealth.harriscountytx.gov/About/Divisions/Community-Health-Wellness-Division/Women-Infants-and-Children/WIC-Center-Locations-Hours', 'h-emerald-plaza'),
    ('wic', 'WIC clinic — Lyon County WIC - Fernley', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-424'),
    ('wic', 'WIC clinic — Nevada Health Centers WIC - Decatur', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-206'),
    ('wic', 'WIC clinic — Nevada Health Centers WIC - Gowan', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-208'),
    ('wic', 'WIC clinic — Nevada Health Centers WIC - Tropicana', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-205'),
    ('wic', 'WIC clinic — Northern Nevada Public Health WIC - Health District', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-302'),
    ('wic', 'WIC clinic — Southeast WIC Center', 'TX', 'Harris County Public Health', 'https://publichealth.harriscountytx.gov/About/Divisions/Community-Health-Wellness-Division/Women-Infants-and-Children/WIC-Center-Locations-Hours', 'h-southeast'),
    ('wic', 'WIC clinic — Southern Seven Health Department - Alexander County', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1208'),
    ('wic', 'WIC clinic — Southern Seven Health Department - Union County', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1211'),
    ('wic', 'WIC clinic — Southern Seven Health Department Massac County', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1213'),
    ('wic', 'WIC clinic — St. Rose - De Lima', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-722'),
    ('wic', 'WIC clinic — St. Rose - West', 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-721'),
    ('wic', "WIC clinic — Sunrise Children's Foundation - Meadows", 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-501'),
    ('wic', "WIC clinic — Sunrise Children's Foundation - Mesquite", 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-504'),
    ('wic', "WIC clinic — Sunrise Children's Foundation - Sahara", 'NV', 'Nevada DPBH WIC Clinic Locator', 'https://nevadawic.org/clinics/', 'NVDPBH-WIC-502'),
    ('wic', 'WIC clinic — TCA Health - 79th Street', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1067'),
    ('wic', 'WIC clinic — Unity East of the River Health Center', 'DC', 'DC OCTO WIC Benefits (2022, CC BY 4.0)', 'https://catalog.data.gov/dataset/wic-benefits', 'DC-OCTO-WICPt_22'),
    ('wic', 'WIC clinic — Unity at Anacostia Health Center', 'DC', 'DC OCTO WIC Benefits (2022, CC BY 4.0)', 'https://catalog.data.gov/dataset/wic-benefits', 'DC-OCTO-WICPt_27'),
    ('wic', 'WIC clinic — Will County Health Department', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1035'),
    ('wic', 'WIC clinic — Will County Health Department - Eastern Branch Office', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-2880'),
    ('wic', 'WIC clinic — Will County Health Department - Northern Branch Office', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-1036'),
    ('wic', 'WIC clinic — Winnebago County Health Department - Rockford', 'IL', 'Illinois DHS WIC Office Locator', 'https://www.dhs.state.il.us/page.aspx?module=12&OfficeType=11', 'IDHS-WIC-2411'),
    ('wic', 'Walsenburg WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/walsenburg-wic-clinic', 'CDPHE-WIC-2801'),
    ('wic', 'Westminster WIC Clinic', 'CO', 'Colorado CDPHE WIC Clinics', 'https://www.coloradowic.gov/find-wic-clinic/westminster-wic-clinic', 'CDPHE-WIC-101'),
    ('education', 'Adrian — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/adrian', 'mn-deed-abe-adrian'),
    ('education', 'Bismarck Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-bismarck:education'),
    ('education', 'Butterfield — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/butterfield', 'mn-deed-abe-butterfield'),
    ('education', 'City Colleges of Chicago-Harry S Truman College — Adult Education / ESL', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.ccc.edu/site/classes-and-locations/', 'nces-edge:144184'),
    ('education', 'City Colleges of Chicago-Kennedy-King College — Adult Education / ESL', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.ccc.edu/site/classes-and-locations/', 'nces-edge:144157'),
    ('education', 'City Colleges of Chicago-Malcolm X College — Adult Education / ESL', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.ccc.edu/site/classes-and-locations/', 'nces-edge:144166'),
    ('education', 'City Colleges of Chicago-Wilbur Wright College — Adult Education / ESL', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.ccc.edu/site/classes-and-locations/', 'nces-edge:144218'),
    ('education', 'Devils Lake Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-devils:education'),
    ('education', 'Dickinson Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-dickinson:education'),
    ('education', 'District Program Center — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/district-program-center', 'mn-deed-abe-district-program-center'),
    ('education', 'English Learning Center', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/english-learning-center', 'mn-deed-abe-english-learning-center'),
    ('education', 'Fairmont — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/fairmont', 'mn-deed-abe-fairmont'),
    ('education', 'Gaylord Adult Education — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/gaylord-adult-education', 'mn-deed-abe-gaylord-adult-education'),
    ('education', 'Grand Forks Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-grand-forks:education'),
    ('education', 'Hub@Harding', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/hubharding', 'mn-deed-abe-hubharding'),
    ('education', 'Hubbs Center', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/hubbs-center', 'mn-deed-abe-hubbs-center'),
    ('education', 'Jamestown Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-jamestown:education'),
    ('education', 'Lincoln Community Center — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/lincoln-community-center', 'mn-deed-abe-lincoln-community-center'),
    ('education', 'Lincoln Land Community College — Adult Education (Millennium Center)', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.llcc.edu/adult-education-literacy/english-language-learning', 'nces-edge:146685'),
    ('education', 'Litchfield ABE — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/litchfield-abe', 'mn-deed-abe-litchfield-abe'),
    ('education', 'MPLS Adult Education-South Campus Day Program', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/mpls-adult-education-south-campus-day-program', 'mn-deed-abe-mpls-adult-education-south-campus-day-program'),
    ('education', 'Madelia — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/madelia', 'mn-deed-abe-madelia'),
    ('education', 'Minot Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-minot:education'),
    ('education', 'Morton College — Adult English Learning', 'IL', 'NCES EDGE Postsecondary School Locations (public-domain factual records; current operator service crosscheck)', 'https://www.morton.edu/adult-education/', 'nces-edge:147411'),
    ('education', 'Mountain Lake — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/mountain-lake', 'mn-deed-abe-mountain-lake'),
    ('education', 'Neighborhood House - Montreal Ave — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/neighborhood-house-montreal-ave', 'mn-deed-abe-neighborhood-house-montreal-ave'),
    ('education', 'Open Door Minneapolis Campus', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/open-door-minneapolis-campus', 'mn-deed-abe-open-door-minneapolis-campus'),
    ('education', 'Rochester Adult Education — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/rochester-adult-education', 'mn-deed-abe-rochester-adult-education'),
    ('education', 'Rush City ABE at SCRED — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/rush-city-abe-scred', 'mn-deed-abe-rush-city-abe-scred'),
    ('education', 'Somali Success School — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/somali-success-school', 'mn-deed-abe-somali-success-school'),
    ('education', 'Tilden Community Center — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/tilden-community-center', 'mn-deed-abe-tilden-community-center'),
    ('education', 'WPL — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/wpl', 'mn-deed-abe-wpl'),
    ('education', 'Waseca ESL/ABE — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/waseca-eslabe', 'mn-deed-abe-waseca-eslabe'),
    ('education', 'Wheaton Adult Basic Education — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/wheaton-adult-basic-education', 'mn-deed-abe-wheaton-adult-basic-education'),
    ('education', 'White Bear Lake ESL — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/white-bear-lake-esl', 'mn-deed-abe-white-bear-lake-esl'),
    ('education', 'Williston Adult Learning Center — Adult basic education', 'ND', 'North Dakota DPI (2026 shareable public adult education directory; factual projection)', 'https://www.nd.gov/dpi/education-programs/adult-education-ged/adult-learning-centers-alc', 'nd-williston:education'),
    ('education', 'Windom — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/windom', 'mn-deed-abe-windom'),
    ('education', 'Winona Senior High School — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/winona-senior-high-school', 'mn-deed-abe-winona-senior-high-school'),
    ('education', 'YMCA — Adult ESL', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/adult-basic-education/ymca', 'mn-deed-abe-ymca'),
    ('jobs', 'CareerForce - Albert Lea', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-albert-lea', 'mn-deed-careerforce-albert-lea'),
    ('jobs', 'CareerForce - Alexandria', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-alexandria', 'mn-deed-careerforce-alexandria'),
    ('jobs', 'CareerForce - Austin', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-austin', 'mn-deed-careerforce-austin'),
    ('jobs', 'CareerForce - Bemidji', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-bemidji', 'mn-deed-careerforce-bemidji'),
    ('jobs', 'CareerForce - Bloomington', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-bloomington', 'mn-deed-careerforce-bloomington'),
    ('jobs', 'CareerForce - Brainerd', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-brainerd', 'mn-deed-careerforce-brainerd'),
    ('jobs', 'CareerForce - Brooklyn Center', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-brooklyn-center', 'mn-deed-careerforce-brooklyn-center'),
    ('jobs', 'CareerForce - Burnsville', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-burnsville', 'mn-deed-careerforce-burnsville'),
    ('jobs', 'CareerForce - Caledonia', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-caledonia', 'mn-deed-careerforce-caledonia'),
    ('jobs', 'CareerForce - Cambridge', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-cambridge', 'mn-deed-careerforce-cambridge'),
    ('jobs', 'CareerForce - Chaska', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-chaska', 'mn-deed-careerforce-chaska'),
    ('jobs', 'CareerForce - Cloquet', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-cloquet', 'mn-deed-careerforce-cloquet'),
    ('jobs', 'CareerForce - Crookston', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-crookston', 'mn-deed-careerforce-crookston'),
    ('jobs', 'CareerForce - Detroit Lakes', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-detroit-lakes', 'mn-deed-careerforce-detroit-lakes'),
    ('jobs', 'CareerForce - Duluth', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-duluth', 'mn-deed-careerforce-duluth'),
    ('jobs', 'CareerForce - Faribault', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-faribault', 'mn-deed-careerforce-faribault'),
    ('jobs', 'CareerForce - Fergus Falls', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-fergus-falls', 'mn-deed-careerforce-fergus-falls'),
    ('jobs', 'CareerForce - Forest Lake', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-forest-lake', 'mn-deed-careerforce-forest-lake'),
    ('jobs', 'CareerForce - Grand Rapids', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-grand-rapids', 'mn-deed-careerforce-grand-rapids'),
    ('jobs', 'CareerForce - Hibbing', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-hibbing', 'mn-deed-careerforce-hibbing'),
    ('jobs', 'CareerForce - Hutchinson', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-hutchinson', 'mn-deed-careerforce-hutchinson'),
    ('jobs', 'CareerForce - International Falls', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-international-falls', 'mn-deed-careerforce-international-falls'),
    ('jobs', 'CareerForce - Litchfield', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-litchfield', 'mn-deed-careerforce-litchfield'),
    ('jobs', 'CareerForce - Little Falls', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-little-falls', 'mn-deed-careerforce-little-falls'),
    ('jobs', 'CareerForce - Marshall', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-marshall', 'mn-deed-careerforce-marshall'),
    ('jobs', 'CareerForce - Minneapolis South', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-minneapolis-south', 'mn-deed-careerforce-minneapolis-south'),
    ('jobs', 'CareerForce - Montevideo', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-montevideo', 'mn-deed-careerforce-montevideo'),
    ('jobs', 'CareerForce - Monticello', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-monticello', 'mn-deed-careerforce-monticello'),
    ('jobs', 'CareerForce - Mora', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-mora', 'mn-deed-careerforce-mora'),
    ('jobs', 'CareerForce - Preston', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-preston', 'mn-deed-careerforce-preston'),
    ('jobs', 'CareerForce - Red Wing', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-red-wing', 'mn-deed-careerforce-red-wing'),
    ('jobs', 'CareerForce - Rochester', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-rochester', 'mn-deed-careerforce-rochester'),
    ('jobs', 'CareerForce - Roseau', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-roseau', 'mn-deed-careerforce-roseau'),
    ('jobs', 'CareerForce - St Cloud', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-st-cloud', 'mn-deed-careerforce-st-cloud'),
    ('jobs', 'CareerForce - Thief River Falls', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-thief-river-falls', 'mn-deed-careerforce-thief-river-falls'),
    ('jobs', 'CareerForce - Virginia', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-virginia', 'mn-deed-careerforce-virginia'),
    ('jobs', 'CareerForce - Wabasha', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-wabasha', 'mn-deed-careerforce-wabasha'),
    ('jobs', 'CareerForce - Wadena', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-wadena', 'mn-deed-careerforce-wadena'),
    ('jobs', 'CareerForce - Winona', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-winona', 'mn-deed-careerforce-winona'),
    ('jobs', 'CareerForce - Worthington', 'MN', 'Minnesota DEED CareerForce (CC BY 4.0; normalized and Census-geocoded factual fields)', 'https://careerforce.mn.gov/careerforce-location/careerforce-worthington', 'mn-deed-careerforce-worthington'),
    ('food', 'Care for Friends — Hot meals and food pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://careforfriends.org/', 'irs-eobmf:461086837'),
    ('food', 'Care for Real — Edgewater food pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://careforreal.org/get-help/', 'irs-eobmf:271962360'),
    ('food', 'Chatham-Avalon Ministries — Food pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.chicagosfoodbank.org/locations/chatham-avalon-ministries-inc/', 'irs-eobmf:161736856'),
    ('food', 'Irving Park Community Food Pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.irvingparkfoodpantry.org/services', 'irs-eobmf:363676275'),
    ('food', 'Legler Regional Library — Food pantry', 'IL', 'IMLS Public Libraries Survey FY2024 (unrestricted factual data; CPL service confirmation)', 'https://www.chipublib.org/about-legler-regional-library/food-pantry/', 'imls-pls24:IL0098045'),
    ('food', 'Maple Morgan Park Community Food Pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.chicagosfoodbank.org/locations/maple-morgan-park-community-food-pantry/', 'irs-eobmf:721586752'),
    ('food', 'Southeast Side of Chicago Food Pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.aldermanchico.org/local-pantries', 'irs-eobmf:833906501'),
    ('food', 'St Cyprian Ecumenical Food Pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.chicagosfoodbank.org/locations/st-cyprian-ecumenical-food-pantry/', 'irs-eobmf:364424199'),
    ('food', 'St. Martin De Porres — Food pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.stmartindeporres217.org/about-us', 'irs-eobmf:300422310'),
    ('food', 'The Friendship Center — Food pantry', 'IL', 'IRS EO BMF (public factual identity/address; operator-confirmed service)', 'https://www.friendshipcenterchicago.org/get-food', 'irs-eobmf:364219965'),
))
# All currently supported fee-policy categories; derive exact-cohort categories
# as a union so new reviewed tuples cannot silently become unreachable.
# Exact fee evidence for separately reviewed Dec29 candidate identities; not mapped or Verified status.
ADDITIONAL_FREE_SERVICES = ADDITIONAL_FREE_SERVICES | frozenset((
    ('financial', 'Alaska Women’s Business Center - free business coaching (contact first)', 'AK', 'U.S. SBA WBC roster; current program operator', 'https://businessimpactnw.org/alaska-womens-business-center/', 'sba-wbc:ak-anchorage'),
    ('financial', 'ACE Metro Atlanta Women’s Business Center - free one-on-one business coaching after training (contact first)', 'GA', 'U.S. SBA WBC roster; current program operator', 'https://aceloans.org/one-on-one-business-coaching/', 'sba-wbc:ga-norcross'),
    ('financial', 'Miles College Women’s Business Center - free business counseling (appointment first)', 'AL', 'U.S. SBA WBC roster; current program operator', 'https://www.miles.edu/miles-college-womens-business-center', 'sba-wbc:al-fairfield'),
    ('education', 'Clark County Library - free adult ESL (register and test first)', 'NV', 'IMLS FY2024 Public Libraries Survey (public domain); Las Vegas-Clark County Library District current Adult Learning Program', 'https://thelibrarydistrict.org/adult-learning/', 'imls-2024:NV0008-04:adult-esl'),
    ('education', 'Spring Valley Library - free adult ESL (register and test first)', 'NV', 'IMLS FY2024 Public Libraries Survey (public domain); Las Vegas-Clark County Library District current Adult Learning Program', 'https://thelibrarydistrict.org/adult-learning/', 'imls-2024:NV0008-18:adult-esl'),
    ('education', 'Sahara West Library - free adult ESL (register and test first)', 'NV', 'IMLS FY2024 Public Libraries Survey (public domain); Las Vegas-Clark County Library District current Adult Learning Program', 'https://thelibrarydistrict.org/adult-learning/', 'imls-2024:NV0008-15:adult-esl'),
    ('wic', 'Duncanville WIC Clinic - free WIC for eligible Texas families (appointment first)', 'TX', 'City of Dallas GIS CRM Hosted Layers WIC Clinic Locations (PDDL; current Texas WIC confirmation)', 'https://www.arcgis.com/home/item.html?id=37237afeb15c4232a656295a2359d567', 'dallas-crm-wic:14'),
    ('wic', 'Lake June Clinic WIC Clinic - free WIC for eligible Texas families (appointment first)', 'TX', 'City of Dallas GIS CRM Hosted Layers WIC Clinic Locations (PDDL; current Texas WIC confirmation)', 'https://www.arcgis.com/home/item.html?id=37237afeb15c4232a656295a2359d567', 'dallas-crm-wic:4'),
    ('food', 'Christian Center of Park City Heber Valley Food Pantry', 'UT', 'Utah Division of Emergency Management Food Pantries (unrestricted use; current operator confirmed)', 'https://www.arcgis.com/home/item.html?id=db7bdb32f77f4c3c97979c3cfbbe9ffc', 'ut-dem-foodpantries:41'),
    ('jobs', 'DC American Job Center - Southeast (free job-search assistance; appointment required)', 'DC', 'DC Department of Employment Services (CC BY 3.0) and OCTO MAR Address Points (CC BY 4.0; normalized)', 'https://does.dc.gov/service/american-job-center', 'dc-does-ajc:50565'),
    ('jobs', 'DC American Job Center - Headquarters (free job-search assistance; appointment required)', 'DC', 'DC Department of Employment Services (CC BY 3.0) and OCTO MAR Address Points (CC BY 4.0; normalized)', 'https://does.dc.gov/service/american-job-center', 'dc-does-ajc:305174'),
    ('jobs', 'DC American Job Center - Downtown (free job-search assistance; appointment required)', 'DC', 'DC Department of Employment Services (CC BY 3.0) and OCTO MAR Address Points (CC BY 4.0; normalized)', 'https://does.dc.gov/service/american-job-center', 'dc-does-ajc:308942'),
    ('education', 'East Bank Regional Library - YMCA free adult ESL (call first)', 'LA', 'IMLS FY2024 Public Libraries Survey (public domain); YMCA Educational Services and Jefferson Parish current program', 'https://www.ymcaneworleans.org/locations/ymca-educational-services-yes/ymca-educational-services-yes/', 'imls-2024:LA0057-002:adult-education'),
    ('education', 'Belle Terre Library - YMCA free adult literacy/GED prep (call first)', 'LA', 'IMLS FY2024 Public Libraries Survey (public domain); YMCA Educational Services and Jefferson Parish current program', 'https://www.ymcaneworleans.org/locations/ymca-educational-services-yes/ymca-educational-services-yes/', 'imls-2024:LA0057-003:adult-education'),
    ('education', 'Wagner Library - YMCA free adult literacy/GED prep (call first)', 'LA', 'IMLS FY2024 Public Libraries Survey (public domain); YMCA Educational Services and Jefferson Parish current program', 'https://www.ymcaneworleans.org/locations/ymca-educational-services-yes/ymca-educational-services-yes/', 'imls-2024:LA0057-018:adult-education'),
    ('jobs', 'Des Moines Central Library - Goodwill Career Connection Center (free employment support; call first)', 'IA', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Goodwill operator', 'https://www.dmgoodwill.org/career-connection-center/', 'imls-pls-fy24:IA0027-002-career-center'),
    ('education', 'Alpharetta Branch - free adult ESL (join year-round)', 'GA', 'IMLS FY2024 Public Libraries Survey (public domain); Fulton County Library official adult ESL calendar', 'https://fulcolibrary.bibliocommons.com/v2/events?series=6a70b3d8e9de653600202058', 'imls-2024:GA0022-014:adult-education'),
    ('education', 'Sandy Springs Branch - free adult ESL (check class dates)', 'GA', 'IMLS FY2024 Public Libraries Survey (public domain); Fulton County Library official adult ESL calendar', 'https://fulcolibrary.bibliocommons.com/v2/events?locations=SDY_SP', 'imls-2024:GA0022-029:adult-education'),
    ('education', 'Dublin Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16461847', 'imls-2024:OH0057-005:adult-education'),
    ('education', 'Gahanna Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/17296150', 'imls-2024:OH0057-007:adult-education'),
    ('education', 'Hilltop Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16741796', 'imls-2024:OH0057-010:adult-education'),
    ('education', 'Karl Road Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16219823', 'imls-2024:OH0057-011:adult-education'),
    ('education', 'Northern Lights Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16273029', 'imls-2024:OH0057-015:adult-education'),
    ('education', 'Northside Branch - Columbus Literacy Council free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16331313', 'imls-2024:OH0057-016:adult-education'),
    ('education', 'Whitehall Branch - Godman Guild free adult ESL (register first)', 'OH', 'IMLS FY2024 Public Libraries Survey (public domain); Columbus Metropolitan Library official ESOL calendar', 'https://events.columbuslibrary.org/event/16226683', 'imls-2024:OH0057-022:adult-education'),
    ('education', 'Central Library - free adult English tutoring (call for schedule)', 'WI', 'IMLS FY2024 Public Libraries Survey (public domain); Milwaukee Public Library current adult tutoring', 'https://www.mpl.org/services/tutoring/', 'imls-2024:WI0199-016:adult-education'),
    ('jobs', 'Nashville Public Library - Madison Jobs Lab (free job search help; appointment)', 'TN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Nashville Public Library operator', 'https://library.nashville.gov/events/jobs-lab', 'imls-pls-fy24:TN0135-015-jobs-lab'),
    ('jobs', 'Nashville Public Library - Looby Jobs Lab (free job search help; appointment)', 'TN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Nashville Public Library operator', 'https://library.nashville.gov/events/jobs-lab', 'imls-pls-fy24:TN0135-020-jobs-lab'),
    ('jobs', 'Nashville Public Library - Edmondson Pike Jobs Lab (free job search help; appointment)', 'TN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Nashville Public Library operator', 'https://library.nashville.gov/events/jobs-lab', 'imls-pls-fy24:TN0135-027-jobs-lab'),
    ('jobs', 'Adams County Workforce & Business Center - Westminster (free employment help for registered job seekers)', 'CO', 'Adams County Colorado Government - Community Resources (CC BY 4.0; normalized; operator-confirmed)', 'https://adamscountyco.gov/our-county/human-services/workforce-business-center/', 'adams-co-community-resources-jobs:9811'),
    ('education', 'Holgate Library - Goodwill free English classes (check schedule)', 'OR', 'IMLS FY2024 Public Libraries Survey (public domain); Multnomah County Library current English learning calendar', 'https://multcolib.org/hours-and-locations/holgate-library', 'imls-2024:OR0063-010:adult-education'),
    ('education', 'Midland Library - Goodwill free English classes (check schedule)', 'OR', 'IMLS FY2024 Public Libraries Survey (public domain); Multnomah County Library current English learning calendar', 'https://multcolib.org/hours-and-locations/midland-library', 'imls-2024:OR0063-012:adult-education'),
    ('education', 'Rockwood Library - Goodwill free English classes (check schedule)', 'OR', 'IMLS FY2024 Public Libraries Survey (public domain); Multnomah County Library current English learning calendar', 'https://multcolib.org/hours-and-locations/rockwood-library', 'imls-2024:OR0063-014:adult-education'),
    ('education', 'Fairview-Columbia Library - Goodwill free English classes (check schedule)', 'OR', 'IMLS FY2024 Public Libraries Survey (public domain); Multnomah County Library current English learning calendar', 'https://multcolib.org/hours-and-locations/fairview-columbia-library', 'imls-2024:OR0063-020:adult-education'),
    ('financial', 'San Francisco Main Library - free financial counseling (appointment)', 'CA', 'IMLS FY2024 Public Libraries Survey; San Francisco Economic Justice Center and SFPL', 'https://sfpl.org/locations/main-library/business-science-technology/personal-finance-investing-and-economics', 'imls-2024:CA0114-002:financial-counseling'),
    ('financial', 'Valdez-Perry Library - free financial coaching (appointment)', 'CO', 'IMLS FY2024 Public Libraries Survey; current public library financial counseling operator', 'https://www.denvergov.org/Government/Agencies-Departments-Offices/Agencies-Departments-Offices-Directory/Human-Rights-Community-Partnerships/Divisions/Aging-Financial-Wellbeing/Free-Financial-Coaching', 'imls-2024:CO0034-029:financial-counseling'),
    ('financial', 'Gonzales Branch Library - free financial coaching (appointment)', 'CO', 'IMLS FY2024 Public Libraries Survey; current public library financial counseling operator', 'https://www.denvergov.org/Government/Agencies-Departments-Offices/Agencies-Departments-Offices-Directory/Human-Rights-Community-Partnerships/Divisions/Aging-Financial-Wellbeing/Free-Financial-Coaching', 'imls-2024:CO0034-032:financial-counseling'),
    ('legal', 'Billings Public Library - MLSA monthly public benefits legal clinic (free; call first)', 'MT', 'IMLS Public Libraries Survey FY24 (public domain); Billings monthly MLSA clinic', 'https://billings.librarycalendar.com/event/public-benefits-clinic-mlsa-37728', 'imls-pls-fy24-library-legal:MT0006-002'),
    ('education', 'Baldwin Hills Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-007:adult-education'),
    ('education', 'Cahuenga Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-010:adult-education'),
    ('education', 'Echo Park Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-016:adult-education'),
    ('education', 'Exposition Park Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-019:adult-education'),
    ('education', 'Junipero Serra Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-028:adult-education'),
    ('education', 'Lincoln Heights Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-029:adult-education'),
    ('education', 'Panorama City Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-041:adult-education'),
    ('education', 'Pico Union Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-076:adult-education'),
    ('education', 'Pio Pico Koreatown Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-042:adult-education'),
    ('education', 'Platt Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-068:adult-education'),
    ('education', 'Robertson Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-044:adult-education'),
    ('education', 'Washington Irving Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-056:adult-education'),
    ('education', 'Watts Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-057:adult-education'),
    ('education', 'Wilmington Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/literacy/locations', 'imls-2024:CA0063-062:adult-education'),
    ('education', 'Cypress Park Branch - free adult literacy & English tutoring (call first)', 'CA', 'IMLS FY2024 Public Libraries Survey (public domain); Los Angeles Public Library Adult Literacy Services', 'https://www.lapl.org/events/adult-literacy-walk-tutoring-15', 'imls-2024:CA0063-014:adult-education'),
    ('jobs', 'Indianapolis Public Library - Martindale-Brightwood Career Center (free job search and resume help; check schedule)', 'IN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Indianapolis Public Library operator', 'https://www.indypl.org/services/careers', 'imls-pls-fy24:IN0210-003-career-center'),
    ('jobs', 'Indianapolis Public Library - Spades Park Career Center (free job search and resume help; check schedule)', 'IN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Indianapolis Public Library operator', 'https://www.indypl.org/services/careers', 'imls-pls-fy24:IN0210-019-career-center'),
    ('jobs', 'Indianapolis Public Library - Wayne Career Center (free job search and resume help; check schedule)', 'IN', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Indianapolis Public Library operator', 'https://www.indypl.org/services/careers', 'imls-pls-fy24:IN0210-022-career-center'),
    ('legal', 'Kokomo Howard County Public Library - weekly free legal intake clinic; call first', 'IN', 'IMLS Public Libraries Survey FY24 (public domain); Indiana Legal Help recurring clinic', 'https://indianalegalhelp.org/event/howard-county-legal-intake-clinic/', 'imls-pls-fy24-library-legal:IN0128-002'),
    ('legal', 'Central Indianapolis Library - monthly free tax dispute legal consultations; call first', 'IN', 'IMLS Public Libraries Survey FY24 (public domain); Indiana Legal Help recurring clinic', 'https://indianalegalhelp.org/event/free-legal-tax-consultations-indianapolis-in/?date=2027-01-18', 'imls-pls-fy24-library-legal:IN0210-034'),
    ('legal', 'Maring Hunt Library - monthly Indiana Legal Services Ask a Lawyer clinic; call first', 'IN', 'IMLS Public Libraries Survey FY24 (public domain); Indiana Legal Help recurring clinic', 'https://indianalegalhelp.org/event/delaware-county-ask-a-lawyer/', 'imls-pls-fy24-library-legal:IN0138-010'),
))

# Exact reviewed Dec29 fee evidence; only the identified service, not publication or eligibility.
ADDITIONAL_FREE_SERVICES = ADDITIONAL_FREE_SERVICES | frozenset((
    ('jobs', 'Columbus Metropolitan Library - Main Library - Ohio Means Jobs free career assistance (check schedule)', 'OH', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Columbus Metropolitan Library operator', 'https://events.columbuslibrary.org/event/17921855', 'imls-pls-fy24:OH0057-003-career-center'),
    ('jobs', 'Columbus Metropolitan Library - Linden Branch - Goodwill free career coaching (check schedule)', 'OH', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Columbus Metropolitan Library operator', 'https://events.columbuslibrary.org/event/18095064', 'imls-pls-fy24:OH0057-012-career-center'),
    ('jobs', 'Columbus Metropolitan Library - Barnett Branch - Goodwill free career coaching (check schedule)', 'OH', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Columbus Metropolitan Library operator', 'https://events.columbuslibrary.org/event/18110144', 'imls-pls-fy24:OH0057-013-career-center'),
    ('legal', 'Garden City Public Library - free monthly IVLP civil legal advice (appointment required)', 'ID', 'IMLS Public Libraries Survey FY24 (public domain); Idaho Volunteer Lawyers Program recurring legal clinic', 'https://ilf.idaho.gov/series/lawyer-in-the-library-garden-city/', 'imls-pls-fy24-library-legal:ID0033-002'),
    ('legal', 'Nampa Public Library - free monthly IVLP civil legal advice (appointment required)', 'ID', 'IMLS Public Libraries Survey FY24 (public domain); Idaho Volunteer Lawyers Program recurring legal clinic', 'https://ilf.idaho.gov/series/lawyer-in-the-library-nampa/', 'imls-pls-fy24-library-legal:ID0069-002'),
    ('legal', 'Payette Public Library - free monthly IVLP civil legal advice (appointment required)', 'ID', 'IMLS Public Libraries Survey FY24 (public domain); Idaho Volunteer Lawyers Program recurring legal clinic', 'https://ilf.idaho.gov/series/ivlp-lawyer-in-the-library-payette/', 'imls-pls-fy24-library-legal:ID0078-002'),
    ('jobs', 'Wichita Public Library - Advanced Learning Library (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-002-job-search-tech-help'),
    ('jobs', 'Wichita Public Library - Rockwell Branch (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-012-job-search-tech-help'),
    ('jobs', 'Wichita Public Library - Westlink Branch (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-013-job-search-tech-help'),
    ('jobs', 'Wichita Public Library - Angelou Northeast Branch (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-014-job-search-tech-help'),
    ('jobs', 'Wichita Public Library - Evergreen Branch (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-015-job-search-tech-help'),
    ('jobs', 'Wichita Public Library - Walters Branch (job search and application computer assistance; appointment and library card required)', 'KS', 'IMLS Public Libraries Survey FY2024 (federal public-use data; normalized) and Wichita Public Library operator', 'https://wichitalibrary.org/Services/Pages/book-a-librarian.aspx', 'imls-pls-fy24:KS0226-016-job-search-tech-help'),
    ('education', 'Chandler Downtown Library - free adult English conversation group (Talk Time; check schedule)', 'AZ', 'IMLS FY2024 Public Libraries Survey (public domain); Chandler Public Library', 'https://chandlerlibrary.org/english-learning-citizenship/', 'imls-2024:AZ0031-002:adult-education'),
    ('education', 'Fargo Adult Learning Center - adult basic education and English classes (call for enrollment)', 'ND', 'NCES EDGE Public School Locations 2025-26 (public domain); Fargo Public Schools', 'https://www.fargo.k12.nd.us/programs/adult-learning-center/overview', 'nd-fargo:education'),
    ('education', 'Laramie County Community College - adult basic education and English classes (Career & Technical Building)', 'WY', 'NCES IPEDS 2024 institutional directory (public domain); Laramie County Community College', 'https://lccc.wy.edu/academics/services/adultEducation/', 'wy-lccc-cheyenne:education'),
    ('financial', 'El Nido Family Centers - FamilySource financial coaching / benefit screening (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); El Nido Family Centers', 'https://www.elnidofamilycenters.org/pacoimafamilysourcecenter', 'la-fsc-2024:af8de911b222e00d2e6e'),
    ('financial', 'El Nido Family Center - FamilySource financial coaching / benefit screening (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); El Nido Family Center', 'https://www.elnidofamilycenters.org/swlafamilysourcecenter', 'la-fsc-2024:8a4f17b79abe2893c527'),
    ('financial', 'All Peoples Community Center - FamilySource financial coaching (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); All People’s Community Center', 'https://allpeoplescc.org/job-opportunities/', 'la-fsc-2024:38b0174438582557c6dd'),
    ('financial', 'New Economics for Women - FamilySource financial coaching / benefit screening (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); New Economics for Women', 'https://neweconomicsforwomen.org/book-an-appointment-individuals-families/', 'la-fsc-2024:493c15ff0d18d64b3370'),
    ('financial', 'Central City Neighborhood Partners - FamilySource financial coaching / benefit screening (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); Central City Neighborhood Partners', 'https://laccnp.org/our-programs/financial-opportunity-center/', 'la-fsc-2024:aaf163da85d5c56a3a56'),
    ('financial', 'Toberman Neighborhood Center - FamilySource financial literacy (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); Toberman Neighborhood Center', 'https://www.toberman.org/services-4', 'la-fsc-2024:71852989d3c03273b261'),
    ('financial', 'Central City Neighborhood Partners - FamilySource financial coaching / benefit screening (call first)', 'CA', 'City of Los Angeles FamilySource Centers (CC0); Central City Neighborhood Partners', 'https://laccnp.org/our-programs/financial-opportunity-center/', 'la-fsc-2024:083e320282f2492269fb'),
    ('education', 'San Diego County Library - Vista (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-034:adult-esl'),
    ('education', 'San Diego County Library - Potrero (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-025:adult-esl'),
    ('education', 'San Diego County Library - Ramona (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-027:adult-esl'),
    ('education', 'San Diego County Library - Imperial Beach (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-017:adult-esl'),
    ('education', 'San Diego County Library - San Marcos (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-029:adult-esl'),
    ('education', 'San Diego County Library - 4S Ranch (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-040:adult-esl'),
    ('education', 'San Diego County Library - Spring Valley (adult English classes; check enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; San Diego County Library', 'https://www.sdcl.org/esl/', 'imls-2024:CA0112-032:adult-esl'),
    ('education', 'Laubach adult ESL at Lemon Grove Library (contact program for enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; Laubach Literacy Council of San Diego County', 'https://laubachsandiegoesl.org/south-county', 'imls-2024:CA0112-022:adult-esl'),
    ('education', 'Laubach adult ESL at Valencia Park/Malcolm X Library (contact program for enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; Laubach Literacy Council of San Diego County', 'https://laubachsandiegoesl.org/central-county', 'imls-2024:CA0113-033:adult-esl'),
    ('education', 'Laubach adult ESL at Lincoln Acres Library (contact program for enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; Laubach Literacy Council of San Diego County', 'https://laubachsandiegoesl.org/central-county', 'imls-2024:CA0112-023:adult-esl'),
    ('education', 'Laubach adult ESL at Fallbrook Library (contact program for enrollment)', 'CA', 'City of San Diego Library Locations (ODC-PDDL); IMLS FY2024 PLS; Laubach Literacy Council of San Diego County', 'https://laubachsandiegoesl.org/north-county', 'imls-2024:CA0112-014:adult-esl'),
    ('jobs', 'Austin Public Library - Pleasant Hill (computer job-search help)', 'TX', 'City of Austin Open Data tc36-hn4j (public domain); Austin Public Library', 'https://library.austintexas.gov/events/computers-technology', 'austin-tc36-hn4j:203-computer-job-search-help'),
    ('utility', 'City of Cambridge DHSP - HEAP application/drop-off, call for appointment', 'MA', 'MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS; MA EOHLC', 'https://www.cambridgema.gov/iwantto/applyforheatinghelp', 'massgis-heap:3616442'),
    ('utility', 'Citizens for Citizens - HEAP application help, call first', 'MA', 'MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS; MA EOHLC', 'https://cfcinc.org/programs/fuel-assistance/', 'massgis-heap:3935119'),
    ('utility', 'People Acting in Community Endeavors - HEAP application/drop-off, call first', 'MA', 'MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS; MA EOHLC', 'https://paceinfo.org/programs/pace-heap/', 'massgis-heap:4068605'),
    ('utility', 'Self Help Inc - HEAP application intake, call first', 'MA', 'MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS; MA EOHLC', 'https://selfhelpinc.org/program-services/fuel-energy/home-energy-assistance/locations/', 'massgis-heap:3420127'),
    ('utility', 'South Middlesex Opportunity Council - HEAP reception and application help, call first', 'MA', 'MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS; MA EOHLC', 'https://smoc.org/service/home-energy-assistance/', 'massgis-heap:PARENT_4343410'),
))

# Separate seven exact service-fee identities reviewed Dec29; service scope only.
ADDITIONAL_FREE_SERVICES = ADDITIONAL_FREE_SERVICES | frozenset((
    ('utility', 'CAP-HC Bloomington - energy assistance application help (call first)', 'MN', 'Metropolitan Council public-domain Address Points; MN Department of Commerce EAP', 'https://caphennepin.org/energy-assistance/', 'mn-metc-eap:7d648b9a-e99c-47ab-8d8a-63c89a6e68df'),
    ('utility', 'CAP Scott County - energy assistance application help (call first)', 'MN', 'Metropolitan Council public-domain Address Points; MN Department of Commerce EAP', 'https://capagency.org/get-help/energy-assistance/', 'mn-metc-eap:11163fd9-7c04-4838-b72b-8665d2b498e9'),
    ('education', 'Nashville Public Library - Richland Park (free basic computer skills help by appointment)', 'TN', 'IMLS FY2024 Public Libraries Survey (public domain); Nashville Public Library', 'https://library.nashville.gov/services/book-librarian', 'imls-2024:TN0135-024:adult-digital-literacy'),
    ('education', 'Nashville Public Library - Hermitage (free basic computer skills help by appointment)', 'TN', 'IMLS FY2024 Public Libraries Survey (public domain); Nashville Public Library', 'https://library.nashville.gov/services/book-librarian', 'imls-2024:TN0135-029:adult-digital-literacy'),
    ('education', 'Nashville Public Library - Main Library (free basic computer skills help by appointment)', 'TN', 'IMLS FY2024 Public Libraries Survey (public domain); Nashville Public Library', 'https://library.nashville.gov/services/book-librarian', 'imls-2024:TN0135-003:adult-digital-literacy'),
    ('legal', 'MC Law Veterans Legal Clinic', 'MS', 'U.S. VA December 2026 Medical Legal Partnerships and VA-Affiliated Legal Clinics', 'https://department.va.gov/homeless/wp-content/uploads/sites/72/2026/12/MLP-LC-List-Dec2026-508c.pdf', 'va-mlp:ms-mclaw-151'),
    ('financial', 'Louisiana SBDC Xavier University - small business financing guidance (appointment required)', 'LA', 'SBA Local Assistance (public domain); City of New Orleans CC0 Site Address Points', 'https://louisianasbdc.org/location/new-orleans/', 'nola-sba:87005122'),
))

# 11 separately reviewed exact free service-only profiles from Dec29 signed Apply.
ADDITIONAL_FREE_SERVICES = ADDITIONAL_FREE_SERVICES | frozenset((
    ('jobs', 'Salt Lake County Library - Millcreek (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-003-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Riverton (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-008-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - South Jordan (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-011-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Ruth Vine Tyler (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-013-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Whitmore (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-016-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Draper (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-018-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Hunter (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-019-job-support-appointment'),
    ('jobs', 'Salt Lake County Library - Herriman (job-search help by appointment)', 'UT', 'IMLS Public Libraries Survey FY2024 (public-use data); Salt Lake County Library', 'https://www.slcolibrary.org/information/forms/librarian-by-appointment', 'imls-pls-fy24:UT0049-021-job-support-appointment'),
    ('education', 'Siouxland Libraries - Downtown (free adult English classes; check class schedule)', 'SD', 'IMLS FY2024 Public Libraries Survey (public domain); Siouxland Libraries', 'https://siouxlandlib.events.mylibrary.digital/event?id=369809', 'imls-2024:SD0141-016:adult-esl'),
    ('education', 'Siouxland Libraries - Caille (free adult English classes; check class schedule)', 'SD', 'IMLS FY2024 Public Libraries Survey (public domain); Siouxland Libraries', 'https://siouxlandlib.events.mylibrary.digital/event?id=426030', 'imls-2024:SD0141-013:adult-esl'),
    ('education', 'West Fargo Adult Learning Center (free adult English classes; spring classes from February 1)', 'ND', 'USDOT National Address Database (public domain); West Fargo Public Schools', 'https://www.west-fargo.k12.nd.us/teaching-learning/adult-learning', 'nad:aa04d1ef-090e-4bcf-aac7-6e186183a406:adult-esl'),
))

COST_POLICY_CATEGORIES = frozenset(("snap", "utility", "benefits", "jobs", "wic", "childcare",
                                   "free-clinics", "health-insurance-enrollment")) | frozenset(
    row[0] for row in ADDITIONAL_FREE_SERVICES)

# Every positive rule below requires an exact (category, URL) combination.
# Derive exact reviewed tuples automatically; explicitly list broad source
# rules so unknown URLs cannot consume title and source-identifier parsing.
COST_POLICY_CATEGORY_URLS = frozenset((
    ("snap", IL_SNAP_URL), ("utility", MA_HEAP_URL), ("benefits", SSA_URL),
    ("jobs", JOBCORPS_URL), ("wic", NY_WIC_URL), ("wic", AUSTIN_WIC_URL),
    ("childcare", HEADSTART_URL), ("free-clinics", CA_FREE_CLINIC_URL),
    ("health-insurance-enrollment", CMS_ENROLLMENT_URL),
)) | frozenset((row[0], row[4]) for row in ADDITIONAL_FREE_SERVICES)

def service_cost(category, title, state, source, url, source_id):
    """Match the map's exact provenance checks; no price/category inference."""
    # Evidence normalization is deliberately limited to ASCII edge whitespace.
    # Both clients and SQL read raw provenance fields before display formatting.
    clean = lambda value: str(value if value is not None else "").strip(" \t\r\n\f\v")
    cat = clean(category).lower()
    # Unreviewed category has no possible positive rule; skip provenance work.
    if cat not in COST_POLICY_CATEGORIES:
        return "unknown"
    url = clean(url)
    if (cat, url) not in COST_POLICY_CATEGORY_URLS:
        return "unknown"
    name = clean(title)
    source = clean(source)
    state = str(state or "").upper()
    if type(source_id) not in (str, int, float):
        return "unknown"
    if type(source_id) in (int,float):
        if not (-2**53+1 <= source_id <= 2**53-1) or source_id != int(source_id):
            return "unknown"
        source_id=int(source_id)
    sid = str(source_id)
    if not re.fullmatch(r"[!-~]{1,128}", sid):
        return "unknown"
    if not source or not name or RETAIL.search(name):
        return "unknown"
    if cat == "snap" and state == "IL" and source == "Illinois Department of Human Services" and url == IL_SNAP_URL and SNAP_OFFICE.search(name):
        return "free"
    if cat == "utility" and state == "MA" and url == MA_HEAP_URL and HEAP.search(name) and INTAKE.search(name):
        return "free"
    if cat == "benefits" and source == "Social Security Administration" and url == SSA_URL and SSA_TITLE.fullmatch(name) and not any(c in name for c in "\r\n\u2028\u2029") and re.fullmatch(r"[A-Z0-9]{3}", sid):
        return "free"
    if cat == "jobs" and source == "U.S. Department of Labor / Job Corps" and url == JOBCORPS_URL and JOBCORPS_TITLE.search(name) and re.fullmatch(r"[0-9]+", sid):
        return "free"
    if cat == "wic" and state == "NY" and source == "New York State Department of Health" and url == NY_WIC_URL and re.fullmatch(r"[0-9]{3}-[0-9]{2}", sid):
        return "free"
    if cat == "wic" and state == "TX" and source == "Austin Public Health" and url == AUSTIN_WIC_URL and AUSTIN_WIC_TITLE.search(name) and re.fullmatch(r"[a-z]+(?:-[a-z]+)*", sid):
        return "free"
    if cat == "childcare" and source == "HHS Administration for Children and Families / Office of Head Start" and url == HEADSTART_URL and HEADSTART_TITLE.search(name) and re.fullmatch(r"[0-9]+", sid):
        return "free"
    if cat == "free-clinics" and state == "CA" and source == CA_FREE_CLINIC_SOURCE and url == CA_FREE_CLINIC_URL and CA_FREE_CLINIC_NAMES.get(sid) == name:
        return "free"
    if cat == "health-insurance-enrollment" and source == CMS_ENROLLMENT_SOURCE and url == CMS_ENROLLMENT_URL and CMS_ENROLLMENT_OFFICES.get(sid) == (state, name):
        return "free"
    if (cat, name, state, source, url, sid) in ADDITIONAL_FREE_SERVICES:
        return "free"
    return "unknown"


SERVICE_COST_SQL = "hm_service_cost(category,title,state,source_name,source_url,source_record_id)"
COST_BUCKETS = ("free", "paid", "copay", "unknown")


def register_service_cost(conn):
    conn.create_function("hm_service_cost", 6, service_cost, deterministic=True)


def selected_service_costs(selected):
    if not isinstance(selected, (list, tuple)):
        return ()
    return tuple(x for x in COST_BUCKETS[:3] if x in selected)


def add_service_filter(conn, where, selected):
    """Filter the classified service price, not financial benefit or subsidy amount."""
    if not isinstance(selected, (list, tuple)) or not selected:
        return where
    accepted = selected_service_costs(selected)
    if not accepted:
        return where + " AND 0"
    # Only static whitelisted SQL literals. Future evidence-backed paid/co-pay
    # classifier cohorts automatically use the same predicate and count contract.
    register_service_cost(conn)
    return where + " AND " + SERVICE_COST_SQL + " IN (" + ",".join("'" + x + "'" for x in accepted) + ")"
