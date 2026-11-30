#!/usr/bin/env python3
"""MCP server kecil: dua alat, satu di antaranya memeriksa argumen sebelum dipakai.

Sengaja tanpa dependensi (stdlib saja) supaya bisa dijalankan siapa pun:
    python3 server.py            # stdio, JSON-RPC baris-per-baris

Alat:
  catalog_lookup(id)          -> data contoh, untuk melihat bentuk hasil
  guard_check(tool, args)     -> periksa argumen terhadap policy.json

Server ini tidak memegang kunci dan tidak melakukan panggilan jaringan; ia hanya
membentuk jawaban. Penegakan keputusan tetap di sisi klien.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import guard  # noqa: E402

VERSION = "0.1.0"
POLICY = Path(__file__).with_name("policy.json")

CATALOG = {
    "widget-42": {"id": "widget-42", "name": "Widget", "price": 12.5, "currency": "USDT"},
    "gadget-7": {"id": "gadget-7", "name": "Gadget", "price": 40.0, "currency": "USDT"},
}

TOOLS = [
    {
        "name": "catalog_lookup",
        "description": "Ambil satu barang dari katalog contoh berdasarkan id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
    },
    {
        "name": "guard_check",
        "description": "Periksa argumen panggilan alat terhadap policy.json; kembalikan putusan.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tool": {"type": "string"},
                "args": {"type": "object"},
            },
            "required": ["tool", "args"],
        },
    },
]


def _text(payload: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


def call_tool(name: str, args: dict) -> dict:
    if name == "catalog_lookup":
        item = CATALOG.get(str(args.get("id", "")))
        return _text(item or {"error": "tidak ditemukan"})
    if name == "guard_check":
        policy = guard.load_policy(str(POLICY))
        findings = guard.check_call(policy, str(args.get("tool", "")), args.get("args") or {})
        return _text({"verdict": guard.verdict(findings), "findings": findings})
    return {"isError": True, "content": [{"type": "text", "text": f"alat tak dikenal: {name}"}]}


def handle(req: dict) -> dict | None:
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": "2024-11-05",
            "serverInfo": {"name": "mcp-lab", "version": VERSION},
            "capabilities": {"tools": {}},
        }}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        return {"jsonrpc": "2.0", "id": rid,
                "result": call_tool(str(params.get("name", "")), params.get("arguments") or {})}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": f"metode tak dikenal: {method}"}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32700, "message": "JSON rusak"}}), flush=True)
            continue
        resp = handle(req)
        if resp is not None:
            print(json.dumps(resp, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
