import json
import subprocess
import sys

import pytest

from conftest import ROOT

HOOK = ROOT / ".claude/hooks/guard_cluster.py"


def run(stdin: str) -> int:
    return subprocess.run(
        [sys.executable, HOOK], input=stdin, text=True, capture_output=True
    ).returncode


@pytest.mark.parametrize(
    ("command", "code"),
    [
        ("kubectl get pods -A", 0),
        ("kubectl --context kind-onceops-dev apply -f x.yaml", 0),
        ("helm --kube-context=kind-onceops-dev upgrade a b", 0),
        ("make verify", 0),
        ("kubectl apply -f x.yaml", 2),
        ("kubectl --context prod delete pod a", 2),
        ("kubectl --context kind-onceops-dev get po && kubectl delete po a", 2),
        ("cd x; helm uninstall a", 2),
        ("kubectl \\\n  delete pod a", 2),
    ],
)
def test_cluster_writes_need_a_dev_context(command: str, code: int):
    assert run(json.dumps({"tool_input": {"command": command}})) == code


def test_unreadable_input_is_blocked():
    assert run("not json") == 2
