"""격리된 kind 클러스터에서 장애를 주입하는 구현."""

from onceops.domain.models import CaseResult, Workflow


class KindReplayLab:
    """T-08. 평가용 앱을 사용하면 안 된다(scenarios/families.yaml의 train_app만 사용)."""

    def run(self, workflow: Workflow) -> list[CaseResult]:
        raise NotImplementedError("T-08")
