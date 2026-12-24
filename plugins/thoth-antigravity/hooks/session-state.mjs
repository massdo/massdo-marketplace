import { randomBytes } from "node:crypto";
import {
  appendFileSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  renameSync,
  rmdirSync,
  rmSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

export const stateRoot = () => path.join(tmpdir(), "thoth");

export function sessionDir(sessionId) {
  const safe = String(sessionId ?? "").replace(/[^A-Za-z0-9_-]/g, "_");
  return path.join(stateRoot(), safe === "" ? "sans-session" : safe);
}

export function agentStepFile(folder, agentId) {
  return path.join(folder, "agents", `${String(agentId).replace(/[^A-Za-z0-9_-]/g, "_")}.json`);
}

export function readJson(file, fallback) {
  try {
    return JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return fallback;
  }
}

export function readJsonStrict(file) {
  let raw;
  try {
    raw = readFileSync(file, "utf8");
  } catch (error) {
    return error?.code === "ENOENT" ? { status: "missing" } : { status: "invalid" };
  }
  try {
    return { status: "ok", value: JSON.parse(raw) };
  } catch {
    return { status: "invalid" };
  }
}

export function writeJson(file, value) {
  mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  const temporary = `${file}.${String(process.pid)}.tmp`;
  writeFileSync(temporary, JSON.stringify(value), { mode: 0o600 });
  renameSync(temporary, file);
}

function isPidDead(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return true;
  try {
    process.kill(pid, 0);
    return false;
  } catch (error) {
    return error?.code === "ESRCH";
  }
}

function tryPublishLock(candidate, lockDir) {
  try {
    renameSync(candidate, lockDir);
    return true;
  } catch {
    return false;
  }
}

function reclaimDeadMarkers(lockDir) {
  let entries;
  try {
    entries = readdirSync(lockDir);
  } catch {
    return false;
  }
  if (entries.length === 0) {
    try {
      rmdirSync(lockDir);
    } catch {
      return true;
    }
    return true;
  }
  let removedAny = false;
  let hasLiveOwner = false;
  for (const entry of entries) {
    const full = path.join(lockDir, entry);
    const ownerMatch = /^owner\.(\d+)\..+$/u.exec(entry);
    if (ownerMatch) {
      if (isPidDead(Number(ownerMatch[1]))) {
        try {
          unlinkSync(full);
          removedAny = true;
        } catch {
          continue;
        }
      } else {
        hasLiveOwner = true;
      }
    } else if (entry === "pid") {
      let raw;
      try {
        raw = readFileSync(full, "utf8").trim();
      } catch {
        continue;
      }
      if (/^\d+$/u.test(raw)) {
        if (isPidDead(Number(raw))) {
          try {
            unlinkSync(full);
            removedAny = true;
          } catch {
            continue;
          }
        } else {
          hasLiveOwner = true;
        }
      } else {
        hasLiveOwner = true;
      }
    } else {
      hasLiveOwner = true;
    }
  }
  if (!hasLiveOwner) {
    try {
      rmdirSync(lockDir);
    } catch {
      return removedAny;
    }
    return true;
  }
  return removedAny;
}

function prepareLockCandidate(name) {
  const root = stateRoot();
  mkdirSync(root, { recursive: true, mode: 0o700 });
  const lockDir = path.join(root, `${name}.lock`);
  const nonce = randomBytes(8).toString("hex");
  const markerName = `owner.${String(process.pid)}.${nonce}`;
  const staging = mkdtempSync(path.join(root, ".lock-"));
  const candidate = path.join(staging, "lock");
  return { lockDir, markerName, staging, candidate };
}

function releaseLock(lockDir, markerName) {
  try {
    unlinkSync(path.join(lockDir, markerName));
  } catch {
    void 0;
  }
  try {
    rmdirSync(lockDir);
  } catch {
    void 0;
  }
}

function acquireLockSync(name, { timeoutMs = 2000, pollMs = 20 } = {}) {
  const { lockDir, markerName, staging, candidate } = prepareLockCandidate(name);
  try {
    mkdirSync(candidate, { mode: 0o700 });
    writeFileSync(path.join(candidate, markerName), `${String(process.pid)}\n`, { mode: 0o600 });
    const deadline = Date.now() + Math.max(0, timeoutMs);
    const waitView = new Int32Array(new SharedArrayBuffer(4));
    for (;;) {
      if (tryPublishLock(candidate, lockDir)) return { lockDir, markerName };
      if (reclaimDeadMarkers(lockDir) && tryPublishLock(candidate, lockDir)) return { lockDir, markerName };
      const remaining = deadline - Date.now();
      if (remaining <= 0) return null;
      Atomics.wait(waitView, 0, 0, Math.min(pollMs, remaining));
    }
  } finally {
    rmSync(staging, { recursive: true, force: true });
  }
}

async function acquireLockAsync(name, { timeoutMs = 10_000, pollMs = 25 } = {}) {
  const { lockDir, markerName, staging, candidate } = prepareLockCandidate(name);
  try {
    mkdirSync(candidate, { mode: 0o700 });
    writeFileSync(path.join(candidate, markerName), `${String(process.pid)}\n`, { mode: 0o600 });
    const deadline = Date.now() + Math.max(0, timeoutMs);
    for (;;) {
      if (tryPublishLock(candidate, lockDir)) return { lockDir, markerName };
      if (reclaimDeadMarkers(lockDir) && tryPublishLock(candidate, lockDir)) return { lockDir, markerName };
      const remaining = deadline - Date.now();
      if (remaining <= 0) return null;
      await new Promise((resolve) => setTimeout(resolve, Math.min(pollMs, remaining)));
    }
  } finally {
    rmSync(staging, { recursive: true, force: true });
  }
}

export function tryWithLock(name, change, options = {}) {
  const held = acquireLockSync(name, options);
  if (held === null) return { acquired: false };
  try {
    return { acquired: true, value: change() };
  } finally {
    releaseLock(held.lockDir, held.markerName);
  }
}

export async function tryWithLockAsync(name, change, options = {}) {
  const held = await acquireLockAsync(name, options);
  if (held === null) return { acquired: false };
  try {
    return { acquired: true, value: await change() };
  } finally {
    releaseLock(held.lockDir, held.markerName);
  }
}

export function withLock(name, change, options = {}) {
  const result = tryWithLock(name, change, options);
  if (!result.acquired) {
    const error = new Error(`Lock unavailable: ${name}`);
    error.code = "LOCK_UNAVAILABLE";
    throw error;
  }
  return result.value;
}

export function answerOf(response) {
  if (typeof response === "string") {
    try {
      return JSON.parse(response);
    } catch {
      return null;
    }
  }
  if (Array.isArray(response)) {
    const text = response.find((block) => block?.type === "text")?.text;
    return text === undefined ? null : answerOf(text);
  }
  if (response && typeof response === "object") {
    if (typeof response.kind === "string") return response;
    if (response.structuredContent) return answerOf(response.structuredContent);
    if (response.content) return answerOf(response.content);
  }
  return null;
}

export function succeeded(response) {
  const answer = answerOf(response);
  return (
    answer !== null &&
    typeof answer === "object" &&
    !Array.isArray(answer) &&
    response?.isError !== true &&
    !(typeof answer.code === "string" && typeof answer.message === "string")
  );
}

export function flowMarks(folder) {
  try {
    return readFileSync(path.join(folder, "flows.jsonl"), "utf8")
      .split("\n")
      .flatMap((line) => {
        try {
          const mark = JSON.parse(line);
          return typeof mark?.at === "string"
            ? [
                {
                  at: Date.parse(mark.at),
                  flowId: mark.flowId,
                  stepIdx: Number.isInteger(mark.stepIdx) ? mark.stepIdx : null,
                },
              ]
            : [];
        } catch {
          return [];
        }
      });
  } catch {
    return [];
  }
}

export function markFlow(folder, flowId, at = new Date().toISOString(), stepIdx = null) {
  mkdirSync(folder, { recursive: true, mode: 0o700 });
  const entry = { at, flowId, ...(Number.isInteger(stepIdx) ? { stepIdx } : {}) };
  appendFileSync(path.join(folder, "flows.jsonl"), `${JSON.stringify(entry)}\n`, { mode: 0o600 });
}

export function compareFlowMarks(left, right) {
  if (left.stepIdx !== null && right.stepIdx !== null) return left.stepIdx - right.stepIdx;
  return left.at - right.at;
}

export function currentFlow(folder) {
  const marks = flowMarks(folder);
  const latest = marks.some((mark) => mark.stepIdx !== null) ? [...marks].sort(compareFlowMarks).at(-1) : marks.at(-1);
  const flowId = latest?.flowId;
  return typeof flowId === "string" ? flowId : null;
}

export const wasOnFlow = (folder) => flowMarks(folder).some((mark) => typeof mark.flowId === "string");

const LAST_REQUEST_FILE = "last-request.json";

export function maxRequestTimeMs(requests) {
  let max = -Infinity;
  for (const request of requests) {
    const ms = Date.parse(request?.at ?? "");
    if (Number.isFinite(ms) && ms > max) max = ms;
  }
  return max;
}

export function lastRequestTimeMs(folder) {
  if (typeof folder !== "string") return -Infinity;
  const raw = readJson(path.join(folder, LAST_REQUEST_FILE), null);
  const ms = typeof raw?.at === "string" ? Date.parse(raw.at) : Number.NaN;
  return Number.isFinite(ms) ? ms : -Infinity;
}

export function rememberLastRequestTime(folder, ms) {
  if (!Number.isFinite(ms)) return;
  writeJson(path.join(folder, LAST_REQUEST_FILE), { at: new Date(ms).toISOString() });
}

export async function readHookInput() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return {};
  }
}
