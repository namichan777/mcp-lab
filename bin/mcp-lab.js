#!/usr/bin/env node
// Pembungkus tipis: jalankan server python di sebelah berkas ini.
const { spawn } = require("node:child_process");
const { join } = require("node:path");
const srv = join(__dirname, "..", "server.py");
const p = spawn(process.env.PYTHON || "python3", [srv], { stdio: "inherit" });
p.on("exit", (c) => process.exit(c ?? 0));
