#!/usr/bin/env python3
"""hash.py：文字正規化後取 SHA-256 前 8 碼。兩邊（Cowork／Code）同一份，自成一體，只用標準函式庫。

正規化：UTF-8、去 BOM、NFC；CRLF/CR → LF；每行去行尾空白與 tab；去結尾空行並保證恰好一個結尾 LF（空檔為空字串）。
用法：hash.py FILE...  |  hash.py --text（讀 stdin）  |  --full 輸出完整 64 碼
"""
import hashlib
import sys
import unicodedata


def norm_text(s):
    s = unicodedata.normalize("NFC", s.lstrip("﻿"))
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = "\n".join(line.rstrip(" \t") for line in s.split("\n")).rstrip("\n")
    return s + "\n" if s else ""


def full_hash(text):
    return hashlib.sha256(norm_text(text).encode("utf-8")).hexdigest()


def short_hash(text):
    return full_hash(text)[:8]


def main(argv):
    full = "--full" in argv
    args = [a for a in argv if a != "--full"]
    if "--text" in args:
        text = sys.stdin.buffer.read().decode("utf-8")
        print(full_hash(text) if full else short_hash(text))
        return 0
    if not args:
        print(__doc__)
        return 2
    for a in args:
        with open(a, "rb") as f:
            text = f.read().decode("utf-8")
        h = full_hash(text) if full else short_hash(text)
        print(f"{h}  {a}" if len(args) > 1 else h)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
