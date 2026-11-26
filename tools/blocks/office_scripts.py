"""Office Scripts for project tests (entwurf/OFFICE_SCRIPTS.md OS-3): check and run a script of
components/office-scripts/ from a test started with `ppp run`, with the Node and the TypeScript of VS Code.

    from office_scripts import check, run
    ran = run("components/office-scripts/read_orders.ts", {"tableName": "Orders"}, workbook="tests/orders.xlsx")
    assert ran["status"] == "ok", ran

run() gives the result of main (what the flow reads as body/result) and raises ScriptError when the check finds an
error or the script throws; check() gives the findings. Paths are relative to the project (PPP_PROJEKT).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ppplib import osts  # noqa: E402

PROJEKT = Path(os.environ.get("PPP_PROJEKT") or Path.cwd())


class ScriptError(AssertionError):
    pass


def _path(path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else PROJEKT / path


def check(script) -> list[dict]:
    """The findings of ppp osts check: dicts with level, rule, line, col and message."""
    return osts.check(_path(script))["findings"]


def run(script, params: dict | None = None, workbook=None, logs: list | None = None):
    """The result of main(workbook, …params) as Run script returns it. workbook: an .xlsx, .xlsm or .json file, or a
    dict in the format of ppp osts run; logs: a list that receives the console.log lines."""
    data = workbook if isinstance(workbook, dict) or workbook is None else osts.load_workbook(_path(workbook))
    response = osts.run(_path(script), params or {}, data)
    errors = [f for f in response["findings"] if f["level"] == "ERROR"]
    ran = response.get("run") or {}
    if errors or not ran.get("ran"):
        raise ScriptError(f"{Path(script).name} did not run: " + ("; ".join(
            f"{f['line']}:{f['col']} [{f['rule']}] {f['message']}" for f in errors[:5]) or ran.get("why", "")))
    if logs is not None:
        logs.extend(ran.get("logs", []))
    if ran.get("error"):
        err = ran["error"]
        raise ScriptError(f"Runtime error: Line {err.get('line')}: {err['message']}")
    return ran.get("result")
