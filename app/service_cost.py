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
))

def service_cost(category, title, state, source, url, source_id):
    """Match the map's exact provenance checks; no price/category inference."""
    # Evidence normalization is deliberately limited to ASCII edge whitespace.
    # Both clients and SQL read raw provenance fields before display formatting.
    clean = lambda value: str(value if value is not None else "").strip(" \t\r\n\f\v")
    cat = clean(category).lower()
    name = clean(title)
    source = clean(source)
    url = clean(url)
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
