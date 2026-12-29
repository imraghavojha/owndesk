"""Can one busy command tolerate short OpenBLAS waits after the other checks exit?"""
import hashlib, json, os, shlex, subprocess, sys, time
from nested import root, stats, tools, work


def compress():
    import numpy as np
    from PIL import Image
    tiles = []
    for name in ("china.jpg", "flower.jpg"):
        image = np.asarray(Image.open(data/"images"/name), float)
        blocks = image[:384, :640].reshape(3, 128, 5, 128, 3).transpose(0, 2, 4, 1, 3)
        for block in blocks.reshape(-1, 128, 128):
            u, s, vt = np.linalg.svd(block, full_matrices=False)
            tile = (u[:, :24] * s[:24]) @ vt[:24]
            np.testing.assert_allclose(((block-tile)**2).sum(), (s[24:]**2).sum(), rtol=1e-10)
            tiles.append(tile)
    assert len(tiles) == 90 and np.isfinite(tiles).all()
    np.save("tiles", np.stack(tiles))


data = next((root/"env/lib").glob("python*/site-packages/sklearn/datasets"))
if len(sys.argv) > 1:
    compress()
    sys.exit()

checks = ["python -B ../capacity/tail.py compress",
          shlex.join(["gzip", "-t", str(data/"data/digits.csv.gz")]),
          shlex.join(["grep", "-q", "china", str(data/"images/README.txt")]),
          "python -B -m json.tool --help >/dev/null"]
assert int(subprocess.check_output([tools/"agent-capacity", "jobs"])) >= 4
env = dict(PATH=str(root/"env/bin")+":/usr/bin:/bin", HOME=str(work), LANG="C.UTF-8")
target = work/"tiles.npy"
expected = None
for trial in range(12):
    runners = (tools, root/"candidate/bin")
    for folder in runners[::(-1 if trial%2 else 1)]:
        target.unlink(missing_ok=True)
        before = stats()
        start = time.perf_counter()
        r = subprocess.run([folder/"agent-check", *checks], cwd=work, env=env,
                           capture_output=True, text=True, timeout=120)
        elapsed = time.perf_counter()-start
        cpu = (stats()["usage_usec"]-before["usage_usec"])/1e6
        assert r.returncode == 0, (r.stdout[-1200:], r.stderr[-500:])
        assert sorted(r.stdout.splitlines()) == [f"PASS {i}" for i in range(1,5)]
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        expected = expected or digest
        print(json.dumps(dict(trial=trial, variant=folder.parent.name, sha256=digest,
                              exact=digest==expected, wall_s=round(elapsed,5), cpu_s=cpu)), flush=True)
