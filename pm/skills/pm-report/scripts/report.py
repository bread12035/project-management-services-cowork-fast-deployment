#!/usr/bin/env python3
"""report.py：計算完成率、階段進度、風險與下一步 → dist/report.json、dist/report.md（唯讀，不寫 db）。

  report.py [--print]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse, json
import common

import reportcore


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--print", action="store_true", help="只印出 Markdown，不寫檔")
    a = ap.parse_args(argv)
    cx = common.connect(); r = reportcore.compute(cx); cx.close()
    md = reportcore.to_markdown(r)
    if a.print:
        print(md); return 0
    out = common.root() / "dist"; out.mkdir(exist_ok=True)
    (out / "report.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.md").write_text(md, encoding="utf-8")
    print(json.dumps({"ok": True, "wrote": ["dist/report.json", "dist/report.md"], "completion": r["kpi"]["completion"], "risks": r["kpi"]["risks"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
