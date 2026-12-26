import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
V = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
VT = ["vt 0 0", "vt .4 0", "vt .4 .4", "vt .6 .6", "vt 1 1", "vt .6 1"]
BASE = V + "\n".join(VT) + "\nf 1/1 2/2 3/3\nf 1/4 3/5 4/6\n"
PERM = V + "\n".join(VT[::-1]) + "\nf 3/2 4/1 1/3\nf 2/5 3/4 1/6\n"
SWAP = BASE.replace("f 1/4 3/5 4/6", "f 1/5 3/4 4/6")


class CliTests(unittest.TestCase):
    def run_audit(self, candidate, *args, reference=BASE):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.obj", Path(tmp)/"b.obj"
            a.write_text(reference)
            b.write_text(candidate)
            result = subprocess.run([sys.executable, str(ROOT/"obj_uv_corner_audit.py"),
                                     str(a), str(b), *args], capture_output=True, text=True)
            self.assertEqual(a.read_text(), reference)
            self.assertEqual(b.read_text(), candidate)
            return result.returncode, json.loads(result.stdout)

    def test_identical(self):
        code, r = self.run_audit(BASE)
        self.assertEqual((code, r["compared_corners"]), (0, 6))

    def test_reindexed_uv_and_face_permutation(self):
        code, r = self.run_audit(PERM)
        self.assertEqual((code, r["changed_uv_corners"]), (0, []))

    def test_swap_identical_uv_inventory(self):
        code, r = self.run_audit(SWAP)
        self.assertEqual(code, 1)
        self.assertEqual([x["vertex"] for x in r["changed_uv_corners"]], [1, 3])
        self.assertTrue(r["topology_contract_ok"])

    def test_negative_indices_at_face(self):
        candidate = V + "\n".join(VT) + "\nf -4/-6 -3/-5 -2/-4\nf -4/-3 -2/-2 -1/-1\nvt 9 9\nv 8 8 8\n"
        # Extra v breaks position contract; extra vt does not.
        self.assertEqual(self.run_audit(candidate)[0], 1)
        self.assertEqual(self.run_audit(candidate.removesuffix("v 8 8 8\n"))[0], 0)

    def test_missing_uv(self):
        code, r = self.run_audit(BASE.replace("1/4", "1"))
        self.assertEqual((code, len(r["missing_uv_corners"])), (1, 1))

    def test_winding(self):
        code, r = self.run_audit(BASE.replace("f 1/4 3/5 4/6", "f 1/4 4/6 3/5"))
        self.assertEqual((code, r["reversed_faces"]), (1, [[1, 3, 4]]))
        self.assertEqual(r["changed_uv_corners"], [])

    def test_position_contract(self):
        code, r = self.run_audit(SWAP.replace("v 1 0 0", "v 1.1 0 0"))
        self.assertEqual((code, r["position_mismatches"], r["compared_corners"]), (1, [2], 0))

    def test_topology(self):
        code, r = self.run_audit(BASE.replace("f 1/4 3/5 4/6", "f 2/4 3/5 4/6"))
        self.assertEqual((code, r["missing_faces"], r["added_faces"]), (1, [[1, 3, 4]], [[2, 3, 4]]))

    def test_tolerance(self):
        updated = BASE.replace("vt .4 0", "vt .4000011 0")
        self.assertEqual(self.run_audit(updated)[0], 1)
        self.assertEqual(self.run_audit(updated, "--uv-tolerance", ".000002")[0], 0)

    def test_duplicate_reverse(self):
        code, r = self.run_audit(BASE + "f 3/3 2/2 1/1\n")
        self.assertEqual(code, 2)
        self.assertIn("duplicate", r["error"])

    def test_bad_indices(self):
        for replacement in ("0/1", "1/0", "1/7", "-5/1", "1/-7", "1//", "1/1/1"):
            with self.subTest(replacement=replacement):
                self.assertEqual(self.run_audit(BASE.replace("1/1", replacement))[0], 2)

    def test_bad_reference_and_nonfinite(self):
        self.assertEqual(self.run_audit(BASE, reference=BASE.replace("1/1", "1"))[0], 2)
        self.assertEqual(self.run_audit(BASE.replace("vt .4 0", "vt nan 0"))[0], 2)
        self.assertEqual(self.run_audit(BASE, "--uv-tolerance", "nan")[0], 2)

    def test_normals_and_metadata(self):
        a = BASE.replace("f 1/1", "vn 0 0 1\ng x\nusemtl x\nf 1/1/1")
        self.assertEqual(self.run_audit(a)[0], 0)

if __name__ == "__main__":
    unittest.main()
