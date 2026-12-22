"""Offline tests for the short audit and the separate exploratory sample."""
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from turkish_morphology.publication.short_run import split_pairs
from turkish_morphology.publication.round_one import summarize


class ShortExplorationTests(TestCase):
    def test_skip_disputed_without_granting_approvals(self):
        pairs={str(i):dict(stratum="abc",count=i) for i in range(280)}
        report=dict(missing_by_reviewer={},outcomes={str(i):"unresolved" if i<21 else "accepted"
                                                      for i in range(93)})
        cfg=dict(seed=4821,design=dict(train=96,dev=24,test=120))
        groups, held, reserve=split_pairs(pairs,report,cfg)
        self.assertEqual(set(held),{str(i) for i in range(21)})
        self.assertEqual(len(reserve),19)
        self.assertEqual({k:len(v) for k,v in groups.items()},cfg["design"])
        self.assertEqual(set(held).union(reserve,*groups.values()),pairs.keys())
        self.assertEqual(len(report["outcomes"]),93)
        report["missing_by_reviewer"]["example"]=["1"]
        with self.assertRaises(ValueError):
            split_pairs(pairs,report,cfg)

    def test_summary_has_no_free_text(self):
        report=dict(outcomes={"a":"unresolved"},agreement={"x":dict(n=1,raw=0,kappa=None)},
                    digest="test",counts={},selected_rows=1,automatic_only_forms=58,
                    follow_up=["a"],sample_alert=True)
        result=summarize(dict(cards={"a":dict(rows=[1])}),
                         [[dict(decision="reject",reason="Kart · private")]],report)
        self.assertEqual(result["disputed_forms"],2)
        self.assertNotIn("private",str(result))

    @skipUnless(find_spec("sklearn") and find_spec("numpy"), "optional ML stack")
    def test_test_panel_replay(self):
        from turkish_morphology.publication.short_scores import panel_scores
        from turkish_morphology.publication.short_report import check_panel
        rows=[dict(id=str((p,s,i)),pair_id=str(p),root_type=s,features=dict(Case=c))
              for p in range(120) for s in ("real","nonce")
              for i,c in enumerate(("Nom","Acc","Dat","Loc","Abl","Gen")*5)]
        pred={r["id"]:r["features"]["Case"] for r in rows}
        indexed={i:pred[r["id"]] for i,r in enumerate(rows)}
        metrics=panel_scores(rows,list(range(len(rows))),indexed)
        self.assertEqual(check_panel(rows,pred,metrics),[0.]*120)
        pred[rows[0]["id"]]="Dat"
        with self.assertRaises(ValueError):
            check_panel(rows,pred,metrics)
        pred.pop(rows[0]["id"])
        with self.assertRaises(ValueError):
            check_panel(rows,pred,metrics)
