/* Pure UI contract and performance regression: synthetic rows only. */
'use strict';
const assert=require('node:assert/strict'),path=require('node:path');
const M=require(process.argv[2]||path.resolve(__dirname,'../web/card-audit.js'));
function row(i){
 if(i%10===0)return[null,"legal","WITHHELD","draft",...Array(6).fill("Protected"),...Array(6).fill("PROTECTED_OR_SENSITIVE")];
 return[i,i%2?"jobs":"legal",i%2?"IL":"IN",i===1?"published":"draft",
   i%3===0?"Fail":"Available","Available","Available","Available","Available","Unknown",
   i%3===0?"PUBLIC_FAVORITE_POLICY_MISMATCH":"FAVORITE_POLICY_ALLOWED",i===1?"PUBLIC_DETAIL_POLICY":"OFFICIAL_PROVIDER_POLICY","EXACT_PUBLIC_POLICY","EXACT_PUBLIC_POLICY","EXACT_PUBLIC_POLICY","NO_CONFIRMED_HOURS"];
}
function wrapped(rows){return{schema_version:1,revision:"a".repeat(40),sampled_utc:"2026-12-30T04:00:00+00:00",quick_check:"ok",mapped:rows.length,columns:M.columns,features:M.features,counts:Object.fromEntries(M.features.map((f,i)=>[f,Object.fromEntries(M.outcomes.map(o=>[o,rows.reduce((n,r)=>n+(r[4+i]===o),0)]))])),rows};}
const rows=Array.from({length:60},(_,i)=>row(i+1));
const snapshot=M.validateSnapshot(wrapped(rows));assert.equal(snapshot.mapped,60);
const selected=rows.filter(r=>M.matches(r,{category:"legal",feature:"favorite",outcome:"Fail",reason:"PUBLIC_FAVORITE_POLICY_MISMATCH"}));
assert.equal(selected.length,8);
assert.equal(rows.filter(r=>M.matches(r,{outcome:"Fail",reason:"NO_CONFIRMED_HOURS"})).length,0);
const mixed=row(2).slice();mixed[0]=null;mixed[4]="Protected";mixed[10]="PUBLIC_FAVORITE_PROOF_REQUIRED";
assert.equal(M.matches(mixed,{outcome:"Protected",issues:true}),false);
assert.equal(M.matches(mixed,{feature:"favorite",outcome:"Protected"}),true);
assert.equal(rows.filter(r=>M.matches(r,{review:"published"})).length,1);
assert.equal(M.publicPath(rows[0]),"/web/helpmap/resource.html?id=1");
assert.equal(M.publicPath(rows[1]),null);assert.equal(M.publicPath(rows[9]),null);
assert.equal(M.publicPath([...rows[0].slice(0,5),"Fail",...rows[0].slice(6)]),null);
assert.equal(selected.slice().sort((a,b)=>M.compareRows(a,b,0,true))[0][0],6);
assert.equal(selected.slice().sort((a,b)=>M.compareRows(a,b,0,false))[0][0],54);
assert.equal(rows.slice().sort((a,b)=>M.compareRows(a,b,0,false)).at(-1)[0],null);
assert.equal(M.safeCsv(selected).split("\r\n").length,9);
assert(M.safeCsv([["=1+1"]]).includes('"\'=1+1"'));
const cloned=()=>JSON.parse(JSON.stringify(wrapped(rows)));
for(const mutate of [
 d=>d.columns[1]="=SOME_FORMULA",
 d=>d.rows[0][1]="Raw private category",
 d=>d.rows[0][10]="private exact address",
 d=>d.rows[0][10]="PROTECTED_OR_SENSITIVE", // contradictory Available + protected proof
 d=>d.rows[1][11]="PUBLIC_DETAIL_POLICY", // draft must use exact provider proof
 d=>{d.rows[1][0]=null;d.rows[1][4]="Protected";d.rows[1][10]="PROTECTED_OR_SENSITIVE";d.counts.favorite.Available--;d.counts.favorite.Protected++}, // protected evidence cannot retain state
 d=>{d.rows[1][0]=null;d.rows[1][7]="Fail";d.rows[1][13]="PUBLIC_ADDRESS_FORMAT";d.counts.apple.Available--;d.counts.apple.Fail++}, // navigation triple must agree
 d=>{d.rows[1][9]="Available";d.rows[1][15]="NO_CONFIRMED_HOURS";d.counts.confirmed_hours.Unknown--;d.counts.confirmed_hours.Available++}, // unconfirmed hours never available
 d=>d.rows[0][2]="12345",
 d=>d.rows[9][0]=10,
 d=>d.rows[1][0]=1,
 d=>d.counts.favorite.Available++,
 d=>d.rows[1][0]=0,
 d=>d.rows[1][8]="Fail",
 d=>d.revision="<script>",
 d=>d.features.pop()
]){
 const d=cloned();mutate(d);assert.throws(()=>M.validateSnapshot(d));
}
const bad=wrapped(rows);bad.raw_protected_fields={example:"SYNTHETIC"};const clean=M.validateSnapshot(bad);assert(!("raw_protected_fields" in clean));
// Representative upper configured bound; timings are synthetic CPU work only.
const big=wrapped(Array.from({length:50000},(_,i)=>row(i+1)));
let start=performance.now();M.validateSnapshot(big);let validate=performance.now()-start;
start=performance.now();const v=big.rows.filter(r=>M.matches(r,{feature:"favorite",outcome:"Fail"})).sort((a,b)=>M.compareRows(a,b,0,false));let filter=performance.now()-start;
assert.equal(v.length,15000);
start=performance.now();
const traversal=[];
for(let i=0;i<250;i++){const part=M.pageSlice(big.rows,i,200);assert.equal(part.page,i);assert.equal(part.max,250);assert.equal(part.rows.length,200);traversal.push(...part.rows);}
assert.equal(traversal.length,50000);assert.equal(new Set(traversal).size,50000);
assert.deepEqual(M.pageSlice(big.rows,999,200).rows,big.rows.slice(-200));
assert.deepEqual(M.pageSlice(big.rows,-1,200).rows,big.rows.slice(0,200));
assert.equal(M.pageSlice(big.rows,0,50000).rows.length,50);
assert.deepEqual(M.pageSlice([],500,200),{page:0,max:1,rows:[]});
assert.equal(M.pageSlice(v,999,200).max,75);
const pagination=performance.now()-start;
console.log(JSON.stringify({status:"PASS",synthetic_rows:50000,validate_ms:+validate.toFixed(2),filter_sort_ms:+filter.toFixed(2),filtered:v.length,exact_filter_rows:selected.length,pages:250,page_size:200,traversed:traversal.length,pagination_ms:+pagination.toFixed(2)}));
