# Plan W63 — The Analyses tab rebuilt

Status: where this item stands is on [the board](../plan.md).

The owner's decisions of 2026-12-28: the hour grid is hard to read, a chart takes its place; the
energy signature gives its result first, and an empty card says what is missing; the tab gets three
sub-tabs. Two additions are ours, shown to the owner on the screenshot: the outdoor temperature of
both weeks, and a day with gaps hatched and left out of the averages. Nothing here changes control
or what is written to a boiler. The tab is one element, `vtherm-smart-boiler-analyses`, on the page
and in the VTherm Dashboard, light and dark, in English and in Polish.

## Sub-tabs

The owner, 2026-12-28: in the VTherm Dashboard the three sub-tabs are pages of the menu, under
headings by subject (Burner, Energy, Diagnostics; and, on 2026-12-29, Configuration over the
settings); the row of buttons stays on the plugin's own page only.

**W63-D1 Three sub-tabs, always all three.** New file `frontend/src/analyses-sections.ts`:

```ts
export const SECTIONS = ["burner", "energy", "diagnostics"] as const;
export type Section = (typeof SECTIONS)[number];
export function sectionOf(value: unknown): Section; // an unknown value: "burner"
export const sectionChoice: { section: Section }; // kept while Home Assistant's page is open
```

The view reads `sectionOf(sectionChoice.section)` as it is made and writes it at each choice, so the
choice survives the dashboard making the page anew, as `tabRange` does (`dashboard-views.ts`, which
does not change). It is not in the address. A reload of the browser's page starts at the first.

`render()` always draws, whatever the state of the days' answer: `<nav class="sections">` with a
label and three `<button class="section" data-section="…">`, `aria-current` `"page"` or `"false"`,
then three `<div class="box" data-section="…">`, all mounted, all but one with `hidden`
(`[hidden] { display: none !important; }`). The row looks quieter than the page's own tabs: no
filled background, the current one underlined, one line on a phone (`overflow-x: auto`,
`white-space: nowrap`). Keyboard: plain buttons — Tab, Enter, Space —, as the page's tabs.

- `burner`: the starts card (D3 to D8). `energy`: the signature card (D9 to D12).
- `diagnostics`: `<vtherm-smart-boiler-gateway-health .hass .installation>` alone, imported from
  `./gateway-health` and drawn always; its own `hidden` attribute stays its own. That file and
  `status-view.ts` do not change here: other work makes it say what to pick where nothing is set up
  and takes it off Status and alarms as the branches merge. Until then the box can be empty.

**W63-D2 The days' answer inside the first two boxes.** Loading (`panel.loading`), reconnecting
(`panel.reconnecting`, above what is shown), an error (`role="alert"`), empty: each stands in both.
A dropped connection keeps what is shown and reads again (`Reconnect`). A broken answer
(`listIn`) shows the error; the next good read clears it. The element put back into the page reads
the days again where its last good read is 30 minutes old or older, or from another day in Home
Assistant's zone, or where there is none: else days that passed meanwhile would read as "no data".

The signature's `ResizeObserver`: a hidden box gives width 0, which the code ignores, and the true
width comes as the box is shown. Today only the first `.plot` is ever observed; it now observes
the `.plot` in the page whenever that element is another one, and forgets its observer in
`disconnectedCallback`.

## The burner's starts

**W63-D3 The days** (`analyses.ts`, pure). `hourRows`, `hourMeans`, `levelOf` and `HourRow` go;
`niceAxis`, `axisTicks`, `signatureRanges` and `changeRange` stay. `StoredDay` gains
`observed_s?`, `outdoor_mean?`, `unseen_hours?`, each `… | null`.

