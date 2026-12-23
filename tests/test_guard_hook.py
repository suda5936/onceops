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
        # 표의 `| bash |`는 파이프가 아니라 글이다
        "cat > a.md <<'EOF'\n| 셸 | bash |\nkubectl delete pod a\nEOF",
        "git commit -q -F - <<'EOF'\n제목\n\nDon't kubectl delete\nEOF",
        "which uv kubectl kind helm && python3 --version",
        # 하위 명령이 없어도 쓰기가 아닌 것이 분명하다
        "kubectl --help",
        "command -v kubectl",
        # 변수에 담거나 치환 앞에 적은 개발용 context도 실제로 쓰인다
        'K="kubectl --context kind-onceops-dev"; $K delete pod a',
        'kubectl --context kind-onceops-dev -n "$(cat ns.txt)" delete pod a',
        'python3 - <<\'EOF\'\nprint("""\nkubectl 명령은 context가 필요하다\n""")\nEOF',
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
        "flock f -c 'kubectl delete pod a'",
        "dash -c 'kubectl delete pod a'",
        "python3 -c \"import os; os.system('kubectl delete pod a')\"",
        "cat <<'EOF' | sudo -E bash\nkubectl delete pod a\nEOF",
        # 적은 글을 같은 호출에서 실행한다
        "cat > a.sh <<'EOF'\nkubectl delete pod a\nEOF\nbash a.sh",
        # 따옴표가 겹치거나 글 속에 따옴표와 #이 있어도 셸은 치환을 실행한다
        'out="$(kubectl -n "$NS" delete pod a 2>&1)"',
        """x="$(grep "it's" f)"; kubectl delete pod a; echo 'done'""",
        'gh pr comment 1 --body "`kubectl get pods`는 되고 #12처럼 `kubectl delete pod a`는 안 됨"',
        "cat <<EOF\ndon't $(kubectl get pods) # It's\n$(kubectl delete pod a)\nEOF",
        # here-document 본문의 #과 작은따옴표는 그냥 글자라 뒤의 치환이 실행된다
        "cat <<EOF\n$(kubectl get pods) # It's $(kubectl delete pod a)\nEOF",
        "cat <<EOF\n$(kubectl get pods) It's\n$(kubectl delete pod a) isn't\nEOF",
        # 동사를 알 수 없으면 읽기라고 확인할 수 없다
        'kubectl "$VERB" pod a',
        # 호출만 보고는 하위 명령을 읽을 수 없다
        'kubectl --context "$(kubectl config current-context)" delete pod a',
        'kubectl -n "$(cat ns.txt)" delete pod a',
        "kubectl -n `cat ns.txt` delete pod a",
        "$(which kubectl) delete pod a",
        "kubectl --kubeconfig=~/다운로드/prod.yaml delete pod a",
        'K="kubectl --context prod"; $K delete pod a',
        "echo delete pod a | xargs kubectl",
        # 글처럼 보이지만 셸이나 다른 프로그램이 실행한다
        'for c in "kubectl get pods" "kubectl delete pod a"; do eval "$c"; done',
        "cat <<EOF\nfor now don't run `kubectl delete pod a`, it's dangerous\nEOF",
        "cat > x.py <<'EOF'\nimport os; os.system('kubectl delete pod a')\nEOF\nuv run x.py",
        "cat > run <<'EOF'\nkubectl delete pod a\nEOF\nsudo ./run",
        "echo 'kubectl delete pod a' | su - deploy",
        r"printf 'a\nkubectl delete pod a\n' | bash",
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
