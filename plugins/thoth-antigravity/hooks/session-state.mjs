import { appendFileSync, mkdirSync, readFileSync, renameSync, rmdirSync, writeFileSync } from "node:fs";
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

export function writeJson(file, value) {
  mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  const temporary = `${file}.${String(process.pid)}.tmp`;
  writeFileSync(temporary, JSON.stringify(value), { mode: 0o600 });
  renameSync(temporary, file);
}

export function withLock(name, change) {
  const lock = path.join(stateRoot(), `${name}.lock`);
  mkdirSync(stateRoot(), { recursive: true, mode: 0o700 });
  let locked = false;
  for (let attempt = 0; attempt < 50 && !locked; attempt += 1) {
    try {
      mkdirSync(lock, { mode: 0o700 });
      locked = true;
    } catch {
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
    }
  }
  try {
    return change();
  } finally {
    if (locked) rmdirSync(lock);
  }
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

export async function readHookInput() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return {};
  }
}
