// What a failed read or action says, as the page shows it (the owner's report of 2026-11-30: a
// read caught in a dropped connection showed "[object Object]"). Home Assistant's WebSocket
// library, home-assistant-js-websocket, rejects a command with `{code, message}` when Home
// Assistant answers an error, but with the whole result, `{type: "result", success: false,
// error: {code: 3, message: "Connection lost"}}`, when the connection drops (9.9.0,
// lib/connection.ts: `connectionLost`), and with the bare code 3 in older releases; an `Error` or
// a text can come from elsewhere.
import { localize } from "./localize";
import { RANGE_DAYS, RANGE_REFUSALS } from "./range";

/** The library's codes for a connection that is down (lib/errors.ts): it could not connect, or it
 * lost the connection. Home Assistant's frontend connects again by itself. */
export const ERR_CANNOT_CONNECT = 1;
export const ERR_CONNECTION_LOST = 3;
const CONNECTION_CODES: ReadonlySet<number> = new Set([ERR_CANNOT_CONNECT, ERR_CONNECTION_LOST]);

export interface ErrorInfo {
  /** Home Assistant's code ("not_running", "unknown_error"…), or the library's number. */
  code?: string | number;
  message?: string;
}

/** The code and the message of a rejection, whatever its shape: `{code, message}`, the result
 * around it (`{error: {code, message}}`), a bare code, a text or an `Error`. */
export function errorInfo(err: unknown, depth = 0): ErrorInfo {
  if (typeof err === "number") return Number.isFinite(err) ? { code: err } : {};
  if (typeof err === "string") return err.trim() ? { message: err } : {};
  if (typeof err !== "object" || err === null) return {};
  const nested = (err as { error?: unknown }).error;
  if (nested != null && depth < 3) {
    const inner = errorInfo(nested, depth + 1);
    if (inner.code !== undefined || inner.message !== undefined) return inner;
  }
  const code = (err as { code?: unknown }).code;
  const message = (err as { message?: unknown }).message;
  const info: ErrorInfo = {};
  if (typeof code === "string" || (typeof code === "number" && Number.isFinite(code))) info.code = code;
  if (typeof message === "string" && message.trim()) info.message = message;
  return info;
}

/** The connection to Home Assistant dropped: not an error of the plugin's — the read is tried
 * again once the connection is back. */
export function connectionDropped(err: unknown): boolean {
  const code = errorInfo(err).code;
  return typeof code === "number" && CONNECTION_CODES.has(code);
}

/** The text of a rejection, in the page's language: its message; for a dropped connection, a
 * range the plugin refuses (I18.1), or where it has no message, the page's own words — never
 * "[object Object]". */
export function errorText(err: unknown, language: string | undefined): string {
  if (connectionDropped(err)) return localize(language, "panel.connection_lost");
  const { code, message } = errorInfo(err);
  if (typeof code === "string" && (RANGE_REFUSALS as readonly string[]).includes(code)) {
    return localize(language, `range.refused.${code}`, { days: String(RANGE_DAYS) });
  }
  if (message) return message;
  if (code !== undefined) return localize(language, "panel.error_code", { code: String(code) });
  return localize(language, "panel.unknown_error");
}
