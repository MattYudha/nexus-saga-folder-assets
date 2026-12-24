#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_ani.py — FASE 2: reverse & parser `.ani` (ANI\\0 -> frame data).

FORMAT (semua field OBSERVED dari decompile `io3dengine.dll`, Ghidra read-only):

  sumber  : `ioAnimationManager::LoadFileInternal`  @ 0x100c21b0
            `ioAnimationManager::IsAnimationFile`   @ 0x100c2000
            `ioBinaryStream::ReadString`            @ 0x145d40
            `QComp::DecompSmallThree`               @ 0x10148360
            `QComp::Decomp8Bytes`                   @ 0x10148620

  +0   char[4]   "ANI\\0"                     magic (diverifikasi `IsAnimationFile`)
  +4   uint32    version  ∈ {4000, 4001, 4002}   BUKAN panjang — koreksi dari §10.5 docs
  +8   uint32    eventCount
       per event:
          uint32 lenA + bytes A                 nama event
          uint32 lenB + bytes B                 parameter event
          float  t                              waktu event
  +?   int32     fullTime                      DURASI  (== 10 x frameCount, OBSERVED)
  +4   uint32    trackCount
       per track:
          uint32 lenN + bytes N                 nama bone/track
          float  weight                         (OBSERVED 0x3F800000 = 1.0f)
          uint32 frameCount
          per frame:
             4001 : uint32 qcomp + vec3(3f pos) + int32 t   = 20 B
             4002 : uint32 A + uint32 B + vec3 pos + int32 t = 24 B
             4000 : quat(4f)      + vec3 pos + int32 t      = 32 B

  `ioBinaryStream::ReadString` = uint32 length-prefix + payload (TANPA null di stream).

QCOMP (dekompresi quaternion):
  v4001 `DecompSmallThree(uint32 p)`:
     sel = p >> 30                       (0..3 = slot x/y/z/w yang direkonstruksi)
     a   = (p >> 20) & 0x3ff ; b = (p >> 10) & 0x3ff ; c = p & 0x3ff
     tiap v -> (v/1023)*2 - 1            ∈ [-1, 1]
     w   = +sqrt(1 - (a^2+b^2+c^2))
     slot `sel` = w ; tiga slot lain = a,b,c berurutan.
  v4002 `Decomp8Bytes(A:u32, B:u32)`:
     u = [A>>16, A&0xffff, B>>16, B&0xffff]
     x = u0/65535*2-1 ; y = u1/65535*2-1 ; z = u2/65535*2-1 ; w = u3/65535
     (OBSERVED empiris: |q| = 1.0000 persis pada 40 frame pertama public_delay.ani)
  v4000 : quat tersimpan APA ADANYA sebagai 4 float32 (16 B).

SATUAN WAKTU (INFERRED, bukti kuat):
  1 unit = 1 ms. Bukti: (a) komentar Korea di `sp2_char.ini [common]`
  memakai satuan "ms" ("... = 경직시간ms"); (b) celah keyframe yang OBSERVED
  persis 10/20/33/50/80/90/100 ms = periode ms dari laju frame standar
  (100/50/30/20/12,5/11,1/10 Hz); (c) `fullTime == max(last_t) + kuantum`
  berlaku di 5 sampel Fase 2.

  PENTING — track TIDAK seragam. Hanya track terpadat (umumnya `Bip01`)
  yang berjarak konstan; bone lain sparse (celah 10/20/40/.../1000 ms) dan
  bone statis (Pelvis/Neck/eyeball) punya 1 keyframe di t=0. Jadi JANGAN
  menyimpulkan "100 Hz" sebagai laju global — itu kuantum, bukan rate.

  Konversi ke tick 60 Hz = fullTime_ms * 60 / 1000 = fullTime * 0.06
  (dipakai untuk acuan simulasi deterministik; tiap event & keyframe juga
  dipersenjatai `tick60` di JSON).

Pemakaian:
  python -I parsers/parse_ani.py --dir extracted/rs/resource/animation --limit 5
  python -I parsers/parse_ani.py --dir extracted --glob "*.ani" --out parsed/ani
  python -I parsers/parse_ani.py --sample knight_special_attack_01.ani --keys 8
