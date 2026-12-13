"""Read-only comparison of the exact candidate archive against tracked files.
No extraction, execution, uploads or automatic Git writes.
Usage: python tools/compare_archive_040.py MOEX_040.zip --html-entry <exact zip member>
"""
import argparse, hashlib, json, pathlib, re, stat, subprocess, zipfile

EXPECTED = "bf74d5bb83eb1f4b5fad871c3d8f02aafae2345cf1d91f3b00e96ff685af0c8a"
HTML = "app/MOEX_StockForecast_040.html"
def digest(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024*1024), b""):
        h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("--html-entry",required=True)
    p.add_argument("--prefix",default="",help="Exact common zip root to remove, e.g. candidate/")
    a=p.parse_args()
    with a.archive.open("rb") as f:
        if digest(f)!=EXPECTED:
            raise SystemExit("BLOCKED: archive SHA-256 mismatch")
    root=pathlib.Path(subprocess.check_output(["git","rev-parse","--show-toplevel"],text=True).strip())
    tracked=set(subprocess.check_output(["git","ls-files","-z"],cwd=root).decode("utf-8").split("\0"))
    results=[]; seen=set()
    with zipfile.ZipFile(a.archive) as z:
        infos=z.infolist()
        if len(infos)!=427 or sum(i.file_size for i in infos)>512*1024*1024:
            raise SystemExit("BLOCKED: unexpected archive entry count or uncompressed size")
        for i in infos:
            n=i.filename
            parts=n.rstrip("/").split("/")
            if (not n or n.startswith("/") or "\\" in n or ":" in n or
                any(v in ("",".","..") for v in parts) or n.casefold() in seen or
                stat.S_ISLNK(i.external_attr >> 16) or i.flag_bits & 1):
                raise SystemExit("BLOCKED: unsafe, duplicate, symlink or encrypted entry")
            seen.add(n.casefold())
        if z.testzip() is not None:
            raise SystemExit("BLOCKED: ZIP CRC failure")
        if a.html_entry not in z.namelist() or z.getinfo(a.html_entry).is_dir():
            raise SystemExit("BLOCKED: explicit HTML entry not found")
        for i in infos:
            if i.is_dir():
                continue
            n=i.filename
            mapped=HTML if n==a.html_entry else n.removeprefix(a.prefix)
            if a.prefix and n!=a.html_entry and not n.startswith(a.prefix):
                results.append({"member":n,"status":"OUTSIDE_PREFIX"}); continue
            with z.open(i) as f:
                sha=digest(f)
            local=root/mapped
            if mapped in tracked and local.is_file() and not local.is_symlink() and local.resolve().is_relative_to(root.resolve()):
                with local.open("rb") as f:
                    same=digest(f)==sha
                status="MATCH" if same else "DIFFERENT"
            else:
                status="NOT_TRACKED"
            results.append({"member":n,"path":mapped,"sha256":sha,"bytes":i.file_size,"status":status})
    print(json.dumps({"archiveSha256":EXPECTED,"entries":len(infos),"files":len(results),"release":False,"manifestVerified":False,"results":results},ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
