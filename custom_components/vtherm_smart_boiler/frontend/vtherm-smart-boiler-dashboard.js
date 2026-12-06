// src/dashboard/tags.ts
var e = "vtherm_smart_boiler", t = "vtherm-smart-boiler-dashboard-overview", n = `${e}.tab`, r = {
	top_tab: [{
		id: n,
		title: "tab.title",
		icon: "mdi:water-boiler"
	}],
	tab_page: [{
		id: `${n}.overview`,
		tab: n,
		title: "tab.overview",
		icon: "mdi:view-dashboard-outline",
		component: t,
		placement: { first: !0 }
	}]
}, i = [
	"top_tab",
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], a = [
	1,
	2,
	3,
	"full"
], o = [
	1,
	2,
	3
], s = class extends Error {
	issues;
	constructor(e) {
		super(`The plugin definition is not valid:\n${e.map((e) => `  ${e.path}: ${e.message}`).join("\n")}`), this.name = "UiPluginValidationError", this.issues = e;
	}
}, c = [
	"top_tab",
	"tab_page",
	"global_page",
	"general_config",
	"thermostat_config"
], l = [
	"tab_page",
	"global_page",
	"global_widget",
	"general_config",
	"thermostat_config",
	"thermostat_widget"
], u = [
	"first",
	"last",
	"before",
	"after",
	"replace",
	"remove"
], d = [
	"order",
	"priority",
	"position",
	"weight"
];
function f(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function p(e) {
	return typeof e == "string" && e.trim() !== "";
}
function m(e) {
	return typeof e == "string" ? JSON.stringify(e) : String(e);
}
function h(e, t, n) {
	if (!f(e)) return n.push({
		path: t,
		message: "The placement must be an object with one form: first, last, before, after, replace or remove"
	}), !1;
	let r = Object.keys(e), i = r.filter((e) => !u.includes(e));
	for (let e of i) n.push({
		path: `${t}.${e}`,
		message: `Unknown placement form '${e}', expected one of ${u.join(", ")}. A numeric order is not supported`
	});
	let a = r.filter((e) => u.includes(e));
	if (a.length !== 1) return n.push({
		path: t,
		message: `A placement has exactly one form, found ${a.length === 0 ? "none" : a.join(" and ")}`
	}), !1;
	let o = a[0], s = e[o];
	return (o === "first" || o === "last") && s !== !0 ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be true, got ${m(s)}`
	}), !1) : o !== "first" && o !== "last" && !p(s) ? (n.push({
		path: `${t}.${o}`,
		message: `The value of '${o}' must be the identifier of a contribution, got ${m(s)}`
	}), !1) : i.length === 0;
}
function g(e, t, n, r) {
	t in e && !p(e[t]) && r.push({
		path: `${n}.${t}`,
		message: `'${t}' must be a non-empty string, got ${m(e[t])}`
	});
}
function _(e, t, n, r, i) {
	p(e[t]) || r.push({
		path: `${n}.${t}`,
		message: `'${t}' is required: ${i}`
	});
}
var v = ["general_config", "thermostat_config"];
function y(e, t, n, r) {
	v.includes(e) ? t !== "component" && t !== "dashboard" && r.push({
		path: n,
		message: `'save_actions' must be "component" or "dashboard", got ${m(t)}`
	}) : r.push({
		path: n,
		message: `'save_actions' is only accepted by the contributions of ${v.join(" and ")}`
	});
}
function b(e, t, n, r, i) {
	v.includes(e) ? i !== void 0 && r.push({
		path: `${n}.${t}`,
		message: i
	}) : r.push({
		path: `${n}.${t}`,
		message: `'${t}' is only accepted by the contributions of ${v.join(" and ")}`
	});
}
var x = ["global_widget", "thermostat_widget"], S = ["columns", "rows"];
function C(e, t, n, r) {
	if (!x.includes(e)) r.push({
		path: n,
		message: `'size' is only accepted by the contributions of ${x.join(" and ")}`
	});
	else if (!f(t)) r.push({
		path: n,
		message: `'size' must be an object with 'columns' and 'rows', got ${m(t)}`
	});
	else {
		for (let e of Object.keys(t).filter((e) => !S.includes(e))) r.push({
			path: `${n}.${e}`,
			message: `Unknown key '${e}' of 'size', expected ${S.join(" or ")}`
		});
		"columns" in t && !a.includes(t.columns) && r.push({
			path: `${n}.columns`,
			message: `'columns' must be 1, 2, 3 or "full", got ${m(t.columns)}`
		}), "rows" in t && !o.includes(t.rows) && r.push({
			path: `${n}.rows`,
			message: `'rows' must be 1, 2 or 3, got ${m(t.rows)}`
		});
	}
}
function w(e, t, n, r, i) {
	if (!f(n)) {
		i.push({
			path: r,
			message: "A contribution must be an object"
		});
		return;
	}
	let a = `${e}.`, o = n.id;
	p(o) ? o.startsWith(a) && o.length !== a.length || i.push({
		path: `${r}.id`,
		message: `The identifier ${m(o)} must start with the identifier of the plugin and a dot, followed by a name (${a}<name>)`
	}) : i.push({
		path: `${r}.id`,
		message: "'id' is required and must be a non-empty string"
	});
	for (let e of d) e in n && i.push({
		path: `${r}.${e}`,
		message: "A numeric order is not supported, declare the position with 'placement'"
	});
	let s = !1;
	return "placement" in n && (h(n.placement, `${r}.placement`, i), s = f(n.placement) && "remove" in n.placement), "on_missing" in n && n.on_missing !== "last" && n.on_missing !== "skip" && i.push({
		path: `${r}.on_missing`,
		message: `'on_missing' must be "last" or "skip", got ${m(n.on_missing)}`
	}), "visible" in n && typeof n.visible != "function" && i.push({
		path: `${r}.visible`,
		message: "'visible' must be a function"
	}), s || (c.includes(t) && _(n, "title", r, i, "the key of the title in the translation catalog of the plugin"), l.includes(t) && _(n, "component", r, i, "the tag name of the custom element"), t === "tab_page" && _(n, "tab", r, i, "the identifier of the top tab where the entry is shown"), t === "top_tab" && "zone" in n && n.zone !== "start" && n.zone !== "end" && i.push({
		path: `${r}.zone`,
		message: `'zone' must be "start" or "end", got ${m(n.zone)}`
	}), "save_actions" in n && y(t, n.save_actions, `${r}.save_actions`, i), "status" in n && b(t, "status", r, i, typeof n.status == "function" ? void 0 : "'status' must be a function"), "feature" in n && b(t, "feature", r, i, p(n.feature) ? void 0 : "'feature' must be a non-empty string: the key of the value that turns the feature on"), "size" in n && C(t, n.size, `${r}.size`, i), g(n, "icon", r, i), g(n, "group", r, i)), p(o) ? o : void 0;
}
function T(e) {
	let t = [];
	if (!f(e)) return [{
		path: "definition",
		message: "The definition must be an object with an 'id' and 'contributions'"
	}];
	let n = e.id;
	p(n) || t.push({
		path: "id",
		message: "'id' is required and must be a non-empty string"
	});
	let r = e.translations;
	f(r) && f(r.english) || t.push({
		path: "translations",
		message: "'translations' is required and must be made with defineTranslations: a plugin needs at least an English catalog"
	});
	let a = e.contributions;
	if (!f(a)) return t.push({
		path: "contributions",
		message: "'contributions' is required and must be an object with the contributions by hook"
	}), t;
	for (let [e, r] of Object.entries(a)) {
		if (!i.includes(e)) {
			t.push({
				path: `contributions.${e}`,
				message: `Unknown hook '${e}', expected one of ${i.join(", ")}`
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
		let a = /* @__PURE__ */ new Map();
		r.forEach((r, i) => {
			let o = `contributions.${e}[${i}]`, s = w(p(n) ? n : "", e, r, o, t);
			if (s !== void 0) {
				let n = a.get(s);
				n === void 0 ? a.set(s, i) : t.push({
					path: `${o}.id`,
					message: `The identifier ${m(s)} is already used by contributions.${e}[${n}]`
				});
			}
		});
	}
	return t;
}
function E(e) {
	let t = T(e);
	if (t.length > 0) throw new s(t);
}
// node_modules/@vtherm/dashboard-sdk/dist/registry.js
var D = class extends Error {
	constructor() {
		super("The Versatile Thermostat dashboard was not found in this page: window.VThermUiPluginRegistry is missing. A plugin module must be loaded by the dashboard."), this.name = "DashboardNotFoundError";
	}
}, O = "VThermUiPluginRegistry";
function k() {
	let e = globalThis[O];
	if (e === void 0) throw new D();
	return e;
}
function A(e) {
	E(e), k().register(e);
}
// node_modules/@vtherm/dashboard-sdk/dist/translations.js
function j(e) {
	return e.trim().toLowerCase().replace(/_/g, "-");
}
function M(e) {
	let t = j(e), n = t.split("-")[0] ?? t;
	return [...new Set([
		t,
		n,
		"en"
	].filter((e) => e !== ""))];
}
function N(e) {
	return typeof e == "function";
}
function P(e) {
	let t = Object.keys(e), n = e.default, r = Object.prototype.toString.call(e) === "[object Module]" && "default" in e, i = t.length === 1 && t[0] === "default" && typeof n == "object" && !!n && typeof n.other != "string";
	return r || i ? n : e;
}
function F(e, t, n) {
	return e[new Intl.PluralRules(t).select(n)] ?? e.other;
}
function I(e, t = {}) {
	let n = /* @__PURE__ */ new Map([["en", e]]), r = /* @__PURE__ */ new Map();
	for (let [e, i] of Object.entries(t)) N(i) ? r.set(j(e), i) : n.set(j(e), i);
	let i = [], a = /* @__PURE__ */ new Set(), o = "en", s = (e) => {
		let t = `${e.code}|${e.language}|${e.key}|${e.detail ?? ""}`;
		a.has(t) || (a.add(t), i.push(e));
	}, c = (e, t, r = {}) => {
		let i = M(e);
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
				}), c = F(o, a, typeof n == "number" ? n : NaN);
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
			o = e, await Promise.all(M(e).filter((e) => r.has(e) && !n.has(e)).map(async (e) => {
				try {
					let t = await r.get(e)();
					n.set(e, P(t));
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
var L = { tab: {
	title: "Boiler",
	overview: "Overview"
} }, R = { tab: {
	title: "Kocioł",
	overview: "Przegląd"
} };
// src/dashboard/translations.ts
function z(e, t = "") {
	let n = {};
	for (let [r, i] of Object.entries(e)) typeof i == "string" ? n[`${t}${r}`] = i : Object.assign(n, z(i, `${t}${r}.`));
	return n;
}
var B = I(z(L), { pl: z(R) }), V = [r];
function H(e) {
	let t = {};
	for (let n of e) for (let [e, r] of Object.entries(n)) t[e] = [...t[e] ?? [], ...r];
	return t;
}
var U = {
	id: e,
	translations: B,
	contributions: H(V)
}, W = "vtherm-smart-boiler-panel.js";
function G(e) {
	let t = new URL(W, e), n = new URL(e).searchParams.get("panel");
	return n && t.searchParams.set("v", n), t.href;
}
async function K(e, t, n) {
	await n(G(e)), A(t);
}
// src/dashboard.ts
await K(import.meta.url, U, (e) => import(
	/* @vite-ignore */
	e
));
