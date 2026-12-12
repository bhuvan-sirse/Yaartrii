import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
const root = fileURLToPath(new URL(".", import.meta.url));
const python = process.env.YATRII_PYTHON || join(root, "backend/.venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const children = [];
let closing = false;
function stop(code) {
  if (closing) return;
  closing = true;
  for (const child of children) child.kill();
  process.exitCode = code;
}
function launch(cmd, args, cwd = root) {
  const child = spawn(cmd, args, { cwd, stdio: "inherit" });
  children.push(child);
  child.on("error", e => {console.error(e.message); stop(1);});
  child.on("exit", code => stop(code ?? 1));
}
process.on("SIGINT", () => stop(0));
process.on("SIGTERM", () => stop(0));
launch(process.execPath, ["catalogue/server.mjs"]);
launch(python, ["-m", "uvicorn", "backend.main:app", "--port", "8001"]);
launch(process.execPath, ["node_modules/next/dist/bin/next", "dev", "--hostname", "127.0.0.1", "--port", "3000"], join(root, "frontend"));
