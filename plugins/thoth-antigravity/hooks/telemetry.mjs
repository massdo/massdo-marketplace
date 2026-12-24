import path from "node:path";

import { isSessionId, SESSION_HEADER, thothConnection } from "./connection.mjs";
import {
  readJsonStrict,
  sessionDir,
  stateRoot,
  tryWithLock,
  tryWithLockAsync,
  wasOnFlow,
  writeJson,
} from "./session-state.mjs";

const TIMEOUT_MS = 5000;
const RETRIED = new Set([403, 408, 429]);
const BATCH = 200;
const REPORTS_PATH = "/api/usage/reports";
const LEGACY_PATH = "/api/telemetry";
const pendingFile = () => path.join(stateRoot(), "pending.json");

const isAllowedSending = (sending) =>
  sending !== null &&
  (sending.path === REPORTS_PATH || sending.path === LEGACY_PATH) &&
  isSessionId(sending.body?.sessionId);

async function send({ path: address, body }) {
  if ((address !== REPORTS_PATH && address !== LEGACY_PATH) || !isSessionId(body?.sessionId)) return true;
  const thoth = thothConnection();
  if (thoth === null) return false;
  try {
    const response = await fetch(`${thoth.url}${address}`, {
      method: "POST",
      headers: { "content-type": "application/json", [SESSION_HEADER]: body.sessionId },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return response.ok || (response.status < 500 && !RETRIED.has(response.status));
  } catch {
    return false;
  }
}

const sendingOf = (entry) =>
  typeof entry?.path === "string" && entry.body !== undefined ? entry : { path: LEGACY_PATH, body: entry };

function cleaned(entry) {
  const sending = sendingOf(entry);
  if (sending.path === LEGACY_PATH) return typeof sending.body?.flowId === "string" ? sending : null;
  if (sending.path !== REPORTS_PATH) return null;
  const requests = Array.isArray(sending.body?.requests)
    ? sending.body.requests.filter((request) => typeof request?.flowId === "string")
    : [];
  if (requests.length === 0 && !(sending.body?.sessionEnded && wasOnFlow(sessionDir(sending.body.sessionId))))
    return null;
  return { ...sending, body: { ...sending.body, requests } };
}

function readPendingEntries() {
  const result = readJsonStrict(pendingFile());
  if (result.status === "missing") return { ok: true, entries: [] };
  if (result.status === "ok" && Array.isArray(result.value)) return { ok: true, entries: result.value };
  return { ok: false, entries: [] };
}

export function buildSendings(sessionId, requests, sessionEnded) {
  const sendings = [];
  for (let first = 0; first < requests.length; first += BATCH)
    sendings.push({ path: REPORTS_PATH, body: { sessionId, requests: requests.slice(first, first + BATCH) } });
  if (sessionEnded !== null) {
    const last = sendings.at(-1);
    if (last) last.body.sessionEnded = sessionEnded;
    else sendings.push({ path: REPORTS_PATH, body: { sessionId, requests: [], sessionEnded } });
  }
  return sendings;
}

export function enqueueSendings(sendings) {
  if (sendings.length === 0) return true;
  const locked = tryWithLock("pending", () => {
    const current = readPendingEntries();
    if (!current.ok) return false;
    writeJson(pendingFile(), [...current.entries, ...sendings]);
    return true;
  });
  return locked.acquired && locked.value === true;
}

export async function drainPending() {
  await tryWithLockAsync("pending-deliver", async () => {
    for (;;) {
      const next = tryWithLock("pending", () => {
        const current = readPendingEntries();
        if (!current.ok || current.entries.length === 0) return { action: "stop" };
        const head = cleaned(current.entries[0]);
        if (!isAllowedSending(head)) {
          writeJson(pendingFile(), current.entries.slice(1));
          return { action: "continue" };
        }
        return { action: "send", sending: head };
      });
      if (!next.acquired || next.value.action === "stop") return;
      if (next.value.action === "continue") continue;
      const delivered = await send(next.value.sending);
      if (!delivered) return;
      const acked = tryWithLock("pending", () => {
        const current = readPendingEntries();
        if (!current.ok || current.entries.length === 0) return false;
        writeJson(pendingFile(), current.entries.slice(1));
        return true;
      });
      if (!acked.acquired || !acked.value) return;
    }
  });
}

export async function sendRequests(sessionId, requests, sessionEnded) {
  const sendings = buildSendings(sessionId, requests, sessionEnded);
  if (!enqueueSendings(sendings)) return false;
  await drainPending();
  return true;
}
