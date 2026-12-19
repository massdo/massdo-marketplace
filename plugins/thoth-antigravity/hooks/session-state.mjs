// The state that the hooks of one Claude Code session share, under $TMPDIR/thoth/<session_id>/.
import { appendFileSync, mkdirSync, readFileSync, renameSync, rmdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

/** The folder of Thoth's hook state on this workstation. */
export const stateRoot = () => path.join(tmpdir(), "thoth");

/** The folder of a session, its id kept to letters, digits, « - » and « _ ». */
export function sessionDir(sessionId) {
  const safe = String(sessionId ?? "").replace(/[^A-Za-z0-9_-]/g, "_");
  return path.join(stateRoot(), safe === "" ? "sans-session" : safe);
}

/** The file that keeps the flow and the step under which a subagent of a session started. */
export function agentStepFile(folder, agentId) {
  return path.join(folder, "agents", `${String(agentId).replace(/[^A-Za-z0-9_-]/g, "_")}.json`);
}

/** A JSON file, or the fallback when it is missing or unreadable. */
export function readJson(file, fallback) {
  try {
    return JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return fallback;
  }
}

/** Writes a JSON file whole: a temporary file renamed over it. */
export function writeJson(file, value) {
  mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  const temporary = `${file}.${String(process.pid)}.tmp`;
  writeFileSync(temporary, JSON.stringify(value), { mode: 0o600 });
  renameSync(temporary, file);
}

/** Runs a short synchronous change under a lock folder, waiting 1 s at most for another hook to finish. */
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

/** The JSON answer of a tool of Thoth, given as text, content blocks or structured content. */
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

/**
 * A successful answer of a tool of Thoth: a readable object, neither an MCP error nor a refusal of Thoth, which has a
 * code and a message.
 */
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

/**
 * The dated marks of the flows of a session, in flows.jsonl, in the order they were written: each says on which flow
 * the session works from its date (and optional Antigravity stepIdx), none after a delivery or an abandonment.
 */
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

/** Dates the flow of the session from a timestamp (now by default), optionally anchored to a transcript stepIdx. */
export function markFlow(folder, flowId, at = new Date().toISOString(), stepIdx = null) {
  mkdirSync(folder, { recursive: true, mode: 0o700 });
  const entry = { at, flowId, ...(Number.isInteger(stepIdx) ? { stepIdx } : {}) };
  appendFileSync(path.join(folder, "flows.jsonl"), `${JSON.stringify(entry)}\n`, { mode: 0o600 });
}

/** Compares two flow marks in chronological order, breaking ties (and same-second events) by stepIdx when present. */
export function compareFlowMarks(left, right) {
  if (left.stepIdx !== null && right.stepIdx !== null) return left.stepIdx - right.stepIdx;
  return left.at - right.at;
}

/** The flow the session works on now, from its latest mark, or null. */
export function currentFlow(folder) {
  const marks = flowMarks(folder);
  const latest = marks.some((mark) => mark.stepIdx !== null) ? [...marks].sort(compareFlowMarks).at(-1) : marks.at(-1);
  const flowId = latest?.flowId;
  return typeof flowId === "string" ? flowId : null;
}

/** True once a mark of the session has named a flow. */
export const wasOnFlow = (folder) => flowMarks(folder).some((mark) => typeof mark.flowId === "string");

/** The JSON input that Claude Code writes on the standard input of a hook. */
export async function readHookInput() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return {};
  }
}