```ts
export const SLOTS = 28, WEEK_DAYS = 7, WHOLE_DAYS_NEEDED = 4, WHOLE_DAY = 0.9;
export type DayState = "whole" | "part" | "none";
export interface DaySlot { date: string; start: number /* ms */; state: DayState;
  starts: number | null; outdoor: number | null; day: StoredDay | null }
export function daySlots(days: StoredDay[], now: number, zone?: string): DaySlot[]; // oldest first
export interface Means { whole: number; starts: number | null; outdoor: number | null }
export function meansOf(slots: DaySlot[]): Means;
export function lastWeek(slots: DaySlot[]): DaySlot[];   // the last 7 slots
export function weekBefore(slots: DaySlot[]): DaySlot[]; // the 7 before them
export type HourState = "known" | "part" | "none";
export interface HourBar { count: number | null; state: HourState }
export function dayHours(slot: DaySlot, zone?: string): HourBar[];     // 24
export function hourProfile(slots: DaySlot[], zone?: string): HourBar[]; // 24, the means
```

- Slots: from `pickableDays(now, zone, SLOTS + 2)`, without today; the last is yesterday where its
  summary is kept, else the day before. They begin at the oldest day kept where that is inside the
  28. No day kept in the 28: `[]`, and the card is today's short empty line.
- A day is found by its date; of two with one date, the one that starts at the slot's start, else
  the later. An entry that is no object, or whose `start` is no time the browser can show, is left
  out; so is one whose `starts` is not a whole number of 0 or more (the slot is `none`).
- `whole`: `observed_s` is a number and at least 90 % of `end − start`. Else a kept day is `part` —
  also with `observed_s` or `end` missing or broken. No summary: `none`.
- `meansOf`: over whole days only; `starts` from 4 whole days on, `outdoor` over those of them whose
  `outdoor_mean` is a number, from 4 on; else `null`.

**W63-D4 The hours.** Each entry of `hourly_starts` goes to its clock hour in Home Assistant's zone,
as today. A repeated hour adds up; an hour the clocks skip is `none`, not 0. An hour is not known
whole where `unseen_hours` names it; without that field, on a part day every hour, on a whole day
none. Not known whole: `part` with its count where it has starts, else `none`. A repeated hour is
`known` only where both are. `hourly_starts` missing, longer than 26 or with an entry that is not a
whole number of 0 or more: all 24 `none`; shorter: the missing hours are `none`. `unseen_hours` of
any other shape counts as missing. `hourProfile` takes `known` hours of whole days only, 4 or more
for each hour, else `none`.

**W63-D5 The new field `unseen_hours`** (`core/daily.py`): `tuple[int, ...] | None = None`, filled by
`summarize_day` through `unseen_hours(flame: Series[bool], start: float, end: float) ->
tuple[int, ...]`: the hours from the day's start — as many as `hourly_starts` has, the last one up
to the day's end — in which the flame was known for less than 90 % of the hour. Stored as a list.
Read back only as a list of different whole numbers (no booleans) of 0 to 25; anything else reads as
`None` and never drops the day, as the water bands do. It is in `_APART`. A day kept before has
`None`: it is not filled in later. An older plugin version ignores the field and drops it at its
next save.

**W63-D6 The card** (`<section class="card starts-card">`), from the top: the title; the sentence
(`.starts-sentence`); below it small (`.starts-weather`) the outdoor temperature of both weeks where
both are known, else only that the weather alone changes the starts — this line only where the week
before is in the sentence; the hint; the zone's note as it is; the legend; the days (`.days-plot`);
one line for what is pointed at (`.starts-line`, its height kept while empty); the lower title and
the hours (`.hours-plot`). A mean is written with no decimals from 9.95 up and for exactly 0, with two
below 0.05, else with one: a drawn bar never reads as 0. A number that rounds to zero has no minus
sign (`formatNumber`, the whole page). No verdict, in words or colour.

