// The burner's starts on the Analyses tab (docs/en/development/plans/plan-w63-analyses-tab.md,
// W63-D6 to D8): a bar for each of the last 28 days, the last 7 stronger, over the starts of each
// clock hour — their average, or those of the day pointed at or held. Plain HTML, so no width is
// measured. The view keeps what is pointed at and held (`Picked`): dates and hours, never texts or
// places, so a new answer draws them again.
import { css, html, nothing, type TemplateResult } from "lit";
import { repeat } from "lit/directives/repeat.js";
import {
  WHOLE_DAYS_NEEDED,
  countTicks,
  dayHours,
  daySlots,
  hourProfile,
  lastWeek,
  meanDigits,
  meansOf,
  weekBefore,
  type DaySlot,
  type HourBar,
  type Means,
  type StoredDay,
} from "./analyses";
import { formatNumber, formatTemperature } from "./format";
import { pluralOf } from "./localize";
import { dayLabel, shortDayLabel } from "./timeline";

/** What the card draws, worked out once for each answer and day. */
export interface StartsData {
  slots: DaySlot[];
  week: Means;
  before: Means;
  all: Means;
  /** Each clock hour's mean. */
  profile: HourBar[];
}

export function startsData(days: StoredDay[], now: number, zone?: string): StartsData {
  const slots = daySlots(days, now, zone);
  return {
    slots,
    week: meansOf(lastWeek(slots)),
    before: meansOf(weekBefore(slots)),
    all: meansOf(slots),
    profile: hourProfile(slots, zone),
  };
}

/** What one chart has pointed at and held, read and written where the view keeps it. */
export interface Picked<T> {
  pointed: T | null;
  held: T | null;
  /** The bar last focused or clicked: where Tab enters the chart. */
  stop: T | null;
  /** The finger on the chart, or lifted from it last. */
  finger: Finger | null;
}

interface Finger {
  id: number;
  /** Where it came down, and on which bar. */
  x: number;
  y: number;
  bar: number;
  /** It has moved over to another bar: a slide, no more a tap. */
  slid: boolean;
  /** When a slide ended, ms; `null` while it goes on. */
  lifted: number | null;
}

export interface StartsWords {
  /** A text of the section "analyses". */
  t: (key: string, values?: Record<string, string>) => string;
  /** The user's language, for numbers and dates. */
  language: string;
  /** The language the texts are in, for their plural forms. */
  textLanguage: string;
  /** Home Assistant's zone, the days' own. */
  zone?: string;
  /** The note that the days are in Home Assistant's zone, where the profile's differs. */
  zoneNote: string | null;
}

// ------------------------------------------------------------------------------ the texts

function meanText(mean: number, words: StartsWords): string {
  return formatNumber(mean, words.language, meanDigits(mean));
}

function sentence(data: StartsData, words: StartsWords): string {
  const { week, before } = data;
  if (week.starts === null) {
    return words.t("starts_too_few_days", { days: String(week.whole), need: String(WHOLE_DAYS_NEEDED) });
  }
  const count = meanText(week.starts, words);
  const form = pluralOf(week.starts, words.textLanguage, meanDigits(week.starts));
  return before.starts === null
    ? words.t(`starts_week_${form}`, { count })
    : words.t(`starts_week_before_${form}`, { count, before: meanText(before.starts, words) });
}

/** Under the sentence, only where it compares two weeks: the weather of both, where known. */
function weather(data: StartsData, words: StartsWords): string | null {
  const { week, before } = data;
  if (week.starts === null || before.starts === null) return null;
  if (week.outdoor === null || before.outdoor === null) return words.t("starts_weather_only");
  // A number and its unit stay on one line.
  const whole = (celsius: number) => formatTemperature(celsius, words.language).replace(" ", "\u00a0");
  return words.t("starts_weather", { now: whole(week.outdoor), before: whole(before.outdoor) });
}

function dateText(slot: DaySlot, words: StartsWords): string {
  return dayLabel(slot.start, words.language, words.zone);
}

function dayText(slot: DaySlot, words: StartsWords): string {
  const date = dateText(slot, words);
  if (slot.starts === null) return words.t("day_none", { date });
  const form = pluralOf(slot.starts, words.textLanguage, 0);
  const parts = [words.t(`day_starts_${form}`, { date, count: formatNumber(slot.starts, words.language, 0) })];
  if (slot.outdoor !== null) parts.push(words.t("day_outdoor", { outdoor: formatTemperature(slot.outdoor, words.language) }));
  if (slot.state === "part") parts.push(words.t("day_part"));
  return parts.join(", ");
}

