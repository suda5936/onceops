from collections import Counter

from conftest import ROOT
from onceops.experiments.matrix import MAIN, build, load

FAMILIES = load(ROOT / "scenarios/families.yaml")


def test_counts_match_spec():
    trials = build(FAMILIES)
    assert (len(FAMILIES.problems("train")), len(FAMILIES.problems("eval"))) == (10, 19)
    assert sum(t.condition in MAIN for t in trials) == 228
    assert len(set(trials)) == len(trials) == 342


def test_train_and_eval_do_not_overlap():
    assert not set(FAMILIES.problems("train")) & set(FAMILIES.problems("eval"))


def test_every_family_has_a_confusion_group():
    grouped = Counter(f for group in FAMILIES.confusion_groups.values() for f in group)
    assert grouped == Counter(FAMILIES.families.keys())
