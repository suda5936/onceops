"""병합된 PR의 리뷰 지적과 CI 실패를 이슈에 모은다 (T-13). LLM을 쓰지 않는다.

모인 내용은 improve-harness 스킬이 읽는다. 표준 라이브러리와 gh CLI만 쓴다.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any, Protocol

# 교훈을 모으는 이슈에만 붙인다. 다른 이슈에도 있으면 번호가 가장 작은 이슈에 모인다.
LABEL = "actor/onceops"
BOT = "github-actions[bot]"
COLLABORATORS = {"OWNER", "MEMBER", "COLLABORATOR"}
# reviewer가 문제를 찾지 못했을 때의 첫 줄. .claude/agents/reviewer.md와 같아야 한다(테스트로 확인).
CLEAN_REVIEW = "reviewer 자동 리뷰: PASS"
# 고친 뒤 스레드에 다는 답글의 첫머리. AGENTS.md와 같아야 한다(테스트로 확인).
RESOLVED_REPLY = "해결 (Claude):"
FAILED = {"failure", "timed_out", "startup_failure"}
EXCERPT = 600
MAX_ITEMS = 60
MARK = re.compile(r"<!-- harness-lessons:pr=(\d+) -->")


class GitHub(Protocol):
    repo: str

    def one(self, path: str) -> dict[str, Any]: ...

    def many(self, path: str, key: str | None = None) -> list[dict[str, Any]]: ...

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]: ...


class GhCli:
    def __init__(self, repo: str) -> None:
        self.repo = repo

    def one(self, path: str) -> dict[str, Any]:
        return self._run(path)

    def many(self, path: str, key: str | None = None) -> list[dict[str, Any]]:
        pages = self._run(path, "--paginate", "--slurp")
        return [item for page in pages for item in (page[key] if key else page)]

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._run(path, "--method", "POST", "--input", "-", stdin=json.dumps(body))

    def _run(self, path: str, *args: str, stdin: str | None = None) -> Any:
        command = ["gh", "api", f"repos/{self.repo}/{path}", *args]
        done = subprocess.run(command, input=stdin, text=True, stdout=subprocess.PIPE, check=True)
        return json.loads(done.stdout)


# --- 수집 -----------------------------------------------------------------------


def collect(gh: GitHub, number: int) -> str:
    pr = gh.one(f"pulls/{number}")
    if not pr["merged_at"]:
        return "병합되지 않은 PR이라 수집하지 않음"
    if number in collected(gh):
        return "이미 수집한 PR"
    # 포크의 PR은 제목, 파일 이름, CI의 job 이름을 외부인이 정한다. 이 이슈는 나중에 LLM이
    # 읽으므로 협력자가 쓴 댓글과 링크만 남긴다.
    own = (pr["head"]["repo"] or {}).get("full_name") == gh.repo
    items = [*review_items(gh, number, own), *ci_items(gh, number, own)]
    if not items:
        return "남길 내용 없음"
    issue = min(lessons_issues(gh), default=None)
    if issue is None:
        body = "병합된 PR의 리뷰 지적과 CI 실패를 자동으로 모은다. improve-harness 스킬이 읽는다."
        created = gh.post("issues", {"title": "하네스 교훈 모음", "body": body, "labels": [LABEL]})
        issue = created["number"]
    shown = items[:MAX_ITEMS]
    if len(items) > len(shown):
        shown.append(f"- 그 밖에 {len(items) - len(shown)}개는 PR에서 확인")
    title = f"### [PR {number}]({pr['html_url']})"
    text = "\n".join([f"<!-- harness-lessons:pr={number} -->", title, "", *shown])
    gh.post(f"issues/{issue}/comments", {"body": text})
    return f"이슈 {issue}에 {len(items)}개 기록"


def merged_prs(gh: GitHub, sha: str) -> list[int]:
    """커밋을 들여온 PR 번호. PR 없이 올린 커밋이면 비어 있다."""
    return [pr["number"] for pr in gh.many(f"commits/{sha}/pulls")]


def review_items(gh: GitHub, number: int, own: bool) -> list[str]:
    items = []
    for source in (f"pulls/{number}/comments", f"pulls/{number}/reviews"):
        items += [("리뷰", c) for c in gh.many(source)]
    items += [("댓글", c) for c in gh.many(f"issues/{number}/comments")]
    result = []
    for kind, comment in items:
        # 공개 저장소에서는 누구나 댓글을 쓸 수 있으므로 협력자가 쓴 것만 받는다.
        trusted = comment["author_association"] in COLLABORATORS
        body = comment.get("body") or ""
        text = plain(body, EXCERPT)
        clean = body.split("\n")[0].strip() == CLEAN_REVIEW
        if trusted and text and not clean and not body.startswith(RESOLVED_REPLY):
            where = f" `{plain(comment['path'], 200)}`" if own and comment.get("path") else ""
            result.append(f"- [{kind}]({comment['html_url']}){where}: {text}")
    return result


def ci_items(gh: GitHub, number: int, own: bool) -> list[str]:
    """강제 push로 사라진 커밋의 실패와, 다시 실행해 성공한 실패는 찾지 못한다."""
    result = []
    for commit in gh.many(f"pulls/{number}/commits"):
        for run in gh.many(f"actions/runs?head_sha={commit['sha']}", "workflow_runs"):
            if run["conclusion"] not in FAILED:
                continue
            jobs = gh.many(f"actions/runs/{run['id']}/jobs", "jobs")
            # 워크플로 파일이 잘못되면 job 없이 실패하므로 실행 자체를 남긴다.
            for item in [j for j in jobs if j["conclusion"] in FAILED] or [run]:
                steps = [s["name"] for s in item.get("steps", []) if s["conclusion"] in FAILED]
                where = ": " + plain(" / ".join([item["name"], *steps]), 200) if own else ""
                result.append(f"- [CI 실패]({item['html_url']}){where}")
    return result


def plain(text: str, limit: int) -> str:
    """한 줄로 줄이고, 알림(@)과 이 스크립트의 표시(<!--)로 해석되지 않게 한다."""
    line = " ".join(text.split())
    line = line if len(line) <= limit else line[:limit] + "…"
    return line.replace("<", "&lt;").replace("@", "@\u200b")


# --- 이슈 -----------------------------------------------------------------------


def lessons_issues(gh: GitHub) -> list[int]:
    """닫힌 이슈도 포함한다. 처리하기 전에 닫아도 모은 내용이 사라지지 않게 하기 위해서다."""
    found = gh.many(f"issues?state=all&labels={LABEL}")
    return sorted(i["number"] for i in found if "pull_request" not in i)


def collected(gh: GitHub) -> set[int]:
    """이미 모은 PR 번호. 다른 사람이 같은 표시를 써도 이 자동화가 남긴 댓글만 믿는다."""
    comments = [c for i in lessons_issues(gh) for c in gh.many(f"issues/{i}/comments")]
    marks = [MARK.match(c["body"]) for c in comments if c["user"]["login"] == BOT]
    return {int(m[1]) for m in marks if m}


# --- 명령 -----------------------------------------------------------------------


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int, nargs="?", help="없으면 GITHUB_SHA를 들여온 PR을 모은다")
    args = parser.parse_args(argv)
    gh = GhCli(os.environ["GITHUB_REPOSITORY"])
    numbers = [args.pr] if args.pr else merged_prs(gh, os.environ["GITHUB_SHA"])
    for number in numbers:
        print(f"PR {number}: {collect(gh, number)}")
    if not numbers:  # PR 없이 올린 커밋이 아니라면 수집을 놓친 것이다
        print(f"커밋 {os.environ['GITHUB_SHA']}을 들여온 PR을 찾지 못함")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
