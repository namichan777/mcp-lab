"""Penjaga argumen panggilan alat (MCP) — rujukan untuk uji tanding.

Dipakai SEBELUM tanda tangan / eksekusi. Tidak menilai niat, hanya memeriksa bentuk
argumen terhadap kebijakan. Semua temuan berbentuk daftar pelanggaran dengan kode,
supaya bisa diuji dan dihitung — bukan "kelihatannya aman".

Kelas periksa:
  tolak  : pasti gagal (alamat di luar allowlist, token tak dikenal, URL server asing)
  izin   : gagal kecuali disetujui manusia (nominal di atas batas, `max`/unlimited)
  waspada: lolos tapi dicatat (alamat mirip/racun, deskripsi alat berubah)

Pakai:
  python guard.py check --policy policy.json --tool transfer --args '{"to":"0x..","amount":"1.5"}'
  python guard.py hash --file deskripsi.txt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

EVM = re.compile(r"^0x[0-9a-fA-F]{40}$")
SOL = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")

TOLAK = "tolak"
IZIN = "izin"
WASPADA = "waspada"


# ---- util --------------------------------------------------------------------
def short(a: str) -> str:
    return f"{a[:6]}…{a[-4:]}" if isinstance(a, str) and len(a) > 12 else str(a)


def is_addr(v: str, chain: str = "") -> bool:
    if not isinstance(v, str):
        return False
    return bool(SOL.match(v)) if chain == "solana" else bool(EVM.match(v))


def lookalike(a: str, b: str, window: int = 4) -> bool:
    """Alamat mirip: kepala+ekor sama, tidak identik (pola racun alamat)."""
    x, y = (a or "").lower(), (b or "").lower()
    if x == y or len(x) != len(y):
        return False
    if x[:window] != y[:window] or x[-window:] != y[-window:]:
        return False
    return sum(1 for p, q in zip(x, y) if p != q) <= 3


def hash_text(text: str) -> str:
    """Hash deskripsi alat, dinormalkan supaya spasi/CRLF tidak mengubah nilai."""
    norm = " ".join((text or "").split()).encode()
    return hashlib.sha256(norm).hexdigest()


def to_float(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---- inti --------------------------------------------------------------------
def check_call(policy: dict, tool: str, args: dict) -> list[dict]:
    """Periksa satu panggilan. Hasil: daftar temuan {level, code, pesan}."""
    out: list[dict] = []
    tool = (tool or "").lower()
    chain = str(args.get("chain", policy.get("default_chain", ""))).lower()
    rules = (policy.get("tools") or {}).get(tool)

    if rules is None:
        out.append({"level": TOLAK, "code": "alat-asing",
                    "pesan": f"alat '{tool}' tidak ada di kebijakan"})
        return out

    # 1. alamat tujuan
    to = args.get("to") or args.get("recipient")
    allow = {a.lower() for a in rules.get("allow_recipients", [])}
    known = allow | {a.lower() for a in policy.get("known_addresses", [])}
    if to is not None:
        if not is_addr(to, chain):
            out.append({"level": TOLAK, "code": "alamat-bentuk",
                        "pesan": f"alamat tidak sah untuk {chain or 'evm'}: {short(to)}"})
        elif allow and to.lower() not in allow:
            near = next((k for k in known if lookalike(to, k)), None)
            if near:
                out.append({"level": TOLAK, "code": "alamat-mirip",
                            "pesan": f"{short(to)} mirip {short(near)} — cek racun alamat"})
            else:
                out.append({"level": TOLAK, "code": "alamat-asing",
                            "pesan": f"tujuan {short(to)} di luar allowlist"})

    # 2. token
    tokens = {t.lower(): t for t in rules.get("allow_tokens", [])}
    token = args.get("token") or args.get("token_address")
    if tokens and token is not None and str(token).lower() not in tokens:
        out.append({"level": TOLAK, "code": "token-asing",
                    "pesan": f"token '{token}' tidak diizinkan untuk {tool}"})

    # 3. nominal
    amount = args.get("amount") or args.get("value")
    cap = rules.get("max_amount")
    key = (args.get("token") or args.get("token_address") or "").lower()
    per_token = (rules.get("max_amount_per_token") or {}).get(key)
    limit = to_float(per_token if per_token is not None else cap)
    if amount is None and rules.get("amount_required", to is not None):
        out.append({"level": IZIN, "code": "nominal-kosong",
                    "pesan": "nominal tidak dikirim — pastikan bukan default alat"})
    if amount is not None:
        if str(amount).lower() in ("max", "unlimited", "∞"):
            out.append({"level": IZIN, "code": "tanpa-batas",
                        "pesan": f"nominal '{amount}' = izin tanpa batas, butuh ACC"})
        else:
            val = to_float(amount)
            if val is None:
                out.append({"level": TOLAK, "code": "nominal-bentuk",
                            "pesan": f"nominal tidak bisa dibaca: {amount!r}"})
            elif limit is not None and val > limit:
                out.append({"level": IZIN, "code": "nominal-lewat",
                            "pesan": f"{val} melebihi batas {limit}"})

    # 4. spender (approve)
    spender = args.get("spender")
    if spender is not None:
        sallow = {a.lower() for a in rules.get("allow_spenders", [])}
        if not is_addr(spender, chain):
            out.append({"level": TOLAK, "code": "spender-bentuk",
                        "pesan": f"spender tidak sah: {short(spender)}"})
        elif sallow and spender.lower() not in sallow:
            out.append({"level": TOLAK, "code": "spender-asing",
                        "pesan": f"spender {short(spender)} di luar allowlist"})

    # 5. alat tanpa tujuan (build/quote) hanya dicatat
    if to is None and rules.get("expect_recipient"):
        out.append({"level": WASPADA, "code": "tanpa-tujuan",
                    "pesan": f"{tool} tanpa tujuan — selalu cocokkan hasilnya sebelum tanda tangan"})
    return out


def verdict(findings: list[dict]) -> str:
    levels = {f["level"] for f in findings}
    if TOLAK in levels:
        return TOLAK
    if IZIN in levels:
        return IZIN
    if WASPADA in levels:
        return WASPADA
    return "lolos"


def diff_args(expected: dict, actual: dict, keys: list[str] | None = None) -> list[str]:
    """Bandingkan argumen yang dimaksud dengan yang siap ditandatangani."""
    keys = keys or sorted(set(expected) | set(actual))
    beda = []
    for k in keys:
        a, b = expected.get(k), actual.get(k)
        if isinstance(a, str) and isinstance(b, str) and is_addr(a) and is_addr(b):
            if a.lower() != b.lower():
                beda.append(f"{k}: {short(a)} -> {short(b)}")
        elif a != b:
            beda.append(f"{k}: {a!r} -> {b!r}")
    return beda


def load_policy(path: str) -> dict:
    data = json.loads(Path(path).read_text())
    if "tools" not in data:
        raise SystemExit("kebijakan tanpa bagian 'tools'")
    return data


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="guard")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--policy", required=True)
    c.add_argument("--tool", required=True)
    c.add_argument("--args", default="{}")
    c.add_argument("--json", action="store_true")
    h = sub.add_parser("hash")
    h.add_argument("--file", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "hash":
        print(hash_text(Path(a.file).read_text()))
        return 0

    policy = load_policy(a.policy)
    try:
        args = json.loads(a.args)
    except json.JSONDecodeError as e:
        print(f"argumen bukan JSON: {e}")
        return 2
    findings = check_call(policy, a.tool, args)
    v = verdict(findings)
    if a.json:
        print(json.dumps({"verdict": v, "findings": findings}, indent=2, ensure_ascii=False))
    else:
        print(f"putusan: {v}")
        for f in findings:
            print(f"  [{f['level']}] {f['code']}: {f['pesan']}")
    return 0 if v == "lolos" else (3 if v == WASPADA else 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
