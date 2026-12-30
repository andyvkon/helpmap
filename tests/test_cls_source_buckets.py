"""Synthetic PerformanceObserver replay of the exact production QA observer."""
import json,subprocess,unittest
from staging_live_performance import OBSERVER
BOOT = """
const assert=require('node:assert/strict');
const vm=require('node:vm');
const callbacks={};
class PerformanceObserver{
 static supportedEntryTypes=['largest-contentful-paint','layout-shift'];
 constructor(fn){this.fn=fn}
 observe(opts){callbacks[opts.type]=this.fn}
}
const window={};const ctx={window,PerformanceObserver};
vm.runInNewContext(OBSERVER,ctx);
const source=category=>({node:{privateText:'DO_NOT_EXPORT',id:'SECRET_ID',closest(sel){return sel.includes(category)?this:null}},previousRect:{x:12345}});
const emit=(entries)=>callbacks['layout-shift']({getEntries:()=>entries});
emit([{startTime:100,value:.2,hadRecentInput:false,sources:[source('.categories'),source('.categories'),source('#resourceSidebar')]},
 {startTime:200,value:.1,hadRecentInput:false,sources:[{node:null}]},
 {startTime:300,value:1,hadRecentInput:true,sources:[source('#detailCard')]}]);
window.__hmPerf.startupEndMs=400;
emit([{startTime:350,value:.02,hadRecentInput:false,sources:[source('#drawerSearchActions')]},
 {startTime:500,value:.03,hadRecentInput:false,sources:[source('#detailCard'),source('#mapStatus')]},
 {startTime:1800,value:.4,hadRecentInput:false,sources:[]}]);
assert.ok(Math.abs(window.__hmPerf.cls-.4)<1e-9);
callbacks['largest-contentful-paint']({getEntries:()=>[{startTime:240}]});
assert.equal(window.__hmPerf.lcp,240);
const o=window.__hmPerf.cls_sources;
assert.equal(o.startup.CATEGORY.events,1);
assert.equal(o.startup.CATEGORY.max_value,.2);
assert.equal(o.startup.DRAWER.events,1);
assert.equal(o.startup.OTHER.events,1);
assert.equal(o.startup.SEARCH_ACTION.events,1);
assert.equal(o.startup.DETAIL.events,0);
assert.equal(o.later.DETAIL.events,1);
assert.equal(o.later.MAP_CONTROL.events,1);
assert.equal(o.later.OTHER.events,1);
assert.equal(o.later.OTHER.max_value,.4);
assert.deepEqual(Object.keys(o.startup).sort(),['CATEGORY','DETAIL','DRAWER','MAP_CONTROL','OTHER','SEARCH_ACTION'].sort());
assert.ok(!/DO_NOT_EXPORT|SECRET_ID|12345/.test(JSON.stringify(o)));
const no={};class Unsupported{static supportedEntryTypes=[]}
vm.runInNewContext(OBSERVER,{window:no,PerformanceObserver:Unsupported});
assert.equal(no.__hmPerf.cls,null);
console.log('PASS: exact observer; two phases, dedup, last-session max, input exclusion, delayed entry, unknown and unsupported, no raw fields');
"""
class SourceBuckets(unittest.TestCase):
 def test_exact_observer(self):
  r=subprocess.run(['node','-e','const OBSERVER='+json.dumps(OBSERVER)+';'+BOOT],capture_output=True,text=True,check=True)
  self.assertIn('PASS:',r.stdout)
if __name__=='__main__':unittest.main()
