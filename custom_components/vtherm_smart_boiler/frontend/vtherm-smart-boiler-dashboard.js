// src/dashboard/tags.ts
var e = "vtherm_smart_boiler", t = "vtherm-smart-boiler-dashboard-overview", n = "vtherm-smart-boiler-dashboard-room", r = "vtherm-smart-boiler-dashboard-alarms", i = "vtherm-smart-boiler-dashboard-boiler-now", a = "vtherm-smart-boiler-dashboard-installation", o = "vtherm-smart-boiler-dashboard-day", s = "vtherm-smart-boiler-dashboard-burner", c = "vtherm-smart-boiler-dashboard-use", l = "vtherm-smart-boiler-dashboard-analyses", u = "vtherm-smart-boiler-dashboard-journal", d = "vtherm-smart-boiler-dashboard-status", ee = `${e}.widget.room`;
function f(e) {
	if (typeof customElements > "u") return !1;
	let t = customElements.get(n);
	return typeof t?.shownFor == "function" && t.shownFor(e);
}
var p = { thermostat_widget: [{
	id: ee,
	component: n,
	size: {
		columns: 1,
		rows: 2
	},
	visible: ({ thermostatId: e }) => f(e)
}] }, m = `${e}.tab`, h = [
	{
		name: "overview",
		icon: "mdi:view-dashboard-outline",
		component: t
	},
	{
		name: "burner",
		icon: "mdi:fire",
		component: s
	},
	{
		name: "use",
		icon: "mdi:chart-bar",
		component: c
	},
	{
		name: "analyses",
		icon: "mdi:chart-box-outline",
		component: l
	},
	{
		name: "journal",
		icon: "mdi:notebook-outline",
		component: u
	},
	{
		name: "status",
		icon: "mdi:alert-circle-outline",
		component: d
	}
], g = (e) => `${m}.${e}`, te = h.map((e, t) => ({
	id: g(e.name),
	tab: m,
	title: `tab.${e.name}`,
	icon: e.icon,
	component: e.component,
	placement: t === 0 ? { first: !0 } : { after: g(h[t - 1].name) }
})), ne = {
	top_tab: [{
		id: m,
		title: "tab.title",
		icon: "mdi:water-boiler"
	}],
	tab_page: te
}, _ = [
	"top_tab",
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], v = [
	1,
	2,
	3,
	"full"
], y = [
	1,
	2,
	3
], b = class extends Error {
	issues;
	constructor(e) {
		super(`The plugin definition is not valid:\n${e.map((e) => `  ${e.path}: ${e.message}`).join("\n")}`), this.name = "UiPluginValidationError", this.issues = e;
	}
}, x = [
	"top_tab",
	"tab_page",
	"global_page",
	"general_config",
	"thermostat_config"
], S = [
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], C = [
	"first",
	"last",
	"before",
	"after",
	"replace",
	"remove"
], w = [
	"order",
	"priority",
	"position",
	"weight"
];
function T(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function E(e) {
	return typeof e == "string" && e.trim() !== "";
}
function D(e) {
	return typeof e == "string" ? JSON.stringify(e) : String(e);
}
function O(e, t, n) {
	if (!T(e)) return n.push({
		path: t,
		message: "The placement must be an object with one form: first, last, before, after, replace or remove"
	}), !1;
	let r = Object.keys(e), i = r.filter((e) => !C.includes(e));
	for (let e of i) n.push({
		path: `${t}.${e}`,
		message: `Unknown placement form '${e}', expected one of ${C.join(", ")}. A numeric order is not supported`
	});
	let a = r.filter((e) => C.includes(e));
	if (a.length !== 1) return n.push({
		path: t,
		message: `A placement has exactly one form, found ${a.length === 0 ? "none" : a.join(" and ")}`
	}), !1;
	let o = a[0], s = e[o];
	return (o === "first" || o === "last") && s !== !0 ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be true, got ${D(s)}`
	}), !1) : o !== "first" && o !== "last" && !E(s) ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be the identifier of a contribution, got ${D(s)}`
	}), !1) : i.length === 0;
}
function k(e, t, n, r) {
	t in e && !E(e[t]) && r.push({
		path: `${n}.${t}`,
		message: `'${t}' must be a non-empty string, got ${D(e[t])}`
	});
}
function A(e, t, n, r, i) {
	E(e[t]) || r.push({
		path: `${n}.${t}`,
		message: `'${t}' is required: ${i}`
	});
}
var j = ["general_config", "thermostat_config"];
function M(e, t, n, r) {
	j.includes(e) ? t !== "component" && t !== "dashboard" && r.push({
		path: n,
		message: `'save_actions' must be "component" or "dashboard", got ${D(t)}`
	}) : r.push({
		path: n,
		message: `'save_actions' is only accepted by the contributions of ${j.join(" and ")}`
	});
}
function N(e, t, n, r, i) {
	j.includes(e) ? i !== void 0 && r.push({
		path: `${n}.${t}`,
		message: i
	}) : r.push({
		path: `${n}.${t}`,
		message: `'${t}' is only accepted by the contributions of ${j.join(" and ")}`
	});
}
var P = ["global_widget", "thermostat_widget"], F = ["columns", "rows"];
function I(e, t, n, r) {
	if (!P.includes(e)) r.push({
		path: n,
		message: `'size' is only accepted by the contributions of ${P.join(" and ")}`
	});
	else if (!T(t)) r.push({
		path: n,
		message: `'size' must be an object with 'columns' and 'rows', got ${D(t)}`
	});
	else {
		for (let e of Object.keys(t).filter((e) => !F.includes(e))) r.push({
			path: `${n}.${e}`,
			message: `Unknown key '${e}' of 'size', expected ${F.join(" or ")}`
		});
		"columns" in t && !v.includes(t.columns) && r.push({
			path: `${n}.columns`,
			message: `'columns' must be 1, 2, 3 or "full", got ${D(t.columns)}`
		}), "rows" in t && !y.includes(t.rows) && r.push({
			path: `${n}.rows`,
			message: `'rows' must be 1, 2 or 3, got ${D(t.rows)}`
		});
	}
}
function L(e, t, n, r, i) {
	if (!T(n)) {
		i.push({
			path: r,
			message: "A contribution must be an object"
		});
		return;
	}
	let a = `${e}.`, o = n.id;
	E(o) ? o.startsWith(a) && o.length !== a.length || i.push({
		path: `${r}.id`,
		message: `The identifier ${D(o)} must start with the identifier of the plugin and a dot, followed by a name (${a}<name>)`
	}) : i.push({
		path: `${r}.id`,
		message: "'id' is required and must be a non-empty string"
	});
	for (let e of w) e in n && i.push({
		path: `${r}.${e}`,
		message: "A numeric order is not supported, declare the position with 'placement'"
	});
	let s = !1;
	return "placement" in n && (O(n.placement, `${r}.placement`, i), s = T(n.placement) && "remove" in n.placement), "on_missing" in n && n.on_missing !== "last" && n.on_missing !== "skip" && i.push({
		path: `${r}.on_missing`,
		message: `'on_missing' must be "last" or "skip", got ${D(n.on_missing)}`
	}), "visible" in n && typeof n.visible != "function" && i.push({
		path: `${r}.visible`,
		message: "'visible' must be a function"
	}), s || (x.includes(t) && A(n, "title", r, i, "the key of the title in the translation catalog of the plugin"), S.includes(t) && A(n, "component", r, i, "the tag name of the custom element"), t === "tab_page" && A(n, "tab", r, i, "the identifier of the top tab where the entry is shown"), t === "top_tab" && "zone" in n && n.zone !== "start" && n.zone !== "end" && i.push({
		path: `${r}.zone`,
		message: `'zone' must be "start" or "end", got ${D(n.zone)}`
	}), "save_actions" in n && M(t, n.save_actions, `${r}.save_actions`, i), "status" in n && N(t, "status", r, i, typeof n.status == "function" ? void 0 : "'status' must be a function"), "feature" in n && N(t, "feature", r, i, E(n.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in n && I(t, n.size, `${r}.size`, i), k(n, "icon", r, i), k(n, "group", r, i)), E(o) ? o : void 0;
}
function R(e) {
	let t = [];
	if (!T(e)) return [{
		path: "definition",
		message: "The definition must be an object with an 'id' and 'contributions'"
	}];
	let n = e.id;
	E(n) || t.push({
		path: "id",
		message: "'id' is required and must be a non-empty string"
	});
	let r = e.translations;
	T(r) && T(r.english) || t.push({
		path: "translations",
		message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog"
	});
	let i = e.contributions;
	if (!T(i)) return t.push({
		path: "contributions",
		message: "'contributions' is required and must be an object with the contributions by hook"
	}), t;
	for (let [e, r] of Object.entries(i)) {
		if (!_.includes(e)) {
			t.push({
				path: `contributions.${e}`,
				message: `Unknown hook '${e}', expected one of ${_.join(", ")}`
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
			let o = `contributions.${e}[${a}]`, s = L(E(n) ? n : "", e, r, o, t);
			if (s !== void 0) {
				let n = i.get(s);
				n === void 0 ? i.set(s, a) : t.push({
					path: `${o}.id`,
					message: `The identifier ${D(s)} is already used by contributions.${e}[${n}]`
				});
			}
		});
	}
	return t;
}
function z(e) {
	let t = R(e);
	if (t.length > 0) throw new b(t);
}
// node_modules/@vtherm/dashboard-sdk/dist/registry.js
var B = class extends Error {
	constructor() {
		super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
	}
}, V = "VThermUiPluginRegistry";
function re() {
	let e = globalThis[V];
	if (e === void 0) throw new B();
	return e;
}
function H(e) {
	z(e), re().register(e);
}
// node_modules/@vtherm/dashboard-sdk/dist/translations.js
function U(e) {
	return e.trim().toLowerCase().replace(/_/g, "-");
}
function W(e) {
	let t = U(e), n = t.split("-")[0] ?? t;
	return [...new Set([
		t,
		n,
		"en"
	].filter((e) => e !== ""))];
}
function G(e) {
	return typeof e == "function";
}
function K(e) {
	let t = Object.keys(e), n = e.default, r = Object.prototype.toString.call(e) === "[object Module]" && "default" in e, i = t.length === 1 && t[0] === "default" && typeof n == "object" && !!n && typeof n.other != "string";
	return r || i ? n : e;
}
function q(e, t, n) {
	return e[new Intl.PluralRules(t).select(n)] ?? e.other;
}
function J(e, t = {}) {
	let n = /* @__PURE__ */ new Map([["en", e]]), r = /* @__PURE__ */ new Map();
	for (let [e, i] of Object.entries(t)) G(i) ? r.set(U(e), i) : n.set(U(e), i);
	let i = [], a = /* @__PURE__ */ new Set(), o = "en", s = (e) => {
		let t = `${e.code}|${e.language}|${e.key}|${e.detail ?? ""}`;
		a.has(t) || (a.add(t), i.push(e));
	}, c = (e, t, r = {}) => {
		let i = W(e);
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
				}), c = q(o, a, typeof n == "number" ? n : NaN);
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
			o = e, await Promise.all(W(e).filter((e) => r.has(e) && !n.has(e)).map(async (e) => {
				try {
					let t = await r.get(e)();
					n.set(e, K(t));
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
var Y = {
	tab: {
		title: "Boiler",
		overview: "Overview",
		burner: "Burner",
		use: "Use",
		analyses: "Analyses",
		journal: "Journal",
		status: "Status and alarms"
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
}, X = {
	tab: {
		title: "Kocioł",
		overview: "Przegląd",
		burner: "Palnik",
		use: "Zużycie",
		analyses: "Analizy",
		journal: "Dziennik",
		status: "Stan i alarmy"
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
function Z(e, t = "") {
	let n = {};
	for (let [r, i] of Object.entries(e)) typeof i == "string" ? n[`${t}${r}`] = i : Object.assign(n, Z(i, `${t}${r}.`));
	return n;
}
var ie = J(Z(Y), { pl: Z(X) }), ae = "core_central_boiler.widget.boiler_power", Q = `${e}.widget`;
function $(e) {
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
var oe = [
	ne,
	{ global_widget: [
		{
			id: `${Q}.alarms`,
			component: r,
			size: { columns: "full" },
			placement: { first: !0 },
			visible: $
		},
		{
			id: `${Q}.boiler_now`,
			component: i,
			size: {
				columns: 2,
				rows: 2
			},
			placement: { after: ae },
			visible: $
		},
		{
			id: `${Q}.installation`,
			component: a,
			size: {
				columns: "full",
				rows: 3
			},
			placement: { after: `${Q}.boiler_now` },
			visible: $
		},
		{
			id: `${Q}.last_24h`,
			component: o,
			size: {
				columns: "full",
				rows: 2
			},
			placement: { after: `${Q}.installation` },
			visible: $
		}
	] },
	p
];
function se(e) {
	let t = {};
	for (let n of e) for (let [e, r] of Object.entries(n)) t[e] = [...t[e] ?? [], ...r];
	return t;
}
var ce = {
	id: e,
	translations: ie,
	contributions: se(oe)
}, le = "vtherm-smart-boiler-panel.js";
function ue(e) {
	let t = new URL(le, e), n = new URL(e).searchParams.get("panel");
	return n && t.searchParams.set("v", n), t.href;
}
async function de(e, t, n) {
	await n(ue(e)), H(t);
}
// src/dashboard.ts
await de(import.meta.url, ce, (e) => import(
	/* @vite-ignore */
	e
));
