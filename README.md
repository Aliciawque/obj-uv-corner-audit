# OBJ UV Corner Audit

A read-only, offline gate for a polygonal OBJ handoff whose vertex IDs and
positions are expected to remain stable. A seam can be broken even when
geometry, UV inventory and UV tile counts all match: the UV records may be
attached to the wrong face corners. This checks the resolved numeric UV at
each corresponding oriented corner against a trusted reference.

## Run

Python 3.10+; no third-party packages.

```sh
python3 obj_uv_corner_audit.py approved.obj delivery.obj
python3 obj_uv_corner_audit.py approved.obj delivery.obj --uv-tolerance 0.00001
python3 -m unittest -v
```

Exit 0 means this contract passed, 1 means a mismatch, and 2 means unreadable,
malformed, ambiguous or unsupported input. Reports are JSON on stdout.
The default component-wise absolute UV tolerance is 1e-6; vertex positions
must match exactly by default. A nonnegative finite `--position-tolerance`
may be used for coordinate rounding; it is not a remapping algorithm.

The gate checks:
- Ordered XYZ position records and vertex count.
- Oriented polygon vertex cycles, allowing cyclic rotation and face reorder
  but not reversal or topology changes. Ambiguous duplicate faces (including
  reversed duplicates) and repeated vertex IDs in a face are rejected.
- Each resolved UV value: harmless texture-record reorder, equivalent UV
  values, unused UV records and cyclic corner rotation do not fail.
- Missing candidate UVs and numeric differences separately, including the
  oriented face cycle and 1-based vertex ID. Missing reference UVs invalidate
  the baseline. Negative position/UV/normal indices use the record counts at
  the face declaration; positive indices must already be defined.

The CLI expects UTF-8 polygonal OBJ with three-component `v`, two-component
`vt`, three-component `vn`, and `f` records. It ignores metadata
`o`, `g`, `s`, `mtllib`, `usemtl` (does not open material files);
other records, line continuations, vertex colors and optional extra position
or texture components are intentionally unsupported. Normal indices are
validated but normal vectors are not compared. For position-contract failure
it declines corner comparison rather than pretending to find a correspondence.
For topology failure it can report UVs on the unchanged oriented face subset.
It neither modifies the two input files nor reads textures.

This does not prove semantic vertex identity, especially with coincident
vertices; the caller must guarantee the reference ID convention. There is
no automatic correspondence after vertex reindexing, welding, retopology,
triangulation, positional edits, or transforms. This is not a generic mesh
or UV validator, overlap checker, UV repair tool, UDIM inventory check, or
exporter compatibility guarantee. A pass is agreement with the reference,
not evidence of beautiful or even valid UV layout.

## Evidence

The tests generate a two-face square with an intentional diagonal seam.
The candidate swaps just two corner assignments without changing positions,
faces or UV inventory; it must fail exactly two corner checks. Reverse the
UV table and reorder/rotate faces while preserving attachments, and it must
pass. Tests also cover relative indices before an extra UV record, missing
corners, reversed winding, changed topology, tolerance and malformed indices.

Optional native verification (Blender 4.3+, isolated synthetic scene):

```sh
blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 2 --python blender_uv_probe.py
```

This imports generated OBJ files using Blender's default Y-up/negative-Z
forward transform, no object/group splitting, then reads active UVs by
polygon loop and compares the unique fixture positions independent of
importer vertex ordering. Verified with Blender 4.3.2: permuted 0 changed,
swapped 2 changed, relative indices 0 changed, each with four unchanged
vertices and two unchanged faces. Python 3.12.16: 13 CLI tests passed.
No rendering, ZBrush, other DCC interoperability or Windows test was run.

Motivation (related user reports, not evidence of a particular exporter bug):
- [UV distortion after export/reimport following weld](https://www.reddit.com/r/blenderhelp/comments/120ymi2/)
- [UV-transfer problems following a ZBrush roundtrip](https://www.reddit.com/r/blender/comments/psy01m/)

These cases may change topology and are *not* promised to be fixed by this
gate. The narrow same-ID handoff check aims to catch silent attachment
changes before texture delivery.

References: [Wavefront OBJ format specification](https://paulbourke.net/dataformats/obj/obj_spec.pdf)
and [Blender Mesh API](https://docs.blender.org/api/current/bpy.types.Mesh.html).
Adjacent tools like [Autounwrapping](https://github.com/kai9987kai/Autounwrapping)
inspect, generate or repair an individual atlas; this checks a paired
approved-reference contract instead.