**W63-D7 The bars.** Plain HTML, no drawing width measured. Each day is `<button class="day-col"
data-date="YYYY-MM-DD">` over the plot's full height with `<i class="day-bar">` in it; each hour
`<button class="hour-col" data-hour="0…23">` with `<i class="hour-bar">`. More classes: `recent`
(the last 7 days), `part`, `none`, `zero`, `held`. `none` has no bar but a faint hatched column;
`part` a hatched bar; `zero` a 2-px line on the axis. The days' scale starts at 0 with 2 or 3 whole
ticks; their dates (`shortDayLabel`) stand under every 7th day counted back from the last. The hours
have two scales from 0, each with its top value on the axis: the average's own, its highest hour (written
as a mean is, 1 where every hour is 0), and the shown day's own, its most and at least 1. `.mean-line` is the
dashed line of `meansOf(slots).starts`, only where there is one. The legend names only what is
drawn. Colours: strong `#2a78d6`, dark theme `#5b9cf0`; earlier days `#84b9f3`, dark `#2d5f9c`. In the
browser's forced colours the bars, the hatching and the legends' marks keep theirs.

**W63-D8 Pointing.** The view keeps dates and hours, never texts or places: `pointedDay`,
`heldDay`, `pointedHour`, `heldHour`. Shown is the pointed one, else the held one.

- The pointer coming over a bar, but not a finger's (`pointerType` `"touch"`), and focus the browser
  shows (`:focus-visible`) point at it; leaving and blur end it: focus that comes back with the
  window after a tap shows nothing. A click, a tap, Enter or Space holds the day (`aria-pressed="true"`),
  lets go of another one held, and on the held one lets it go; each ends the pointing too, so a
  second tap leaves nothing. Escape lets go of all, and calls `stopPropagation` only where something
  was held or pointed at. The hours work the same, on their own.
- A finger moved sideways over a chart holds the bar under it, one after another, and past an end the
  one at that end, as the bars of a phone are too narrow to hit; moved up or down it scrolls the page (`touch-action: pan-y`). A
  finger that stays on the bar it came down on is a tap.
- One tab stop for each of the two charts: `tabindex` 0 on the bar last focused or clicked, else on
  the last day or hour 0, −1 on the others; neither pointing nor letting go moves it. Left, right, Home and End move from the bar that has the focus and stop
  at the ends.
- A day's text is `day_starts_*`, then `day_outdoor` where known, then `day_part` on a part day,
  joined with ", "; or `day_none`. `{date}` in this card is `dayLabel`, the weekday and the day.
- The shown day's hours take the average's place in the lower chart, its title naming the day. The
  line shows what is pointed at — the hour, else the day —, else what is held, the hour first. Each button's `aria-label` is that same text; the line
  is not a live region, so a screen reader hears it once.
- A new answer every 30 minutes draws from the same dates: what is held or focused stays. A held day
  no longer among the slots is let go.

## The energy signature

**W63-D9 One gas source.** `DaySummary` gains `gas_key: str = ""`, in `_APART`: the key of the gas
source the day was measured with, `""` where not known. In `coordinator.py`, beside
`summary_settings`, which does not change (a new key there would set every kept day aside):

```python
def gas_source(config: EntryConfig) -> str  # "meter", "modulation", "none", "off", "not_offered"
def gas_key(config: EntryConfig, source: Callable[[str], str] | None = None) -> str
```

- `gas_source`: `meter` where it is mapped; else `modulation` where that and both gas rates are;
  else `not_offered` for an oil boiler, whose settings have no gas fields; else `off` or `none` by
  `config.gas_use`. `gas_key`: for the meter `settings_key` of its registry source and `has_dhw`;
  for the modulation of both rates, the modulation's registry source, `modulation_scale` and
  `has_dhw`; `""` for the others. `SmartBoilerCoordinator.gas_key` holds it from its start.
- `_keep_days` stamps each day it adds. At loading, every day whose `gas_key` is empty takes the key
  in force, where there is one, and a save is scheduled (`SLOW_SAVE_DELAY_S`). It does not ask for
  the day's `settings` to match: they also cover entities that have nothing to do with the gas, so
  days without control would be lost for good. A source changed while the days had no key
  stays unseen, as today: before that load, while no source was in force, or under an older plugin
  version, which drops the field; between keyed days every change is told apart. A stored value that is no text reads as `""` and
  never drops the day.