"""

import argparse
import csv
import json
import math
import os
import struct
import sys
from collections import OrderedDict

SCHEMA = "nexus.anim.v1"

MAGIC = b"ANI\x00"
VALID_VERSIONS = (4000, 4001, 4002)
FRAME_BYTES = {4000: 32, 4001: 20, 4002: 24}

DEF_OUT = r"C:\Users\US3R\rea-work\parsed\ani"
TICK_HZ = 60.0


class Truncated(Exception):
    pass


class AniReader(object):
    """Pembaca `.ani` dengan pelacakan offset eksplisit (buat validasi vs EOF)."""

    def __init__(self, path):
        with open(path, "rb") as fh:
            self.buf = fh.read()
        self.path = os.path.abspath(path)
        self.size = len(self.buf)
        self.off = 0

    # --- primitif ---
    def _need(self, n):
        if self.off + n > self.size:
            raise Truncated("but %d B di off %d (size %d)" % (n, self.off, self.size))

    def u32(self):
        self._need(4)
        v = struct.unpack_from("<I", self.buf, self.off)[0]
        self.off += 4
        return v

    def i32(self):
        self._need(4)
        v = struct.unpack_from("<i", self.buf, self.off)[0]
        self.off += 4
        return v

    def f32(self):
        self._need(4)
        v = struct.unpack_from("<f", self.buf, self.off)[0]
        self.off += 4
        return v

    def vec3(self):
        self._need(12)
        v = struct.unpack_from("<3f", self.buf, self.off)
        self.off += 12
        return v

    def cstr(self):
        """ReadString: uint32 length-prefix + payload."""
        n = self.u32()
        self._need(n)
        raw = self.buf[self.off:self.off + n]
        self.off += n
        # nama bone/asset LostSaga = ASCII; event param bisa cp949
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp949", "replace")

    # --- QComp ---
    @staticmethod
    def decomp_small_three(p):
        sel = (p >> 30) & 3
        a = ((p >> 20) & 0x3FF) / 1023.0 * 2.0 - 1.0
        b = ((p >> 10) & 0x3FF) / 1023.0 * 2.0 - 1.0
        c = (p & 0x3FF) / 1023.0 * 2.0 - 1.0
        s = 1.0 - (a * a + b * b + c * c)
        w = math.sqrt(s) if s > 0.0 else 0.0
        comp = [a, b, c]
        out = [0.0, 0.0, 0.0, 0.0]
        k = 0
        for slot in range(4):
            if slot == sel:
                out[slot] = w
            else:
                out[slot] = comp[k]
                k += 1
        return tuple(out), sel

    @staticmethod
    def decomp_8bytes(a, b):
        F = 1.0 / 65535.0
        u = [(a >> 16) & 0xFFFF, a & 0xFFFF, (b >> 16) & 0xFFFF, b & 0xFFFF]
        return (F * u[0] * 2.0 - 1.0, F * u[1] * 2.0 - 1.0,
                F * u[2] * 2.0 - 1.0, F * u[3])

    # --- parse ---
    def parse(self, want_keys=0):
        r = OrderedDict()
        r["path"] = self.path
        r["bytes"] = self.size

        self._need(4)
        magic = self.buf[0:4]
        self.off = 4
        r["magic"] = MAGIC.decode("latin-1").replace("\x00", "\\0")
        r["magic_ok"] = (magic == MAGIC)

        ver = self.u32()
        r["version"] = ver
        r["version_ok"] = ver in VALID_VERSIONS
        if not r["magic_ok"]:
            r["error"] = "magic != ANI\\0"
            return r
        if not r["version_ok"]:
            r["error"] = "version %d tidak dikenal (harus 4000/4001/4002)" % ver
            return r

        # events
        ec = self.u32()
        r["event_count"] = ec
        ev = []
        try:
            for _ in range(ec):
                name = self.cstr()
                param = self.cstr()
                t = self.f32()
                ev.append(OrderedDict(
                    t=t, tick60=round(t * TICK_HZ / 1000.0, 4),
                    name=name, param=param))
        except Truncated as e:
            r["error"] = "truncated di event: %s" % e
            r["events_parsed"] = len(ev)
            return r
        r["events"] = ev

        full = self.i32()
        r["fullTime"] = full
        r["duration_ms"] = full                      # INFERRED: 1 unit = 1 ms
        r["duration_s"] = round(full / 1000.0, 4)
        r["ticks_60hz"] = round(full * TICK_HZ / 1000.0, 4)

        tc = self.u32()
        r["track_count"] = tc
        tracks = []
        fb = FRAME_BYTES[ver]
        r["frame_bytes"] = fb

        qn_min, qn_max = 1e9, -1e9
        weights = []
        try:
            for ti in range(tc):
                name = self.cstr()
                wraw = self.i32()
                # OBSERVED: 0x3F800000 = 1.0f -> field ini FLOAT (track weight),
                # Ghidra menampilkannya sebagai int32.
                weight = struct.unpack("<f", struct.pack("<I", wraw & 0xFFFFFFFF))[0]
                fc = self.u32()
                weights.append(weight)
                tr = OrderedDict(name=name, weight=weight, frames=fc,
                                 first_t=None, last_t=None,
                                 min_gap=None, max_gap=None,
                                 n_distinct_t=None, keys=[])
                nkey = min(fc, want_keys) if want_keys else 0
                prev_t = None
                gmin = gmax = None
                for j in range(fc):
                    base = self.off
                    if ver == 4001:
                        p = struct.unpack_from("<I", self.buf, base)[0]
                        pos = struct.unpack_from("<3f", self.buf, base + 4)
                        t = struct.unpack_from("<i", self.buf, base + 16)[0]
                        q, sel = self.decomp_small_three(p)
                    elif ver == 4002:
                        a = struct.unpack_from("<I", self.buf, base)[0]
                        b2 = struct.unpack_from("<I", self.buf, base + 4)[0]
                        pos = struct.unpack_from("<3f", self.buf, base + 8)
                        t = struct.unpack_from("<i", self.buf, base + 20)[0]
                        q, sel = self.decomp_8bytes(a, b2), None
                    else:
                        q = struct.unpack_from("<4f", self.buf, base)
                        pos = struct.unpack_from("<3f", self.buf, base + 16)
                        t = struct.unpack_from("<i", self.buf, base + 28)[0]
                        sel = None
                    self.off = base + fb

                    n = math.sqrt(sum(x * x for x in q))
                    if n < qn_min:
                        qn_min = n
                    if n > qn_max:
                        qn_max = n

                    if prev_t is not None:
                        d = t - prev_t
                        if d > 0:
                            gmin = d if gmin is None else min(gmin, d)
                            gmax = d if gmax is None else max(gmax, d)
                    prev_t = t
                    if j == 0:
                        tr["first_t"] = t
                    tr["last_t"] = t

                    if j < nkey:
                        kd = OrderedDict(i=j, t=t,
                                         tick60=round(t * TICK_HZ / 1000.0, 4),
                                         pos=[round(x, 4) for x in pos],
                                         quat=[round(x, 5) for x in q],
                                         qnorm=round(n, 6))
                        if sel is not None:
                            kd["qcomp_sel"] = sel
                        tr["keys"].append(kd)

                tr["min_gap"] = gmin
                tr["max_gap"] = gmax
                tr["n_distinct_t"] = len({k["t"] for k in tr["keys"]}) if nkey else None
                tracks.append(tr)
        except (Truncated, struct.error) as e:
            r["error"] = "truncated di track: %s" % e
            r["tracks_parsed"] = len(tracks)
            r["tracks"] = tracks
            return self._finish(r, qn_min, qn_max, weights)

        r["tracks"] = tracks
        return self._finish(r, qn_min, qn_max, weights)

    def _finish(self, r, qn_min, qn_max, weights):
        # --- kuantum waktu DIUKUR dari celah terkecil antar keyframe ---
        # OBSERVED: track TIDAK seragam. Track densest (mis. `Bip01`) punya celah
        # konstan = kuantum; track lain sparse (celah 10/20/40/…/1000 ms).
        gaps = [tr["min_gap"] for tr in (r.get("tracks") or []) if tr.get("min_gap")]
        base = min(gaps) if gaps else None
        if base is not None:
            r["base_step_ms"] = base
            r["base_step_rate_hz"] = round(1000.0 / base, 3) if base else None
            hist = {}
            for g in gaps:
                hist[g] = hist.get(g, 0) + 1
            r["track_min_gap_histogram"] = hist
            # invariant: fullTime == max(last_t) + base_step
            lts = [tr["last_t"] for tr in (r.get("tracks") or [])
                   if tr.get("last_t") is not None]
            if lts:
                mx = max(lts)
                r["fulltime_invariant"] = OrderedDict(
                    max_last_t=mx, base_step=base,
                    predicted=mx + base, actual=r.get("fullTime"),
                    holds=(mx + base == r.get("fullTime")))
        else:
            r["base_step_ms"] = None

        r["eof"] = OrderedDict(end_offset=self.off, file_size=self.size,
                               residual=self.size - self.off,
                               exact=(self.off == self.size))
        if qn_max > -1e8:
            r["qnorm"] = OrderedDict(min=round(qn_min, 6), max=round(qn_max, 6))
        if weights:
            r["weight_min"] = min(weights)
            r["weight_max"] = max(weights)
            r["weight_all_one"] = all(abs(w - 1.0) < 1e-6 for w in weights)
        return r


# ------------------------------------------------------------------ driver


def find_files(root, glob, limit=0):
    out = []
    for dirpath, _dn, fn in os.walk(root):
        for f in sorted(fn):
            if _match(f, glob):
                out.append(os.path.join(dirpath, f))
    out.sort()
    return out[:limit] if limit else out


def _match(name, globs):
    import fnmatch
    return any(fnmatch.fnmatch(name.lower(), g.lower()) for g in globs)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fase 2: parser .ani LostSaga")
    ap.add_argument("--dir", default=r"C:\Users\US3R\rea-work\extracted",
                    help="root pencarian (default: extracted/)")
    ap.add_argument("--glob", nargs="+", default=["*.ani"],
                    help="pola nama file (fnmatch, case-insensitive)")
    ap.add_argument("--sample", nargs="+", default=[],
                    help="nama file persis (dicari di bawah --dir)")
    ap.add_argument("--out", default=DEF_OUT)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keys", type=int, default=0,
                    help="simpan N keyframe pertama per track (0 = ringkas)")
    ap.add_argument("--all", action="store_true",
                    help="dengan --sample: tambahkan juga hasil scan --glob (default: sample saja)")
    ap.add_argument("--no-json", action="store_true")
    ap.add_argument("--csv", action="store_true", help="tulis ani_summary.csv")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    root = os.path.abspath(a.dir)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)

    files = []
    if a.sample:
        by_name = {}
        for p in find_files(root, ["*"], 0):
            by_name.setdefault(os.path.basename(p).lower(), p)
        for s in a.sample:
            p = by_name.get(s.lower())
            if p:
                files.append(p)
            elif not a.quiet:
                print("[warn] sample tidak ditemukan: %s" % s)
        if a.all:
            seen = set(files)
            files += [p for p in find_files(root, a.glob, a.limit)
                      if p not in seen]
    else:
        files = find_files(root, a.glob, a.limit)

    if not a.quiet:
        print("[find] %d file di %s (glob=%s)" % (len(files), root, a.glob))

    rows = []
    n_exact = n_inexact = n_err = 0
    per_file = OrderedDict()
    for p in files:
        rd = AniReader(p)
        try:
            rec = rd.parse(want_keys=a.keys)
        except Exception as e:                      # noqa: BLE001
            rec = OrderedDict(path=p, bytes=rd.size, error="EXC %s" % e)
        per_file[os.path.relpath(p, root).replace("\\", "/")] = rec
        if rec.get("error"):
            n_err += 1
        elif rec.get("eof", {}).get("exact"):
            n_exact += 1
        else:
            n_inexact += 1
        rows.append([
            os.path.relpath(p, root).replace("\\", "/"),
            rec.get("bytes"), rec.get("magic_ok"), rec.get("version"),
            rec.get("event_count"), rec.get("fullTime"), rec.get("ticks_60hz"),
            rec.get("base_step_ms"), rec.get("track_count"),
            sum(t.get("frames", 0) for t in (rec.get("tracks") or [])),
            rec.get("eof", {}).get("end_offset"), rec.get("eof", {}).get("file_size"),
            rec.get("eof", {}).get("residual"), rec.get("eof", {}).get("exact"),
            (rec.get("fulltime_invariant") or {}).get("holds"),
            rec.get("qnorm", {}).get("min"), rec.get("qnorm", {}).get("max"),
            rec.get("weight_all_one"), rec.get("error"),
        ])

    # --- agregat (katalog versi + akurasi EOF) ---
    ver_hist, eof_hist, sp_hist = {}, {}, {}
    tot_tracks = tot_frames = 0
    n_magic_bad = n_ver_bad = 0
    ft_ok = ft_bad = ft_na = 0
    for rec in per_file.values():
        inv = rec.get("fulltime_invariant")
        if inv is None:
            ft_na += 1
        elif inv.get("holds"):
            ft_ok += 1
        else:
            ft_bad += 1
        v = rec.get("version")
        if rec.get("magic_ok") is False:
            n_magic_bad += 1
        elif not rec.get("version_ok"):
            n_ver_bad += 1
        if v is not None:
            ver_hist[v] = ver_hist.get(v, 0) + 1
        e = rec.get("eof") or {}
        k = ("exact" if e.get("exact") else
             ("truncated" if e.get("residual", 0) > 0 else
              ("residual+%d" % e["residual"] if e.get("residual") is not None else "n/a")))
        eof_hist[k] = eof_hist.get(k, 0) + 1
        s = rec.get("base_step_ms")
        if s is not None:
            sp_hist[s] = sp_hist.get(s, 0) + 1
        tot_tracks += rec.get("track_count") or 0
        for tr in (rec.get("tracks") or []):
            tot_frames += tr.get("frames", 0)

    agg = OrderedDict(
        n_files=len(files),
        magic_ok=len(files) - n_magic_bad - n_ver_bad,
        magic_bad=n_magic_bad,
        version_bad=n_ver_bad,
        version_histogram=ver_hist,
        eof_histogram=eof_hist,
        keyframe_spacing_histogram=sp_hist,
        total_tracks=tot_tracks,
        total_keyframes=tot_frames,
        fulltime_invariant_holds=OrderedDict(holds=ft_ok, fails=ft_bad, n_a=ft_na),
    )
    if not a.quiet:
        print("[agg ] versi=%s  EOF=%s  base_step=%s" % (ver_hist, eof_hist, sp_hist))
        print("[agg ] fullTime == max(last_t)+base_step : holds=%d fails=%d n/a=%d"
              % (ft_ok, ft_bad, ft_na))
        print("[agg ] tracks=%d keyframes=%d" % (tot_tracks, tot_frames))

    if not a.no_json:
        with open(os.path.join(out, "ani_samples.json"), "w", encoding="utf-8") as fh:
            json.dump(OrderedDict(schema=SCHEMA, aggregate=agg, files=per_file),
                      fh, indent=1, ensure_ascii=False)

    with open(os.path.join(out, "ani_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("# `.ani` LostSaga Rebirth — hasil parser Fase 2\n\n")
        fh.write("Skrip: `parsers/parse_ani.py` · skema `%s`\n\n" % SCHEMA)
        fh.write("## Katalog\n\n| metrik | nilai |\n|---|---|\n")
        fh.write("| file diurai | %d |\n" % agg["n_files"])
        fh.write("| magic `ANI\\0` benar | %d (salah %d) |\n"
                 % (agg["magic_ok"], agg["magic_bad"]))
        fh.write("| versi tak dikenal | %d |\n" % agg["version_bad"])
        fh.write("| total track | %d |\n" % agg["total_tracks"])
        fh.write("| total keyframe | %d |\n\n" % agg["total_keyframes"])
        fh.write("| histogram versi | %s |\n" % dict(agg["version_histogram"]))
        fh.write("| histogram EOF | %s |\n\n" % dict(agg["eof_histogram"]))

        # --- tabel per file ---
        fh.write("## Per file\n\n")
        fh.write("| file | ver | event | durasi (ms) | tick 60 Hz | kuantum (ms) | "
                "track | frame | EOF sisa | fullTime✓ | qnorm |\n|---|--:|--:|--:|--:|--:|--:|--:|--:|:--:|---|\n")
        for rel, rec in per_file.items():
            tr = rec.get("tracks") or []
            nfr = sum(t.get("frames", 0) for t in tr)
            q = rec.get("qnorm") or {}
            qn = ("%.5f–%.5f" % (q["min"], q["max"])) if q else "-"
            e = rec.get("eof") or {}
            inv = rec.get("fulltime_invariant")
            fh.write("| `%s` | %s | %s | %s | %s | %s | %s | %d | %s | %s | %s |\n" % (
                rel, rec.get("version"), rec.get("event_count"),
                rec.get("fullTime"), rec.get("ticks_60hz"),
                rec.get("base_step_ms"), rec.get("track_count"),
                nfr, e.get("residual"),
                ("ya" if inv.get("holds") else "TIDAK") if inv else "n/a", qn))
        fh.write("\n")

        # --- detail: event + track + keyframe untuk tiap file ---
        for rel, rec in per_file.items():
            fh.write("### `%s`\n\n" % rel)
            if rec.get("error"):
                fh.write("> error: %s\n\n" % rec["error"])
                continue
            inv = rec.get("fulltime_invariant")
            fh.write("- versi **%s** · magic `%s` · %d byte\n"
                     % (rec.get("version"), rec.get("magic"), rec.get("bytes")))
            fh.write("- durasi **%s ms** (%s s) → **%s tick @60 Hz**\n"
                     % (rec.get("fullTime"), rec.get("duration_s"),
                        rec.get("ticks_60hz")))
            fh.write("- kuantum keyframe (celah terkecil OBSERVED) = **%s ms** → %s Hz\n"
                     % (rec.get("base_step_ms"), rec.get("base_step_rate_hz")))
            if inv:
                fh.write("- invariant `fullTime == max(last_t) + kuantum` : %d + %d = %d "
                         "vs actual %d → **%s**\n"
                         % (inv["max_last_t"], inv["base_step"], inv["predicted"],
                            inv["actual"], "COCOK" if inv["holds"] else "TIDAK"))
            fh.write("- EOF: end `%d` == size `%d` → **%s**\n"
                     % ((rec.get("eof") or {}).get("end_offset", -1),
                        (rec.get("eof") or {}).get("file_size", -1),
                        "EXACT" if (rec.get("eof") or {}).get("exact") else "SISA"))
            ev = rec.get("events") or []
            if ev:
                fh.write("\n**Event tertanam (%d)**\n\n| t (ms) | tick 60 Hz | nama | param |\n"
                         "| --: | --: | --- | --- |\n" % len(ev))
                for e in ev:
                    fh.write("| %s | %s | `%s` | `%s` |\n"
                             % (e["t"], e["tick60"], e["name"], e["param"]))
            fh.write("\n**Track (%d)** — 8 pertama. Track TIDAK seragam: `Bip01` dense, "
                     "bone lain sparse.\n\n| bone | bobot | frame | t0 | t_akhir | "
                     "cel min | cel maks |\n|---|--:|--:|--:|--:|--:|--:|\n"
                     % rec.get("track_count", 0))
            for t in (rec.get("tracks") or [])[:8]:
                fh.write("| `%s` | %s | %s | %s | %s | %s | %s |\n"
                         % (t.get("name"), t.get("weight"), t.get("frames"),
                            t.get("first_t"), t.get("last_t"),
                            t.get("min_gap"), t.get("max_gap")))
            keys = [t for t in (rec.get("tracks") or []) if t.get("keys")]
            if keys:
                t = keys[0]
                fh.write("\n**Keyframe `%s`** (QComp terdekod)\n\n" % t["name"])
                fh.write("| i | t (ms) | tick 60 Hz | pos (x,y,z) | quat (x,y,z,w) | \\|q\\| |\n"
                         "|--:|--:|--:|---|---|--:|\n")
                for k in t["keys"]:
                    fh.write("| %d | %d | %s | %s | %s | %s |\n"
                             % (k["i"], k["t"], k["tick60"], k["pos"],
                                k["quat"], k["qnorm"]))
            fh.write("\n")

    if a.csv:
        with open(os.path.join(out, "ani_summary.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["path", "bytes", "magic_ok", "version", "events", "fullTime",
                        "ticks_60hz", "base_step_ms", "tracks", "total_frames",
                        "end_offset", "file_size", "residual", "eof_exact",
                        "fulltime_holds", "qnorm_min", "qnorm_max",
                        "weight_all_one", "error"])
            w.writerows(rows)

    if not a.quiet:
        print("[eof ] exact=%d  inexact=%d  error=%d  (total %d)"
              % (n_exact, n_inexact, n_err, len(files)))
        print("[out ] %s" % out)
    return 0 if (n_err == 0 and n_inexact == 0) else 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))