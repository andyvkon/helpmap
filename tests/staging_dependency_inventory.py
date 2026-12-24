"""Safe metadata-only inventory of the Staging app's venv during CI deploy.
Not a claim that the service uses this interpreter. No package imports, process
environment, service command lines, configuration files or paths in output.
"""
from importlib import metadata
import json, os, re
from pathlib import Path

STAGING=Path("/srv/helpmap-staging/app")
ALLOWED=frozenset(("fastapi","starlette","uvicorn","pydantic","pydantic-core","requests","httpx","httpcore","h11",
                   "httptools","anyio","certifi","charset-normalizer","click","idna","urllib3","uvloop","watchfiles",
                   "websockets","python-dotenv","pyyaml","typing-extensions","typing-inspection","annotated-types",
                   "annotated-doc","opentelemetry-api","python-multipart"))
VERSION=re.compile(r"[0-9A-Za-z][0-9A-Za-z.+!_-]{0,79}\Z")
def norm(name):
    return re.sub(r"[-_.]+","-",name).lower()

def inventory(root):
    root=Path(root).resolve()
    venv=root/".venv"
    empty={"scope":"staging_app_venv_metadata_only_not_service_attestation","versions":{}}
    if venv.is_symlink() or not venv.is_dir() or not venv.resolve().is_relative_to(root):
        return dict(empty,status="unavailable")
    paths=[p for p in (venv/"lib").glob("python*/site-packages")
           if p.is_dir() and not p.is_symlink() and p.resolve().is_relative_to(venv.resolve())]
    if len(paths)!=1:return dict(empty,status="ambiguous_or_unavailable")
    result={}
    try:
        for info in paths[0].glob("*.dist-info"):
            # Do not follow package metadata symlinks outside the known venv.
            if info.is_symlink() or not info.is_dir() or not info.resolve().is_relative_to(paths[0].resolve()):
                continue
            meta_file=info/"METADATA"
            if meta_file.is_symlink() or not meta_file.is_file() or meta_file.stat().st_size>1024*1024:
                continue
            # Installed dist-info basenames carry normalized distribution name.
            # Inspect only metadata for our public package allowlist.
            if not any(norm(info.name).startswith(name+"-") for name in ALLOWED):
                continue
            dist=metadata.PathDistribution(info)
            raw_name=dist.metadata.get("Name","")
            if not isinstance(raw_name,str):continue
            name=norm(raw_name)
            if name not in ALLOWED:continue
            version=dist.version
            if not isinstance(version,str) or not VERSION.fullmatch(version):
                return dict(empty,status="invalid_metadata")
            if name in result and result[name]!=version:
                return dict(empty,status="ambiguous_metadata")
            result[name]=version
    except Exception:
        return dict(empty,status="metadata_unavailable")
    return dict(empty,status="ok" if result else "no_allowlisted_packages",versions=dict(sorted(result.items())))

if __name__=="__main__":
    import pwd,sys
    if sys.argv[1:]!=["--staging-check-only"] or Path.cwd().resolve()!=STAGING or pwd.getpwuid(os.getuid()).pw_name!="helpmap-deploy":
        raise SystemExit("Restricted to the Staging deploy-check context")
    print(json.dumps(inventory(STAGING),sort_keys=True))
