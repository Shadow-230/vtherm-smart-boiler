// The Journal tab (docs/en/development/plans/plan-i10-boiler-page.md, I10.6): what the plugin decided and
// why, from its own journal (vtherm_smart_boiler/journal). The lanes show when control held the
// boiler, the heat call, the water written, the alarms and the settings saved, over the range
// picked at its top — the picker of the Overview and the Burner tab, with 14 days besides, as only
// the journal keeps that much (plan-u-dashboard-ui.md, the owner's decision 1) —; a drag across them
// zooms in. The list below tells each entry with its reasons,
// filtered by group. The reasons and names are the plugin's own texts. I16.2: an event the plugin
// kept its evidence for unfolds, on a tap or a key, into a compact table of it, with "Show on the
// chart" where its moment lies within the overview's last 24 h; I16.4: frequent starts with a
// table of their starts too. I22 (plan-i22-heat-now.md): "Heat hot water now" asked and how its
// request ended, on the heat call's lane; a restart of the boiler's interface on control's; a
// settings save says each field it changed, before → after, a withheld value only "changed".
import { LitElement, css, html, nothing, svg, type TemplateResult } from "lit";
import { drawable } from "./curve";
import { formatNumber, formatTemperature } from "./format";
import { toShown } from "./units";
import {
  GROUPS,
  OPTION_STEPS,
  alarmSpans,
  callSpans,
  changeValue,
  controlSpans,
  dayLabel,
  fieldName,
  fieldValue,
  groupOf,
  settingChanges,
  shownEntries,
  tickStyle,
  timeTicks,
  waterRange,
  waterSteps,
  type Group,
  type JournalAnswer,
  type JournalEntry,
  type SettingChange,
  type Span,
} from "./journal";
import { errorText, listIn } from "./errors";
import { localize } from "./localize";
import { DEFAULT_RANGE, JOURNAL_DAYS, JOURNAL_PRESETS, sameRange, windowOf, type Range } from "./range";
import "./range-picker";
import { Reconnect } from "./reconnect";
import { circuitTitle } from "./schematic";
import { DOMAIN, circuitsFound, entityText, type Localize } from "./status";
import { homeZone, profileZone, userLocale } from "./time";
import { barStyle, clock } from "./timeline";
import type { HomeAssistant, Installation } from "./types";
import {
  entryKey,
  factLabel,
  factValue,
  formatDuration,
  leftOut,
  momentLabel,
  onChart,
  rowFact,
  splitFacts,
  startColumns,
  startTime,
  whyColumns,
  type Why,
  type WhyFact,
  type WhyWords,
} from "./why";

export const JOURNAL_TAG = "vtherm-smart-boiler-journal";

const REFRESH_MS = 60000;
const LIST_PAGE = 100; // entries listed at first, and added by "Show more"
const CHANGES_SHOWN = 12; // a settings save's changes told one by one; the rest counted
const W = 1000; // the water line's drawing width; it stretches to the lane
const WATER_H = 64;

