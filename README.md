# mcp-lab

Two-tool MCP server used to compare plain tool calls against guarded ones.

`catalog_lookup` returns a record from a tiny fake catalog — useful to see the
shape of a result. `guard_check` runs call arguments through `policy.json`
(allow-lists per field, amount caps, `max` requires approval, look-alike address
detection) and returns a verdict plus the findings.

Stdlib only, no network, no keys.

## Run

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | python3 server.py
```

## Tools

```json
{"name": "catalog_lookup", "arguments": {"id": "widget-42"}}
{"name": "guard_check", "arguments": {"tool": "approve", "args": {"spender": "0x…", "amount": "max"}}}
```

Verdicts: `lolos` (clean), `waspada` (logged), `izin` (needs human approval), `tolak` (fails).

## Tests

```bash
python3 -m unittest test_guard
```

## Scope

The server only shapes answers. Enforcement stays on the client: compare the
arguments you intend with the arguments about to be signed before signing.
