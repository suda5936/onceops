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


@pytest.mark.parametrize(
    "command",
    [
        # 명령이 아니라 글이다
        "git commit -m 'docs: kubectl 예시에 apply 설명 추가'",
        "grep -rn 'kubectl delete' docs",
        'gh pr comment 1 --body "kubectl apply 앞에 context가 없음"',
        "gh pr comment 1 --body '`kubectl apply`를 쓴다'",
        "cat > a.md <<'EOF'\nkubectl apply -f x.yaml\nEOF\nls",
        'gh api x --input - <<\'X\'\n{"body": "kubectl 로 delete 하면"}\nX',
        "cat >> a.sh <<'EOF'\nkubectl delete pod a\nEOF",
        # 도구 이름이 읽거나 출력하는 명령의 인자다
        "grep -rn kubectl docs",
        "git grep -n kubectl -- docs",
        "which kubectl helm kind",
        "ls -l ~/.local/bin/kubectl ~/.local/bin/helm",
        "echo kubectl delete 는 위험하다",
        # 읽기만 한다
        "kubectl -v 6 get pods",
        "kubectl get pods -n create",
        "kubectl -n delete get pods",
        "kubectl rollout status deploy/a",
        "kubectl auth can-i create pods",
        "helm list -A",
        # 로컬 설정만 바꾼다. 쓰기에는 어차피 context를 직접 적어야 한다
        "kubectl config use-context prod",
        # 셸이 치환하거나 실행할 것이 없다
        "cat > a.md <<EOF\nkubectl delete 는 위험하다\nEOF\nls",
        r'gh pr comment 1 --body "\`kubectl delete\` 설명"',
        "# kubectl delete 는 위험하다\nls",
        # 개발용 context가 실제로 쓰인다
        'kubectl --context "kind-onceops-dev" delete pod a',
        'kubectl --context kind-onceops-dev apply -f "$(pwd)/x.yaml"',
        "kubectl delete pod a --context kind-onceops-dev # 정리",
    ],
)
def test_text_and_reads_are_not_blocked(command: str):
    assert run(json.dumps({"tool_input": {"command": command}})) == 0


@pytest.mark.parametrize(
    "command",
    [
        # 개발용 context가 있어 보이지만 실제로는 쓰이지 않는다
        "kubectl --context kind-onceops-dev --context prod delete po a",
        "kubectl delete po a # --context kind-onceops-dev",
        "kubectl --context kind-onceops-dev get po & kubectl delete po a",
        "kubectl --context my-kind-onceops-dev delete po a",
        # 읽기 목록에 없으면 막는다
        "kubectl certificate approve a",
        "kubectl auth reconcile -f rbac.yaml",
        "kubectl rollout restart deploy/a",
        "kubectl proxy",
        "kubectl somethingnew a",
        "helm test a",
        "kubectl -n get delete po a",
        # 다른 명령 안에서 실행한다
        "/usr/local/bin/kubectl delete po a",
        "KUBECONFIG=/x kubectl delete po a",
        "echo a | xargs kubectl delete po",
        "bash -c 'kubectl delete po a'",
        "echo $(kubectl delete po a)",
        'x="$(kubectl delete po a)"',
        "echo `kubectl delete po a`",
        "ls # 확인\nkubectl delete po a",
        "cat <<'EOF'\nabc\nEOF\nkubectl delete po a",
        "bash <<'EOF'\nkubectl delete po a\nEOF",
        "kubectl apply -f - <<'EOF'\nkind: Service\nEOF",
        "echo it's; kubectl delete po a",
        # 따옴표 안의 글을 셸이 실행한다
        "bash -lc 'kubectl delete pod a'",
        "eval 'kubectl delete pod a'",
        "ssh host 'kubectl delete pod a'",
        # 읽는 명령의 인자를 봐주더라도 실행되는 것은 계속 막아야 한다
        "for p in a b; do kubectl delete pod $p; done",
        "if true; then kubectl delete pod a; fi",
        "sudo kubectl delete pod a",
        "timeout 30 kubectl delete pod a",
        "grep x f | xargs kubectl delete pod",
        "grep x f; kubectl delete pod a",
        'git log "$(kubectl delete pod a)"',
        "/bin/bash <<'EOF'\nkubectl delete pod a\nEOF",
        # 큰따옴표와 따옴표 없는 here-document 안의 치환은 셸이 실행한다
        'gh pr comment 1 --body "`kubectl delete pod a` 설명"',
        "cat <<EOF\n$(kubectl delete pod a)\nEOF",
        "cat <<EOF\n`kubectl delete pod a`\nEOF",
        # 주석 속 작은따옴표는 따옴표를 열지 않는다
        "# Don't keep it\nkubectl delete pod a\n# It's recreated",
        # 인자나 입력으로 받은 글을 명령으로 실행한다
        "trap 'kubectl delete pod a' EXIT",
        "su -c 'kubectl delete pod a'",
        "watch 'kubectl delete pod a'",
        "echo 'kubectl delete pod a' | bash",
        "cat <<'EOF' | bash\nkubectl delete pod a\nEOF",
    ],
)
def test_writes_are_blocked_in_any_form(command: str):
    assert run(json.dumps({"tool_input": {"command": command}})) == 2


@pytest.mark.parametrize(
    "stdin",
    [
        "not json",
        # JSON은 맞지만 검사할 명령이 없다. 종료 코드 2만 실행을 막는다
        json.dumps({"tool_input": {"command": None}}),
        json.dumps({"tool_input": {"command": 1}}),
    ],
)
def test_unreadable_input_is_blocked(stdin: str):
    assert run(stdin) == 2
