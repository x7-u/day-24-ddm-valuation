"""Day 24. DDM orchestrator."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from dataclasses import dataclass, field
from typing import Any

from ddm_ai import DdmCommentary, commentary as draft_commentary
from ddm_maths import DdmResult, compute, sensitivity_table
from ddm_schema import DdmInput, parse_inputs

log = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    run_id: str
    inputs: DdmInput
    result: DdmResult
    sensitivity: dict | None = None
    commentary: DdmCommentary | None = None
    elapsed_ms: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "inputs": self.inputs.to_dict(),
            "result": self.result.to_dict(),
            "sensitivity": _json_safe(self.sensitivity),
            "commentary": self.commentary.to_dict() if self.commentary else None,
            "elapsed_ms": self.elapsed_ms,
            "warnings": self.warnings,
        }


def _json_safe(obj):
    """Replace inf/nan with None for JSON serialisation."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, float):
        if math.isinf(obj) or math.isnan(obj):
            return None
        return obj
    return obj


def _deterministic_run_id(inp: DdmInput) -> str:
    d = inp.to_dict()
    d.pop("notes", None)
    blob = json.dumps(d, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


def analyse(raw: dict[str, Any] | DdmInput, *,
            skip_ai: bool = False,
            api_key: str | None = None,
            model: str | None = None,
            run_id: str | None = None) -> AnalysisResult:
    t0 = time.monotonic()
    inp = raw if isinstance(raw, DdmInput) else parse_inputs(raw)
    rid = run_id or _deterministic_run_id(inp)
    res = compute(inp)
    sens = sensitivity_table(inp)

    com: DdmCommentary | None = None
    if skip_ai:
        from ddm_ai import fallback_commentary
        com = fallback_commentary(res)
    else:
        com = draft_commentary(res, api_key=api_key, model=model)

    elapsed = int((time.monotonic() - t0) * 1000)
    warnings = list(res.warnings)
    if com and com.warnings:
        warnings.extend(com.warnings)
    return AnalysisResult(
        run_id=rid, inputs=inp, result=res,
        sensitivity=sens, commentary=com,
        elapsed_ms=elapsed, warnings=warnings,
    )
