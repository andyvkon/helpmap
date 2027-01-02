import argparse,tarfile,io,hashlib,base64,re,gzip,json
from pathlib import Path
url="https://registry.npmjs.org/@tabler/core/-/core-1.2.0.tgz"
parser=argparse.ArgumentParser(description="Reproduce pinned local Tabler admin CSS from a verified npm tarball; no network.")
parser.add_argument("archive",type=Path)
parser.add_argument("output",type=Path,help="Destination for generated CSS and license")
args=parser.parse_args()
data=args.archive.read_bytes()
assert base64.b64encode(hashlib.sha512(data).digest()).decode()=="Zrisg/pMi3c/X8AFbmwY6GNlWS/XPlW/jzt6grMar8ICOT7jO0weU9f/KCVgA49I1jMg2ev0uGxcpI5DP3CNdQ=="
t=tarfile.open(fileobj=io.BytesIO(data),mode="r:gz")
full=t.extractfile("package/dist/css/tabler.min.css").read()
assert hashlib.sha256(full).hexdigest()=="0ceb08e09d2e033081c468bea37295cc5b9947600e889aeadb6bbf8b0c9bd452"
license=t.extractfile("package/LICENSE").read().decode()
css=full.decode()
header=re.match(r'@charset "UTF-8";\s*/\*!.*?\*/',css,re.S).group()
css=re.sub(r'/\*.*?\*/','',css[len(header):],flags=re.S)
wanted={"card","card-header","card-body","card-title","card-footer","btn","btn-primary","btn-outline-secondary","btn-sm","form-label","form-control","form-select","list-group","list-group-item","alert","alert-info","badge","container-xl"}
classes=re.compile(r'\.([a-zA-Z_][a-zA-Z0-9_-]*)')
# Split only where CSS grammar permits, respecting quoted strings, escapes, and parentheses/brackets.
def find_delim(s,i,look):
    q=None;p=b=0
    while i<len(s):
        ch=s[i]
        if ch=="\\":
            i+=2;continue
        if q:
            if ch==q:q=None
        elif ch in "\"'":q=ch
        elif ch=="(":p+=1
        elif ch==")":p-=1
        elif ch=="[":b+=1
        elif ch=="]":b-=1
        elif p==0 and b==0 and ch in look:return i
        i+=1
    return len(s)
def end_body(s,i):
    depth=1
    while depth:
        j=find_delim(s,i,"{}")
        assert j<len(s)
        depth+= 1 if s[j]=="{" else -1
        i=j+1
    return i-1
def keep_rules(s):
    i=0;out=[]
    while i<len(s):
        j=find_delim(s,i,"{;")
        if j==len(s):break
        sel=s[i:j].strip(); i=j+1
        if s[j]==";":continue
        k=end_body(s,i);body=s[i:k];i=k+1
        if sel.startswith(("@media","@supports")):
            sub=keep_rules(body)
            if sub:out.append(sel+"{"+sub+"}")
        elif not sel.startswith("@"):
            found=set(classes.findall(sel))
            if (found & wanted or (not found and ("--tblr-" in body and (":root" in sel or "[data-bs-theme" in sel)))) and not "sourceMappingURL" in body:
                out.append(sel+"{"+body+"}")
    return "\n".join(out)
result=header+"\n/* HelpMap: selected exact component rules from official Tabler v1.2.0; see provenance. */\n"+keep_rules(css)+"\n"
# No data: image requests under HelpMap's strict admin CSP; native select arrows are retained in layout CSS.
result=re.sub(r'url\("data:[^"]*"\)',"none",result)
assert "url(" not in result
assert not re.search(r'@import|url\((?!["\\x27 ]*data:)', result, re.I), "external URL or import"
assert all("."+c in result for c in wanted)
args.output.mkdir(parents=True,exist_ok=True)
(args.output/"helpmap-admin-subset.css").write_bytes(result.encode())
(args.output/"LICENSE").write_bytes(license.encode())
print(json.dumps({"sha256":hashlib.sha256(result.encode()).hexdigest(),"size":len(result.encode()),"gzip":len(gzip.compress(result.encode())),"rules":result.count("{")}))
