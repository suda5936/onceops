"""OpenAPI 파일 생성: python -m onceops.api.export <폴더>"""

import json
import sys
from pathlib import Path

from onceops.api.app import app as public
from onceops.gateway.app import app as gateway


def documents() -> dict[str, str]:
    return {
        name: json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        for name, app in {"openapi.json": public, "openapi-gateway.json": gateway}.items()
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    for name, text in documents().items():
        (target / name).write_text(text, encoding="utf-8")
