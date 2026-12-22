from pathlib import Path

import pytest
import yaml

from onceops.domain.models import Workflow, WorkflowStatus

ROOT = Path(__file__).parents[1]


@pytest.fixture
def selector_workflow() -> Workflow:
    data = yaml.safe_load((ROOT / "workflows/wrong-service-selector.yaml").read_text())
    return Workflow.model_validate(data | {"status": WorkflowStatus.VERIFIED})
