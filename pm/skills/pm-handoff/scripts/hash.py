#!/usr/bin/env python3
"""hash.py: normalise the text, then take the first 8 hex digits of its SHA-256. The same file on both sides (Cowork / Code); self-contained, standard library only.

Normalisation: UTF-8, strip the BOM, NFC; CRLF/CR -> LF; strip trailing spaces and tabs on every line; drop trailing blank lines and keep exactly one final LF (an empty file stays an empty string).
Usage: hash.py FILE...  |  hash.py --text (reads stdin)  |  --full prints all 64 digits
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
