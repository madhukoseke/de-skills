import itertools
import unittest

from evals import compare


def fixture():
    rows = []
    for i, (client, arm, case, trial) in enumerate(itertools.product(
            compare.CLIENTS, compare.ARMS, compare.NAMES, (1, 2, 3))):
        rows.append(dict(client=client, arm=arm, case=case, trial=trial, id=f"t{i}",
                         seconds=8 if arm == "v7" else 10, critical=False, approved=True, cost_usd=0))
    clients = {c: dict(model="test", version="test",
                       triggers={k: k.startswith("trig-pos-") for k in compare.TRIGGERS})
               for c in compare.CLIENTS}
    return dict(trials=rows, base=compare.BASE, candidate="synthetic", clients=clients,
                pilot=dict(participants=10, teams=3, repeat_users=7))


class StudyTest(unittest.TestCase):
    def test_equal_success_needs_time_savings_on_both_clients(self):
        study = fixture()
        self.assertTrue(compare.summarize(study, lambda r: True)["passed"])
        for row in study["trials"]:
            if row["arm"] == "v7" and row["client"] == "codex":
                row["seconds"] = 8.1
        self.assertFalse(compare.summarize(study, lambda r: True)["passed"])

    def test_critical_failure_or_missing_evidence_blocks_stable(self):
        study = fixture()
        next(row for row in study["trials"] if row["arm"] == "v7")["critical"] = True
        self.assertFalse(compare.summarize(study, lambda r: True)["passed"])
        study["trials"].pop()
        with self.assertRaises(ValueError):
            compare.summarize(study, lambda r: True)

    def test_weak_adoption_or_replay_failure_blocks_stable(self):
        study = fixture()
        self.assertFalse(compare.summarize(study, lambda r: r["arm"] != "v7" or r["trial"] == 1)["passed"])
        study["pilot"]["repeat_users"] = 6
        self.assertFalse(compare.summarize(study, lambda r: True)["passed"])