const clockHour = (hour: number) => String(hour).padStart(2, "0");

/** An hour's text: of the day with `date`, or of the average where `date` is `null`. */
function hourText(bar: HourBar, at: number, date: string | null, words: StartsWords): string {
  const hour = clockHour(at);
  if (date === null) {
    return bar.count === null ? words.t("hour_mean_none", { hour }) : words.t("hour_mean", { hour, count: meanText(bar.count, words) });
  }
  if (bar.count === null) return words.t("hour_none", { date, hour });
  return words.t(bar.state === "part" ? "hour_part" : "hour", { date, hour, count: formatNumber(bar.count, words.language, 0) });
}

// ------------------------------------------------------------------------------ pointing

/** The pointed one, else the held one. */
export function shownOf<T>(picked: Picked<T>): T | null {
  return picked.pointed ?? picked.held;
}

/** The arrows, Home and End move the focus along a chart's bars, stopping at its ends. */
function move(e: KeyboardEvent): void {
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const bars = [...(e.currentTarget as HTMLElement).querySelectorAll("button")];
  const at = bars.findIndex((bar) => bar === (e.target as HTMLElement).closest("button"));
  if (at < 0) return;
  const last = bars.length - 1;
  const targets: Record<string, number> = { ArrowLeft: Math.max(0, at - 1), ArrowRight: Math.min(last, at + 1), Home: 0, End: last };
  if (!Object.hasOwn(targets, e.key)) return;
  e.preventDefault();
  bars[targets[e.key]].focus();
}

/** Whether the browser shows the focus of `element`; one that does not know of it: yes. */
function focusShown(element: Element): boolean {
  try {
    return element.matches(":focus-visible");
  } catch {
    return true;
  }
}

/** The widest a column gets, px: with few days the columns end before their box does. */
const COLUMN_PX = 56;
/** How long after a slide the browser may still send the click of its finger, ms. */
const LATE_CLICK_MS = 500;

/** The place of the column at `x` among `count`; beside them, the nearest one's. */
function columnAt(box: DOMRect, x: number, count: number): number {
  const at = Math.floor((x - box.left) / Math.min(COLUMN_PX, box.width / count));
  return Math.max(0, Math.min(count - 1, at));
}

/** A finger moved sideways over a chart holds the bar under it, one after another: a phone's bars
 * are too narrow to hit. One that stays on its bar is a tap, which the bar's click takes. */
function sliding<T>(picked: Picked<T>, values: readonly T[]) {
  const under = (e: PointerEvent) =>
    columnAt((e.currentTarget as HTMLElement).getBoundingClientRect(), e.clientX, values.length);
  const mine = (e: PointerEvent) => (picked.finger?.id === e.pointerId && picked.finger.lifted === null ? picked.finger : null);
  return {
    down: (e: PointerEvent) => {
      picked.finger =
        e.pointerType === "touch"
          ? { id: e.pointerId, x: e.clientX, y: e.clientY, bar: under(e), slid: false, lifted: null }
          : null;
    },
    move: (e: PointerEvent) => {
      const finger = mine(e);
      if (!finger) return;
      const at = under(e);
      if (!finger.slid) {
        // Up or down it scrolls the page.
        if (at === finger.bar || Math.abs(e.clientX - finger.x) <= Math.abs(e.clientY - finger.y)) return;
        finger.slid = true;
      }
      picked.held = values[at];
      picked.pointed = null;
    },
    up: (e: PointerEvent) => {
      const finger = mine(e);
      if (finger) finger.lifted = Date.now();
    },
    cancel: (e: PointerEvent) => {
      if (mine(e)) picked.finger = null;
    },
  };
}

/** Whether a click is the end of a slide, which holds what it holds already. */
function endsSlide<T>(picked: Picked<T>): boolean {
  const finger = picked.finger;
  picked.finger = null;
  return finger !== null && finger.slid && Date.now() - (finger.lifted ?? Date.now()) <= LATE_CLICK_MS;
}

