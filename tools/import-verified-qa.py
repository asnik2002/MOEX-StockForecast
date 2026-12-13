#!/usr/bin/env python3
"""Verify and stage original 040 QA files; no network, commit, or push."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import zipfile

BRANCH = 'candidate/4.0.0-040-source-intake'
BASE = 'fe7bcfbb35100cb5af7e5a2dcf82d3cf206bcf55'
MAIN = '19f6544479beb7b571be071764c39813a694706a'
PACK = 'aabd926be9381e9b409118a0a4d9c2ec33081cd45f809fd3940d31791fcd908d'
ARCHIVE = 'bf74d5bb83eb1f4b5fad871c3d8f02aafae2345cf1d91f3b00e96ff685af0c8a'
MANIFEST = 'c4d7b989c973530f00a62bd7b671aafc07c5db212cb0a48d0eec75fba2ade2f8'
RECOVERY = 'docs/ORIGINAL_040_RECOVERY.json'
PREFIX = 'original/040/'
ALLOWED = re.compile(r'^(?:tests|qa_legacy/(?:tests|coverage|lab)|tools|reports)/[A-Za-z0-9_.-]+\.(?:cjs|py|json|html|txt)$')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def run(root, *args, check=True):
    return subprocess.run(['git', '-C', str(root), *args], check=check, capture_output=True)


def git(root, *args):
    return run(root, *args).stdout.decode('utf-8').strip()


def safe_path(root, rel):
    p = PurePosixPath(rel)
    require(not p.is_absolute() and all(x not in ('', '.', '..') for x in p.parts), 'unsafe path: ' + rel)
    path = root.joinpath(*p.parts)
    # Refuse symlinks and Windows junctions, including parents.
    for candidate in [path, *path.parents]:
        if candidate == root:
            break
        require(not candidate.is_symlink() and not getattr(candidate, 'is_junction', lambda: False)(), 'linked path: ' + rel)
    require(path.resolve().is_relative_to(root), 'path escape: ' + rel)
    return path


def plan(root, package):
    require(sha(package.read_bytes()) == PACK, 'supplemental package SHA-256 mismatch')
    require(git(root, 'branch', '--show-current') == BRANCH, 'wrong candidate branch')
    require(run(root, 'merge-base', '--is-ancestor', BASE, 'HEAD', check=False).returncode == 0, 'candidate baseline not ancestor')
    require(not git(root, 'status', '--porcelain', '--untracked-files=all'), 'worktree/index must be clean')
    if run(root, 'show-ref', '--verify', '--quiet', 'refs/heads/main', check=False).returncode == 0:
        require(git(root, 'rev-parse', 'refs/heads/main') == MAIN, 'main differs from reviewed baseline')
    mf = safe_path(root, PREFIX+'SOURCE_MANIFEST_040.sha256').read_bytes()
    require(sha(mf) == MANIFEST, 'original manifest mismatch')
    manifest = {}
    for row in mf.decode('utf-8').splitlines():
        h, name = row.split('  ', 1)
        require(name not in manifest and re.fullmatch('[0-9a-f]{64}', h), 'invalid original manifest')
        manifest[name] = h
    require(len(manifest) == 421, 'wrong original manifest count')
    recovery = json.loads(safe_path(root, RECOVERY).read_bytes())
    registered = {x['archivePath']: x for x in recovery['originalTransfer']}
    require(len(registered) == len(recovery['originalTransfer']), 'duplicate recovery entries')
    for name, entry in registered.items():
        require(entry['repositoryPath'] == PREFIX+name, 'invalid recovery path')
        data = safe_path(root, entry['repositoryPath']).read_bytes()
        require(sha(data) == entry['sha256'] and blob(data) == entry['gitBlobSha1'], 'existing original mismatch: '+name)
        if name in manifest:
            require(sha(data) == manifest[name], 'existing original manifest mismatch: '+name)
        if 'bytes' in entry:
            require(len(data) == entry['bytes'], 'existing original size mismatch: '+name)
    additions, already = [], []
    with zipfile.ZipFile(package) as z:
        infos = z.infolist()
        require(len(infos) == 210 and len({i.filename for i in infos}) == len(infos), 'unexpected ZIP entries')
        require(sum(i.file_size for i in infos) <= 16*1024*1024, 'ZIP expansion limit')
        require(all(not i.is_dir() and not i.flag_bits & 1 and ((i.external_attr >> 16) & 0o170000) in (0, 0o100000) for i in infos), 'unsafe ZIP member')
        require(z.testzip() is None, 'ZIP CRC failure')
        index = json.loads(z.read('INTAKE_MANIFEST.json'))
        require(index['baselineHead'] == BASE and index['originalArchiveSha256'] == ARCHIVE and index['archiveManifestSha256'] == MANIFEST and index['release'] is False, 'package provenance mismatch')
        require(len(index['files']) == 208, 'wrong file count')
        seen = set()
        for row in index['files']:
            name = row['archivePath']; rel = row['repositoryPath']
            require(ALLOWED.fullmatch(name) and rel == PREFIX+name and name not in seen, 'rejected member: '+name)
            seen.add(name)
            data = z.read(rel)
            require(len(data) == row['bytes'] and sha(data) == row['sha256'] == manifest.get(name) and blob(data) == row['gitBlobSha1'], 'member hash mismatch: '+name)
            path = safe_path(root, rel)
            if path.exists():
                require(name in registered and path.is_file() and path.read_bytes() == data, 'existing file conflict: '+rel)
                already.append(name)
                continue
            require(name not in registered, 'registered file missing: '+rel)
            additions.append((path, row, data))
        require({i.filename for i in infos} == {'INTAKE_MANIFEST.json','README_INTAKE_RU.txt'} | {PREFIX+x for x in seen}, 'unexpected ZIP payload')
    return recovery, additions, already


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('package', type=Path)
    ap.add_argument('--repo', type=Path, default=Path.cwd())
    ap.add_argument('--apply', action='store_true', help='write new files and recovery metadata; never commit or push')
    args = ap.parse_args(); root = args.repo.resolve()
    head = git(root, 'rev-parse', 'HEAD')
    recovery, additions, already = plan(root, args.package)
    print(json.dumps({'head':head,'branch':BRANCH,'mode':'apply' if args.apply else 'dry-run','verifiedPackageEntries':208,'alreadyPresent':len(already),'newFiles':len(additions),'newBytes':sum(len(x[2]) for x in additions),'release':False}, ensure_ascii=False, indent=2))
    if not args.apply or not additions:
        return
    require(git(root, 'rev-parse', 'HEAD') == head and not git(root,'status','--porcelain','--untracked-files=all'), 'worktree changed since preflight')
    metadata = safe_path(root, RECOVERY)
    old = metadata.read_bytes(); created = []
    try:
        for path, row, data in additions:
            path.parent.mkdir(parents=True, exist_ok=True)
            safe_path(root, row['repositoryPath'])
            with path.open('xb') as f:
                created.append(path)
                f.write(data)
            require(path.read_bytes() == data, 'postwrite mismatch: '+row['repositoryPath'])
            recovery['originalTransfer'].append(row)
        recovery['supplementalQAIntake'] = {'packageSha256':PACK,'verifiedEntries':208,'alreadyPresent':len(already),'added':len(additions),'release':False,'scope':'Original bytes imported; no browser or license acceptance'}
        recovery['fullTreeTransferredToGitHub'] = False
        metadata.write_text(json.dumps(recovery,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        # Confirm Git will preserve exact bytes (including LF on Windows).
        for path, row, data in additions:
            require(git(root,'hash-object','--path='+row['repositoryPath'],str(path)) == row['gitBlobSha1'], 'Git filtered bytes differ: '+row['repositoryPath'])
        print('PASS: exact original files written. Review git status, run node tools/verify-original-040.mjs, then commit and push only the candidate branch.')
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        metadata.write_bytes(old)
        raise


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        print('BLOCKED:', exc, file=sys.stderr)
        sys.exit(2)
