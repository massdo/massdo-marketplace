// Usage reports sent to Thoth, kept in pending.json with their address while Thoth cannot be reached. A session on a
// flow sends what is kept first, then its own, in order: the first sending kept stops the pass.
import path from "node:path";

import { isSessionId, SESSION_HEADER, thothConnection } from "./connection.mjs";
import { readJson, sessionDir, stateRoot, wasOnFlow, withLock, writeJson } from "./session-state.mjs";

const TIMEOUT_MS = 5000;
/**
 * Refusals that may pass later: the throttle, the server. An unknown session (401) never becomes known by waiting,
 * since every call to Thoth with its identity records it.
 */
const RETRIED = new Set([403, 408, 429]);
/** The most requests one sending carries, as the server accepts them. */
const BATCH = 200;
const REPORTS_PATH = "/api/usage/reports";
/** Where a plugin older than 1.12.0 sent its model reports, kept in pending.json without their address. */
const LEGACY_PATH = "/api/telemetry";
const pendingFile = () => path.join(stateRoot(), "pending.json");

/**
 * Sends one body to its address under the Claude Code session that produced it, named in the body; false when it must
 * be sent again later. A body without a session identifier can never be accepted: it is dropped.
 */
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

/** An entry of pending.json: a sending with its address, or a model report kept by a plugin older than 1.12.0. */
const sendingOf = (entry) =>
  typeof entry?.path === "string" && entry.body !== undefined ? entry : { path: LEGACY_PATH, body: entry };

/**
 * What of a kept sending may still leave, or null: a model report of an older plugin only with its flow; the requests
 * of a flow only; a body left without request only when it ends a session that was on a flow.
 */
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

/** Sends in order; the first sending that must wait is kept with all those after it, none of them tried. */
async function deliver(sendings) {
  for (const [index, sending] of sendings.entries())
    if (!(await send(sending))) {
      keep(sendings.slice(index));
      return;
    }
}

/** Takes what earlier failures kept, cleaned of what will never leave. */
function takePending() {
  const entries = withLock("pending", () => {
    const kept = readJson(pendingFile(), []);
    if (kept.length > 0) writeJson(pendingFile(), []);
    return kept;
  });
  return entries.map(cleaned).filter((sending) => sending !== null);
}

/**
 * Sends what earlier failures kept, then the requests of a session, 200 at most per sending; the last sending of an
 * ended session says so, even without any request.
 */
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
