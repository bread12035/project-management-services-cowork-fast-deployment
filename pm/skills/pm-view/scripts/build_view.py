#!/usr/bin/env python3
"""build_view.py：把資料庫目前的狀態做成單一 HTML 畫面（dist/view.html）。

資料以 <script id="pm-data" type="application/json"> 內嵌；畫面唯讀，修改走指令籃。
  python build_view.py            輸出 dist/view.html
  python build_view.py --out F    指定輸出
  python build_view.py --data     只印 pm-data JSON（除錯／測試用）
  python build_view.py --split    資料量過大時，另存 dist/view-data.json（畫面仍內嵌，供除錯／分批讀取）

主題與左右欄預設值來自 pm/config.json 的 theme／layout（本期只實作 ivory）。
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


def build(data):
    data = dict(data)
    data["config"] = dict(data.get("config") or {}, theme=common.theme(), layout=common.layout())
    shell = (ASSETS / "shell.html").read_text(encoding="utf-8")
    fm = (common.config().get("factory") or {})
    title = f"{fm.get('header_prefix', 'Coding Factory')}: {data['project']}"
    for key, val in (("__TITLE__", title), ("__CSS__", (ASSETS / "style.css").read_text(encoding="utf-8")),
                     ("__BASKET__", BASKET.read_text(encoding="utf-8")), ("__APP__", (ASSETS / "app.js").read_text(encoding="utf-8"))):
        shell = shell.replace(key, val)
    return shell.replace("__DATA__", dumps(data))      # 資料最後換，避免資料裡的 __XXX__ 被誤取代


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
        print(f"[警告] 內嵌資料超過 {SIZE_WARN // 1000} KB，載入會變慢；可考慮縮小 dream/notes 或 events 範圍", file=sys.stderr)
    if a.split:
        (out.parent / "view-data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "file": str(out), "bytes": out.stat().st_size, "rev": data["rev"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
