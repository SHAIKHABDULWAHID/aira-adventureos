import { API } from "./api";

const storageKey = "aira_session_v2";
const legacyKey = "aira_session_id";
const uuidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

let currentSession;
let pendingSession;

function readStoredSession() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (uuidPattern.test(saved?.id) && typeof saved.token === "string") return saved;
  } catch {
    // The embed can keep a session in memory when browser storage is unavailable.
  }
  return null;
}

async function openSession(accessKey) {
  const saved = currentSession || readStoredSession();
  if (saved && !accessKey) return saved;
  let legacy;
  try {
    legacy = localStorage.getItem(legacyKey);
  } catch {
    // Storage may be unavailable inside a customer’s iframe.
  }

  const request = (legacyId) => fetch(API + "/session", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(accessKey ? { "X-Demo-Key": accessKey } : {}),
    },
    body: JSON.stringify({ legacy_session_id: uuidPattern.test(legacyId) ? legacyId : null }),
    cache: "no-store",
  });

  let response = await request(legacy);
  if (response.status === 409) {
    const otherTab = readStoredSession();
    if (otherTab) return otherTab;
    response = await request(null);
  }
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("Session unavailable");

  return rememberSession(await response.json());
}

function rememberSession(session) {
  currentSession = session;
  try {
    localStorage.setItem(storageKey, JSON.stringify(session));
    localStorage.removeItem(legacyKey);
  } catch {
    // This tab can continue with the in-memory credential.
  }
  return session;
}

export function getSession(accessKey = "") {
  if (!pendingSession) {
    pendingSession = openSession(accessKey).finally(() => { pendingSession = undefined; });
  }
  return pendingSession;
}

export function forgetSession(session) {
  if (currentSession?.token === session.token) currentSession = undefined;
  try {
    if (readStoredSession()?.token === session.token) localStorage.removeItem(storageKey);
  } catch {
    // Memory is cleared above.
  }
}

export function sessionFetch(session, path, options = {}) {
  return fetch(API + path, {
    ...options,
    cache: "no-store",
    headers: { "X-AIRA-Session": session.token, ...options.headers },
  });
}

export async function resetSession(session) {
  const response = await sessionFetch(session, "/session/reset", { method: "POST" });
  if (!response.ok) throw new Error("Couldn’t reset chat");
  return rememberSession(await response.json());
}
