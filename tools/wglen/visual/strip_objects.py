"""Drop whole objects from an OBJ, in place (0.51: trackgen's pit box paint, Pit_BoxMarks).

    python tools/wglen/visual/strip_objects.py <obj> <object name> [...]

The user (24 Nov): the box markings should line up with the garages.  trackgen paints 11 plain rectangles 18 m apart
(Pit_BoxMarks, M_PitBox_Paint); EA's garage set already paints every team's box (pit_decal_*, at the 15 m garages), as
at Bahrain.  The user chose to keep EA's only.  The object's faces (and its o / usemtl lines) go; vertices stay, so
every other object's indices are unchanged.
"""
import sys
from pathlib import Path


def main(argv):
    path, names = Path(argv[1]), set(argv[2:])
    out, cur, dropped = [], None, 0
    for line in path.read_text().splitlines(keepends=True):
        if line.startswith("o "):
            cur = line[2:].strip()
            if cur in names:
                continue
        elif cur in names and (line.startswith("f ") or line.startswith("usemtl") or line.startswith("s ")):
            dropped += line.startswith("f ")
            continue
        out.append(line)
    if not dropped:
        raise SystemExit(f"none of {sorted(names)} in {path}")
    path.write_text("".join(out))
    print(f"{path.name}: dropped {dropped} faces of {sorted(names)}")


if __name__ == "__main__":
    main(sys.argv)