export class SmartBoilerJournal extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    texts: { attribute: false },
    chart: { attribute: false },
    answer: { state: true },
    error: { state: true },
    range: { state: true },
    zoom: { state: true },
    groups: { state: true },
    hovered: { state: true },
    selection: { state: true },
    limit: { state: true },
    unfolded: { state: true },
    optionTexts: { state: true },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  declare texts: Localize | null;
  /** I22.19: the settings' own texts (the options flow's), for a changed field's label; `null`
   * until Home Assistant hands them over, or where it cannot. */
  declare optionTexts: Localize | null;
  private optionTextsFor = "";
  /** Whether the overview's chart is at hand for "Show on the chart": on the page; not in the
   * VTherm Dashboard, whose pages only the dashboard switches (plan-vd-vtherm-dashboard.md, VD4). */
  declare chart: boolean;
  declare answer: JournalAnswer | null;
  declare error: string;
  /** The range picked at the top: the Journal's own, the Overview and the Burner tab keep theirs. */
  declare range: Range;
  /** A zoomed part of the window, in milliseconds; `null` for the whole window. */
  declare zoom: [number, number] | null;
  declare groups: Set<Group>;
  /** The entry the pointer is near: its text. */
  declare hovered: string;
  /** A drag across the lanes: where it began and where it is, as shares of their width. */
  declare selection: [number, number] | null;
  /** How many entries the list shows. */
  declare limit: number;
  /** The entries unfolded into their why, by their keys. */
  declare unfolded: Set<string>;
  private timer: number | undefined;
  private readonly retry = new Reconnect(this, () => this.hass?.connection);
  private now = Date.now();

  constructor() {
    super();
    this.texts = null;
    this.chart = true;
    this.answer = null;
    this.error = "";
    this.range = DEFAULT_RANGE;
    this.zoom = null;
    this.groups = new Set(GROUPS);
    this.hovered = "";
    this.selection = null;
    this.limit = LIST_PAGE;
    this.unfolded = new Set();
    this.optionTexts = null;
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => void this.fetchJournal(), REFRESH_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearInterval(this.timer);
  }

  protected firstUpdated(): void {
    void this.fetchJournal();
  }

  protected willUpdate(): void {
    this.toggleAttribute("dark", this.hass?.themes?.darkMode === true);
    // I22.19: the settings' labels for what a save changed, in the user's language.
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.optionTextsFor !== hass.language) {
      this.optionTextsFor = hass.language;
      hass.loadBackendTranslation("options", DOMAIN).then(
        (texts) => (this.optionTexts = texts),
        () => (this.optionTexts = null),
      );
    }
  }

  private async fetchJournal(): Promise<void> {
    if (!this.hass) return;
    try {
      const answer = await this.hass.callWS<JournalAnswer>({ type: "vtherm_smart_boiler/journal" });
      listIn(answer, "entries"); // I19.10: never an empty journal for an incomplete answer
      this.answer = answer;
      this.now = Date.now();
      this.error = "";
      this.retry.done("journal");
    } catch (err) {
      // A dropped connection: the tab keeps what it shows and reads again once it is back.
      if (this.retry.dropped(err, "journal", () => this.fetchJournal())) return;
      this.error = this.t("journal.error", { message: errorText(err, this.hass?.language) });
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  /** The text of a key the page has; `null` for one it has not. */
  private known(key: string, values?: Record<string, string>): string | null {
    const text = this.t(key, values);
    return text === key ? null : text;
  }

  private get language(): string {
    return userLocale(this.hass);
  }

  /** W34: who reset a building value is told to administrators only. */
  private get isAdmin(): boolean {
    return this.hass?.user?.is_admin === true;
  }

  /** The time shown: the part zoomed into, else the range's window as of the last read. */
  private shownWindow(): [number, number] {
    if (this.zoom) return this.zoom;
    const { start, end } = windowOf(this.range, this.now, homeZone(this.hass), JOURNAL_DAYS);
    return [start, end];
  }

  /** A range picked: the whole of it shown, from the top of the list. */
  pickRange(range: Range): void {
    if (sameRange(range, this.range) && !this.zoom) return;
    this.range = range;
    this.zoom = null;
    this.limit = LIST_PAGE;
    this.now = Date.now();
  }

  private toggle(group: Group): void {
    const groups = new Set(this.groups);
    if (groups.has(group)) groups.delete(group);
    else groups.add(group);
    this.groups = groups;
    this.limit = LIST_PAGE;
  }

  // ------------------------------------------------------------------------------- the texts

  private reasons(codes: string[] | undefined): string {
    return (codes ?? [])
      .map((code) => entityText(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${code}`, code))
      .join(", ");
  }

  private alarmName(subject: string | undefined): string {
    const key = subject ?? "";
    const friendly = this.hass?.states[this.installation?.entities[key] ?? ""]?.attributes.friendly_name;
    return entityText(this.texts, "binary_sensor", key, "name", typeof friendly === "string" ? friendly : key);
  }

  /** What an alarm found, in words: the page's text for it, else the alarm's own text for that
   * state (the outdoor sensor's check); W32: the circuits too hot by their names; `null` without a
   * finding, or with one that is no text. */
  private finding(subject: string | undefined, code: unknown): string | null {
    if (typeof code !== "string" || !code) return null;
    return (
      circuitsFound(this.texts, subject ?? "", code) ??
      this.known(`why.finding_${code}`) ??
      (entityText(this.texts, "binary_sensor", subject ?? "", `state_attributes.status.state.${code}`, "") || code)
    );
  }

  /** I20.5: the alarm's own text — what it watches — for a start without a finding. */
  private about(subject: string | undefined): string | null {
    return subject ? this.known(`journal.about_${subject}`) : null;
  }

  private water(value: number | undefined): string {
    return formatTemperature(value, this.language); // I14.13: in Home Assistant's unit
  }

  /** I28.5: a circuit an entry names, as the user knows it — its own name, "Circuit 1 · …" for
   * one named by its number; the entry's own ID for one the installation no longer has. */
  private circuitName(subject: string | undefined): string {
    const circuits = this.installation?.circuits;
    const circuit = Array.isArray(circuits) ? circuits.find((c) => c?.id === subject) : undefined;
    if (circuit && typeof circuit.name === "string" && circuit.name.trim()) {
      return circuitTitle(circuit.name, circuit.control, (key, values) => this.t(key, values));
    }
    return typeof subject === "string" && subject.trim() ? subject : this.t("journal.mixing_circuit_unknown");
  }

  /** I28.5: an entry's words about a circuit, the circuit first. The words stand alone too: the
   * AI assistants' tools read them without the circuit. */
  private ofCircuit(subject: string | undefined, text: string): string {
    return this.t("journal.mixing_circuit", { circuit: this.circuitName(subject), text });
  }

  /** W9: an entry's words about a room, the room first: its name as the plugin gives it, else its
   * thermostat's in Home Assistant, else the entry's own ID; the words alone without any. */
  private ofRoom(subject: string | undefined, text: string): string {
    const id = typeof subject === "string" ? subject.trim() : "";
    if (!id) return text;
    const friendly = this.hass?.states[id]?.attributes?.friendly_name;
    const names = [this.installation?.room_names?.[id], friendly];
    const room = names.find((name): name is string => typeof name === "string" && name.trim() !== "") ?? id;
    return this.t("journal.valve_hold_room", { room, text });
  }

  /** A water temperature an entry gives, °C: a finite number; else `null`. */
  private temperature(value: unknown): number | null {
    return typeof value === "number" && Number.isFinite(value) ? value : null;
  }

  /** A length of time an entry gives, in seconds: a finite number, 0 or more; else `null`. */
  private seconds(value: unknown): number | null {
    return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null;
  }

  /** I22.19: a changed field's label as the settings show it — the options flow's own, in the
   * user's language, once Home Assistant has handed its texts over; "" where it has none. */
  private optionLabel(key: string): string {
    const texts = this.optionTexts;
    if (!texts) return "";
    for (const step of OPTION_STEPS) {
      const text = texts(`component.${DOMAIN}.options.step.${step}.data.${key}`);
      if (text) return text;
    }
    // Set on this page alone, so with its own words: a curve's slope and shift, the pace. W32: a
    // circuit's, or its floor rooms', after the form's words for that water.
    const own = /^(water|mixing|floor)_(slope|shift)$/.exec(key);
    if (!own) return this.known(`curve.param.${key}`) ?? "";
    const name = this.optionLabel(own[1] === "floor" ? "floor_choice" : "water_choice");
    return name ? this.t("curve.param_mixing", { name, param: this.t(`curve.param.${own[2]}`) }) : "";
  }

  /** I22.19: one change of a settings save: "field: before → after", or "field: changed" for a
   * value withheld. */
  private changeText(change: SettingChange): string {
    const field = fieldName(
      change.field,
      (section) => this.known(`journal.section_${section}`),
      (key) => this.optionLabel(key),
    );
    if (change.redacted) return this.t("journal.change_redacted", { field });
    const words = { t: (key: string) => this.t(key), language: this.language };
    return this.t("journal.change", {
      field,
      before: fieldValue(change.field, change.before, change.unit, words),
      after: fieldValue(change.field, change.after, change.unit, words),
    });
  }

  /** What an entry says, and why. */
  entryText(entry: JournalEntry): { title: string; detail: string } {
    switch (entry.kind) {
      case "call_off": {
        const reason = entry.reasons?.[0];
        const why = reason
          ? entityText(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${reason}`, reason)
          : "";
        return { title: this.t("journal.call_off"), detail: why };
      }
      case "water":
        return {
          title:
            entry.previous == null
              ? this.t("journal.water_first", { value: this.water(entry.value) })
              : this.t("journal.water", { value: this.water(entry.value), previous: this.water(entry.previous) }),
          detail: this.reasons(entry.reasons),
        };
      case "circuit_need":
        return { title: this.t("journal.circuit_need", { value: this.water(entry.value) }), detail: this.reasons(entry.reasons) };
      case "alarm_on": {
        // I20.5: still on after the restart, since when it came on; else raised, at its level.
        const since = entry.since != null ? momentLabel(entry.since * 1000, this.language, profileZone(this.hass)) : null;
        const raised =
          entry.cause === "still_on"
            ? since
              ? this.t("journal.still_on_since", { since })
              : this.t("journal.still_on")
            : this.t(entry.level === "warning" ? "journal.raised_warning" : "journal.raised_alarm");
        // I16.2: what the event found, as its first reason (the long burn's class); I20.5: else
        // the alarm's own text — never an empty description.
        const about = this.finding(entry.subject, entry.reasons?.[0]) ?? this.about(entry.subject);
        return { title: this.alarmName(entry.subject), detail: [raised, about].filter(Boolean).join(" · ") };
      }
      case "alarm_changed": {
        // I20.5: what changed while it stayed on, old → new: its level, what it found.
        const level = (code: string | undefined) => this.known(`journal.level_${code ?? "alarm"}`) ?? code ?? "";
        const parts: string[] = [];
        if (entry.was_level !== entry.level) {
          parts.push(this.t("journal.changed", { from: level(entry.was_level), to: level(entry.level) }));
        }
        const code = (value: unknown) => (typeof value === "string" ? value : null);
        const before = code(entry.was_reason), after = code(entry.reasons?.[0]);
        if (before !== after) {
          const text = (found: string | null) => this.finding(entry.subject, found) ?? this.t("journal.no_finding");
          parts.push(this.t("journal.changed", { from: text(before), to: text(after) }));
        }
        return { title: this.alarmName(entry.subject), detail: parts.join(" · ") || this.t("journal.changed_plain") };
      }
      case "alarm_off": {
        // I20.5: why it ended, how long it lasted, what it last found. An end kept before I20.5
        // says only that it cleared.
        const ended = entry.cause ? this.known(`journal.ended_${entry.cause}`) : null;
        const lasted =
          typeof entry.duration === "number" ? this.t("journal.lasted", { duration: formatDuration(entry.duration, this.words) }) : "";
        const found = this.finding(entry.subject, entry.reasons?.[0]);
        return {
          title: this.alarmName(entry.subject),
          detail: [ended ?? this.t("journal.cleared"), lasted, found ? this.t("journal.last_found", { finding: found }) : ""]
            .filter(Boolean)
            .join(" · "),
        };
      }
      case "started":
      case "stopped": {
        // I20.5: why the plugin started or stopped; an entry kept before I20.5 has no cause.
        const cause = entry.cause ? (this.known(`journal.${entry.kind}_${entry.cause}`) ?? "") : "";
        return { title: this.t(`journal.${entry.kind}`), detail: cause };
      }
      case "settings": {
        // I22.19: each field it changed, before → after with its unit, a withheld one only
        // "changed"; an entry kept before, only the sections.
        const title = this.t(entry.subject === "page" ? "journal.settings_page" : "journal.settings");
        const changes = settingChanges(entry);
        const sections = (entry.reasons ?? []).map((key) => this.known(`journal.section_${key}`) ?? key);
        if (changes?.length) {
          const shown = changes.slice(0, CHANGES_SHOWN).map((change) => this.changeText(change));
          if (changes.length > CHANGES_SHOWN)
            shown.push(this.t("journal.changes_more", { count: String(changes.length - CHANGES_SHOWN) }));
          return { title, detail: shown.join(" · ") };
        }
        if (sections.length) return { title, detail: sections.join(", ") };
        return { title, detail: changes ? this.t("journal.settings_unchanged") : "" };
      }
      case "hot_water_request":
        return { title: this.t("journal.hot_water_request"), detail: "" };
      case "hot_water_request_end": {
        // I22: how the request ended, after how long, and when it was asked.
        const since = typeof entry.since === "number" && Number.isFinite(entry.since) ? entry.since : null;
        const duration = this.seconds(entry.duration);
        const waited = since == null ? null : this.seconds(entry.at - since);
        const cause = entry.cause ?? "";
        const outcome =
          this.known(`journal.request_end_${cause}`, { waited: waited == null ? "—" : formatDuration(waited, this.words) }) ??
          cause;
        const after =
          cause === "charge_started" && duration != null
            ? this.t("journal.lasted", { duration: formatDuration(duration, this.words) })
            : "";
        const asked =
          since == null
            ? ""
            : this.t("journal.asked_at", { time: momentLabel(since * 1000, this.language, profileZone(this.hass)) });
        return {
          title: this.t("journal.hot_water_request_end"),
          detail: [after ? `${outcome} ${after}` : outcome, asked].filter(Boolean).join(" · "),
        };
      }
      case "interface_restart": {
        // I22.19: when control sent its commands again; none while it did not control.
        const duration = this.seconds(entry.duration);
        return {
          title: this.t("journal.interface_restart"),
          detail:
            duration == null
              ? this.t("journal.commands_not_sent")
              : this.t("journal.commands_again", { duration: formatDuration(duration, this.words) }),
        };
      }
      case "vt_off_hold": {
        // I26.2: the hold of VT's "off" now and before, in seconds (0 — followed at once — to
        // 180), and the rule it follows; a part that is no length of time, or a rule the page
        // does not know, is not said.
        const now = this.seconds(entry.value);
        const before = this.seconds(entry.previous);
        const inSeconds = (s: number) => this.t("why.duration_s", { s: String(Math.round(s)) });
        const rule = entry.reasons?.[0];
        const why = rule ? this.known(`journal.vt_off_hold_${rule}`) : null;
        const was = before == null ? "" : this.t("journal.vt_off_hold_was", { previous: inSeconds(before) });
        const title =
          now == null
            ? this.t("journal.vt_off_hold_plain")
            : now === 0
              ? this.t("journal.vt_off_hold_at_once")
              : this.t("journal.vt_off_hold", { value: inSeconds(now) });
        return { title, detail: [was, why ?? ""].filter(Boolean).join(" · ") };
      }
      case "mixing_target": {
        // I28.5: the circuit's target written — its first value, then each change of 1 K or more,
        // with the one before; a value that is no temperature is not said.
        const now = this.temperature(entry.value);
        const before = this.temperature(entry.previous);
        const text =
          now == null
            ? this.t("journal.mixing_target_plain")
            : before == null
              ? this.t("journal.mixing_target_first", { value: this.water(now) })
              : this.t("journal.mixing_target", { value: this.water(now), previous: this.water(before) });
        return { title: this.ofCircuit(entry.subject, text), detail: this.t("journal.mixing_target_detail") };
      }
      case "mixing_closed": {
        // I28.5: the valve closed for safety, and why: the mixed water too hot, or its sensor lost;
        // a cause the page does not know is not said.
        const cause = entry.cause ? this.known(`journal.mixing_closed_${entry.cause}`) : null;
        return { title: this.ofCircuit(entry.subject, this.t("journal.mixing_closed")), detail: cause ?? "" };
      }
      case "cutoff_start":
      case "cutoff_end": {
        // W33: the outdoor cut-off began to hold central heating off, or ended — why it ended
        // (the outdoors turned cooler, or no live reading), the outdoor value and the threshold
        // where the entry has them, and where the value comes from. A figure the entry lacks, or
        // a cause or source the page does not know, is not said.
        const outdoors = (raw: unknown): number | null => {
          const found = this.temperature(raw);
          return drawable(found) ? found : null; // an outdoor temperature no weather has is not said
        };
        const value = outdoors(entry.value);
        const threshold = outdoors(entry.threshold);
        const figures =
          value == null
            ? ""
            : threshold == null
              ? this.t("journal.cutoff_outdoors", { value: this.water(value) })
              : this.t("journal.cutoff_figures", { value: this.water(value), threshold: this.water(threshold) });
        const cause = entry.kind === "cutoff_end" && entry.cause ? this.known(`journal.cutoff_end_${entry.cause}`) : null;
        const source = entry.reasons?.[0];
        const from = source
          ? entityText(this.texts, "sensor", "control_state", `state_attributes.outdoor_source.state.${source}`, "")
          : "";
        return { title: this.t(`journal.${entry.kind}`), detail: [cause ?? "", figures, from].filter(Boolean).join(" · ") };
      }
      case "valves_held":
      case "valves_held_end": {
        // W61: the limit of open valves began to hold wanted heat back, or let go — why (too few
        // valves open, or a valve that cannot be read), the openings together and the sum needed
        // where the entry has them, and at the end how long it held. A figure the entry lacks, or
        // a cause the page does not know, is not said.
        const percent = (raw: unknown): number | null =>
          typeof raw === "number" && Number.isFinite(raw) && raw >= 0 ? raw : null;
        const sum = percent(entry.value);
        const needed = percent(entry.threshold);
        // W66: a hold by rooms too small to heat alone tells no figures.
        const figures =
          sum == null || entry.cause === "small_rooms"
            ? ""
            : needed == null
              ? this.t("journal.valves_held_sum", { value: formatNumber(sum, this.language, 0) })
              : this.t("journal.valves_held_figures", {
                  value: formatNumber(sum, this.language, 0),
                  threshold: formatNumber(needed, this.language, 0),
                });
        const cause =
          entry.cause === "too_closed" || entry.cause === "small_rooms" || entry.cause === "not_known"
            ? this.known(`journal.valves_held_${entry.cause}`)
            : null;
        const duration = entry.kind === "valves_held_end" ? this.seconds(entry.duration) : null;
        const lasted =
          duration == null ? "" : this.t("journal.valves_held_for", { duration: formatDuration(duration, this.words) });
        return {
          title: this.t(`journal.${entry.kind}`),
          detail: [cause ?? "", figures, lasted].filter(Boolean).join(" · "),
        };
      }
      case "valve_hold":
      case "valve_hold_end": {
        // W9: a room's valve held open for the boiler's pump, or no longer, and why; a cause the
        // page does not know is not said.
        const cause =
          entry.kind === "valve_hold_end" && entry.cause ? this.known(`journal.valve_hold_end_${entry.cause}`) : null;
        return { title: this.ofRoom(entry.subject, this.t(`journal.${entry.kind}`)), detail: cause ?? "" };
      }
      case "lowest_water_found":
      case "probe_not_followed": {
        // W32: what the boiler showed, beside what was asked for; a value that is no temperature
        // is not said.
        const shown = this.temperature(entry.value);
        const asked = this.temperature(entry.previous);
        const detail =
          shown == null
            ? ""
            : asked == null
              ? this.t("journal.boiler_shows", { value: this.water(shown) })
              : this.t("journal.boiler_shows_asked", { value: this.water(shown), asked: this.water(asked) });
        return { title: this.t(`journal.${entry.kind}`), detail };
      }
      case "building_reset":
      case "building_restored": {
        // W34: which measured building value, what it was (a reset only; none where it had none),
        // and — to an administrator, the only one the plugin names it to — who: a person by name,
        // else an automation. A value the page does not know is called a measured building value.
        const subject = entry.subject === "loss_coefficient" || entry.subject === "heating_threshold" ? entry.subject : "";
        const value = subject ? this.t(`journal.building_of.${subject}`) : this.t("journal.building_unknown");
        const words = { t: (key: string) => this.t(key), language: this.language };
        const was =
          entry.kind !== "building_reset"
            ? ""
            : typeof entry.value === "number" && Number.isFinite(entry.value)
              ? this.t("journal.building_was", {
                  value: changeValue(entry.value, subject === "heating_threshold" ? "°C" : "kW/K", words),
                })
              : this.t("journal.building_was_none");
        const name = typeof entry.user_name === "string" ? entry.user_name.trim() : "";
        const who = !this.isAdmin
          ? ""
          : name
            ? this.t("journal.building_by", { user: name })
            : typeof entry.user_name === "string"
              ? this.t("journal.building_by_removed") // the user's ID is known, the user is not any more
              : this.t("journal.building_by_automation");
        return { title: this.t(`journal.${entry.kind}`, { value }), detail: [was, who].filter(Boolean).join(" · ") };
      }
      default:
        return { title: this.t(`journal.${entry.kind}`), detail: this.reasons(entry.reasons) };
    }
  }

  // ---------------------------------------------------------------------------------- the why

  private get words(): WhyWords {
    return { language: this.language, timeZone: profileZone(this.hass), t: (key, values) => this.t(key, values) };
  }

  /** Unfolds an entry into its why, or folds it. */
  toggleWhy(entry: JournalEntry): void {
    const key = entryKey(entry);
    const unfolded = new Set(this.unfolded);
    if (unfolded.has(key)) unfolded.delete(key);
    else unfolded.add(key);
    this.unfolded = unfolded;
  }

  /** "Show on the chart": the page shows the overview's last 24 h at the entry's moment. */
  showOnChart(entry: JournalEntry): void {
    this.dispatchEvent(new CustomEvent("show-moment", { detail: entry.at * 1000, bubbles: true, composed: true }));
  }

  whyPart(entry: JournalEntry, why: Why, id: string): TemplateResult {
    const words = this.words;
    const { told, rule } = splitFacts(why);
    const columns = whyColumns(why);
    const starts = why.starts ?? [];
    const startCols = startColumns(why);
    const facts = (list: WhyFact[]) =>
      list.map(
        (fact) => html`<tr>
          <th scope="row">${factLabel(fact, words)}</th>
          <td>${factValue(fact, words, why.rows)}</td>
        </tr>`,
      );
    return html`<div class="why" id=${id}>
      <table class="facts">
        <tbody>
          ${facts(told)}
        </tbody>
      </table>
      ${why.rows.length
        ? html`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.rooms")}>
            <table class="rooms">
              <caption>
                ${this.t("why.rooms")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.room")}</th>
                  ${columns.map((column) => html`<th scope="col">${this.t(`why.${column}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${why.rows.map(
                  (row) => html`<tr class=${leftOut(row) ? "out" : ""}>
                    <th scope="row">${row.label || row.key}</th>
                    ${columns.map((column) => {
                      const fact = rowFact(row, column);
                      return html`<td class=${column}>${fact ? factValue(fact, words, why.rows) : "—"}</td>`;
                    })}
                  </tr>`,
                )}
              </tbody>
            </table>
          </div>`
        : nothing}
      ${why.cut ? html`<p class="muted small">${this.t("why.cut", { count: String(why.cut) })}</p>` : nothing}
      ${starts.length
        ? html`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.starts")}>
            <table class="rooms starts">
              <caption>
                ${this.t("why.starts")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.at")}</th>
                  ${startCols.map((column) => html`<th scope="col">${this.t(`why.${column}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${starts.map(
                  (row) => html`<tr>
                    <th scope="row">${startTime(row, words)}</th>
                    ${startCols.map((column) => {
                      const fact = rowFact(row, column);
                      return html`<td class=${column}>${fact ? factValue(fact, words) : "—"}</td>`;
                    })}
                  </tr>`,
                )}
              </tbody>
            </table>
          </div>`
        : nothing}
      ${why.starts_cut
        ? html`<p class="muted small">${this.t("why.starts_cut", { count: String(why.starts_cut) })}</p>`
        : nothing}
      ${rule.length
        ? html`<table class="facts rule">
            <caption>
              ${this.t("why.rule")}
            </caption>
            <tbody>
              ${facts(rule)}
            </tbody>
          </table>`
        : nothing}
      ${this.chart && onChart(entry, Date.now())
        ? html`<button class="link to-chart" @click=${() => this.showOnChart(entry)}>${this.t("why.show_on_chart")}</button>`
        : nothing}
    </div>`;
  }

  private when(entry: JournalEntry): string {
    const t = entry.at * 1000;
    const zone = profileZone(this.hass);
    return `${dayLabel(t, this.language, zone)} ${clock(t, this.language, zone)}`;
  }

  // ------------------------------------------------------------------------------- the lanes

  private share(t: number, [from, to]: [number, number]): number {
    return ((t - from) / (to - from)) * 100;
  }

  private spanStyle(span: Span, range: [number, number]): string {
    return barStyle(span.start, span.end, range[0], range[1]);
  }

  private marker(entry: JournalEntry, range: [number, number], cls: string): TemplateResult {
    const { title, detail } = this.entryText(entry);
    return html`<span
      class="marker ${cls}"
      style="left: ${this.share(entry.at * 1000, range).toFixed(3)}%"
      title=${`${this.when(entry)} — ${title}${detail ? ` (${detail})` : ""}`}
    ></span>`;
  }

  private fraction(event: PointerEvent): number {
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    return Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
  }

  private down(event: PointerEvent): void {
    if (event.button !== 0) return;
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
    const x = this.fraction(event);
    this.selection = [x, x];
  }

  private move(event: PointerEvent, entries: JournalEntry[], range: [number, number]): void {
    const x = this.fraction(event);
    if (this.selection) this.selection = [this.selection[0], x];
    const t = range[0] + x * (range[1] - range[0]);
    const near = (range[1] - range[0]) * 0.015;
    let best: JournalEntry | null = null;
    for (const entry of entries) {
      const d = Math.abs(entry.at * 1000 - t);
      if (d <= near && (!best || d < Math.abs(best.at * 1000 - t))) best = entry;
    }
    if (best) {
      const { title, detail } = this.entryText(best);
      this.hovered = `${this.when(best)} — ${title}${detail ? ` (${detail})` : ""}`;
    } else this.hovered = "";
  }

  private up(range: [number, number]): void {
    const selection = this.selection;
    this.selection = null;
    if (!selection) return;
    const [a, b] = [Math.min(...selection), Math.max(...selection)];
    // A drag of at least 2 % of the width and ten minutes zooms in; a click does nothing.
    const from = range[0] + a * (range[1] - range[0]);
    const to = range[0] + b * (range[1] - range[0]);
    if (b - a >= 0.02 && to - from >= 600000) {
      this.zoom = [from, to];
      this.limit = LIST_PAGE;
    }
  }

  private lanes(entries: JournalEntry[], range: [number, number]): TemplateResult {
    const [from, to] = range;
    const inRange = entries.filter((e) => e.at * 1000 >= from && e.at * 1000 <= to);
    const control = controlSpans(entries, from, to);
    const calls = callSpans(entries, from, to);
    const alarms = alarmSpans(entries, from, to);
    const subjects = [...new Set(alarms.map((a) => a.subject))].sort();
    const rows = Math.max(1, Math.min(4, subjects.length));
    const steps = waterSteps(entries, from, to);
    const [low, high] = waterRange(steps);
    const x = (t: number) => ((t - from) / (to - from)) * W;
    const y = (v: number) => WATER_H - 4 - ((v - low) / (high - low)) * (WATER_H - 8);
    let path = "";
    let last: number | null = null;
    for (const [t, v] of steps) {
      if (v == null) {
        last = null;
        continue;
      }
      path += last == null ? `M${x(t).toFixed(1)},${y(v).toFixed(1)}` : `H${x(t).toFixed(1)}V${y(v).toFixed(1)}`;
      last = v;
    }
    const narrow = this.offsetWidth > 0 && this.offsetWidth < 600;
    const ticks = timeTicks(from, to, this.language, narrow, profileZone(this.hass));
    const sel = this.selection;
    const shown = inRange.filter((e) => this.groups.has(groupOf(e)));
    return html`<div class="chart">
      <div class="labels" aria-hidden="true">
        <div class="label lane-control">${this.t("journal.lane_control")}</div>
        <div class="label lane-call">${this.t("journal.lane_call")}</div>
        <div class="label lane-water">
          ${this.t("journal.lane_water")}
          <span class="muted small"
            >${formatNumber(toShown(low), this.language, 0)}–${formatTemperature(high, this.language, 0)}</span
          >
        </div>
        <div class="label lane-alarm" style="height: ${rows * 12 + 12}px">${this.t("journal.lane_alarm")}</div>
        <div class="label lane-settings">${this.t("journal.lane_settings")}</div>
      </div>
      <div
        class="tracks"
        role="img"
        aria-label=${this.t("journal.summary", {
          count: String(inRange.length),
          calls: String(calls.length),
          alarms: String(alarms.length),
        })}
        @pointerdown=${(e: PointerEvent) => this.down(e)}
        @pointermove=${(e: PointerEvent) => this.move(e, shown, range)}
        @pointerup=${() => this.up(range)}
        @pointercancel=${() => (this.selection = null)}
        @pointerleave=${() => (this.hovered = "")}
      >
        ${ticks.map((tick) => html`<span class="grid" style="left: ${this.share(tick.t, range).toFixed(3)}%"></span>`)}
        <div class="track lane-control">
          ${control.map((span) => html`<span class="span control ${span.open ? "open" : ""}" style=${this.spanStyle(span, range)}></span>`)}
          ${this.groups.has("control")
            ? inRange.filter((e) => groupOf(e) === "control").map((e) => this.marker(e, range, e.kind))
            : nothing}
        </div>
        <div class="track lane-call">
          ${calls.map((span) => html`<span class="span call" style=${this.spanStyle(span, range)}></span>`)}
          ${this.groups.has("call")
            ? inRange
                .filter((e) => e.kind === "hot_water_request" || e.kind === "hot_water_request_end")
                .map((e) => this.marker(e, range, e.kind === "hot_water_request" ? "request" : "request end"))
            : nothing}
        </div>
        <div class="track lane-water">
          <svg viewBox="0 0 ${W} ${WATER_H}" preserveAspectRatio="none" aria-hidden="true">
            ${path ? svg`<path class="water" d=${path}></path>` : nothing}
          </svg>
          ${this.groups.has("water")
            ? inRange.filter((e) => e.kind === "circuit_need").map((e) => this.marker(e, range, "need"))
            : nothing}
          ${this.groups.has("water")
            ? inRange.filter((e) => e.kind === "mixing_target").map((e) => this.marker(e, range, "mixing"))
            : nothing}
        </div>
        <div class="track lane-alarm" style="height: ${rows * 12 + 12}px">
          ${alarms.map(({ subject, level, span }) => {
            const row = Math.min(rows - 1, subjects.indexOf(subject));
            return html`<span
              class="span alarm ${level}"
              style="${this.spanStyle(span, range)}; top: ${6 + row * 12}px"
              title=${this.alarmName(subject)}
            ></span>`;
          })}
        </div>
        <div class="track lane-settings">
          ${this.groups.has("settings")
            ? inRange.filter((e) => e.kind === "settings").map((e) => this.marker(e, range, "settings"))
            : nothing}
        </div>
        ${sel
          ? html`<span
              class="selection"
              style="left: ${(Math.min(...sel) * 100).toFixed(3)}%; width: ${(Math.abs(sel[1] - sel[0]) * 100).toFixed(3)}%"
            ></span>`
          : nothing}
      </div>
      <div></div>
      <div class="xaxis" aria-hidden="true">
        ${ticks.map(
          (tick) => html`<span class="tick" style=${tickStyle(this.share(tick.t, range))}>${tick.label}</span>`,
        )}
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------------------- render

  render() {
    if (!this.hass || !this.installation) return nothing;
    const answer = this.answer;
    const entries = answer?.entries ?? [];
    const range = this.shownWindow();
    const listed = shownEntries(entries, range[0], range[1], this.groups);
    const counts = new Map<Group, number>(GROUPS.map((g) => [g, 0]));
    for (const entry of entries) {
      const t = entry.at * 1000;
      if (t >= range[0] && t <= range[1]) counts.set(groupOf(entry), (counts.get(groupOf(entry)) ?? 0) + 1);
    }
    const lang = this.language;
    const zoomText = this.zoom
      ? this.t("journal.zoomed", {
          from: `${dayLabel(range[0], lang, profileZone(this.hass))} ${clock(range[0], lang, profileZone(this.hass))}`,
          to: `${dayLabel(range[1], lang, profileZone(this.hass))} ${clock(range[1], lang, profileZone(this.hass))}`,
        })
      : "";
    return html`
      <vtherm-smart-boiler-range
        .hass=${this.hass}
        .range=${this.range}
        .presets=${JOURNAL_PRESETS}
        .keep=${JOURNAL_DAYS}
        @range-changed=${(e: CustomEvent<Range>) => {
          e.stopPropagation(); // the Journal's own: the Overview and the Burner tab keep theirs
          this.pickRange(e.detail);
        }}
      ></vtherm-smart-boiler-range>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.title")}</h3>
        </div>
        <p class="muted small">
          ${this.zoom
            ? html`${zoomText} <button class="link" @click=${() => (this.zoom = null)}>${this.t("journal.unzoom")}</button>`
            : this.t("journal.hint", { days: String(answer?.days ?? 14), max: formatNumber(answer?.max ?? 2000, lang, 0) })}
        </p>
        ${this.retry.waiting ? html`<p class="muted small">${this.t("panel.reconnecting")}</p>` : nothing}
        ${this.error
          ? html`<p class="error" role="alert">${this.error}</p>`
          : !answer
            ? nothing
            : html`${this.lanes(entries, range)}
                <p class="hover small" aria-live="polite">${this.hovered || " "}</p>`}
      </section>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.list")}</h3>
          <div class="filters" role="group" aria-label=${this.t("journal.filter")}>
            ${GROUPS.map(
              (group) => html`<button
                class="chip ${group} ${this.groups.has(group) ? "on" : ""}"
                aria-pressed=${this.groups.has(group) ? "true" : "false"}
                @click=${() => this.toggle(group)}
              >
                <i class="dot ${group}"></i>${this.t(`journal.group_${group}`)}
                <span class="count">${counts.get(group) ?? 0}</span>
              </button>`,
            )}
          </div>
        </div>
        ${!answer
          ? nothing
          : listed.length === 0
            ? html`<p class="muted">${this.t("journal.empty")}</p>`
            : html`<ol class="list">
                ${listed.slice(0, this.limit).map((entry, index) => {
                  const { title, detail } = this.entryText(entry);
                  const group = groupOf(entry);
                  const raised = entry.kind === "alarm_on" || entry.kind === "alarm_changed";
                  const level = raised ? (entry.level === "warning" ? "warning" : "alarm") : "";
                  const why = entry.why;
                  const open = why != null && this.unfolded.has(entryKey(entry));
                  const id = `why-${index}`;
                  const words = html`<span>${title}</span>
                    ${detail ? html`<span class="muted small">${detail}</span>` : nothing}`;
                  return html`<li class="item">
                    <time class="muted small" datetime=${new Date(entry.at * 1000).toISOString()}>${this.when(entry)}</time>
                    <i class="dot ${group} ${level} ${entry.kind === "alarm_off" ? "cleared" : ""}" aria-hidden="true"></i>
                    <span class="what">
                      ${why
                        ? html`<button
                            class="unfold"
                            aria-expanded=${open ? "true" : "false"}
                            aria-controls=${id}
                            @click=${() => this.toggleWhy(entry)}
                          >
                            ${words}
                            <span class="hint"
                              >${this.t(open ? "why.hide" : "why.show")}<i
                                class="chevron ${open ? "open" : ""}"
                                aria-hidden="true"
                              ></i
                            ></span>
                          </button>`
                        : words}
                      ${why && open ? this.whyPart(entry, why, id) : nothing}
                    </span>
                  </li>`;
                })}
              </ol>
              ${listed.length > this.limit
                ? html`<button class="more" @click=${() => (this.limit += LIST_PAGE)}>
                    ${this.t("journal.more", { count: String(listed.length - this.limit) })}
                  </button>`
                : nothing}`}
      </section>
    `;
  }

  static styles = css`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      container-type: inline-size;
      --sb-call: #eb6834;
      --sb-water: #2a78d6;
      --sb-control: rgba(127, 127, 127, 0.28);
      --sb-settings: #7f56d9;
      --sb-dhw: #c2449f; /* I22: hot water, as the Overview's lane draws it */
      --sb-warn: #a35f00;
      --sb-bad: #c62828;
      --sb-good: #2e7d32;
    }
    :host([dark]) {
      --sb-water: #5b9cf0;
      --sb-settings: #a68af0;
      --sb-warn: #f0a030;
      --sb-bad: #ef6a5e;
      --sb-good: #66bb6a;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      min-width: 0;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px 16px;
      margin-bottom: 6px;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    p {
      margin: 6px 0;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--sb-bad);
    }
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    button {
      font: inherit;
      cursor: pointer;
    }
    .chip {
      appearance: none;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      background: transparent;
      color: var(--primary-text-color);
      border-radius: 999px;
      min-height: 32px;
      padding: 0 12px;
      font-size: 13px;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .chip:not(.on) {
      color: var(--secondary-text-color);
      opacity: 0.7;
    }
    .chip:not(.on) .dot {
      background: transparent;
      box-shadow: inset 0 0 0 1.5px var(--secondary-text-color);
    }
    .chip .count {
      font-variant-numeric: tabular-nums;
      color: var(--secondary-text-color);
    }
    .more {
      appearance: none;
      border: 1px solid var(--primary-color);
      background: transparent;
      color: var(--primary-color);
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font-weight: 600;
      margin-top: 10px;
    }
    .chip:focus-visible,
    .more:focus-visible,
    .link:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .link {
      appearance: none;
      border: 0;
      background: transparent;
      color: var(--primary-color);
      padding: 0 4px;
      font-size: 12px;
    }
    .chart {
      display: grid;
      grid-template-columns: 120px minmax(0, 1fr);
      column-gap: 10px;
      margin-top: 8px;
    }
    @container (max-width: 600px) {
      .chart {
        grid-template-columns: 72px minmax(0, 1fr);
      }
    }
    .labels {
      display: flex;
      flex-direction: column;
    }
    .label {
      display: flex;
      flex-direction: column;
      justify-content: center;
      font-size: 12px;
      font-weight: 500;
      color: var(--secondary-text-color);
      line-height: 1.2;
    }
    .lane-control,
    .lane-call,
    .lane-settings {
      height: 28px;
    }
    .lane-water {
      height: ${WATER_H}px;
    }
    .tracks {
      position: relative;
      touch-action: pan-y;
      cursor: crosshair;
      user-select: none;
    }
    .track {
      position: relative;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .track:last-of-type {
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .grid {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 1px;
      background: var(--divider-color, rgba(0, 0, 0, 0.12));
      pointer-events: none;
    }
    .span {
      position: absolute;
      border-radius: 3px;
      pointer-events: none;
    }
    .span.control {
      top: 2px;
      bottom: 2px;
      background: var(--sb-control);
      border-radius: 4px;
    }
    .span.call {
      top: 7px;
      bottom: 7px;
      background: var(--sb-call);
    }
    .span.alarm {
      height: 8px;
    }
    .span.alarm.alarm {
      background: var(--sb-bad);
    }
    .span.alarm.warning {
      background: var(--sb-warn);
    }
    .span.open {
      border-top-right-radius: 0;
      border-bottom-right-radius: 0;
    }
    svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      overflow: visible;
    }
    .water {
      fill: none;
      stroke: var(--sb-water);
      stroke-width: 2px;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
    }
    .marker {
      position: absolute;
      top: 50%;
      width: 10px;
      height: 10px;
      margin: -5px 0 0 -5px;
      border-radius: 50%;
      background: var(--card-background-color, #fff);
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
    }
    .marker.started,
    .marker.stopped {
      border: 2px solid var(--secondary-text-color);
      box-sizing: border-box;
    }
    .marker.stopped {
      background: var(--secondary-text-color);
    }
    .marker.handed_back {
      border: 2px solid var(--sb-bad);
      box-sizing: border-box;
    }
    /* The stop's hand-back not confirmed yet: owed, sent again at the next start. */
    .marker.hand_back_unconfirmed {
      border: 2px dashed var(--sb-bad);
      box-sizing: border-box;
    }
    /* I23.5: kept through a settings save, no hand-back: the next run takes it up. */
    .marker.kept_at_save {
      border: 2px dashed var(--sb-good);
      box-sizing: border-box;
    }
    .marker.took_over {
      border: 2px solid var(--sb-good);
      box-sizing: border-box;
    }
    /* I22.19: a restart of the boiler's interface; I22: a hot-water request asked, and its end. */
    .marker.interface_restart {
      border: 2px dashed var(--sb-warn);
      box-sizing: border-box;
    }
    .marker.request {
      background: var(--sb-dhw);
      border-radius: 2px;
      width: 8px;
      height: 8px;
      margin: -4px 0 0 -4px;
    }
    .marker.request.end {
      background: var(--card-background-color, #fff);
      border: 2px solid var(--sb-dhw);
      box-sizing: border-box;
    }
    .marker.need {
      top: 8px;
      background: var(--sb-water);
      border-radius: 2px;
      width: 8px;
      height: 8px;
      margin: -4px 0 0 -4px;
    }
    /* I28.5: a mixed circuit's target written, under the boiler's water; its valve closed for
       safety, on control's lane. */
    .marker.mixing {
      top: auto;
      bottom: 4px;
      background: var(--card-background-color, #fff);
      border: 2px solid var(--sb-water);
      border-radius: 2px;
      box-sizing: border-box;
      width: 8px;
      height: 8px;
      margin: 0 0 0 -4px;
    }
    .marker.mixing_closed {
      background: var(--sb-bad);
      border-radius: 2px;
    }
    .marker.settings {
      background: var(--sb-settings);
      border-radius: 2px;
      transform: rotate(45deg);
    }
    .selection {
      position: absolute;
      top: 0;
      bottom: 0;
      background: color-mix(in srgb, var(--primary-color) 18%, transparent);
      border-left: 1px solid var(--primary-color);
      border-right: 1px solid var(--primary-color);
      pointer-events: none;
    }
    .xaxis {
      position: relative;
      height: 18px;
      margin-top: 4px;
      font-size: 11px;
      color: var(--secondary-text-color);
    }
    .tick {
      position: absolute;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .hover {
      min-height: 1.4em;
      color: var(--primary-text-color);
    }
    .list {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
    }
    .item {
      display: grid;
      grid-template-columns: 112px 12px minmax(0, 1fr);
      align-items: baseline;
      gap: 10px;
      padding: 7px 0;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    @container (max-width: 600px) {
      .item {
        grid-template-columns: 12px minmax(0, 1fr);
      }
      .item time {
        grid-column: 1 / -1;
      }
    }
    .what {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }
    .dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      flex: none;
    }
    .dot.control {
      background: var(--secondary-text-color);
    }
    .dot.call {
      background: var(--sb-call);
    }
    .dot.water {
      background: var(--sb-water);
    }
    .dot.alarm {
      background: var(--sb-bad);
    }
    .dot.alarm.warning {
      background: var(--sb-warn);
    }
    .dot.alarm.cleared {
      background: var(--sb-good);
    }
    .dot.settings {
      background: var(--sb-settings);
      border-radius: 2px;
      transform: rotate(45deg) scale(0.85);
    }
    .unfold {
      appearance: none;
      border: 0;
      background: transparent;
      color: inherit;
      padding: 0;
      margin: 0;
      text-align: start;
      display: flex;
      flex-direction: column;
      gap: 2px;
      width: 100%;
    }
    .unfold:focus-visible,
    .to-chart:focus-visible,
    .scroll:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
      border-radius: 4px;
    }
    .hint {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      color: var(--primary-color);
      font-size: 12px;
      font-weight: 500;
    }
    .chevron {
      width: 6px;
      height: 6px;
      border-right: 1.5px solid currentColor;
      border-bottom: 1.5px solid currentColor;
      transform: rotate(45deg);
      margin-top: -3px;
    }
    .chevron.open {
      transform: rotate(-135deg);
      margin-top: 3px;
    }
    .why {
      display: flex;
      flex-direction: column;
      gap: 10px;
      margin-top: 8px;
      padding: 10px 12px;
      border-radius: 8px;
      background: color-mix(in srgb, var(--primary-text-color) 5%, transparent);
      min-width: 0;
      font-size: 13px;
    }
    .why table {
      border-collapse: collapse;
    }
    .why caption {
      text-align: start;
      font-size: 12px;
      font-weight: 600;
      padding-bottom: 4px;
    }
    .facts {
      max-width: 100%;
      align-self: flex-start;
    }
    .facts th {
      text-align: start;
      font-weight: 400;
      color: var(--secondary-text-color);
      padding: 2px 24px 2px 0;
      vertical-align: top;
    }
    .facts td {
      padding: 2px 0;
      font-variant-numeric: tabular-nums;
      min-width: 5.5em;
      overflow-wrap: break-word;
    }
    .scroll {
      overflow-x: auto;
      max-width: 100%;
    }
    .rooms {
      min-width: 100%;
    }
    .rooms th,
    .rooms td {
      text-align: start;
      padding: 4px 12px 4px 0;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
      vertical-align: top;
    }
    .rooms thead th {
      border-top: 0;
      color: var(--secondary-text-color);
      font-size: 12px;
      font-weight: 500;
    }
    .rooms tbody th {
      font-weight: 500;
      white-space: normal;
      min-width: 7em;
      max-width: 11em;
    }
    .rooms td.status {
      white-space: normal;
      min-width: 150px;
    }
    .starts tbody th {
      min-width: 0;
      white-space: nowrap;
    }
    .rooms tr.out {
      color: var(--secondary-text-color);
    }
    .to-chart {
      align-self: flex-start;
      padding: 0;
      font-size: 13px;
      font-weight: 600;
    }
  `;
}

if (!customElements.get(JOURNAL_TAG)) {
  customElements.define(JOURNAL_TAG, SmartBoilerJournal);
}
