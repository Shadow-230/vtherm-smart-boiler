// A read caught in a dropped connection is not an error (the owner's report of 2026-11-30: on a
// phone, Home Assistant's app drops its connection in the background or between networks, and a
// read caught in between showed in red). The view keeps what it shows, says at most that it is
// reconnecting, and reads again once the connection is back: at the connection's "ready", and
// after a wait growing from 2 s to 30 s should that not come or not be reachable. It stops when
// the view is removed, and goes on if the view comes back.
import type { ReactiveController, ReactiveControllerHost } from "lit";
import { connectionDropped } from "./errors";
import type { ConnectionEvents } from "./types";

const FIRST_MS = 2000;
const MAX_MS = 30000;

/** A read to run again: it calls `dropped` or `done` itself as it ends. */
type Read = () => Promise<void> | void;

export class Reconnect implements ReactiveController {
  private readonly host: ReactiveControllerHost;
  private readonly connection: () => ConnectionEvents | undefined;
  /** The reads a dropped connection failed, by name. */
  private readonly reads = new Map<string, Read>();
  /** Reads run again and not ended yet. */
  private running = 0;
  private attempt = 0;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private listening: { connection: ConnectionEvents; listener: () => void } | undefined;
  private live = true;

  constructor(host: ReactiveControllerHost, connection: () => ConnectionEvents | undefined) {
    this.host = host;
    this.connection = connection;
    host.addController(this);
  }

  /** Some read waits for the connection: the view may say it is reconnecting. */
  get waiting(): boolean {
    return this.reads.size > 0 || this.running > 0;
  }

  /** After a read failed: `true` when the connection dropped — `again` then runs once it is back,
   * and the view keeps what it shows; `false` for a real error, which the view shows. */
  dropped(err: unknown, name: string, again: Read): boolean {
    if (!connectionDropped(err)) {
      this.done(name);
      return false;
    }
    this.reads.set(name, again);
    this.arm();
    this.host.requestUpdate();
    return true;
  }

  /** The read went through, or failed for a real reason: it waits no more. */
  done(name: string): void {
    if (!this.reads.delete(name)) return;
    this.settle();
  }

  hostConnected(): void {
    this.live = true;
    if (this.reads.size) this.arm();
  }

  hostDisconnected(): void {
    this.live = false;
    this.disarm();
  }

  private arm(): void {
    if (!this.live || this.timer !== undefined) return;
    const connection = this.connection();
    if (typeof connection?.addEventListener === "function") {
      // Its own listener each time: a removal still waiting (below) takes only the one it names.
      const listener = (): void => queueMicrotask(() => this.again());
      connection.addEventListener("ready", listener);
      this.listening = { connection, listener };
    }
    const wait = Math.min(MAX_MS, FIRST_MS * 2 ** this.attempt);
    this.attempt += 1;
    this.timer = setTimeout(() => this.again(), wait);
  }

  private disarm(): void {
    if (this.timer !== undefined) clearTimeout(this.timer);
    this.timer = undefined;
    // Older releases of the library call the listeners on the live list: one removing itself
    // while they are called would skip the next. The removal waits until they are through.
    const listening = this.listening;
    this.listening = undefined;
    if (listening) {
      queueMicrotask(() => listening.connection.removeEventListener?.("ready", listening.listener));
    }
  }

  private again(): void {
    if (this.timer === undefined) return; // already run, or the view was removed
    this.disarm();
    const reads = [...this.reads.values()];
    this.reads.clear();
    this.running += reads.length;
    for (const read of reads) {
      void Promise.resolve()
        .then(read)
        .catch(() => undefined)
        .finally(() => {
          this.running -= 1;
          this.settle();
        });
    }
  }

  /** Nothing waits any more: the next drop starts from the first wait again. */
  private settle(): void {
    if (!this.waiting) {
      this.disarm();
      this.attempt = 0;
    }
    this.host.requestUpdate();
  }
}
