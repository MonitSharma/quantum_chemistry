"""Pure tests for the N2 Helios replication namespace."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_n2_spanning_helios import replication_stage_key


class ReplicationStageKeyTests(unittest.TestCase):
    def test_primary_stage_key_remains_backward_compatible(self):
        self.assertEqual(
            replication_stage_key("ideal", 500, None), "ideal_500"
        )

    def test_replication_gets_independent_manifest_namespace(self):
        self.assertEqual(
            replication_stage_key("noisy", 2000, "independent-02"),
            "noisy_2000__rep_independent-02",
        )

    def test_unsafe_replication_id_is_rejected(self):
        for value in ("../escape", "space label", "_leading", "x" * 65):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    replication_stage_key("ideal", 500, value)


if __name__ == "__main__":
    unittest.main()
