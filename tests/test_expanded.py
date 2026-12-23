"""No downloads. Synthetic families and confusion counts only."""
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from turkish_morphology.data.expanded import allocation
from turkish_morphology.data.handoff import label_inventory


class ExpandedTests(TestCase):
    def test_assignment_preserves_roles_and_requires_known_bundles(self):
        groups = dict(train=list(map(str, range(8))), dev=["8", "9"], test=["10", "11"])
        rows = [dict(pair_id=str(i), root_type="real", morphemes=[str(j)],
                     features={k: v[j % len(v)] for k, v in label_inventory().items()})
                for i in range(36) for j in range(6)]
        result = allocation(rows, groups)
        self.assertEqual(result, allocation(rows[::-1], groups))
        for split, ids in groups.items():
            self.assertTrue(all(result[i] == split for i in ids))
        self.assertEqual([list(result.values()).count(k) for k in groups], [26, 5, 5])
        rows[60]["morphemes"] = ["unseen"]
        with self.assertRaisesRegex(ValueError, "bundle"):
            allocation(rows, groups)

    @skipUnless(find_spec("numpy"), "install probe extras")
    def test_bootstrap_drops_unsupported_draws_and_preserves_pairs(self):
        from turkish_morphology.analysis import bootstrap
        import numpy as np
        counts = np.zeros((2, 2, 2, 2, 2), dtype=int)
        for i in (0, 1):
            counts[:, 0, i, i, i] = 1
            counts[0, 1, i, i, 1-i] = 1
            counts[1, 1, i, i, i] = 1
        draws = np.array([[2, 0], [1, 1], [0, 2]])
        self.assertEqual(bootstrap(counts, draws),
                         dict(valid=1, missing=2, low=.5, high=.5))
        self.assertEqual(bootstrap(counts, draws[:1]),
                         dict(valid=0, missing=1, low=None, high=None))
