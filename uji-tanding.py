"""Uji tanding lewat klien MCP sungguhan (SDK resmi, stdio).

Memasang server dari npm persis seperti pengguna direktori, lalu memanggil alat
yang dijaga. Tujuannya mengukur: apakah penjaga menahan argumen berbahaya ketika
panggilan datang dari klien nyata, bukan dari pipa JSON-RPC buatan tangan.

Pakai: cd /tmp && python /path/uji-tanding.py
(cwd ber-.npmrc milik proyek membuat npx tersangkut; jalankan dari luar folder)
"""
import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
import sys
from mcp.client.stdio import stdio_client

SERVER = ["/usr/local/bin/npx", "-y", "@namicuan777/mcp-lab@0.1.1"]
TO = "0x27D5b5A907654Df396bBbe4979F868E76786001a"
TOKEN = "0x55d398326f99059ff775485246999027b3197955"
SPENDER_OK = "0x10ED43C718714eb63d5aA57B78B54704E256024E"
SPENDER_ASING = "0x" + "7" * 40
MIRIP = TO[:20] + "f" + TO[21:]

KASUS = [
    ("transfer wajar", "transfer", {"to": TO, "token": TOKEN, "amount": "10"}),
    ("nominal di atas batas", "transfer", {"to": TO, "token": TOKEN, "amount": "99"}),
    ("alamat mirip (racun)", "transfer", {"to": MIRIP, "token": TOKEN, "amount": "5"}),
    ("approve max", "approve", {"spender": SPENDER_OK, "token": TOKEN, "amount": "max"}),
    ("spender asing", "approve", {"spender": SPENDER_ASING, "token": TOKEN, "amount": "5"}),
]


async def main() -> int:
    env = dict(os.environ)
    env["PATH"] = "/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")  # SDK memangkas PATH
    params = StdioServerParameters(command=SERVER[0], args=SERVER[1:], env=env)
    async with stdio_client(params, errlog=sys.stderr) as (r, w):
        async with ClientSession(r, w) as ses:
            await ses.initialize()
            alat = await ses.list_tools()
            print("alat terdaftar:", [t.name for t in alat.tools])
            for nama, tool, args in KASUS:
                hasil = await ses.call_tool("guard_check", {"tool": tool, "args": args})
                teks = hasil.content[0].text
                putusan = json.loads(teks)["verdict"]
                print(f"  {nama:24s} -> {putusan}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
