"""Compress a sparse VM disk except for clusters read by a training run."""
import json, re, subprocess as sp, sys, tempfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()
block = 65536
hot = set()
reads = total = 0
for line in (root/"train.log").open():
    m = re.search(r"pci_nvme_read .*nsid 1 nlb (\d+) count (\d+) lba (0x[0-9a-fA-F]+)", line)
    if m:
        size, off = int(m[2]), int(m[3], 16) * 512
        assert size == int(m[1]) * 512 > 0
        hot.update(range(off//block, (off+size+block-1)//block))
        reads += 1
        total += size
assert hot
src = root/"plain.qcow2"
dest = root/"mixed.qcow2"
assert not dest.exists()

def convert(kind, to, *args):
    sp.run(["qemu-img", "convert", "-f", kind, "-O", to, *args], check=True)

# Punching out the active ranges before compression avoids retaining a second
# compressed copy next to the uncompressed blocks in the mixed image.
with tempfile.TemporaryDirectory(dir=root) as folder:
    raw = Path(folder)/"cold.raw"
    convert("qcow2", "raw", src, raw)
    spans = []
    for i in sorted(hot):
        if spans and spans[-1][0]+spans[-1][1] == i and spans[-1][1] < 64:
            spans[-1][1] += 1
        else:
            spans.append([i, 1])
    writes = []
    cached = 0
    with raw.open("r+b") as f:
        for i, n in spans:
            off, size = i*block, n*block
            f.seek(off)
            data = f.read(size)
            assert len(data) == size
            if not data.strip(b"\0"):
                continue
            (Path(folder)/str(i)).write_bytes(data)
            f.seek(off)
            f.write(bytes(size))
            writes.append(f"write -q -s {i} {off} {size}\n")
            cached += size
    assert writes
    convert("raw", "qcow2", "-c", "-o", "cluster_size=65536,compression_type=zstd", raw, dest)
    sp.run(["qemu-io", "-f", "qcow2", dest], input="".join(writes), text=True, cwd=folder,
           stdout=sp.DEVNULL, check=True)

print(json.dumps(dict(training_reads=reads, training_bytes=total, active_bytes=cached, writes=len(writes))))
