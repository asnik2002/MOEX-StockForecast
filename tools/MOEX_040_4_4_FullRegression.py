"""Offline regression of 040 source with the 040.4.4 ledger/FX stress and Evidence modules.
Does not modify the project, MASTER, Git, or the QA kit.
"""
from pathlib import Path
import argparse, base64, hashlib, os, re, shutil, subprocess, sys, tempfile, json

MASTER_SHA = 'f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda'
CANDIDATE_SHA = '5ba03f03c7bf15d98e98d2397e0a3b28d2ddae24d36d459722bae88c8290c9f9'
OLD_MODULE_SHA = '7ebce3ab61d6b3e646d8fd2ec28ddbab0ad266371a8e2dbb8f8934ee276633fc'
NEW_MODULE_SHA = 'fb6fac8dd44f250339f78250c0b25f5775464e21148c04bb485a1cf7f97c8113'
OLD_EVIDENCE_SHA = '569f33482381e061b70daccb0586ce768e0715428131158ec5c327e98e9d67af'
NEW_EVIDENCE_SHA = 'a5dd461d4267ad24864756a25f4856205e8f2a2925852589dd217526e847cb70'
VERIFY_SHA = '30753c4272457726ea6a5d5b1b3a485eaa001db6a6a68d8743eebcbc000de364'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def verified(path, expected):
    data=path.read_bytes()
    check(sha(data)==expected, 'SHA-256 mismatch: '+str(path))
    return data

def script(html, id):
    matches=re.findall(rb'<script id="'+id.encode()+rb'">([\s\S]*?)</script>', html)
    check(len(matches)==1, 'Script not unique: '+id)
    return matches[0]

def exact_replace(data, previous, new):
    check(data.count(previous)==1, 'Replacement anchor not unique')
    return data.replace(previous,new,1)

def csp_hash(body):
    return b"'sha256-"+base64.b64encode(hashlib.sha256(body).digest())+b"'"

def expected_rebuild(master, candidate, old, old_evidence):
    p=script(master,'sf4-portfolio-source')
    check(p.endswith(old), 'Original HTML and source module differ')
    prefix=p[:-len(old)]
    q=script(candidate,'sf4-portfolio-source')
    check(q.startswith(prefix),'Unexpected portfolio prefix changes')
    new=q[len(prefix):]
    check(sha(new)==NEW_MODULE_SHA,'Candidate portfolio module digest mismatch')
    e=script(master,'sf4-evidence-source')
    check(e==old_evidence,'Original Evidence source mismatch')
    n=script(candidate,'sf4-evidence-source')
    check(sha(n)==NEW_EVIDENCE_SHA,'Candidate Evidence digest mismatch')
    expected=master
    for prior,next_ in [(p,q),(e,n)]:
        expected=exact_replace(exact_replace(expected,prior,next_),csp_hash(prior),csp_hash(next_))
    return expected,new,n

def emit(obj):
    print(json.dumps(obj,ensure_ascii=True),flush=True)

