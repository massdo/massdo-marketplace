import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  chmodSync,
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";

export const VERSION = "22.23.5";

function script(file, body) {
  writeFileSync(file, `#!/bin/sh\n${body}`);
  chmodSync(file, 0o700);
}

export function fakeNode(file, version = VERSION) {
  mkdirSync(path.dirname(file), { recursive: true });
  script(
    file,
    `if [ "$1" = --version ]; then echo v${version}; exit 0; fi\nprintf '%s\\n' "$1"\n/bin/cat\nexit "\${THOTH_TEST_NODE_EXIT:-0}"\n`,
  );
}

export function workstation({ os = "Darwin", cpu = "arm64" } = {}) {
  const root = mkdtempSync(path.join(tmpdir(), "thoth-node-sh-"));
  const bin = path.join(root, "bin");
  const home = path.join(root, "home with spaces");
  const plugin = path.join(root, "plugin root");
  mkdirSync(bin);
  mkdirSync(home);
  mkdirSync(path.join(plugin, "hooks"), { recursive: true });
  if (existsSync(path.join(import.meta.dirname, "node.sh")))
    copyFileSync(path.join(import.meta.dirname, "node.sh"), path.join(plugin, "hooks", "node.sh"));
  script(path.join(bin, "uname"), `case "$1" in -s) echo ${os} ;; -m) echo ${cpu} ;; esac\n`);
  script(
    path.join(bin, "curl"),
    [
      'printf \'%s\\n\' "$*" >> "$THOTH_TEST_ROOT/curl.log"',
      "for a; do last=$a; done",
      'case "$last" in',
      '  *"/plugin/node?platform="*)',
      '    [ -f "$THOTH_TEST_ROOT/given-delay" ] && sleep "$(cat "$THOTH_TEST_ROOT/given-delay")"',
      '    [ -f "$THOTH_TEST_ROOT/given" ] || exit 7; cat "$THOTH_TEST_ROOT/given" ;;',
      "  https://nodejs.org/*)",
      '    [ -f "$THOTH_TEST_ROOT/download-delay" ] && sleep "$(cat "$THOTH_TEST_ROOT/download-delay")"',
      '    [ -f "$THOTH_TEST_ROOT/download-exit" ] && exit "$(cat "$THOTH_TEST_ROOT/download-exit")"',
      '    out=""; prev=""; for a; do [ "$prev" = -o ] && out=$a; prev=$a; done',
      '    cat "$THOTH_TEST_ROOT/archive" > "$out" ;;',
      "esac",
      "",
    ].join("\n"),
  );
  const thoth = path.join(home, ".local", "share", "thoth");
  const station = {
    root,
    bin,
    home,
    plugin,
    nodeSh: path.join(plugin, "hooks", "node.sh"),
    privateNode: path.join(thoth, "node", "bin", "node"),
    status: path.join(thoth, "node.status"),
    lock: path.join(thoth, "node.lock"),
    part: path.join(thoth, `node-v${VERSION}-darwin-arm64.tar.xz.part`),
    env: (extra = {}) => ({
      HOME: home,
      PATH: `${bin}:/usr/bin:/bin`,
      THOTH_TEST_ROOT: root,
      CLAUDE_PLUGIN_OPTION_SERVER_URL: "http://localhost:8080/",
      THOTH_SERVER_URL: "",
      PLUGIN_DATA: "",
      THOTH_NODE_WAIT: "0",
      ...extra,
    }),
    give(version = VERSION, sha = archiveSha) {
      writeFileSync(path.join(root, "given"), `${version} ${sha}\n`);
    },
    curlCalls: () =>
      existsSync(path.join(root, "curl.log"))
        ? readFileSync(path.join(root, "curl.log"), "utf8").trim().split("\n")
        : [],
    statusLine: () => (existsSync(station.status) ? readFileSync(station.status, "utf8").trim() : null),
    run(args, { input = "", env = {} } = {}) {
      return spawnSync("/bin/sh", [station.nodeSh, ...args], { input, encoding: "utf8", env: station.env(env) });
    },
    command(command, { input = "", env = {} } = {}) {
      return spawnSync("/bin/sh", ["-c", command], {
        input,
        encoding: "utf8",
        env: { ...station.env(env), CLAUDE_PLUGIN_ROOT: plugin },
      });
    },
    async settle(result = () => true) {
      for (let waited = 0; waited < 15_000; waited += 100) {
        if (!existsSync(station.lock) && result()) return;
        await sleep(100);
      }
      throw new Error("the installation in the background did not end");
    },
  };
  const packageDir = path.join(root, "package");
  fakeNode(path.join(packageDir, `node-v${VERSION}-darwin-arm64`, "bin", "node"));
  const archive = path.join(root, "archive");
  const tar = spawnSync("tar", ["-cJf", archive, "-C", packageDir, `node-v${VERSION}-darwin-arm64`]);
  if (tar.status !== 0) throw new Error(`tar: ${tar.stderr}`);
  const archiveSha = createHash("sha256").update(readFileSync(archive)).digest("hex");
  after(async () => {
    await station.settle().catch(() => {});
    rmSync(root, { recursive: true, force: true });
  });
  return station;
}

export function livingProcess() {
  const child = spawn("sleep", ["60"], { stdio: "ignore" });
  after(() => child.kill());
  return child;
}

export async function deadPid() {
  const child = spawn("true", [], { stdio: "ignore" });
  await new Promise((resolve) => child.on("exit", resolve));
  return child.pid;
}

export function holdLock(station, pid) {
  mkdirSync(station.lock, { recursive: true });
  writeFileSync(path.join(station.lock, "pid"), `${String(pid)}\n`);
}
