// src/dashboard/tags.ts
var e = "vtherm_smart_boiler", t = "vtherm-smart-boiler-dashboard-overview", n = "vtherm-smart-boiler-dashboard-alarms", r = "vtherm-smart-boiler-dashboard-boiler-now", i = "vtherm-smart-boiler-dashboard-installation", a = "vtherm-smart-boiler-dashboard-day", o = `${e}.tab`, s = {
	top_tab: [{
		id: o,
		title: "tab.title",
		icon: "mdi:water-boiler"
	}],
	tab_page: [{
		id: `${o}.overview`,
		tab: o,
		title: "tab.overview",
		icon: "mdi:view-dashboard-outline",
		component: t,
		placement: { first: !0 }
	}]
}, c = [
	"top_tab",
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], l = [
	1,
	2,
	3,
	"full"
], u = [
	1,
	2,
	3
], d = class extends Error {
	issues;
	constructor(e) {
		super(`The plugin definition is not valid:\n${e.map((e) => `  ${e.path}: ${e.message}`).join("\n")}`), this.name = "UiPluginValidationError", this.issues = e;
	}
}, f = [
	"top_tab",
	"tab_page",
	"global_page",
	"general_config",
	"thermostat_config"
], p = [
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], m = [
	"first",
	"last",
	"before",
	"after",
	"replace",
	"remove"
], h = [
	"order",
	"priority",
	"position",
	"weight"
];
function g(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function _(e) {
	return typeof e == "string" && e.trim() !== "";
}
function v(e) {
	return typeof e == "string" ? JSON.stringify(e) : String(e);
}
function y(e, t, n) {
	if (!g(e)) return n.push({
		path: t,
		message: "The placement must be an object with one form: first, last, before, after, replace or remove"
	}), !1;
	let r = Object.keys(e), i = r.filter((e) => !m.includes(e));
	for (let e of i) n.push({
		path: `${t}.${e}`,
		message: `Unknown placement form '${e}', expected one of ${m.join(", ")}. A numeric order is not supported`
	});
	let a = r.filter((e) => m.includes(e));
	if (a.length !== 1) return n.push({
		path: t,
		message: `A placement has exactly one form, found ${a.length === 0 ? "none" : a.join(" and ")}`
	}), !1;
	let o = a[0], s = e[o];
	return (o === "first" || o === "last") && s !== !0 ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be true, got ${v(s)}`
	}), !1) : o !== "first" && o !== "last" && !_(s) ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be the identifier of a contribution, got ${v(s)}`
	}), !1) : i.length === 0;
}
function b(e, t, n, r) {
	t in e && !_(e[t]) && r.push({
		path: `${n}.${t}`,
		message: `'${t}' must be a non-empty string, got ${v(e[t])}`
	});
}
function x(e, t, n, r, i) {
	_(e[t]) || r.push({
		path: `${n}.${t}`,
		message: `'${t}' is required: ${i}`
	});
}
var S = ["general_config", "thermostat_config"];
function C(e, t, n, r) {
	S.includes(e) ? t !== "component" && t !== "dashboard" && r.push({
		path: n,
		message: `'save_actions' must be "component" or "dashboard", got ${v(t)}`
	}) : r.push({
		path: n,
		message: `'save_actions' is only accepted by the contributions of ${S.join(" and ")}`
	});
}
function w(e, t, n, r, i) {
	S.includes(e) ? i !== void 0 && r.push({
		path: `${n}.${t}`,
		message: i
	}) : r.push({
		path: `${n}.${t}`,
		message: `'${t}' is only accepted by the contributions of ${S.join(" and ")}`
	});
}
var T = ["global_widget", "thermostat_widget"], E = ["columns", "rows"];
function D(e, t, n, r) {
	if (!T.includes(e)) r.push({
		path: n,
		message: `'size' is only accepted by the contributions of ${T.join(" and ")}`
	});
	else if (!g(t)) r.push({
		path: n,
		message: `'size' must be an object with 'columns' and 'rows', got ${v(t)}`
	});
	else {
		for (let e of Object.keys(t).filter((e) => !E.includes(e))) r.push({
			path: `${n}.${e}`,
			message: `Unknown key '${e}' of 'size', expected ${E.join(" or ")}`
		});
		"columns" in t && !l.includes(t.columns) && r.push({
			path: `${n}.columns`,
			message: `'columns' must be 1, 2, 3 or "full", got ${v(t.columns)}`
		}), "rows" in t && !u.includes(t.rows) && r.push({
			path: `${n}.rows`,
			message: `'rows' must be 1, 2 or 3, got ${v(t.rows)}`
		});
	}
}
function O(e, t, n, r, i) {
	if (!g(n)) {
		i.push({
			path: r,
			message: "A contribution must be an object"
		});
		return;
	}
	let a = `${e}.`, o = n.id;
	_(o) ? o.startsWith(a) && o.length !== a.length || i.push({
		path: `${r}.id`,
		message: `The identifier ${v(o)} must start with the identifier of the plugin and a dot, followed by a name (${a}<name>)`
	}) : i.push({
		path: `${r}.id`,
		message: "'id' is required and must be a non-empty string"
	});
	for (let e of h) e in n && i.push({
		path: `${r}.${e}`,
		message: "A numeric order is not supported, declare the position with 'placement'"
	});
	let s = !1;
	return "placement" in n && (y(n.placement, `${r}.placement`, i), s = g(n.placement) && "remove" in n.placement), "on_missing" in n && n.on_missing !== "last" && n.on_missing !== "skip" && i.push({
		path: `${r}.on_missing`,
		message: `'on_missing' must be "last" or "skip", got ${v(n.on_missing)}`
	}), "visible" in n && typeof n.visible != "function" && i.push({
		path: `${r}.visible`,
		message: "'visible' must be a function"
	}), s || (f.includes(t) && x(n, "title", r, i, "the key of the title in the translation catalog of the plugin"), p.includes(t) && x(n, "component", r, i, "the tag name of the custom element"), t === "tab_page" && x(n, "tab", r, i, "the identifier of the top tab where the entry is shown"), t === "top_tab" && "zone" in n && n.zone !== "start" && n.zone !== "end" && i.push({
		path: `${r}.zone`,
		message: `'zone' must be "start" or "end", got ${v(n.zone)}`
	}), "save_actions" in n && C(t, n.save_actions, `${r}.save_actions`, i), "status" in n && w(t, "status", r, i, typeof n.status == "function" ? void 0 : "'status' must be a function"), "feature" in n && w(t, "feature", r, i, _(n.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in n && D(t, n.size, `${r}.size`, i), b(n, "icon", r, i), b(n, "group", r, i)), _(o) ? o : void 0;
}
function k(e) {
	let t = [];
	if (!g(e)) return [{
		path: "definition",
		message: "The definition must be an object with an 'id' and 'contributions'"
	}];
	let n = e.id;
	_(n) || t.push({
		path: "id",
		message: "'id' is required and must be a non-empty string"
	});
	let r = e.translations;
	g(r) && g(r.english) || t.push({
		path: "translations",
		message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog"
	});
	let i = e.contributions;
	if (!g(i)) return t.push({
		path: "contributions",
		message: "'contributions' is required and must be an object with the contributions by hook"
	}), t;
	for (let [e, r] of Object.entries(i)) {
		if (!c.includes(e)) {
			t.push({
				path: `contributions.${e}`,
				message: `Unknown hook '${e}', expected one of ${c.join(", ")}`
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
			let o = `contributions.${e}[${a}]`, s = O(_(n) ? n : "", e, r, o, t);
			if (s !== void 0) {
				let n = i.get(s);
				n === void 0 ? i.set(s, a) : t.push({
					path: `${o}.id`,
					message: `The identifier ${v(s)} is already used by contributions.${e}[${n}]`
				});
			}
		});
	}
	return t;
}
function A(e) {
	let t = k(e);
	if (t.length > 0) throw new d(t);
}
// node_modules/@vtherm/dashboard-sdk/dist/registry.js
var j = class extends Error {
	constructor() {
		super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
	}
}, M = "VThermUiPluginRegistry";
function N() {
	let e = globalThis[M];
	if (e === void 0) throw new j();
	return e;
}
function P(e) {
	A(e), N().register(e);
}
// node_modules/@vtherm/dashboard-sdk/dist/translations.js
function F(e) {
	return e.trim().toLowerCase().replace(/_/g, "-");
}
function I(e) {
	let t = F(e), n = t.split("-")[0] ?? t;
	return [...new Set([
		t,
		n,
		"en"
	].filter((e) => e !== ""))];
}
function L(e) {
	return typeof e == "function";
}
function R(e) {
	let t = Object.keys(e), n = e.default, r = Object.prototype.toString.call(e) === "[object Module]" && "default" in e, i = t.length === 1 && t[0] === "default" && typeof n == "object" && !!n && typeof n.other != "string";
	return r || i ? n : e;
}
function z(e, t, n) {
	return e[new Intl.PluralRules(t).select(n)] ?? e.other;
}
function B(e, t = {}) {
	let n = /* @__PURE__ */ new Map([["en", e]]), r = /* @__PURE__ */ new Map();
	for (let [e, i] of Object.entries(t)) L(i) ? r.set(F(e), i) : n.set(F(e), i);
	let i = [], a = /* @__PURE__ */ new Set(), o = "en", s = (e) => {
		let t = `${e.code}|${e.language}|${e.key}|${e.detail ?? ""}`;
		a.has(t) || (a.add(t), i.push(e));
	}, c = (e, t, r = {}) => {
		let i = I(e);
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
				}), c = z(o, a, typeof n == "number" ? n : NaN);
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
			o = e, await Promise.all(I(e).filter((e) => r.has(e) && !n.has(e)).map(async (e) => {
				try {
					let t = await r.get(e)();
					n.set(e, R(t));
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
var V = {
	tab: {
		title: "Boiler",
		overview: "Overview"
	},
	widget: {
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
}, H = {
	tab: {
		title: "Kocioł",
		overview: "Przegląd"
	},
	widget: {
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
function U(e, t = "") {
	let n = {};
	for (let [r, i] of Object.entries(e)) typeof i == "string" ? n[`${t}${r}`] = i : Object.assign(n, U(i, `${t}${r}.`));
	return n;
}
var W = B(U(V), { pl: U(H) }), G = "core_central_boiler.widget.boiler_power", K = `${e}.widget`;
function q(e) {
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
var J = [s, { global_widget: [
	{
		id: `${K}.alarms`,
		component: n,
		size: { columns: "full" },
		placement: { first: !0 },
		visible: q
	},
	{
		id: `${K}.boiler_now`,
		component: r,
		size: {
			columns: 2,
			rows: 2
		},
		placement: { after: G },
		visible: q
	},
	{
		id: `${K}.installation`,
		component: i,
		size: {
			columns: "full",
			rows: 3
		},
		placement: { after: `${K}.boiler_now` },
		visible: q
	},
	{
		id: `${K}.last_24h`,
		component: a,
		size: {
			columns: "full",
			rows: 2
		},
		placement: { after: `${K}.installation` },
		visible: q
	}
] }];
function Y(e) {
	let t = {};
	for (let n of e) for (let [e, r] of Object.entries(n)) t[e] = [...t[e] ?? [], ...r];
	return t;
}
var X = {
	id: e,
	translations: W,
	contributions: Y(J)
}, Z = "vtherm-smart-boiler-panel.js";
function Q(e) {
	let t = new URL(Z, e), n = new URL(e).searchParams.get("panel");
	return n && t.searchParams.set("v", n), t.href;
}
async function $(e, t, n) {
	await n(Q(e)), P(t);
}
// src/dashboard.ts
await $(import.meta.url, X, (e) => import(
	/* @vite-ignore */
	e
));
