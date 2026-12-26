#!/usr/bin/env python3
"""Compare resolved per-corner UVs of two indexed polygon OBJ files."""
import argparse
import json
import math
from pathlib import Path


class ObjError(ValueError):
    pass


def numbers(parts, count, kind):
    if len(parts) != count:
        raise ObjError(f"{kind} requires {count} coordinates")
    values = tuple(float(x) for x in parts)
    if not all(map(math.isfinite, values)):
        raise ObjError(f"nonfinite {kind}")
    return values


def index(token, count):
    i = int(token)
    resolved = i if i > 0 else count + i + 1
    if i == 0 or not 1 <= resolved <= count:
        raise ObjError(f"index {token} out of range for {count} preceding records")
    return resolved


def canonical(ids):
    start = ids.index(min(ids))
    return ids[start:] + ids[:start]


def parse(path):
    vertices, textures, faces = [], [], {}
    orientations = set()
    normals = 0
    with Path(path).open(encoding="utf-8-sig") as file:
        for line_no, line in enumerate(file, 1):
            words = line.partition("#")[0].split()
            if not words:
                continue
            kind, *args = words
            try:
                if kind == "v":
                    vertices.append(numbers(args, 3, kind))
                elif kind == "vt":
                    textures.append(numbers(args, 2, kind))
                elif kind == "vn":
                    numbers(args, 3, kind)
                    normals += 1
                elif kind == "f":
                    corners = {}
                    for arg in args:
                        c = arg.split("/")
                        if len(c) > 3 or not c[0] or (len(c) == 2 and not c[1]) or (len(c) == 3 and not c[2]):
                            raise ObjError(f"invalid face corner {arg}")
                        vid = index(c[0], len(vertices))
                        if vid in corners:
                            raise ObjError("face repeats a vertex ID")
                        uv = textures[index(c[1], len(textures)) - 1] if len(c) > 1 and c[1] else None
                        if len(c) == 3:
                            index(c[2], normals)
                        corners[vid] = uv
                    if len(corners) < 3:
                        raise ObjError("face needs 3 or more distinct vertices")
                    key = canonical(tuple(corners))
                    undirected = min(key, canonical(key[::-1]))
                    if undirected in orientations:
                        raise ObjError(f"ambiguous duplicate face {key}")
                    orientations.add(undirected)
                    faces[key] = corners
                elif kind not in {"o", "g", "s", "mtllib", "usemtl"}:
                    raise ObjError(f"unsupported record {kind}")
            except (ValueError, OverflowError) as exc:
                raise ObjError(f"{path}:{line_no}: {exc}") from exc
    if not vertices or not faces:
        raise ObjError(f"{path}: no polygon mesh")
    return vertices, faces


def close(a, b, tolerance):
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def audit(ref, candidate, tolerance=1e-6, position_tolerance=0):
    if not all(math.isfinite(x) and x >= 0 for x in (tolerance, position_tolerance)):
        raise ObjError("tolerances must be finite and nonnegative")
    av, af = parse(ref)
    bv, bf = parse(candidate)
    if any(uv is None for face in af.values() for uv in face.values()):
        raise ObjError("reference contains missing UV corners")
    report = {"reference_vertices": len(av), "candidate_vertices": len(bv),
              "reference_faces": len(af), "candidate_faces": len(bf),
              "position_mismatches": [], "missing_faces": [], "added_faces": [],
              "reversed_faces": [], "missing_uv_corners": [], "changed_uv_corners": [],
              "compared_corners": 0}
    report["position_mismatches"] = [
        i for i, (a, b) in enumerate(zip(av, bv), 1) if not close(a, b, position_tolerance)]
    missing, added = set(af) - set(bf), set(bf) - set(af)
    for face in sorted(missing):
        reverse = canonical(face[::-1])
        if reverse in added:
            report["reversed_faces"].append(face)
            added.remove(reverse)
        else:
            report["missing_faces"].append(face)
    report["added_faces"] = sorted(added)
    # Do not report UV correspondences when the position-ID contract is broken.
    positions_ok = len(av) == len(bv) and not report["position_mismatches"]
    topology_ok = not any(report[k] for k in ("missing_faces", "added_faces", "reversed_faces"))
    report["position_contract_ok"] = positions_ok
    report["topology_contract_ok"] = topology_ok
    if positions_ok:
        for face in sorted(set(af) & set(bf)):
            for vid in face:
                a, b = af[face][vid], bf[face][vid]
                item = {"face": face, "vertex": vid, "expected": a, "actual": b}
                if b is None:
                    report["missing_uv_corners"].append(item)
                else:
                    report["compared_corners"] += 1
                    if not close(a, b, tolerance):
                        report["changed_uv_corners"].append(item)
    report["passed"] = positions_ok and topology_ok and not (
        report["missing_uv_corners"] or report["changed_uv_corners"])
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--uv-tolerance", type=float, default=1e-6)
    p.add_argument("--position-tolerance", type=float, default=0)
    args = p.parse_args(argv)
    try:
        result = audit(args.reference, args.candidate, args.uv_tolerance, args.position_tolerance)
    except (OSError, UnicodeError, ObjError) as exc:
        print(json.dumps({"error": str(exc), "passed": False}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
