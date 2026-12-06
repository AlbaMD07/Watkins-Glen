"""Put a new trackgen collision road into the barriers stage's hybrid OBJ (road_quick.sh): every COL_Road face is
replaced by the new OBJ's COL_Road (its vertices appended); everything else is left as it is.
    python splice_road.py <hybrid OBJ> <new trackgen collision OBJ> <out OBJ>"""
import sys


def road(path):
    V, F, cur = [], [], None
    for line in open(path):
        if line.startswith("v "):
            V.append(line)
        elif line[:2] in ("o ", "g "):
            cur = line.split()[1]
        elif line.startswith("f ") and cur == "COL_Road":
            F.append([int(x.split("/")[0]) for x in line.split()[1:]])
    used = sorted({i for f in F for i in f})
    remap = {old: k for k, old in enumerate(used)}
    return [V[i - 1] for i in used], [[remap[i] for i in f] for f in F]


hyb, new, out = sys.argv[1:4]
NV, NF = road(new)
nv = sum(1 for line in open(hyb) if line.startswith("v "))
with open(out, "w") as o:
    cur = None
    for line in open(hyb):
        if line[:2] in ("o ", "g "):
            cur = line.split()[1]
        if cur == "COL_Road" and line.startswith("f "):
            continue
        o.write(line)
    o.writelines(NV)
    o.write("o COL_Road\n")
    for f in NF:
        o.write("f " + " ".join(str(nv + 1 + i) for i in f) + "\n")
print(f"COL_Road: {len(NF)} faces, {len(NV)} vertices spliced")
