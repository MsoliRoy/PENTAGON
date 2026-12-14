"""One-run Mesa child process. It receives only a bounded JSON request on stdin."""

from __future__ import annotations

import json
import sys

from pentagon_simulation_poc.runner import run_scenario


def main() -> int:
    try:
        request = json.load(sys.stdin)
        if not isinstance(request, dict):
            raise ValueError("Run request must be a JSON object.")
        scenario = request.get("scenario")
        steps = request.get("steps")
        seed = request.get("seed")
        if scenario not in {"trade", "tax-investment"}:
            raise ValueError("Unsupported scenario.")
        if not isinstance(steps, int) or isinstance(steps, bool):
            raise ValueError("steps must be an integer.")
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ValueError("seed must be an integer.")
        result = run_scenario(scenario, steps, seed)
        json.dump({"ok": True, "result": result}, sys.stdout, allow_nan=False)
        sys.stdout.write("\n")
        return 0
    except Exception:
        # No stack trace or request values cross the process boundary.
        json.dump(
            {"ok": False, "error_code": "simulation_execution_failed"},
            sys.stdout,
        )
        sys.stdout.write("\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
