"""Rebuild and test the original 040 in a temporary directory; never modify tracked originals."""
import argparse, hashlib, os, pathlib, shutil, subprocess, sys, tempfile, json
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parents[1]
expected = 'f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda'
acorn_sha = 'fdb08546776ec6228b03e8d02b40d4ab3255bae5f401adba7ff5dad927ac5c9c'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def run_original_node_qa(runner, directory, env, qa_log=None):
    """Preserve the full TAP log before TemporaryDirectory is removed."""
    log = directory / 'reports' / 'NODE_TESTS_040.log'
    if log.exists():
        raise RuntimeError('Unexpected pre-existing Node QA log in isolated tree')
    try:
        subprocess.run([sys.executable, str(runner)], cwd=directory, check=True, env=env)
    except subprocess.CalledProcessError:
        if log.is_file():
            raw = log.read_bytes()
            print('=== FULL ORIGINAL NODE QA TAP (FAILURE) ===', flush=True)
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
            print('\n=== END FULL ORIGINAL NODE QA TAP ===', flush=True)
        else:
            print('Original Node QA exited before generating a TAP log', file=sys.stderr)
        raise
    finally:
        if qa_log is not None and log.is_file():
            # Never overwrite an earlier user's evidence.
            with qa_log.open('xb') as output:
                output.write(log.read_bytes())
            print('Complete original Node QA log saved: ' + str(qa_log), flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--qa', action='store_true')
    parser.add_argument('--test-concurrency', type=int, choices=range(1,33),
                        help='Node test file scheduling limit (1 for isolated timing; all assertions retained)')
    parser.add_argument('--project-root', type=pathlib.Path, default=DEFAULT_ROOT,
                        help='Explicit project directory to read (default: script repository)')
    parser.add_argument('--qa-log', type=pathlib.Path,
                        help='New complete Node TAP log file outside project; saved even on failure')
    parser.add_argument('--legacy-acorn', type=pathlib.Path, help='Explicit archived Acorn file; verified SHA-256, temporary QA only')
    args = parser.parse_args()
    if args.legacy_acorn and not args.qa: parser.error('--legacy-acorn requires --qa')
    if args.qa_log and not args.qa: parser.error('--qa-log requires --qa')
    if args.test_concurrency and not args.qa: parser.error('--test-concurrency requires --qa')
    root = args.project_root.resolve()
    archive = root / 'original' / '040'
    qa_log = args.qa_log.resolve() if args.qa_log else None
    if qa_log is not None:
        if root == qa_log or root in qa_log.parents:
            parser.error('--qa-log must be outside the project')
        if not qa_log.parent.is_dir() or qa_log.exists():
            parser.error('--qa-log requires a new file in an existing directory')
    subprocess.run(['node', str(root/'tools/verify-original-040.mjs')], cwd=root, check=True)
    with tempfile.TemporaryDirectory(prefix='moex-040-rebuild-') as directory:
        d = pathlib.Path(directory)
        shutil.copytree(archive, d, dirs_exist_ok=True)
        env = {**os.environ, 'PYTHONUTF8':'1'}
        subprocess.run([sys.executable, str(d/'tools'/'build.py')], cwd=d, check=True, env=env)
        out = d/'MOEX_StockForecast.html'
        original = root/'app'/'MOEX_StockForecast_040.html'
        raw = out.read_bytes()
        canonical = raw.replace(b'\r\n', b'\n') if os.name == 'nt' else raw
        digest = hashlib.sha256(canonical).hexdigest()
        if digest != expected or canonical != original.read_bytes():
            raise RuntimeError('Original rebuild differs from tracked original 040')
        print(json.dumps({'status':'PASS','bytes':len(canonical),'sha256':digest,'platform':sys.platform,'native_output_sha256':sha(out),'newline_normalization':os.name=='nt' and raw!=canonical,'scope':'original 040 source rebuild only'}))
        if args.qa:
            out.write_bytes(canonical)
            tests = sorted((d/'tests').glob('*.cjs'))
            if len(tests)!=118: raise RuntimeError('Incomplete original Node suite')
            # The historical parser expects TAP. Node 24 defaults to spec even on pipes.
            # Pin the reporter only in this temporary copy, retaining every original check.
            runner = d / 'tools' / 'run_node_tests_040.py'
            if sha(runner) != 'e78afd817a9c7535d37b93b1e9335af941741283e0f06ee635002ad59b3cdc71':
                raise RuntimeError('Unexpected original QA runner digest')
            source = runner.read_bytes()
            command = b"['node','--test',"
            if source.count(command) != 1:
                raise RuntimeError('Unexpected original QA command')
            reporter = b"'--test-reporter=tap',"
            if args.test_concurrency is not None:
                reporter += ("'--test-concurrency=%d'," % args.test_concurrency).encode('ascii')
            print(json.dumps({'nodeTestFileScheduling':args.test_concurrency if args.test_concurrency is not None else 'node-default',
                              'testFiles':len(tests),'timingAssertionsUnchanged':True}),flush=True)
            runner.write_bytes(source.replace(command, command + reporter, 1))
            run_original_node_qa(runner, d, env, qa_log)
            report=json.loads((d/'reports'/'NODE_TESTS_040.json').read_text(encoding='utf-8'))
            if report['testFiles']!=118 or report['tests']!=311 or report['passed']!=311 or report['failed']!=0:
                raise RuntimeError('Original Node QA count mismatch')
            legacy_dir=d/'qa_legacy'/'tests'
            if args.legacy_acorn:
                if sha(args.legacy_acorn)!=acorn_sha: raise RuntimeError('Archived Acorn digest mismatch')
                shutil.copy2(args.legacy_acorn,d/'qa_legacy'/'vendor'/'acorn.js')
                legacy=json.loads((d/'reports'/'LEGACY_REGRESSION_040.json').read_text(encoding='utf-8'))['suiteNames']
                if len(legacy)!=27 or len(set(legacy))!=27 or any(pathlib.Path(n).name!=n or not n.endswith('.cjs') for n in legacy):
                    raise RuntimeError('Invalid archived Legacy suite inventory')
                scope='full original Legacy QA, local supplied archive vendor'
            else:
                legacy=['download_lifecycle.cjs','market_paging.cjs','scanner_paging.cjs']
                scope='Legacy subset only; full Legacy QA requires provenance-verified archived Acorn input'
            subprocess.run(['node','--test',*[str(legacy_dir/n) for n in legacy]],cwd=d,check=True)
            subprocess.run([sys.executable,str(legacy_dir/'csp_hash_check.py'),str(out)],cwd=d,check=True)
            print(json.dumps({'status':'PASS','nodeFiles':118,'nodeTests':311,'legacySuites':len(legacy),'scope':scope,'browser':'NOT_RUN','release':False}))
if __name__ == '__main__': main()
