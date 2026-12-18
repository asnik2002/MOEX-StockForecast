"""Offline QA orchestrator. One run, one log, no writes to the source project."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

def stamp():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")

def run(kit, project, plan_path, log_path):
    plan=json.loads(plan_path.read_text(encoding="utf-8-sig"))
    stages=plan["stages"]
    if not isinstance(stages,list) or not stages:
        raise ValueError("No QA stages")
    if len({s["id"] for s in stages}) != len(stages):
        raise ValueError("Duplicate stage IDs")
    for s in stages:
        if not isinstance(s["args"],list) or not all(isinstance(x,str) for x in s["args"]) or s["program"] not in ("node","python"):
            raise ValueError("Invalid stage command")
        if type(s["expected_tests"]) is not int or s["expected_tests"]<1:
            raise ValueError("Expected positive test count")
        if not isinstance(s["timeout_seconds"],int) or not 1<=s["timeout_seconds"]<=7200:
            raise ValueError("Invalid timeout")
    project=project.resolve()
    log_path=log_path.resolve()
    if log_path==project or project in log_path.parents:
        raise ValueError("QA log must be outside source project")
    values={"PROJECT":str(project),"KIT":str(kit)}
    results=[]
    env={**os.environ,"PYTHONUTF8":"1"}
    with log_path.open("x",encoding="utf-8",newline="\n") as log:
        def out(x):
            log.write(x+"\n")
            log.flush()
        out(json.dumps({"candidate":plan["candidate"],"project":str(project),"startedUtc":stamp(),"release":False},ensure_ascii=False))
        for n,s in enumerate(stages,1):
            name=s["id"]
            print(f"[{n}/{len(stages)}] {name}...",flush=True)
            start=time.monotonic()
            argv=[sys.executable if s["program"]=="python" else "node"]+[values.get(x,x) for x in s["args"]]
            out("\n=== "+name+" ===")
            out(json.dumps(argv,ensure_ascii=False))
            status="FAIL"
            counts={}
            code=None
            try:
                p=subprocess.run(argv,cwd=kit,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=s["timeout_seconds"],check=False)
                code=p.returncode
                content=p.stdout.decode("utf-8",errors="replace")
                out(content)
                for k in ("tests","pass","fail","cancelled","skipped","todo"):
                    matches=re.findall(r"^# "+k+r" (\d+)\s*$",content,re.M)
                    if len(matches)==1:
                        counts[k]=int(matches[0])
                expected={"tests":s["expected_tests"],"pass":s["expected_tests"],"fail":0,"cancelled":0,"skipped":0,"todo":0}
                status="PASS" if code==0 and counts==expected else "FAIL"
            except subprocess.TimeoutExpired as exc:
                content=exc.stdout or b""
                out(content.decode("utf-8",errors="replace") if isinstance(content,bytes) else content)
                out("TIMEOUT: "+str(exc))
            except (OSError,ValueError) as exc:
                out("ERROR: "+str(exc))
            result={"id":name,"status":status,"exitCode":code,"counts":counts,"elapsedSeconds":round(time.monotonic()-start,3)}
            results.append(result)
            out(json.dumps(result,ensure_ascii=False))
            print("  "+status,flush=True)
        successful=all(x["status"]=="PASS" for x in results)
        out(json.dumps({"overall":"PASS" if successful else "FAIL","stages":results,"releaseGate":"BLOCKED","release":False,"finishedUtc":stamp()},ensure_ascii=False))
    print("Overall: "+("PASS" if successful else "FAIL"))
    print("Log: "+str(log_path))
    return 0 if successful else 1

def main():
    kit=Path(__file__).resolve().parent
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root",type=Path,default=Path(r"N:\ПО\II\MOEX-StockForecast"))
    p.add_argument("--plan",type=Path,default=kit/"QA_PLAN.json")
    p.add_argument("--log",type=Path)
    a=p.parse_args()
    try:
        return run(kit,a.project_root,a.plan.resolve(),a.log or Path(tempfile.gettempdir())/("MOEX_ALL_QA_"+stamp()+".txt"))
    except (OSError,ValueError,KeyError,TypeError) as e:
        print("QA launcher error: "+str(e),file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
