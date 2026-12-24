#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lsini.py — pembaca .ini LostSaga Rebirth yang aman-encoding.

Dipakai bersama oleh parser Fase 1 (parse_combat_ini.py) dan parser lain yang
membaca config `.ini`. Sengaja dipisah supaya reusable.

MASALAH ENCODING (OBSERVED, bukan asumsi):
  File `.ini` di `extracted/rs` HETEROGEN. Sebagian murni cp949 (Korea),
  sebagian UTF-8 yang SUDAH berisi U+FFFD tertanam (mis. 001_skill.ini punya
  98 run `EF BF BD`). Teks Korea cp949 praktis tidak pernah valid sebagai
  UTF-8 (lead byte 0xB0 + continuation 0xA1 => invalid), jadi urutan
  "UTF-8 strict dulu, baru cp949" cukup diskriminatif.

Urutan decode:  utf-8 strict  ->  cp949 strict  ->  cp949 replace  ->  latin-1 replace
Codec + jumlah U+FFFD dikembalikan supaya laporan bisa jujur soal berapa
banyak Korea yang selamat.
"""

import os
import re
import sys
from collections import OrderedDict

__all__ = ["decode_bytes", "read_text", "read_ini", "coerce", "IniFile"]

# ---------------------------------------------------------------- regex

_RE_SECTION = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_RE_KV = re.compile(r"^\s*([^=;#]+?)\s*=\s*(.*)$")
_RE_BANNER = re.compile(r";\s*[-=*/\s]*[/]\s*(.+?)\s*$")

_RE_F_SUFFIX = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)f$", re.IGNORECASE)
_RE_INT = re.compile(r"^[+-]?\d+$")
_RE_FLOAT = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


# ---------------------------------------------------------------- decode

def decode_bytes(b):
    """(text, codec, errors, n_replacement). Lihat docstring untuk alasan urutan."""
    for codec, errs in (("utf-8", "strict"), ("cp949", "strict"),
                        ("cp949", "replace"), ("latin-1", "replace")):
        try:
            t = b.decode(codec, errs)
            return t, codec, errs, t.count("\ufffd")
        except UnicodeDecodeError:
            continue
    t = b.decode("latin-1", "replace")
    return t, "latin-1", "replace", t.count("\ufffd")


def read_text(path):
    with open(path, "rb") as fh:
        b = fh.read()
    t, codec, errs, nfffd = decode_bytes(b)
    return {
        "path": os.path.abspath(path),
        "bytes": len(b),
        "codec": codec,
        "errors": errs,
        "n_replacement": nfffd,
        "text": t,
    }


# ---------------------------------------------------------------- coerce

def coerce(v):
    """'0.5f' -> 0.5 ; '2000' -> 2000 ; 'Box' -> 'Box' ; '' -> ''."""
    s = v.strip()
    if s == "":
        return ""
    m = _RE_F_SUFFIX.match(s)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return s
    if _RE_INT.match(s):
        try:
            return int(s)
        except ValueError:
            return s
    if _RE_FLOAT.match(s):
        try:
            return float(s)
        except ValueError:
            return s
    return s


# ---------------------------------------------------------------- INI

class IniFile(object):
    """Hasil baca satu .ini: sections OrderedDict + meta + banner label per section."""

    def __init__(self, path):
        info = read_text(path)
        self.path = info["path"]
        self.bytes = info["bytes"]
        self.codec = info["codec"]
        self.errors = info["errors"]
        self.n_replacement = info["n_replacement"]

        self.sections = OrderedDict()      # name -> OrderedDict(key -> value)
        self.order = []                    # urutan kemunculan section
        self.banner = {}                   # section -> label banner ';' terakhir
        self.key_note = {}                 # (section, key) -> komentar ';' tepat di atasnya
        self.disabled = []                 # (section, key, value, lineno) key yang di-comment-out
        self.comments = []                 # (lineno, text) untuk baris komentar
        self.n_keys = 0
        self.dup_keys = 0                  # key duplikat dalam section (last-wins)
        self.dups = []                     # (section, key) yang ter-duplikat
        self.bad_lines = []                # (lineno, text) yang tak ter-parse

        pending = []                       # label banner yang belum dipakai
        pending_notes = []                 # komentar yang belum dipakai
        lineno = 0
        cur = None
        for raw in info["text"].splitlines():
            lineno += 1
            line = raw.strip()
            if not line:
                continue
            if line.startswith(";") or line.startswith("#"):
                self.comments.append((lineno, line))
                mb = _RE_BANNER.match(line)
                if mb:
                    pending.append(mb.group(1))
                else:
                    body = line.lstrip(";# ").strip()
                    mk2 = _RE_KV.match(body)
                    if mk2 and "=" in body:
                        # baris komentar yang ISINYA `key = value` -> key yang DIMATIKAN,
                        # bukan catatan prosa untuk key berikutnya.
                        self.disabled.append(
                            (cur, mk2.group(1).strip(), coerce(mk2.group(2)), lineno))
                    else:
                        pending_notes.append(body)
                continue
            ms = _RE_SECTION.match(line)
            if ms:
                name = ms.group(1).strip()
                cur = name
                if name not in self.sections:
                    self.sections[name] = OrderedDict()
                    self.order.append(name)
                if pending:
                    self.banner[name] = "; ".join(pending)
                    pending = []
                pending_notes = []
                continue
            mk = _RE_KV.match(line)
            if mk and cur is not None:
                k = mk.group(1).strip()
                v = coerce(mk.group(2))
                d = self.sections[cur]
                if k in d:
                    self.dup_keys += 1
                    self.dups.append((cur, k))
                d[k] = v
                self.n_keys += 1
                if pending_notes:
                    self.key_note[(cur, k)] = " | ".join(pending_notes)
                pending_notes = []
                continue
            self.bad_lines.append((lineno, line))

    # --- akseshelper ---
    def get(self, section, key, default=None):
        return self.sections.get(section, {}).get(key, default)

    def note(self, section, key):
        """Komentar ';' yang tepat di atas `key` (sering menjelaskan satuan/rumus)."""
        return self.key_note.get((section, key))

    def section_names(self):
        return list(self.order)

    def meta(self):
        return {
            "path": self.path,
            "bytes": self.bytes,
            "codec": self.codec,
            "decode_errors": self.errors,
            "n_replacement": self.n_replacement,
            "n_sections": len(self.order),
            "n_keys": self.n_keys,
            "dup_keys": self.dup_keys,
            "n_disabled_keys": len(self.disabled),
            "n_bad_lines": len(self.bad_lines),
        }

    def __repr__(self):
        return "<IniFile %s sections=%d keys=%d codec=%s>" % (
            os.path.basename(self.path), len(self.order), self.n_keys, self.codec)


def read_ini(path):
    return IniFile(path)


# ---------------------------------------------------------------- CLI self-test

def _main(argv):
    if not argv:
        print(__doc__)
        return 0
    for p in argv:
        f = IniFile(p)
        print("%-55s %s" % (os.path.basename(p), f))
        print("    meta: %s" % f.meta())
        if f.banner:
            print("    banners: %s" % dict(list(f.banner.items())[:6]))
        notes = [(s, k, v) for (s, k), v in f.key_note.items()][:6]
        if notes:
            print("    key notes (contoh):")
            for s, k, v in notes:
                print("      [%s] %s = %r  # %s" % (s, k, f.get(s, k), v))
        if f.dups:
            print("    dups(%d): %s" % (len(f.dups), f.dups[:6]))
        if f.bad_lines:
            print("    bad_lines(%d): %s" % (len(f.bad_lines), f.bad_lines[:4]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(_main(sys.argv[1:]))