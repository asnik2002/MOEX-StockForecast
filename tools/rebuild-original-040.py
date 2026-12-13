"""Rebuild exact archived 040 in an isolated directory; never overwrite tracked files."""
import hashlib, os, pathlib, shutil, subprocess, sys, tempfile, json
root = pathlib.Path(__file__).resolve().parents[1]
archive = root / 'original' / '040'
expected = 'f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    subprocess.run(['node', str(root/'tools/verify-original-040.mjs')], cwd=root, check=True)
    with tempfile.TemporaryDirectory(prefix='moex-040-rebuild-') as directory:
        d = pathlib.Path(directory)
        shutil.copytree(archive/'src', d/'src')
        (d/'tools').mkdir()
        shutil.copy2(archive/'tools'/'build.py', d/'tools'/'build.py')
        subprocess.run([sys.executable, str(d/'tools'/'build.py')], cwd=d, check=True, env={**os.environ, 'PYTHONUTF8':'1'})
        out = d/'MOEX_StockForecast.html'
        original = root/'app'/'MOEX_StockForecast_040.html'
        # Historical Python write_text uses native newline translation on Windows.
        # Compare exact canonical LF bytes without changing the archived builder.
        raw = out.read_bytes()
        canonical = raw.replace(b'\r\n', b'\n') if os.name == 'nt' else raw
        digest = hashlib.sha256(canonical).hexdigest()
        if digest != expected or canonical != original.read_bytes():
            raise RuntimeError('Original rebuild differs from tracked original 040')
        print(json.dumps({'status':'PASS','bytes':len(canonical),'sha256':digest,'platform':sys.platform,'native_output_sha256':sha(out),'newline_normalization':os.name=='nt' and raw!=canonical,'scope':'original 040 source rebuild only'}))
        if '--qa' in sys.argv:
            tests = ["test-cbr-archive-040.cjs","test-coverage-gate-040.cjs","test-entitlement-ledger-040.cjs","test-entitlement-ledger-performance-040.cjs","test-entitlement-ledger-properties-040.cjs","test-pdf-signature-inspection-040.cjs","test-revision-chain-040.cjs","test-sha256-fallback-040.cjs","test-ui-integration-040.cjs"]
            (d/'tests').mkdir()
            for name in tests:
                shutil.copy2(archive/'tests'/name, d/'tests'/name)
            shutil.copy2(archive/'tests'/'reference-stage65-2.json', d/'tests'/'reference-stage65-2.json')
            shutil.copy2(archive/'tests'/'test-stage65-2.cjs', d/'tests'/'test-stage65-2.cjs')
            tests.append('test-stage65-2.cjs')
            legacy = ['download_lifecycle.cjs','market_paging.cjs','scanner_paging.cjs','csp_hash_check.py']
            (d/'qa_legacy'/'tests').mkdir(parents=True)
            for name in legacy:
                shutil.copy2(archive/'qa_legacy'/'tests'/name, d/'qa_legacy'/'tests'/name)
            # Canonical bytes in temporary directory, never modify tracked original.
            out.write_bytes(canonical)
            (d/'reports').mkdir()
            shutil.copy2(archive/'reports'/'BRANCH_COVERAGE_GATE_040.json', d/'reports'/'BRANCH_COVERAGE_GATE_040.json')
            subprocess.run(['node','--test',*[str(d/'tests'/name) for name in tests]], cwd=d, check=True)
            subprocess.run(['node','--test',*[str(d/'qa_legacy'/'tests'/n) for n in legacy if n.endswith('.cjs')]], cwd=d, check=True)
            subprocess.run([sys.executable, str(d/'qa_legacy'/'tests'/'csp_hash_check.py'), str(out)], cwd=d, check=True)
            print(json.dumps({'status':'PASS','scope':'10 complete original Node test files, 3 legacy Node files, original CSP; not full original suite','certification_fixture_pending':'tests/reference-stage65-4.json'}))
if __name__ == '__main__': main()
