"""Optional Blender native-import cross-check, run from the project directory."""
import bpy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_obj_uv_corner_audit import BASE, PERM, SWAP, V, VT

def imported(path):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.wm.obj_import(filepath=str(path), forward_axis="NEGATIVE_Z", up_axis="Y",
                          use_split_objects=False, use_split_groups=False)
    meshes = [o.data for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(meshes) == 1
    mesh = meshes[0]
    uv = mesh.uv_layers.active
    assert uv is not None
    # Use unique geometric positions for this fixture, not the importer's indices.
    coords = [tuple(round(float(p), 6) for p in v.co) for v in mesh.vertices]
    assert len(set(coords)) == 4
    results = {}
    for face in mesh.polygons:
        corners = {}
        for loop in face.loop_indices:
            position = coords[mesh.loops[loop].vertex_index]
            corners[position] = tuple(round(float(x), 6) for x in uv.data[loop].uv)
        results[tuple(sorted(corners))] = corners
    return set(coords), results

with tempfile.TemporaryDirectory() as tmp:
    files = {}
    negative = V + "\n".join(VT) + "\nf -4/-6 -3/-5 -2/-4\nf -4/-3 -2/-2 -1/-1\nvt 9 9\n"
    for name, contents in {"baseline": BASE, "permutation": PERM, "swap": SWAP,
                           "negative": negative}.items():
        path = Path(tmp)/f"{name}.obj"
        path.write_text(contents)
        files[name] = imported(path)
    coords, ref = files["baseline"]
    for name, expected in {"permutation": 0, "swap": 2, "negative": 0}.items():
        test_coords, test = files[name]
        assert coords == test_coords and set(ref) == set(test)
        differences = sum(ref[f][p] != test[f][p] for f in ref for p in ref[f])
        assert differences == expected, (name, differences, expected)
        print(f"PASS {name}: {differences} changed loop UVs; 4 vertices and 2 faces unchanged")
