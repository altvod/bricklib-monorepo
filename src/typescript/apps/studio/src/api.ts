
import { messages } from "./i18n/en.ts";
async function loadJson(url: string) {
  const response = await fetch(url);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || messages.requestFailed(response.status));
  }
  return response.json();
}

async function sendJson(url: string, payload: unknown, signal?: AbortSignal) {
  const response = await fetch(url, {
    signal,
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  const responsePayload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(responsePayload.error || messages.requestFailed(response.status));
  }
  return responsePayload;
}

export { loadJson, sendJson };
