// src/dashboard/tags.ts
var e = "vtherm_smart_boiler", t = "vtherm-smart-boiler-dashboard-overview", n = "vtherm-smart-boiler-dashboard-burner", r = "vtherm-smart-boiler-dashboard-use", i = "vtherm-smart-boiler-dashboard-analyses", a = "vtherm-smart-boiler-dashboard-journal", o = `${e}.tab`, s = [
	{
		name: "overview",
		icon: "mdi:view-dashboard-outline",
		component: t
	},
	{
		name: "burner",
		icon: "mdi:fire",
		component: n
	},
	{
		name: "use",
		icon: "mdi:chart-bar",
		component: r
	},
	{
		name: "analyses",
		icon: "mdi:chart-box-outline",
		component: i
	},
	{
		name: "journal",
		icon: "mdi:notebook-outline",
		component: a
	}
], c = (e) => `${o}.${e}`, l = s.map((e, t) => ({
	id: c(e.name),
	tab: o,
	title: `tab.${e.name}`,
	icon: e.icon,
	component: e.component,
	placement: t === 0 ? { first: !0 } : { after: c(s[t - 1].name) }
})), u = {
	top_tab: [{
		id: o,
		title: "tab.title",
		icon: "mdi:water-boiler"
	}],
	tab_page: l
}, d = [
	"top_tab",
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], f = [
	1,
	2,
	3,
	"full"
], p = [
	1,
	2,
	3
], m = class extends Error {
	issues;
	constructor(e) {
		super(`The plugin definition is not valid:\n${e.map((e) => `  ${e.path}: ${e.message}`).join("\n")}`), this.name = "UiPluginValidationError", this.issues = e;
	}
}, h = [
	"top_tab",
	"tab_page",
	"global_page",
	"general_config",
	"thermostat_config"
], g = [
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], _ = [
	"first",
	"last",
	"before",
	"after",
	"replace",
	"remove"
], v = [
	"order",
	"priority",
	"position",
	"weight"
];
function y(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function b(e) {
	return typeof e == "string" && e.trim() !== "";
}
function x(e) {
	return typeof e == "string" ? JSON.stringify(e) : String(e);
}
function S(e, t, n) {
	if (!y(e)) return n.push({
		path: t,
		message: "The placement must be an object with one form: first, last, before, after, replace or remove"
	}), !1;
	let r = Object.keys(e), i = r.filter((e) => !_.includes(e));
	for (let e of i) n.push({
		path: `${t}.${e}`,
		message: `Unknown placement form '${e}', expected one of ${_.join(", ")}. A numeric order is not supported`
	});
	let a = r.filter((e) => _.includes(e));
	if (a.length !== 1) return n.push({
		path: t,
		message: `A placement has exactly one form, found ${a.length === 0 ? "none" : a.join(" and ")}`
	}), !1;
	let o = a[0], s = e[o];
	return (o === "first" || o === "last") && s !== !0 ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be true, got ${x(s)}`
	}), !1) : o !== "first" && o !== "last" && !b(s) ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be the identifier of a contribution, got ${x(s)}`
	}), !1) : i.length === 0;
}
function C(e, t, n, r) {
	t in e && !b(e[t]) && r.push({
		path: `${n}.${t}`,
		message: `'${t}' must be a non-empty string, got ${x(e[t])}`
	});
}
function w(e, t, n, r, i) {
	b(e[t]) || r.push({
		path: `${n}.${t}`,
		message: `'${t}' is required: ${i}`
	});
}
var T = ["general_config", "thermostat_config"];
function E(e, t, n, r) {
	T.includes(e) ? t !== "component" && t !== "dashboard" && r.push({
		path: n,
		message: `'save_actions' must be "component" or "dashboard", got ${x(t)}`
	}) : r.push({
		path: n,
		message: `'save_actions' is only accepted by the contributions of ${T.join(" and ")}`
	});
}
function D(e, t, n, r, i) {
	T.includes(e) ? i !== void 0 && r.push({
		path: `${n}.${t}`,
		message: i
	}) : r.push({
		path: `${n}.${t}`,
		message: `'${t}' is only accepted by the contributions of ${T.join(" and ")}`
	});
}
var O = ["global_widget", "thermostat_widget"], k = ["columns", "rows"];
function A(e, t, n, r) {
	if (!O.includes(e)) r.push({
		path: n,
		message: `'size' is only accepted by the contributions of ${O.join(" and ")}`
	});
	else if (!y(t)) r.push({
		path: n,
		message: `'size' must be an object with 'columns' and 'rows', got ${x(t)}`
	});
	else {
		for (let e of Object.keys(t).filter((e) => !k.includes(e))) r.push({
			path: `${n}.${e}`,
			message: `Unknown key '${e}' of 'size', expected ${k.join(" or ")}`
		});
		"columns" in t && !f.includes(t.columns) && r.push({
			path: `${n}.columns`,
			message: `'columns' must be 1, 2, 3 or "full", got ${x(t.columns)}`
		}), "rows" in t && !p.includes(t.rows) && r.push({
			path: `${n}.rows`,
			message: `'rows' must be 1, 2 or 3, got ${x(t.rows)}`
		});
	}
}
function j(e, t, n, r, i) {
	if (!y(n)) {
		i.push({
			path: r,
			message: "A contribution must be an object"
		});
		return;
	}
	let a = `${e}.`, o = n.id;
	b(o) ? o.startsWith(a) && o.length !== a.length || i.push({
		path: `${r}.id`,
		message: `The identifier ${x(o)} must start with the identifier of the plugin and a dot, followed by a name (${a}<name>)`
	}) : i.push({
		path: `${r}.id`,
		message: "'id' is required and must be a non-empty string"
	});
	for (let e of v) e in n && i.push({
		path: `${r}.${e}`,
		message: "A numeric order is not supported, declare the position with 'placement'"
	});
	let s = !1;
	return "placement" in n && (S(n.placement, `${r}.placement`, i), s = y(n.placement) && "remove" in n.placement), "on_missing" in n && n.on_missing !== "last" && n.on_missing !== "skip" && i.push({
		path: `${r}.on_missing`,
		message: `'on_missing' must be "last" or "skip", got ${x(n.on_missing)}`
	}), "visible" in n && typeof n.visible != "function" && i.push({
		path: `${r}.visible`,
		message: "'visible' must be a function"
	}), s || (h.includes(t) && w(n, "title", r, i, "the key of the title in the translation catalog of the plugin"), g.includes(t) && w(n, "component", r, i, "the tag name of the custom element"), t === "tab_page" && w(n, "tab", r, i, "the identifier of the top tab where the entry is shown"), t === "top_tab" && "zone" in n && n.zone !== "start" && n.zone !== "end" && i.push({
		path: `${r}.zone`,
		message: `'zone' must be "start" or "end", got ${x(n.zone)}`
	}), "save_actions" in n && E(t, n.save_actions, `${r}.save_actions`, i), "status" in n && D(t, "status", r, i, typeof n.status == "function" ? void 0 : "'status' must be a function"), "feature" in n && D(t, "feature", r, i, b(n.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in n && A(t, n.size, `${r}.size`, i), C(n, "icon", r, i), C(n, "group", r, i)), b(o) ? o : void 0;
}
function M(e) {
	let t = [];
	if (!y(e)) return [{
		path: "definition",
		message: "The definition must be an object with an 'id' and 'contributions'"
	}];
	let n = e.id;
	b(n) || t.push({
		path: "id",
		message: "'id' is required and must be a non-empty string"
	});
	let r = e.translations;
	y(r) && y(r.english) || t.push({
		path: "translations",
		message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog"
	});
	let i = e.contributions;
	if (!y(i)) return t.push({
		path: "contributions",
		message: "'contributions' is required and must be an object with the contributions by hook"
	}), t;
	for (let [e, r] of Object.entries(i)) {
		if (!d.includes(e)) {
			t.push({
				path: `contributions.${e}`,
				message: `Unknown hook '${e}', expected one of ${d.join(", ")}`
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
			let o = `contributions.${e}[${a}]`, s = j(b(n) ? n : "", e, r, o, t);
			if (s !== void 0) {
				let n = i.get(s);
				n === void 0 ? i.set(s, a) : t.push({
					path: `${o}.id`,
					message: `The identifier ${x(s)} is already used by contributions.${e}[${n}]`
				});
			}
		});
	}
	return t;
}
function N(e) {
	let t = M(e);
	if (t.length > 0) throw new m(t);
}
// node_modules/@vtherm/dashboard-sdk/dist/registry.js
var P = class extends Error {
	constructor() {
		super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
	}
}, F = "VThermUiPluginRegistry";
function I() {
	let e = globalThis[F];
	if (e === void 0) throw new P();
	return e;
}
function L(e) {
	N(e), I().register(e);
}
// node_modules/@vtherm/dashboard-sdk/dist/translations.js
function R(e) {
	return e.trim().toLowerCase().replace(/_/g, "-");
}
function z(e) {
	let t = R(e), n = t.split("-")[0] ?? t;
	return [...new Set([
		t,
		n,
		"en"
	].filter((e) => e !== ""))];
}
function B(e) {
	return typeof e == "function";
}
function V(e) {
	let t = Object.keys(e), n = e.default, r = Object.prototype.toString.call(e) === "[object Module]" && "default" in e, i = t.length === 1 && t[0] === "default" && typeof n == "object" && !!n && typeof n.other != "string";
	return r || i ? n : e;
}
function H(e, t, n) {
	return e[new Intl.PluralRules(t).select(n)] ?? e.other;
}
function U(e, t = {}) {
	let n = /* @__PURE__ */ new Map([["en", e]]), r = /* @__PURE__ */ new Map();
	for (let [e, i] of Object.entries(t)) B(i) ? r.set(R(e), i) : n.set(R(e), i);
	let i = [], a = /* @__PURE__ */ new Set(), o = "en", s = (e) => {
		let t = `${e.code}|${e.language}|${e.key}|${e.detail ?? ""}`;
		a.has(t) || (a.add(t), i.push(e));
	}, c = (e, t, r = {}) => {
		let i = z(e);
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
				}), c = H(o, a, typeof n == "number" ? n : NaN);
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
			o = e, await Promise.all(z(e).filter((e) => r.has(e) && !n.has(e)).map(async (e) => {
				try {
					let t = await r.get(e)();
					n.set(e, V(t));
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
var W = { tab: {
	title: "Boiler",
	overview: "Overview",
	burner: "Burner",
	use: "Use",
	analyses: "Analyses",
	journal: "Journal"
} }, G = { tab: {
	title: "Kocioł",
	overview: "Przegląd",
	burner: "Palnik",
	use: "Zużycie",
	analyses: "Analizy",
	journal: "Dziennik"
} };
// src/dashboard/translations.ts
function K(e, t = "") {
	let n = {};
	for (let [r, i] of Object.entries(e)) typeof i == "string" ? n[`${t}${r}`] = i : Object.assign(n, K(i, `${t}${r}.`));
	return n;
}
var q = U(K(W), { pl: K(G) }), J = [u];
function Y(e) {
	let t = {};
	for (let n of e) for (let [e, r] of Object.entries(n)) t[e] = [...t[e] ?? [], ...r];
	return t;
}
var X = {
	id: e,
	translations: q,
	contributions: Y(J)
}, Z = "vtherm-smart-boiler-panel.js";
function Q(e) {
	let t = new URL(Z, e), n = new URL(e).searchParams.get("panel");
	return n && t.searchParams.set("v", n), t.href;
}
async function $(e, t, n) {
	await n(Q(e)), L(t);
}
// src/dashboard.ts
await $(import.meta.url, X, (e) => import(
	/* @vite-ignore */
	e
));
