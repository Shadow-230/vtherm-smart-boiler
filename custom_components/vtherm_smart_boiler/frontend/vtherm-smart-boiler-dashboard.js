// src/dashboard/tags.ts
var e = "vtherm_smart_boiler", t = "vtherm-smart-boiler-dashboard-overview", n = "vtherm-smart-boiler-dashboard-room", r = "vtherm-smart-boiler-dashboard-alarms", i = "vtherm-smart-boiler-dashboard-boiler-now", a = "vtherm-smart-boiler-dashboard-installation", o = "vtherm-smart-boiler-dashboard-day", s = `${e}.widget.room`;
function c(e) {
	if (typeof customElements > "u") return !1;
	let t = customElements.get(n);
	return typeof t?.shownFor == "function" && t.shownFor(e);
}
var l = { thermostat_widget: [{
	id: s,
	component: n,
	size: {
		columns: 1,
		rows: 2
	},
	visible: ({ thermostatId: e }) => c(e)
}] }, u = `${e}.tab`, d = {
	top_tab: [{
		id: u,
		title: "tab.title",
		icon: "mdi:water-boiler"
	}],
	tab_page: [{
		id: `${u}.overview`,
		tab: u,
		title: "tab.overview",
		icon: "mdi:view-dashboard-outline",
		component: t,
		placement: { first: !0 }
	}]
}, f = [
	"top_tab",
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], p = [
	1,
	2,
	3,
	"full"
], m = [
	1,
	2,
	3
], h = class extends Error {
	issues;
	constructor(e) {
		super(`The plugin definition is not valid:\n${e.map((e) => `  ${e.path}: ${e.message}`).join("\n")}`), this.name = "UiPluginValidationError", this.issues = e;
	}
}, g = [
	"top_tab",
	"tab_page",
	"global_page",
	"general_config",
	"thermostat_config"
], _ = [
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], v = [
	"first",
	"last",
	"before",
	"after",
	"replace",
	"remove"
], y = [
	"order",
	"priority",
	"position",
	"weight"
];
function b(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function x(e) {
	return typeof e == "string" && e.trim() !== "";
}
function S(e) {
	return typeof e == "string" ? JSON.stringify(e) : String(e);
}
function C(e, t, n) {
	if (!b(e)) return n.push({
		path: t,
		message: "The placement must be an object with one form: first, last, before, after, replace or remove"
	}), !1;
	let r = Object.keys(e), i = r.filter((e) => !v.includes(e));
	for (let e of i) n.push({
		path: `${t}.${e}`,
		message: `Unknown placement form '${e}', expected one of ${v.join(", ")}. A numeric order is not supported`
	});
	let a = r.filter((e) => v.includes(e));
	if (a.length !== 1) return n.push({
		path: t,
		message: `A placement has exactly one form, found ${a.length === 0 ? "none" : a.join(" and ")}`
	}), !1;
	let o = a[0], s = e[o];
	return (o === "first" || o === "last") && s !== !0 ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be true, got ${S(s)}`
	}), !1) : o !== "first" && o !== "last" && !x(s) ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be the identifier of a contribution, got ${S(s)}`
	}), !1) : i.length === 0;
}
function w(e, t, n, r) {
	t in e && !x(e[t]) && r.push({
		path: `${n}.${t}`,
		message: `'${t}' must be a non-empty string, got ${S(e[t])}`
	});
}
function T(e, t, n, r, i) {
	x(e[t]) || r.push({
		path: `${n}.${t}`,
		message: `'${t}' is required: ${i}`
	});
}
var E = ["general_config", "thermostat_config"];
function D(e, t, n, r) {
	E.includes(e) ? t !== "component" && t !== "dashboard" && r.push({
		path: n,
		message: `'save_actions' must be "component" or "dashboard", got ${S(t)}`
	}) : r.push({
		path: n,
		message: `'save_actions' is only accepted by the contributions of ${E.join(" and ")}`
	});
}
function O(e, t, n, r, i) {
	E.includes(e) ? i !== void 0 && r.push({
		path: `${n}.${t}`,
		message: i
	}) : r.push({
		path: `${n}.${t}`,
		message: `'${t}' is only accepted by the contributions of ${E.join(" and ")}`
	});
}
var k = ["global_widget", "thermostat_widget"], A = ["columns", "rows"];
function j(e, t, n, r) {
	if (!k.includes(e)) r.push({
		path: n,
		message: `'size' is only accepted by the contributions of ${k.join(" and ")}`
	});
	else if (!b(t)) r.push({
		path: n,
		message: `'size' must be an object with 'columns' and 'rows', got ${S(t)}`
	});
	else {
		for (let e of Object.keys(t).filter((e) => !A.includes(e))) r.push({
			path: `${n}.${e}`,
			message: `Unknown key '${e}' of 'size', expected ${A.join(" or ")}`
		});
		"columns" in t && !p.includes(t.columns) && r.push({
			path: `${n}.columns`,
			message: `'columns' must be 1, 2, 3 or "full", got ${S(t.columns)}`
		}), "rows" in t && !m.includes(t.rows) && r.push({
			path: `${n}.rows`,
			message: `'rows' must be 1, 2 or 3, got ${S(t.rows)}`
		});
	}
}
function M(e, t, n, r, i) {
	if (!b(n)) {
		i.push({
			path: r,
			message: "A contribution must be an object"
		});
		return;
	}
	let a = `${e}.`, o = n.id;
	x(o) ? o.startsWith(a) && o.length !== a.length || i.push({
		path: `${r}.id`,
		message: `The identifier ${S(o)} must start with the identifier of the plugin and a dot, followed by a name (${a}<name>)`
	}) : i.push({
		path: `${r}.id`,
		message: "'id' is required and must be a non-empty string"
	});
	for (let e of y) e in n && i.push({
		path: `${r}.${e}`,
		message: "A numeric order is not supported, declare the position with 'placement'"
	});
	let s = !1;
	return "placement" in n && (C(n.placement, `${r}.placement`, i), s = b(n.placement) && "remove" in n.placement), "on_missing" in n && n.on_missing !== "last" && n.on_missing !== "skip" && i.push({
		path: `${r}.on_missing`,
		message: `'on_missing' must be "last" or "skip", got ${S(n.on_missing)}`
	}), "visible" in n && typeof n.visible != "function" && i.push({
		path: `${r}.visible`,
		message: "'visible' must be a function"
	}), s || (g.includes(t) && T(n, "title", r, i, "the key of the title in the translation catalog of the plugin"), _.includes(t) && T(n, "component", r, i, "the tag name of the custom element"), t === "tab_page" && T(n, "tab", r, i, "the identifier of the top tab where the entry is shown"), t === "top_tab" && "zone" in n && n.zone !== "start" && n.zone !== "end" && i.push({
		path: `${r}.zone`,
		message: `'zone' must be "start" or "end", got ${S(n.zone)}`
	}), "save_actions" in n && D(t, n.save_actions, `${r}.save_actions`, i), "status" in n && O(t, "status", r, i, typeof n.status == "function" ? void 0 : "'status' must be a function"), "feature" in n && O(t, "feature", r, i, x(n.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in n && j(t, n.size, `${r}.size`, i), w(n, "icon", r, i), w(n, "group", r, i)), x(o) ? o : void 0;
}
function N(e) {
	let t = [];
	if (!b(e)) return [{
		path: "definition",
		message: "The definition must be an object with an 'id' and 'contributions'"
	}];
	let n = e.id;
	x(n) || t.push({
		path: "id",
		message: "'id' is required and must be a non-empty string"
	});
	let r = e.translations;
	b(r) && b(r.english) || t.push({
		path: "translations",
		message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog"
	});
	let i = e.contributions;
	if (!b(i)) return t.push({
		path: "contributions",
		message: "'contributions' is required and must be an object with the contributions by hook"
	}), t;
	for (let [e, r] of Object.entries(i)) {
		if (!f.includes(e)) {
			t.push({
				path: `contributions.${e}`,
				message: `Unknown hook '${e}', expected one of ${f.join(", ")}`
			});
			continue;
		}
		if (!Array.isArray(r)) {
			t.push({
				path: `contributions.${e}`,
				message: "The contributions of a hook must be a list"
			});
			continue;
		}
		let i = /* @__PURE__ */ new Map();
		r.forEach((r, a) => {
			let o = `contributions.${e}[${a}]`, s = M(x(n) ? n : "", e, r, o, t);
			if (s !== void 0) {
				let n = i.get(s);
				n === void 0 ? i.set(s, a) : t.push({
					path: `${o}.id`,
					message: `The identifier ${S(s)} is already used by contributions.${e}[${n}]`
				});
			}
		});
	}
	return t;
}
function P(e) {
	let t = N(e);
	if (t.length > 0) throw new h(t);
}
// node_modules/@vtherm/dashboard-sdk/dist/registry.js
var F = class extends Error {
	constructor() {
		super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
	}
}, I = "VThermUiPluginRegistry";
function L() {
	let e = globalThis[I];
	if (e === void 0) throw new F();
	return e;
}
function R(e) {
	P(e), L().register(e);
}
// node_modules/@vtherm/dashboard-sdk/dist/translations.js
function z(e) {
	return e.trim().toLowerCase().replace(/_/g, "-");
}
function B(e) {
	let t = z(e), n = t.split("-")[0] ?? t;
	return [...new Set([
		t,
		n,
		"en"
	].filter((e) => e !== ""))];
}
function V(e) {
	return typeof e == "function";
}
function H(e) {
	let t = Object.keys(e), n = e.default, r = Object.prototype.toString.call(e) === "[object Module]" && "default" in e, i = t.length === 1 && t[0] === "default" && typeof n == "object" && !!n && typeof n.other != "string";
	return r || i ? n : e;
}
function U(e, t, n) {
	return e[new Intl.PluralRules(t).select(n)] ?? e.other;
}
function W(e, t = {}) {
	let n = /* @__PURE__ */ new Map([["en", e]]), r = /* @__PURE__ */ new Map();
	for (let [e, i] of Object.entries(t)) V(i) ? r.set(z(e), i) : n.set(z(e), i);
	let i = [], a = /* @__PURE__ */ new Set(), o = "en", s = (e) => {
		let t = `${e.code}|${e.language}|${e.key}|${e.detail ?? ""}`;
		a.has(t) || (a.add(t), i.push(e));
	}, c = (e, t, r = {}) => {
		let i = B(e);
		for (let a of i) {
			let o = n.get(a)?.[t];
			if (o === void 0) continue;
			a === "en" && i.some((e) => e !== "en" && n.has(e)) && s({
				code: "fallback",
				language: e,
				key: t
			});
			let c;
			if (typeof o == "string") c = o;
			else {
				let n = r.count;
				typeof n != "number" && s({
					code: "missing_param",
					language: e,
					key: t,
					detail: "count"
				}), c = U(o, a, typeof n == "number" ? n : NaN);
			}
			return c.replace(/\{(\w+)\}/g, (n, i) => {
				let a = r[i];
				return a === void 0 ? (s({
					code: "missing_param",
					language: e,
					key: t,
					detail: i
				}), n) : String(a);
			});
		}
		return s({
			code: "missing_key",
			language: e,
			key: t
		}), t;
	};
	return {
		english: e,
		catalogs: t,
		t: (e, t) => c(o, e, t),
		get language() {
			return o;
		},
		async setLanguage(e) {
			o = e, await Promise.all(B(e).filter((e) => r.has(e) && !n.has(e)).map(async (e) => {
				try {
					let t = await r.get(e)();
					n.set(e, H(t));
				} catch (t) {
					r.delete(e), s({
						code: "load_failed",
						language: e,
						key: "",
						detail: t instanceof Error ? t.message : String(t)
					});
				}
			}));
		},
		resolve: c,
		get warnings() {
			return i;
		}
	};
}
// ../custom_components/vtherm_smart_boiler/frontend/translations/en.json
var G = {
	tab: {
		title: "Boiler",
		overview: "Overview"
	},
	widget: {
		room: {
			title: "This room and the boiler",
			calling: "Calls for heat now",
			counted: "Counted by VT's central boiler",
			circuit: "Circuit",
			critical: "Needs heat most in its circuit",
			below: "Below its setpoint by",
			above: "Above its setpoint by",
			window: "Window",
			window_open: "Open",
			window_closed: "Closed",
			window_warming_back: "Closed, the room warming back",
			yes: "Yes",
			no: "No",
			unavailable: "unavailable",
			outside: "This room does not call the boiler: VT's central boiler does not count it. To change that, tick “Used by central boiler” in this thermostat's settings in Versatile Thermostat.",
			outside_on_purpose: "This room does not call the boiler: it is left outside the boiler on purpose, in its circuit in Smart Boiler's settings.",
			parent: "This thermostat does not call the boiler itself: the thermostats it drives call it for this room ({names})."
		},
		alarms: {
			title: "Boiler: alarms and warnings",
			summary_well: "Everything works as it should",
			summary_counts: "Alarms: {alarms} · Warnings: {warnings}",
			summary_attention: "No alarm or warning — a check point needs a look",
			summary_unknown: "No alarm or warning — some things cannot be checked now",
			why: "Why?",
			why_none: "The plugin keeps no more detail for it.",
			since: "On since {time}",
			unknown_alarms: "Cannot be judged now: {names}",
			checks: "Check points",
			check_link: "Boiler link",
			check_signals: "Signals",
			check_boiler_fault: "Boiler fault",
			check_pressure: "Water pressure",
			check_control: "Control",
			check_verdict: "Boiler diagnosis",
			link_ok: "Connected",
			link_lost: "Lost",
			signals_ok: "All reported and fresh",
			boiler_fault_ok: "None reported",
			not_set_up: "Not set up",
			state_ok: "fine",
			state_problem: "needs a look",
			state_unknown: "not known",
			state_off: "off",
			state_not_set_up: "not set up"
		},
		boiler_now: {
			title: "Boiler now",
			modulation: "Burner modulation",
			curve: "Curve water now",
			pressure: "Water pressure",
			hot_water: "Hot water",
			hot_water_on: "Heating hot water",
			hot_water_off: "Not now",
			control: "Control",
			no_alarm: "No alarm or warning"
		}
	}
}, K = {
	tab: {
		title: "Kocioł",
		overview: "Przegląd"
	},
	widget: {
		room: {
			title: "Ten pokój i kocioł",
			calling: "Woła o ciepło teraz",
			counted: "Liczony przez kocioł centralny VT",
			circuit: "Obieg",
			critical: "Najbardziej potrzebuje ciepła w obiegu",
			below: "Poniżej nastawy o",
			above: "Powyżej nastawy o",
			window: "Okno",
			window_open: "Otwarte",
			window_closed: "Zamknięte",
			window_warming_back: "Zamknięte, pokój się dogrzewa",
			yes: "Tak",
			no: "Nie",
			unavailable: "niedostępne",
			outside: "Ten pokój nie wzywa kotła: kocioł centralny VT go nie liczy. Aby to zmienić, zaznacz „Używane przez kocioł centralny” w ustawieniach tego termostatu w Versatile Thermostat (w panelu VTherm po angielsku: „Used by central boiler”).",
			outside_on_purpose: "Ten pokój nie wzywa kotła: celowo zostawiono go poza kotłem, w jego obiegu w ustawieniach Smart Boiler.",
			parent: "Ten termostat sam nie wzywa kotła: za ten pokój wołają termostaty, którymi steruje ({names})."
		},
		alarms: {
			title: "Kocioł: alarmy i ostrzeżenia",
			summary_well: "Wszystko działa jak należy",
			summary_counts: "Alarmy: {alarms} · Ostrzeżenia: {warnings}",
			summary_attention: "Brak alarmów i ostrzeżeń — jeden z punktów kontrolnych wymaga uwagi",
			summary_unknown: "Brak alarmów i ostrzeżeń — części nie da się teraz sprawdzić",
			why: "Dlaczego?",
			why_none: "Wtyczka nie przechowuje dla niego więcej szczegółów.",
			since: "Trwa od {time}",
			unknown_alarms: "Nie da się teraz ocenić: {names}",
			checks: "Punkty kontrolne",
			check_link: "Łączność z kotłem",
			check_signals: "Sygnały",
			check_boiler_fault: "Usterka kotła",
			check_pressure: "Ciśnienie wody",
			check_control: "Sterowanie",
			check_verdict: "Diagnoza kotła",
			link_ok: "Jest",
			link_lost: "Utracona",
			signals_ok: "Wszystkie zgłaszane i aktualne",
			boiler_fault_ok: "Kocioł nie zgłasza usterki",
			not_set_up: "Nie skonfigurowano",
			state_ok: "w porządku",
			state_problem: "wymaga uwagi",
			state_unknown: "nieznane",
			state_off: "wyłączone",
			state_not_set_up: "nie skonfigurowano"
		},
		boiler_now: {
			title: "Kocioł teraz",
			modulation: "Modulacja palnika",
			curve: "Woda z krzywej teraz",
			pressure: "Ciśnienie wody",
			hot_water: "Ciepła woda",
			hot_water_on: "Grzeje ciepłą wodę",
			hot_water_off: "Nie teraz",
			control: "Sterowanie",
			no_alarm: "Brak alarmów i ostrzeżeń"
		}
	}
};
// src/dashboard/translations.ts
function q(e, t = "") {
	let n = {};
	for (let [r, i] of Object.entries(e)) typeof i == "string" ? n[`${t}${r}`] = i : Object.assign(n, q(i, `${t}${r}.`));
	return n;
}
var J = W(q(G), { pl: q(K) }), Y = "core_central_boiler.widget.boiler_power", X = `${e}.widget`;
function Z(e) {
	let { entities: t, states: n } = e.hass;
	if (!t) return !1;
	for (let e of Object.values(t)) {
		if (e.platform !== "vtherm_smart_boiler") continue;
		let t = n[e.entity_id];
		if (t && t.state !== "unavailable") return !0;
	}
	return !1;
}
// src/dashboard/definition.ts
var Q = [
	d,
	{ global_widget: [
		{
			id: `${X}.alarms`,
			component: r,
			size: { columns: "full" },
			placement: { first: !0 },
			visible: Z
		},
		{
			id: `${X}.boiler_now`,
			component: i,
			size: {
				columns: 2,
				rows: 2
			},
			placement: { after: Y },
			visible: Z
		},
		{
			id: `${X}.installation`,
			component: a,
			size: {
				columns: "full",
				rows: 3
			},
			placement: { after: `${X}.boiler_now` },
			visible: Z
		},
		{
			id: `${X}.last_24h`,
			component: o,
			size: {
				columns: "full",
				rows: 2
			},
			placement: { after: `${X}.installation` },
			visible: Z
		}
	] },
	l
];
function $(e) {
	let t = {};
	for (let n of e) for (let [e, r] of Object.entries(n)) t[e] = [...t[e] ?? [], ...r];
	return t;
}
var ee = {
	id: e,
	translations: J,
	contributions: $(Q)
}, te = "vtherm-smart-boiler-panel.js";
function ne(e) {
	let t = new URL(te, e), n = new URL(e).searchParams.get("panel");
	return n && t.searchParams.set("v", n), t.href;
}
async function re(e, t, n) {
	await n(ne(e)), R(t);
}
// src/dashboard.ts
await re(import.meta.url, ee, (e) => import(
	/* @vite-ignore */
	e
));
