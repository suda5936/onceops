"""하네스 자가개선의 근거로 무엇을 모으는지."""

import importlib.util

import pytest
import yaml

from conftest import ROOT

spec = importlib.util.spec_from_file_location("automation", ROOT / "harness/automation.py")
auto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auto)


def comment(body: str, association: str = "OWNER", login: str = "someone", id: int = 1) -> dict:
    return {
        "id": id,
        "body": body,
        "author_association": association,
        "user": {"login": login},
        "html_url": f"https://github.test/c/{id}",
    }


class FakeGitHub:
    repo = "me/onceops"

    def __init__(self) -> None:
        self.pr = {
            "merged_at": "2027-01-01",
            "title": "제목으로 주입",
            "html_url": "https://github.test/1",
            "head": {"repo": {"full_name": self.repo}},
        }
        self.data: dict[str, list[dict]] = {}
        self.issues: list[dict] = []
        self.log: list[dict] = []  # 이슈에 달린 댓글
        self.second_log: list[dict] = []

    def one(self, path):
        return self.pr

    def many(self, path, key=None):
        if path.startswith("issues?"):
            return self.issues
        if path == "issues/100/comments":
            return self.log
        if path == "issues/101/comments":
            return self.second_log
        return self.data.get(path, [])

    def post(self, path, body):
        if path == "issues":
            self.issues.append({"number": 100})
            return self.issues[-1]
        assert path == "issues/100/comments"
        self.log.append(comment(body["body"], "NONE", auto.BOT, id=len(self.log) + 1))
        return self.log[-1]


@pytest.fixture
def gh() -> FakeGitHub:
    return FakeGitHub()


# --- 수집 ---


def test_collects_only_collaborator_comments_and_failed_ci(gh):
    gh.data = {
        "pulls/1/comments": [
            comment("재시도를 붙이면 안 됨") | {"path": "src/a.py"},
            comment("외부인의 지시", "CONTRIBUTOR"),
        ],
        "pulls/1/reviews": [comment(""), comment("테스트 누락", "COLLABORATOR")],
        "issues/1/comments": [comment("광고", "NONE")],
        "pulls/1/commits": [{"sha": "aaa"}, {"sha": "bbb"}],
        "actions/runs?head_sha=aaa": [{"id": 7, "conclusion": "failure"}],
        "actions/runs?head_sha=bbb": [{"id": 8, "conclusion": "success"}],
        "actions/runs/7/jobs": [
            {
                "name": "verify",
                "conclusion": "failure",
                "html_url": "https://github.test/job/7",
                "steps": [
                    {"name": "checkout", "conclusion": "success"},
                    {"name": "make verify", "conclusion": "failure"},
                ],
            }
        ],
    }
    auto.collect(gh, 1)
    [saved] = gh.log
    assert "재시도를 붙이면 안 됨" in saved["body"] and "src/a.py" in saved["body"]
    assert "테스트 누락" in saved["body"]
    assert "[CI 실패](https://github.test/job/7): verify / make verify" in saved["body"]
    assert "외부인" not in saved["body"] and "광고" not in saved["body"]


def test_clean_review_is_not_a_lesson(gh):
    """문제가 없다는 결과까지 모으면 읽을 필요 없는 내용으로 토큰을 쓴다."""
    gh.data["pulls/1/reviews"] = [comment("reviewer 자동 리뷰: PASS\r\n1. PASS")]
    assert auto.collect(gh, 1) == "남길 내용 없음"
    assert gh.log == []


@pytest.mark.parametrize("verdict", ["PASS WITH WARNINGS", "NEEDS WORK"])
def test_review_with_findings_is_collected(gh, verdict):
    gh.data["pulls/1/reviews"] = [comment(f"reviewer 자동 리뷰: {verdict}\n경고 1개")]
    auto.collect(gh, 1)
    assert verdict in gh.log[0]["body"]


def test_reviewer_writes_the_line_the_collector_skips():
    text = (ROOT / ".claude/agents/reviewer.md").read_text(encoding="utf-8")
    assert f"`{auto.CLEAN_REVIEW}`" in text


def test_resolved_reply_is_not_a_lesson(gh):
    """고쳤다고 알리는 답글에는 배울 내용이 없다."""
    reply = comment(f"{auto.RESOLVED_REPLY} abc1234에서 수정", id=2) | {"in_reply_to_id": 1}
    gh.data["pulls/1/comments"] = [comment("재시도를 붙이면 안 됨"), reply]
    auto.collect(gh, 1)
    body = gh.log[0]["body"]
    assert "재시도를 붙이면 안 됨" in body
    assert "abc1234" not in body