/** One chart's bar: what every bar does, whatever it stands for. */
function bar<T extends string | number>(o: {
  picked: Picked<T>;
  value: T;
  /** Where Tab enters the chart. */
  stop: boolean;
  kind: "day" | "hour";
  classes: string;
  count: number | null;
  top: number;
  text: string;
}): TemplateResult {
  const { picked, value } = o;
  const leave = () => {
    if (picked.pointed === value) picked.pointed = null;
  };
  const held = picked.held === value;
  const classes = [
    `${o.kind}-col`,
    o.classes,
    o.count === 0 ? "zero" : "",
    held ? "held" : "",
    shownOf(picked) === value ? "shown" : "",
  ];
  return html`<button
    type="button"
    class=${classes.filter(Boolean).join(" ")}
    data-date=${o.kind === "day" ? value : nothing}
    data-hour=${o.kind === "hour" ? value : nothing}
    tabindex=${o.stop ? "0" : "-1"}
    aria-pressed=${held ? "true" : "false"}
    aria-label=${o.text}
    @pointerenter=${(e: PointerEvent) => {
      if (e.pointerType !== "touch") picked.pointed = value;
    }}
    @pointerleave=${leave}
    @focus=${(e: FocusEvent) => {
      picked.stop = value;
      if (focusShown(e.currentTarget as Element)) picked.pointed = value;
    }}
    @blur=${leave}
    @click=${() => {
      if (endsSlide(picked)) return;
      picked.stop = value;
      picked.held = picked.held === value ? null : value;
      picked.pointed = null;
    }}
  >${o.count === null ? nothing : html`<i class="${o.kind}-bar" style="height: ${((o.count / o.top) * 100).toFixed(1)}%"></i>`}</button>`;
}

// ------------------------------------------------------------------------------ the two charts

/** A line of the scale with its number. */
function rule(value: number, top: number, text: string): TemplateResult {
  return html`<span class="rule" style="bottom: ${((value / top) * 100).toFixed(1)}%" aria-hidden="true"><b>${text}</b></span>`;
}

const columnsOf = (count: number) => `grid-template-columns: repeat(${count}, minmax(0, ${COLUMN_PX}px))`;

function daysPlot(data: StartsData, words: StartsWords, picked: Picked<string>): TemplateResult {
  const { slots } = data;
  const ticks = countTicks(Math.max(0, ...slots.map((slot) => slot.starts ?? 0)));
  const top = ticks[ticks.length - 1];
  const last = slots.length - 1;
  const stop = (slots.find((slot) => slot.date === picked.stop) ?? slots[last]).date;
  const recent = new Set(lastWeek(slots));
  const mean = data.all.starts;
  const columns = columnsOf(slots.length);
  const slide = sliding(
    picked,
    slots.map((slot) => slot.date),
  );
  return html`<div class="days-plot" role="group" aria-label=${words.t("days_label")}>
    <div class="area">
      ${ticks.map((v) => rule(v, top, formatNumber(v, words.language, 0)))}
      <div
        class="cols"
        style=${columns}
        @keydown=${move}
        @pointerdown=${slide.down}
        @pointermove=${slide.move}
        @pointerup=${slide.up}
        @pointercancel=${slide.cancel}
      >
        ${repeat(
          slots,
          (slot) => slot.date,
          (slot) =>
            bar({
              picked,
              value: slot.date,
              stop: slot.date === stop,
              kind: "day",
              classes: [recent.has(slot) ? "recent" : "", slot.state === "whole" ? "" : slot.state].filter(Boolean).join(" "),
              count: slot.starts,
              top,
              text: dayText(slot, words),
            }),
        )}
      </div>
      ${mean === null ? nothing : html`<div class="mean-line" style="bottom: ${((mean / top) * 100).toFixed(1)}%"></div>`}
    </div>
    <div class="places" style=${columns} aria-hidden="true">
      ${slots.map((slot, k) => html`<span>${(last - k) % 7 === 0 ? shortDayLabel(slot.start, words.language, words.zone) : nothing}</span>`)}
    </div>
  </div>`;
}

function hoursPlot(bars: HourBar[], date: string | null, title: string, words: StartsWords, picked: Picked<number>): TemplateResult {
  const most = Math.max(0, ...bars.map((item) => item.count ?? 0));
  const top = date === null ? most || 1 : Math.max(1, most);
  const topText = date === null && most ? meanText(top, words) : formatNumber(top, words.language, 0);
  const stop = picked.stop ?? 0;
  const columns = columnsOf(bars.length);
  const slide = sliding(
    picked,
    bars.map((_, hour) => hour),
  );
  return html`<div class="hours-plot" role="group" aria-label=${title}>
    <div class="area">
      ${rule(0, top, formatNumber(0, words.language, 0))}${rule(top, top, topText)}
      <div
        class="cols"
        style=${columns}
        @keydown=${move}
        @pointerdown=${slide.down}
        @pointermove=${slide.move}
        @pointerup=${slide.up}
        @pointercancel=${slide.cancel}
      >
        ${bars.map((item, hour) =>
          bar({
            picked,
            value: hour,
            stop: hour === stop,
            kind: "hour",
            classes: item.state === "known" ? "" : item.state,
            count: item.count,
            top,
            text: hourText(item, hour, date, words),
          }),
        )}
      </div>
    </div>
    <div class="places" style=${columns} aria-hidden="true">
      ${bars.map((_, hour) => html`<span>${hour % 3 === 0 ? clockHour(hour) : nothing}</span>`)}
    </div>
  </div>`;
}

