"""Synthetic count-scale rehearsal only; never opens real data."""
import collections,json, sqlite3,tempfile,time
from pathlib import Path
from rehearse import rehearsal,sha
from test_rehearse import SCHEMA

def main():
    with tempfile.TemporaryDirectory(prefix='hm-offering-scale-') as d:
        root=Path(d); src=root/'synthetic.snapshot.sqlite3';out=root/'synthetic.rehearsal.sqlite3'
        counts={'affordable-housing':10202,'rental-assistance':33,'emergency-shelter':28,'medical':1711,'jobs':4621}
        assert sum(counts.values())==16595
        with sqlite3.connect(src) as c:
            c.executescript(SCHEMA)
            idx=0
            for cat,n in counts.items():
                for i in range(n):
                    idx+=1;status='published' if idx<=514 else 'draft'
                    c.execute("INSERT INTO grants(id,title,status,category,address,state,lat,lng,source_name,source_url,source_record_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (idx,'Synthetic resource '+str(idx),status,cat,'synthetic '+str(idx),'IL',42,-88,'synthetic','https://fixture.example.test',str(idx)))
                    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,?)",(idx,'synthetic',str(idx),'{}',status=='draft'))
        original=sha(src);start=time.perf_counter();result=rehearsal(src,root,out);elapsed=time.perf_counter()-start
        with sqlite3.connect(out) as c:
            cat_counts=dict(c.execute('SELECT category,count(*) FROM grants GROUP BY category'))
            status_counts=dict(c.execute('SELECT status,count(*) FROM grants GROUP BY status'))
            costs=dict(c.execute('SELECT cost_model,count(*) FROM hm_offering GROUP BY cost_model'))
        assert cat_counts==counts and status_counts=={'published':514,'draft':16081} and costs=={'unknown':16595}
        assert sha(src)==original and result['reviewed_public_locations']==0
        print(json.dumps({'synthetic_only':True,'elapsed_seconds':round(elapsed,3),'legacy_categories_unchanged':cat_counts,'legacy_visibility_unchanged':status_counts,'costs_default':costs,'result':result},indent=2,sort_keys=True))
if __name__=='__main__':main()
