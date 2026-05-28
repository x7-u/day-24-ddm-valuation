"""Day 24. CLI entry."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chart import render_all
from csv_writer import write_commentary_csv, write_sensitivity_csv, write_stages_csv
from excel_writer import write_workbook
from pipeline import analyse


def main() -> int:
    p = argparse.ArgumentParser(description="Day 24. DDM CLI.")
    p.add_argument("input")
    p.add_argument("--out-dir", default=str(HERE / "outputs"))
    p.add_argument("--skip-ai", action="store_true")
    args = p.parse_args()
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    out = analyse(raw, skip_ai=args.skip_ai)
    out_dir = Path(args.out_dir)
    charts = render_all(out.result, out.sensitivity,
                          out_dir / "charts" / out.run_id)
    xlsx = write_workbook(out, out_dir, charts=charts)
    write_stages_csv(out.result, out_dir / "csv" / f"stages_{out.run_id}.csv")
    write_sensitivity_csv(out.sensitivity,
        out_dir / "csv" / f"sensitivity_{out.run_id}.csv")
    if out.commentary:
        write_commentary_csv(out.commentary,
            out_dir / "csv" / f"commentary_{out.run_id}.csv")
    print(f"OK -> {xlsx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
