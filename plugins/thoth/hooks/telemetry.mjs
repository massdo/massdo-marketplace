import path from "node:path";

import { isSessionId, SESSION_HEADER, thothConnection } from "./connection.mjs";
import { readJson, sessionDir, stateRoot, wasOnFlow, withLock, writeJson } from "./session-state.mjs";

const TIMEOUT_MS = 5000;
const RETRIED = new Set([403, 408, 429]);
const BATCH = 200;
const REPORTS_PATH = "/api/usage/reports";
const LEGACY_PATH = "/api/telemetry";
const pendingFile = () => path.join(stateRoot(), "pending.json");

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

function keep(sendings) {
  if (sendings.length > 0)
    withLock("pending", () => writeJson(pendingFile(), [...readJson(pendingFile(), []), ...sendings]));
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

async function deliver(sendings) {
  for (const [index, sending] of sendings.entries())
    if (!(await send(sending))) {
      keep(sendings.slice(index));
      return;
    }
}

function takePending() {
  const entries = withLock("pending", () => {
    const kept = readJson(pendingFile(), []);
    if (kept.length > 0) writeJson(pendingFile(), []);
    return kept;
  });
  return entries.map(cleaned).filter((sending) => sending !== null);
}

export async function sendRequests(sessionId, requests, sessionEnded) {
  const sendings = [];
  for (let first = 0; first < requests.length; first += BATCH)
    sendings.push({ path: REPORTS_PATH, body: { sessionId, requests: requests.slice(first, first + BATCH) } });
  if (sessionEnded !== null) {
    const last = sendings.at(-1);
    if (last) last.body.sessionEnded = sessionEnded;
    else sendings.push({ path: REPORTS_PATH, body: { sessionId, requests: [], sessionEnded } });
  }
  await deliver([...takePending(), ...sendings]);
}
