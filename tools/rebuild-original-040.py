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
if __name__ == '__main__': main()