def run(root, kit):
    root,kit=root.resolve(),kit.resolve()
    env={**os.environ,'PYTHONUTF8':'1'}
    verify=root/'tools'/'verify-original-040.mjs'
    check(sha(verify.read_bytes().replace(b'\r\n',b'\n'))==VERIFY_SHA,'Unexpected original verifier; stop')
    master=verified(root/'app'/'MOEX_StockForecast_040.html',MASTER_SHA)
    candidate=verified(kit/'dist'/'MOEX_StockForecast_040_4_4.html',CANDIDATE_SHA)
    archive=root/'original'/'040'
    old=verified(archive/'src'/'multicurrency-engine.js',OLD_MODULE_SHA)
    old_evidence=verified(archive/'src'/'evidence-engine.js',OLD_EVIDENCE_SHA)
    expected,new,new_evidence=expected_rebuild(master,candidate,old,old_evidence)
    emit({'scope':'040 original source + two modules from 040.4.4 (ledger/FX and Evidence); NOT the entire candidate app','release':False,'masterSha256':sha(master),'candidateSha256':sha(candidate),'optimizedModuleSha256':sha(new),'evidenceModuleSha256':sha(new_evidence)})
    subprocess.run(['node',str(verify)],cwd=root,check=True,env=env)
    tempbase=Path(tempfile.gettempdir()).resolve()
    check(root!=tempbase and root not in tempbase.parents,'TEMP must be outside project')
    check(kit!=tempbase and kit not in tempbase.parents,'TEMP must be outside QA kit')
    with tempfile.TemporaryDirectory(prefix='moex-04044-regression-') as tmp:
        d=Path(tmp)
        shutil.copytree(archive,d,dirs_exist_ok=True)
        # Explicit CommonJS scope only in the disposable copy.
        package=d/'package.json'
        check(not package.exists(),'Unexpected existing package.json in archive')
        package.write_text('{"type":"commonjs"}\n',encoding='utf-8')
        def build():
            subprocess.run([sys.executable,str(d/'tools'/'build.py')],cwd=d,check=True,env=env)
            path=d/'MOEX_StockForecast.html'
            raw=path.read_bytes()
            return raw.replace(b'\r\n',b'\n') if os.name=='nt' else raw
        check(build()==master,'Baseline original rebuild differs')
        emit({'baselineRebuild':'PASS'})
        (d/'src'/'multicurrency-engine.js').write_bytes(new)
        (d/'src'/'evidence-engine.js').write_bytes(new_evidence)
        patched=build()
        check(patched==expected,'Patched rebuild contains unexpected changes')
        # Canonical copy used by tests (including checks on embedded scripts).
        (d/'MOEX_StockForecast.html').write_bytes(patched)
        emit({'patchedRebuild':'PASS','sha256':sha(patched),'candidatePortfolioScriptMatches':True,'candidateEvidenceScriptMatches':True,'otherOriginalHtmlChanges':'none outside portfolio and Evidence scripts and corresponding CSP hashes'})
        tests=sorted((d/'tests').glob('*.cjs'))
        check(len(tests)==118,'Expected exactly 118 original Node test files')
        emit({'testFiles':len(tests),'testConcurrency':1,'timingAssertionsUnchanged':True,'node':subprocess.check_output(['node','--version'],text=True).strip()})
        command=['node','--test','--test-concurrency=1','--test-reporter=tap',*[str(p.relative_to(d)) for p in tests]]
        # Stream TAP into the caller's redirected log, retain a temporary copy for strict validation.
        log=d/'regression-tap.log'
        with log.open('wb') as f:
            proc=subprocess.Popen(command,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            try:
                for line in iter(proc.stdout.readline,b''):
                    f.write(line)
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
                code=proc.wait()
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                proc.stdout.close()
        tap=log.read_text(encoding='utf-8',errors='replace')
        counts={}
        for name in ('tests','pass','fail','cancelled','skipped','todo'):
            vals=re.findall(r'^# '+name+r' (\d+)\s*$',tap,re.M)
            check(len(vals)==1,'Missing or ambiguous TAP count: '+name)
            counts[name]=int(vals[0])
        good=code==0 and counts=={'tests':311,'pass':311,'fail':0,'cancelled':0,'skipped':0,'todo':0}
        emit({'regressionStatus':'PASS' if good else 'FAIL','returnCode':code,'testFiles':118,'counts':counts,'release':False})
    subprocess.run(['node',str(verify)],cwd=root,check=True,env=env)
    verified(root/'app'/'MOEX_StockForecast_040.html',MASTER_SHA)
    verified(archive/'src'/'multicurrency-engine.js',OLD_MODULE_SHA)
    verified(archive/'src'/'evidence-engine.js',OLD_EVIDENCE_SHA)
    emit({'originalAfterQA':'PASS','browser':'NOT_RUN','releaseGate':'BLOCKED'})
    return 0 if good else 1

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',required=True,type=Path)
    parser.add_argument('--qa-kit',required=True,type=Path)
    opts=parser.parse_args()
    try:
        return run(opts.project_root,opts.qa_kit)
    except Exception as exc:
        emit({'regressionStatus':'ERROR','message':str(exc),'releaseGate':'BLOCKED'})
        return 2

if __name__=='__main__':
    sys.exit(main())