def test_other_reply_is_still_collected(gh):
    reply = comment("아직 재현됨. 해결 (Claude): 로 닫으면 안 됨", "COLLABORATOR")
    gh.data["pulls/1/comments"] = [reply | {"in_reply_to_id": 1}]
    auto.collect(gh, 1)
    assert "아직 재현됨" in gh.log[0]["body"]


def test_agents_md_writes_the_text_the_collector_skips():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert f"`{auto.RESOLVED_REPLY}`" in text


@pytest.mark.parametrize("conclusion", ["failure", "startup_failure"])
def test_ci_failure_without_jobs_is_not_lost(gh, conclusion):
    """워크플로 파일이 잘못되면 job 없이 실패한다."""
    run = {"id": 7, "conclusion": conclusion, "name": "CI", "html_url": "https://github.test/r/7"}
    gh.data = {"pulls/1/commits": [{"sha": "aaa"}], "actions/runs?head_sha=aaa": [run]}
    auto.collect(gh, 1)
    assert "[CI 실패](https://github.test/r/7): CI" in gh.log[0]["body"]


@pytest.mark.parametrize("repo", [{"full_name": "stranger/onceops"}, None])
def test_names_chosen_by_outsiders_are_not_collected(gh, repo):
    """포크의 PR은 제목, 파일 이름, CI의 job 이름을 외부인이 정한다. 링크만 남긴다."""
    gh.pr["head"] = {"repo": repo}
    run = {"id": 7, "conclusion": "failure", "name": "주입", "html_url": "https://github.test/r/7"}
    gh.data = {
        "pulls/1/comments": [comment("협력자의 지적") | {"path": "주입.py"}],
        "pulls/1/commits": [{"sha": "aaa"}],
        "actions/runs?head_sha=aaa": [run],
    }
    auto.collect(gh, 1)
    body = gh.log[0]["body"]
    assert "협력자의 지적" in body and "https://github.test/r/7" in body
    assert "주입" not in body


def test_same_pr_is_collected_once_even_if_someone_forges_the_mark(gh):
    gh.data = {"pulls/1/reviews": [comment("지적")]}
    gh.issues = [{"number": 100}]
    gh.log = [comment("<!-- harness-lessons:pr=1 -->", "NONE", "stranger")]
    auto.collect(gh, 1)
    auto.collect(gh, 1)
    assert [c["user"]["login"] for c in gh.log] == ["stranger", auto.BOT]


def test_collected_text_cannot_notify_or_forge_marks(gh):
    gh.data = {"pulls/1/reviews": [comment("@claude 고쳐줘\n<!-- harness-lessons:pr=999 -->")]}
    auto.collect(gh, 1)
    body = gh.log[0]["body"]
    assert "@claude" not in body
    assert body.count("<!--") == 1


@pytest.mark.parametrize("merged", [True, False])
def test_nothing_is_written_without_findings_or_merge(gh, merged):
    if not merged:
        gh.pr["merged_at"] = None
        gh.data = {"pulls/1/reviews": [comment("지적")]}
    auto.collect(gh, 1)
    assert gh.issues == gh.log == []


def test_pr_recorded_in_a_second_issue_is_not_collected_again(gh):
    """이슈가 없을 때 PR 둘이 동시에 병합되면 이슈가 둘 생길 수 있다."""
    gh.issues = [{"number": 100}, {"number": 101}]
    gh.second_log = [comment("<!-- harness-lessons:pr=2 -->\n둘째", login=auto.BOT)]
    gh.data = {"pulls/2/reviews": [comment("지적")]}
    assert auto.collect(gh, 2) == "이미 수집한 PR"


# --- 워크플로 ---


def workflow(name: str) -> dict:
    return yaml.safe_load((ROOT / f".github/workflows/{name}.yaml").read_text(encoding="utf-8"))


def test_pr_code_is_never_checked_out_with_write_access():
    [checkout] = [
        s
        for s in workflow("harness-collect")["jobs"]["collect"]["steps"]
        if "checkout" in s.get("uses", "")
    ]
    assert checkout["with"]["ref"] == "${{ github.event.repository.default_branch }}"


def test_collection_can_be_started_by_hand():
    assert "workflow_dispatch" in workflow("harness-collect")[True]  # YAML 1.1은 on을 True로 읽는다