| What happens | The days |
|---|---|
| The meter is renamed | nothing: the registry source stays |
| Another meter is picked | days of the old one are left out; the last 28 days are summarised again as today, from what the recorder has of the new one |
| The meter goes, the rates are used | the same: another key |
| Gas use off | no key in force: no day in the signature, the card says what to switch on |
| On again with the same source | the older days count again, the last 28 are summarised again |
| A stored day without a key | takes the key in force, whatever its settings; with none in force it stays without |

A meter that keeps its entity and changes its unit is not noticed, as today.

**W63-D10 The signature** (`core/signature.py`): `energy_signature(days, threshold, gas_key: str |
None = None)`. `None` takes every day, as now; a text only days with that very key, and `""` none.
`Signature` gains `left_out: int = 0`, the days that would have been shown but for their gas source;
`SignatureFit` gains `days: int = 0` and `spread: float | None = None`, its heating days and the
kelvins they spread over (`None` without a day). Days the outdoor cut-off held are fitted as today:
the gas it saves is part of what control does.

The Use tab's weeks keep their band from every day, so `ws_days` works out a second signature with
no `gas_key` for them alone: nothing changes there.

**W63-D11 The answer of `vtherm_smart_boiler/days`.** Every key stays, only these come:
`gas_source` (as above); `gas_rates_offered` (`bool`): `config_flow.stored_heat_source(options)` is
neither electric nor oil, and `config_flow.signal_shown(options, "modulation", True)` — false for a
relay that reads nothing else —, with the entry's options; in `signature` `left_out`, in `observing`
and `control` `days` and `spread_k`; each day has `unseen_hours` and `gas_key`. `gas_unit` stays:
the meter's own, `null` with an estimate. The unit's text goes by `gas_source`: a meter whose unit is not known now no longer reads as "estimated".

**W63-D12 The card** (`<section class="card signature-card">`), from the top: the title; the
result (`.result`), its range small below (`.result-range`); the days left out (`.left-out`), where
there are any; the hint, the legend, the drawing, the axis note; the pointed dot's line
(`.signature-line`); a small muted slope for each group that has a line. R², the balance
temperature, the counts and the gas at one temperature leave the text. The slope is per degree of the
unit shown, by `differenceFromShown(1)` as now. The drawing's `aria-label` is the count of days and
the result. Its axes write every tick with the decimals of their step (2.5: one), never two ticks
alike.

`verdictOf(signature: Signature): Verdict` in `analyses.ts` picks the sentence, the first that fits:

1. a comparison `shown`, with a `changeRange` and a change that does not round to 0 %: less or more;
2. any other comparison: no clear difference;
3. both lines and no comparison: `no_overlap` where they share no temperature, else `unknown`;
4. a line missing: the first of `too_few_days` (both groups together where both), `too_little_spread`,
   `not_heating`, `too_scattered`; within one reason the days without control first;
5. an unknown reason, or its number missing: "No comparison yet."

```ts
export type Group = "observing" | "control";
export type Verdict =
  | { kind: "less" | "more"; percent: number; from: number; to: number } // percent, 0–100
  | { kind: "none" | "no_overlap" | "unknown" }
  | { kind: "too_few_days"; group: Group | "both"; observing: number; control: number }
  | { kind: "too_little_spread"; group: Group; spread: number }
  | { kind: "not_heating" | "too_scattered"; group: Group };
```

For "less" the percents end at 100. `{spread}` has one decimal, rounded down in the unit shown, so it never reads as the needed value;
its `{need}` has a decimal only where it is not whole (8 °C, 14.4 °F).

No day to show: the empty line, its texts in this order, each that applies: `empty_no_flame` alone
where `installation.signals.flame` is missing (the starts card says it too where it is empty); the
gas source's (`off`, `none`, `not_offered`), after the first two `empty_gas_rates` where
`gas_rates_offered` is `true`; `empty_no_outdoor` where neither `installation.signals.outdoor` nor
`installation.weather` is there; where none of these applies, `no_days`; last `left_out`.
A key missing from the answer adds nothing. `signature` missing, or its `days` no list, counts as
no day; a dot without a finite temperature and gas is left out, a line with a number that is not
finite counts as none.