/** Only what the days' chart draws. */
function legend(data: StartsData, words: StartsWords): TemplateResult {
  const { slots } = data;
  const recent = lastWeek(slots);
  const mean = data.all.starts;
  const items: [string, string, boolean][] = [
    ["recent", words.t("legend_recent"), recent.some((slot) => slot.starts !== null)],
    ["earlier", words.t("legend_earlier"), slots.slice(0, -recent.length).some((slot) => slot.starts !== null)],
    ["average", mean === null ? "" : words.t("legend_mean", { count: meanText(mean, words) }), mean !== null],
    ["part", words.t("legend_part"), slots.some((slot) => slot.state === "part")],
    ["none", words.t("legend_none"), slots.some((slot) => slot.state === "none")],
  ];
  return html`<div class="legend">
    ${items.filter(([, , drawn]) => drawn).map(([mark, text]) => html`<span><i class="mark ${mark}"></i>${text}</span>`)}
  </div>`;
}

/** The whole card; `data` has a day or more. */
export function startsCard(data: StartsData, words: StartsWords, days: Picked<string>, hours: Picked<number>): TemplateResult {
  const day = data.slots.find((slot) => slot.date === shownOf(days)) ?? null;
  const date = day && dateText(day, words);
  const bars = day ? dayHours(day, words.zone) : data.profile;
  // What is pointed at, the hour before the day; else what is held, the hour first too.
  const hour = hours.pointed ?? (days.pointed === null ? hours.held : null);
  const line = hour !== null ? hourText(bars[hour], hour, date, words) : day ? dayText(day, words) : " ";
  const title = date === null ? words.t("hours_mean") : words.t("hours_day", { date });
  const under = weather(data, words);
  const release = (e: KeyboardEvent) => {
    if (e.key !== "Escape" || (shownOf(days) === null && shownOf(hours) === null)) return;
    days.pointed = days.held = null;
    hours.pointed = hours.held = null;
    e.stopPropagation();
  };
  return html`<section class="card starts-card" @keydown=${release}>
    <h3>${words.t("starts")}</h3>
    <p class="starts-sentence">${sentence(data, words)}</p>
    ${under === null ? nothing : html`<p class="starts-weather muted small">${under}</p>`}
    <p class="muted small">${words.t("starts_hint")}</p>
    ${words.zoneNote === null ? nothing : html`<p class="muted small">${words.zoneNote}</p>`}
    ${legend(data, words)} ${daysPlot(data, words, days)}
    <p class="starts-line">${line}</p>
    <h4>${title}</h4>
    ${hoursPlot(bars, date, title, words, hours)}
  </section>`;
}

