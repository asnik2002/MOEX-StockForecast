"""Fail closed on inconsistent current candidate metadata; historical reports remain historical."""
import hashlib,json
from pathlib import Path

def verify(root):
    def load(name): return json.loads((root/name).read_text())
    m,s,b=map(load,['MASTER_VERSION.json','PROJECT_STATE.json','reports/BUILD_REPORT.json'])
    digest=hashlib.sha256((root/m['entryPoint']).read_bytes()).hexdigest()
    if not (m['master']==s['checkpoint']==s['latestCandidate']): raise ValueError('Candidate identity mismatch')
    if not all(x==digest for x in [m['masterSha256'],s['htmlSha256'],s['qa']['htmlSha256'],s['latestCandidateQA']['htmlSha256'],s['build']['sha256'],b['sha256']]): raise ValueError('HTML digest mismatch')
    if m['release']!=s['release']: raise ValueError('Release status mismatch')
    return digest
if __name__=='__main__': print('Version gate PASS:',verify(Path(__file__).resolve().parents[1]))