The pointed dot is the view's own state, `pointedDot` (the day's start), its text worked out as it is
drawn. The dots keep `mouseenter` and `mouseleave`: the text goes as the pointer leaves, and on a
phone it stays until the next tap elsewhere. Dots name their day by `shortDayLabel`: over a year a
weekday and a day of the month say nothing.

## Texts

Section `analyses` of the page's translations. The plural form comes from `pluralOf(value: number,
language: string, digits: number): "one" | "few" | "many" | "other"` in `localize.ts`
(`Intl.PluralRules` with the decimals shown, so 1.0 is no "one"; any other form or a language it
does not know: `other`). Both languages have all four forms; below, the changing word stands as
one/few/many/other.

Gone: `line`, `no_line_*`, `compare_*`, `not_kept`, `hour_not_kept`, `mean`. Changed or new:

| Key | English | Polish |
|---|---|---|
| `sections.label` | Parts of the analyses | Części analiz |
| `sections.burner` | Burner activity | Praca palnika |
| `sections.energy` | Energy | Energia |
| `sections.diagnostics` | Diagnostics | Diagnostyka |
| `starts` | Burner starts | Starty palnika |
| `starts_hint` | Starts for heating, without hot water. Point at a day, or pick it, to see its hours below. | Starty na ogrzewanie, bez ciepłej wody. Wskaż dzień albo go wybierz, a niżej zobaczysz jego godziny. |
| `starts_week_*` | Last 7 days: {count} start/starts/starts/starts a day on average. | Ostatnie 7 dni: średnio {count} start/starty/startów/startu dziennie. |
| `starts_week_before_*` | Last 7 days: {count} start/starts/starts/starts a day on average, {before} the week before. | Ostatnie 7 dni: średnio {count} start/starty/startów/startu dziennie, tydzień wcześniej {before}. |
| `starts_too_few_days` | Not enough whole days in the last 7 for an average: {days}, and {need} are needed. | Za mało pełnych dni z ostatnich 7, by podać średnią: {days}, a potrzeba {need}. |
| `starts_weather` | Outdoors {now} on average in these days, {before} the week before. The weather alone changes the number of starts. | Na zewnątrz średnio {now}, tydzień wcześniej {before}. Sama pogoda zmienia liczbę startów. |
| `starts_weather_only` | The weather alone changes the number of starts. | Sama pogoda zmienia liczbę startów. |
| `legend_recent` | Last 7 days | Ostatnie 7 dni |
| `legend_earlier` | Earlier days | Wcześniejsze dni |
| `legend_mean` | Average: {count} | Średnia: {count} |
| `legend_part` | Part of the data missing | Brak części danych |
| `legend_none` | No data | Brak danych |
| `days_label` | Starts of each day | Starty każdego dnia |
| `day_starts_*` | {date}: {count} start/starts/starts/starts | {date}: {count} start/starty/startów/startu |
| `day_outdoor` | outdoors {outdoor} on average | na zewnątrz średnio {outdoor} |
| `day_part` | data for part of the day only | dane tylko z części dnia |
| `day_none` | {date}: no data | {date}: brak danych |
| `hours_mean` | Average starts by hour, last 4 weeks | Średnia liczba startów w każdej godzinie, ostatnie 4 tygodnie |
| `hours_day` | Starts by hour, {date} | Starty według godzin, {date} |
| `hour` | as now | as now |
| `hour_part` | {date} {hour}:00 — starts: {count}, data for part of the hour only | {date} {hour}:00 — starty: {count}, dane tylko z części godziny |
| `hour_none` | {date} {hour}:00 — no data | {date} {hour}:00 — brak danych |
| `hour_mean` | {hour}:00 — starts on average: {count} | {hour}:00 — starty, średnio: {count} |
| `hour_mean_none` | {hour}:00 — not enough days with data for an average | {hour}:00 — za mało dni z danymi, by podać średnią |
| `observing` | Without control | Bez sterowania |
| `signature_summary` | Days: {count}. {result} | Dni: {count}. {result} |
| `y_no_unit` | Up: heating gas per day, by the gas meter. Across: the day's mean outdoor temperature. | W górę: gaz na grzanie na dzień, z licznika gazu. W poprzek: średnia temperatura zewnętrzna dnia. |
| `slope_observing` | Without control: {gas} more gas a day for each degree colder. | Bez sterowania: o {gas} więcej gazu na dzień na każdy stopień chłodniej. |
| `slope_control` | Under control: {gas} more gas a day for each degree colder. | Pod sterowaniem: o {gas} więcej gazu na dzień na każdy stopień chłodniej. |
| `result_less` | Under control the house takes about {percent} % less gas than without it at similar outdoor temperatures. | Pod sterowaniem dom zużywa około {percent} % mniej gazu niż bez niego przy podobnej temperaturze na zewnątrz. |
| `result_more` | Under control the house takes about {percent} % more gas than without it at similar outdoor temperatures. | Pod sterowaniem dom zużywa około {percent} % więcej gazu niż bez niego przy podobnej temperaturze na zewnątrz. |
| `result_range_less` | Likely {from}–{to} % less. | Prawdopodobnie o {from}–{to} % mniej. |
| `result_range_more` | Likely {from}–{to} % more. | Prawdopodobnie o {from}–{to} % więcej. |
| `result_none` | So far no clear difference in gas with and without control. | Na razie nie widać wyraźnej różnicy w zużyciu gazu ze sterowaniem i bez niego. |
| `result_no_overlap` | No comparison yet: the days without control and under control had no outdoor temperature in common. | Jeszcze bez porównania: dni bez sterowania i pod sterowaniem nie miały wspólnych temperatur zewnętrznych. |
| `result_unknown` | No comparison yet. | Jeszcze bez porównania. |
| `result_too_few_days_both` | Not enough heating days to compare: without control {observing}, under control {control}, and each needs {need}. A day without control comes only while control is off or not set up. | Za mało dni grzania, by porównać: bez sterowania {observing}, pod sterowaniem {control}, a po każdej stronie potrzeba {need}. Dzień bez sterowania przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione. |
| `result_too_few_days_observing` | Not enough heating days without control to compare: {observing}, and {need} are needed. Such a day comes only while control is off or not set up. | Za mało dni grzania bez sterowania, by porównać: {observing}, a potrzeba {need}. Taki dzień przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione. |
| `result_too_few_days_control` | Not enough heating days under control to compare: {control}, and {need} are needed. Such a day comes only when the plugin controls the boiler for an hour or more. | Za mało dni grzania pod sterowaniem, by porównać: {control}, a potrzeba {need}. Taki dzień przybywa tylko, gdy wtyczka steruje kotłem godzinę lub dłużej. |
| `result_too_little_spread_observing` | The days without control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed. | Dni bez sterowania są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}. |
| `result_too_little_spread_control` | The days under control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed. | Dni pod sterowaniem są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}. |
| `result_not_heating_observing` | No comparison: on the colder days without control the boiler took no more gas than on the milder ones. | Bez porównania: w chłodniejsze dni bez sterowania kocioł nie zużył więcej gazu niż w cieplejsze. |
| `result_not_heating_control` | No comparison: on the colder days under control the boiler took no more gas than on the milder ones. | Bez porównania: w chłodniejsze dni pod sterowaniem kocioł nie zużył więcej gazu niż w cieplejsze. |
| `result_too_scattered_observing` | No comparison: the days without control differ too much in gas at similar outdoor temperatures. | Bez porównania: dni bez sterowania za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej. |
| `result_too_scattered_control` | No comparison: the days under control differ too much in gas at similar outdoor temperatures. | Bez porównania: dni pod sterowaniem za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej. |
| `left_out` | Days left out: {count}. Their gas was measured with another meter or other gas settings. | Pominięte dni: {count}. Ich gaz zmierzono innym licznikiem albo przy innych ustawieniach gazu. |
| `empty_no_flame` | The plugin does not see the burner. In the settings, under “Heating”, pick “Flame”. | Wtyczka nie widzi palnika. W ustawieniach, w „Ogrzewanie”, wybierz „Płomień”. |
| `empty_gas_off` | Gas use is not estimated. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power”, switch on “Gas use estimates”, then pick the “Gas meter”. | Zużycie gazu nie jest szacowane. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc”, włącz „Szacowanie zużycia gazu”, a potem wybierz „Licznik gazu”. |
| `empty_gas_none` | The gas has no source yet. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power” and pick the “Gas meter”. | Gaz nie ma jeszcze źródła. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc” i wybierz „Licznik gazu”. |
| `empty_gas_rates` | Without a meter: pick “Modulation” under “Heating”, then enter “Gas at minimum power” and “Gas at maximum power” under “Gas and power”. | Bez licznika: wybierz „Modulacja” w „Ogrzewanie”, a potem podaj „Gaz przy mocy minimalnej” i „Gaz przy mocy maksymalnej” w „Gaz i moc”. |
| `empty_gas_not_offered` | The plugin does not work out the fuel of an oil boiler, so there is nothing to compare here. | Wtyczka nie wylicza paliwa kotła olejowego, więc nie ma tu czego porównać. |
| `empty_no_outdoor` | The outdoor temperature is not known. In the settings, under “Heating”, pick the “Outdoor temperature sensor” or the “Weather entity”. | Nie jest znana temperatura zewnętrzna. W ustawieniach, w „Ogrzewanie”, wybierz „Czujnik temperatury zewnętrznej” albo „Encja pogody”. |

## Files

- **Python**: `core/daily.py`, `core/signature.py`, `coordinator.py` (the functions above,
  `_keep_days`, the loading), `websocket_api.py`.
- **Page**: `analyses-sections.ts` (new), `analyses.ts`, `analyses-view.ts`, `localize.ts`, the
  comment in `timeline.ts` that names the grid, `frontend/translations/{en,pl}.json`.
- **Sample and browser scripts**: `frontend/preview/index.html` (`sampleWeeks`: the new fields, a
  part day, a missing day, a whole comparison with its range); `frontend/e2e/page.mjs`: the tab waits
  for `vtherm-smart-boiler-analyses .days-plot`, and two more views, `analyses-energy` (clicks
  `button.section[data-section="energy"]`, waits for `svg.signature`) and `analyses-diagnostics`
  (clicks its button, waits for its box shown); `frontend/scripts/screenshots.mjs` the same way, a
  field `section` on its views.
- **Not here**: the built page (`custom_components/vtherm_smart_boiler/frontend/*.js`) and
  `frontend/e2e/fixtures/` are built by other work after the merge; nobody commits them on this
  branch. Not touched: control, the alarms, `gateway-health.ts`, `status.ts`, `status-view.ts`,
  `dashboard-widgets.ts`, the settings' forms, `devenv/j4/`, `sim/`. The Use tab's 12 weeks still mix
  gas sources: noted for the owner. A comparison week by week over the year is a later item.
- **Merge condition**: the other work's change of the gateway card — it says what to pick where
  nothing is set up, and leaves `status-view.ts` — comes in the same pull request.

## Tests

- **Sub-tabs** (`analyses-sections.test.ts`; `analyses-view.test.ts` with happy-dom): three
  buttons and three boxes; the first shown at first; a click shows only its box; the choice kept by a
  new element; an unknown kept value (`"x"`, `null`, 7) reads as the first. While the days load, with
  no day, a broken answer, a failed read and a dropped connection: the row, the three boxes, and in
  the third the gateway's element with the same `hass` and `installation`.
- **The width**: a width of 0 changes nothing; a new `.plot` after an error, and after the element is
  taken out and put back, is observed.
- **Slots and means** (`analyses.test.ts`): yesterday kept or not yet; 28, 5 and no days; only days
  older than 28; a gap; 0 starts against no data; exactly 90 % and just below; 3 and 4 whole days;
  outdoor known for 3 of 7; two days of one date; days out of order. Wrong: `start` NaN, infinite or
  too large, `starts` −1, 1.5, a text, `observed_s` a text or missing, a day that is `null`.
- **Hours**: a day of 23 and of 25 hours; a zone other than the browser's (`time.test.ts`, moved to
  `dayHours`); an unseen hour with and without starts; a whole and a part day without the field; the
  wrong shapes of D4; an hour known on 3 and on 4 days.
- **The starts card**: the sentence in both languages for 1, 3, 9.9, 9.96, 22 and 46 starts and 0;
  with and without the week before; too few days; the weather's two texts; the legend with only what
  is drawn; an average hour of 0.5 beside a day's hour of 10, each on its own scale with its top
  written; no "NaN" or "undefined" anywhere.
- **Pointing**: hover, focus, blur, click, a second click, another day, Escape, a finger; arrows, Home
  and End stop at the ends; one tab stop; the lower chart follows and goes back; a held day stays over
  a new answer and goes with its slot; the starts' text never stands in the signature's box.
- **The verdict**: one case for each kind, for both groups; the order of the reasons; a change that
  rounds to 0 %; both lines sharing temperatures but no comparison; an unknown reason; no `days` or
  `spread_k`. A spread of 7.96 K reads 7.9 of 8 °C, and 14.3 of 14.4 °F; the slope in °C and in °F.
- **The empty lines** (`empty-states.test.ts`): each text alone; gas and outdoor both missing; days
  left out only; the new keys missing from the answer; the quoted names equal those in
  `custom_components/vtherm_smart_boiler/translations/{en,pl}.json` (`options.step.gas_power`,
  `heating`, `init`, `level`, `selector.level`).
- **Texts** (`localize.test.ts`): `pluralOf`; the rule on a count before a noun lets the four plural
  forms pass, and its two gone keys leave its list.
- **`core/daily.py`**: `unseen_hours` for a day known whole, unknown whole, one hour known 90 % and
  just below, 23 and 25 hours, no flame signal; the round trip; wrong stored values (a text, −1, 26,
  twice the same, a boolean, NaN, a mapping) give `None` and keep the day; a `gas_key` that is a
  number or a list gives `""` and keeps it; a store without both fields.
- **`core/signature.py`**: two sources never in one line; `left_out` counts only days otherwise
  shown; `""` shows none; no `gas_key` given is as before; a day the cut-off held is fitted as any other.
- **The coordinator**: each row of D9's table; the first load after an update, with days of several
  `settings` and no key: all take the key in force, and it is saved; no control write differs (the
  damaged-store test of `test_control.py` goes on writing the same setpoint with both fields broken).
- **`test_websocket.py`**: the new keys; each `gas_source`; it and `gas_rates_offered` for a gas, an
  electric and an oil boiler, one whose fuel is not said, and a relay that reads nothing else; the
  unit known, not known now, and an estimate; the weeks' band unchanged by a second source.
  Its signature test sets the coordinator's and the days' `gas_key`.

## Docs

English and Polish: the user guide (the tab's row and "Analyses, in full", the time zone's
sentence), the technical document (`vtherm_smart_boiler/days`, the two stored fields), the scope's
list of tabs, the references' range of work items; `CHANGELOG.md` under `[Unreleased]`; the board's
row for W63. What the guide says of the card on restarts is the other work's.

## J4 impact

P2 reads `vtherm_smart_boiler/days` and its keys; DB1 opens the Analyses page in the VTherm
Dashboard; B1 and B5 compare the kept days before and after a reload, now with both new fields.
No scenario sets up a gas meter or checks an hour without data: the tests above cover those.
