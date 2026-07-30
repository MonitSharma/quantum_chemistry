from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_4fe4s_candidates import (
    complementary_trees,
    fcidump_header,
    maximum_spanning_tree,
)


class CandidateTopologyTests(unittest.TestCase):
    def test_maximum_tree_connects_every_vertex(self):
        matrix = np.array(
            [
                [0.0, 9.0, 1.0, 1.0],
                [9.0, 0.0, 8.0, 1.0],
                [1.0, 8.0, 0.0, 7.0],
                [1.0, 1.0, 7.0, 0.0],
            ]
        )
        tree = maximum_spanning_tree(matrix)
        self.assertEqual(tree, [(0, 1), (1, 2), (2, 3)])

    def test_complementary_trees_are_edge_disjoint_when_possible(self):
        rng = np.random.default_rng(7)
        matrix = rng.random((8, 8))
        matrix = matrix + matrix.T
        np.fill_diagonal(matrix, 0.0)
        trees = complementary_trees(matrix, count=3)
        self.assertTrue(all(len(tree) == 7 for tree in trees))
        edge_sets = [set(tree) for tree in trees]
        self.assertFalse(edge_sets[0] & edge_sets[1])
        self.assertFalse(edge_sets[0] & edge_sets[2])
        self.assertFalse(edge_sets[1] & edge_sets[2])

    def test_fcidump_identity_parser(self):
        with tempfile.TemporaryDirectory() as tempdir:
            path = Path(tempdir) / "FCIDUMP"
            path.write_text(
                " &FCI NORB=36, NELEC=54, MS2=0,\n ORBSYM=1,1,\n &END\n",
                encoding="utf-8",
            )
            self.assertEqual(
                fcidump_header(path), {"norb": 36, "nelec": 54, "ms2": 0}
            )


if __name__ == "__main__":
    unittest.main()