export const startsStyles = css`
  .starts-sentence {
    margin: 6px 0 4px;
    font-size: 16px;
    font-weight: 600;
    line-height: 1.35;
  }
  .starts-weather {
    margin: 0 0 10px;
  }
  .starts-card .legend {
    margin-top: 12px;
  }
  .mark {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 2px;
    box-sizing: border-box;
  }
  .mark.recent {
    background: var(--sb-bar);
  }
  .mark.earlier {
    background: var(--sb-bar-earlier);
  }
  .mark.average {
    width: 16px;
    height: 0;
    border-radius: 0;
    border-top: 2px dashed var(--primary-text-color);
  }
  .mark.part {
    border: 1px solid var(--sb-bar);
    background: repeating-linear-gradient(45deg, var(--sb-bar) 0 2px, transparent 2px 4px);
  }
  .mark.none {
    background: var(--sb-no-data);
  }
  /* A chart: its scale's numbers on the left, its columns, their places below. The columns touch,
     so the pointer is always on one; the 2 px between the bars are the bars' own. */
  .days-plot,
  .hours-plot {
    margin-top: 14px;
    font-variant-numeric: tabular-nums;
  }
  .area {
    position: relative;
    height: 140px;
    margin-left: 32px;
  }
  .hours-plot .area {
    height: 96px;
  }
  .rule {
    position: absolute;
    left: 0;
    right: 0;
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
  }
  .rule b {
    position: absolute;
    right: 100%;
    padding-right: 6px;
    font-size: 11px;
    font-weight: 400;
    line-height: 14px;
    transform: translateY(-50%);
    color: var(--secondary-text-color);
  }
  .cols {
    position: absolute;
    inset: 0;
    display: grid;
    touch-action: pan-y; /* a finger moved sideways picks the bars, up or down it scrolls */
  }
  .cols button {
    --sb-this: var(--sb-bar);
    appearance: none;
    position: relative;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    min-width: 0;
    height: 100%;
    margin: 0;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
    user-select: none;
    -webkit-user-select: none;
    -webkit-tap-highlight-color: transparent;
  }
  .cols .day-col {
    --sb-this: var(--sb-bar-earlier);
  }
  .cols .day-col.recent {
    --sb-this: var(--sb-bar);
  }
  .day-bar,
  .hour-bar {
    display: block;
    box-sizing: border-box;
    width: calc(100% - 2px);
    max-width: 24px;
    min-height: 2px;
    border-radius: 3px 3px 0 0;
    background: var(--sb-this);
  }
  .zero .day-bar,
  .zero .hour-bar {
    border-radius: 0;
  }
  .part .day-bar,
  .part .hour-bar {
    border: 1px solid var(--sb-this);
    background: repeating-linear-gradient(45deg, var(--sb-this) 0 2px, transparent 2px 5px);
  }
  .cols .none::before {
    content: "";
    width: calc(100% - 2px);
    max-width: 24px;
    height: 100%;
    background: var(--sb-no-data);
  }
  /* Pointed at or held: a ring round the bar, not a colour alone; held, a mark under it too. */
  .cols .shown {
    z-index: 1;
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
  }
  .shown .day-bar,
  .shown .hour-bar,
  .cols .none.shown::before {
    outline: 2px solid var(--primary-text-color);
    outline-offset: 0;
  }
  .cols .held::after {
    content: "";
    position: absolute;
    left: 50%;
    bottom: -7px;
    border: 4px solid transparent;
    border-top-width: 0;
    border-bottom: 5px solid var(--primary-text-color);
    transform: translateX(-50%);
  }
  .cols button:focus-visible {
    z-index: 2;
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 2px;
    border-radius: 2px;
  }
  .mean-line {
    position: absolute;
    left: 0;
    right: 0;
    border-top: 1px dashed var(--primary-text-color);
    pointer-events: none;
    z-index: 1;
  }
  .places {
    display: grid;
    margin: 9px 0 0 32px;
    height: 14px;
    font-size: 11px;
    line-height: 14px;
    color: var(--secondary-text-color);
  }
  .places span {
    display: flex;
    justify-content: center;
    min-width: 0;
    white-space: nowrap;
  }
  .starts-line {
    min-height: 1.4em;
    margin: 8px 0 0;
    font-size: 13px;
    line-height: 1.4;
    font-variant-numeric: tabular-nums;
  }
  h4 {
    margin: 16px 0 0;
    font-size: 13px;
    font-weight: 600;
    line-height: 1.35;
  }
  /* A narrow card: the lines that change as a day is pointed at keep room for two, so what is
     below them stays in its place. */
  @container (max-width: 560px) {
    .starts-line {
      min-height: 2.8em;
    }
    h4 {
      display: flex;
      align-items: flex-end;
      min-height: 2.7em;
      margin-top: 0;
    }
    /* The last date ends with its column: centred it would leave the chart. */
    .places span:last-child {
      justify-content: flex-end;
    }
  }
  /* The browser's forced colours: the bars and marks keep theirs, which say what they mean; what
     only outlines them, and the hatching of no data, takes a colour seen on that background. */
  @media (forced-colors: active) {
    :host {
      --sb-hatch: GrayText;
    }
    .day-bar,
    .hour-bar,
    .cols .none::before,
    .cols .held::after,
    .mark,
    .dot {
      forced-color-adjust: none;
    }
    .shown .day-bar,
    .shown .hour-bar,
    .cols .none.shown::before,
    .cols button:focus-visible {
      outline-color: Highlight;
    }
    .cols .held::after {
      border-bottom-color: Highlight;
    }
    .mark.average {
      border-top-color: CanvasText;
    }
  }
`;
