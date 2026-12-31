#!/usr/bin/env python3
"""build_html.py: turn the current database state into a single HTML view (dist/view.html).

The data is embedded as <script id="pm-data" type="application/json">; the view is read-only and every change goes through the basket.
  python build_html.py            write dist/view.html
  python build_html.py --out F    choose the output file
  python build_html.py --data     print the pm-data JSON only (debugging / tests)
  python build_html.py --split    also save dist/view-data.json (the view still embeds it; for debugging / chunked reading)

Theme and the default left/right column state come from theme / layout in pm/config.json (only ivory is implemented).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import common      # noqa: E402
import viewdata    # noqa: E402

ASSETS = HERE.parent / "assets"
BASKET = HERE.parents[1] / "pm-basket" / "assets" / "basket.js"


def dumps(data):
    s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


SIZE_WARN = 1_500_000


def with_config(data):
    return dict(data, config=dict(data.get("config") or {}, theme=common.theme(), layout=common.layout()))


def build(data):
    data = with_config(data)
    fm = (common.config().get("factory") or {})
    return render(data, f"{fm.get('header_prefix', 'Project Management')}: {data['project']}")


def build_all(multi):
    """One page for several projects: {"order": [...], "projects": {id: data}}."""
    multi = dict(multi, projects={k: with_config(v) for k, v in multi["projects"].items()})
    return render(multi, "Project Management")


def render(data, title):
    shell = (ASSETS / "shell.html").read_text(encoding="utf-8")
    for key, val in (("__TITLE__", title), ("__CSS__", (ASSETS / "style.css").read_text(encoding="utf-8")),
                     ("__BASKET__", BASKET.read_text(encoding="utf-8")), ("__APP__", (ASSETS / "app.js").read_text(encoding="utf-8"))):
        shell = shell.replace(key, val)
    return shell.replace("__DATA__", dumps(data))      # data is replaced last so that __XXX__ inside the data is not substituted


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out"); ap.add_argument("--data", action="store_true"); ap.add_argument("--split", action="store_true")
    a = ap.parse_args()
    cx = common.connect()
    try:
        data = viewdata.build_data(cx)
    finally:
        cx.close()
    if a.data:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    out = Path(a.out) if a.out else common.root() / "dist" / "view.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    html = build(data)
    out.write_text(html, encoding="utf-8", newline="\n")
    if len(dumps(data).encode("utf-8")) > SIZE_WARN:
        print(f"[warning] embedded data is over {SIZE_WARN // 1000} KB and will load slowly; consider shrinking the events range or the request source previews", file=sys.stderr)
    if a.split:
        (out.parent / "view-data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "file": str(out), "bytes": out.stat().st_size, "rev": data["rev"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
