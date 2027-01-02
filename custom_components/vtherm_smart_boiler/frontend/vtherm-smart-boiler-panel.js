// node_modules/@lit/reactive-element/css-tag.js
var e = globalThis, t = e.ShadowRoot && (e.ShadyCSS === void 0 || e.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, n = Symbol(), r = /* @__PURE__ */ new WeakMap(), i = class {
	constructor(e, t, r) {
		if (this._$cssResult$ = !0, r !== n) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
		this.cssText = e, this.t = t;
	}
	get styleSheet() {
		let e = this.o, n = this.t;
		if (t && e === void 0) {
			let t = n !== void 0 && n.length === 1;
			t && (e = r.get(n)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), t && r.set(n, e));
		}
		return e;
	}
	toString() {
		return this.cssText;
	}
}, a = (e) => new i(typeof e == "string" ? e : e + "", void 0, n), o = (e, ...t) => new i(e.length === 1 ? e[0] : t.reduce((t, n, r) => t + ((e) => {
	if (!0 === e._$cssResult$) return e.cssText;
	if (typeof e == "number") return e;
	throw Error("Value passed to 'css' function must be a 'css' function result: " + e + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
})(n) + e[r + 1], e[0]), e, n), s = (n, r) => {
	if (t) n.adoptedStyleSheets = r.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
	else for (let t of r) {
		let r = document.createElement("style"), i = e.litNonce;
		i !== void 0 && r.setAttribute("nonce", i), r.textContent = t.cssText, n.appendChild(r);
	}
}, c = t ? (e) => e : (e) => e instanceof CSSStyleSheet ? ((e) => {
	let t = "";
	for (let n of e.cssRules) t += n.cssText;
	return a(t);
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: f, getOwnPropertySymbols: p, getPrototypeOf: m } = Object, h = globalThis, g = h.trustedTypes, _ = g ? g.emptyScript : "", v = h.reactiveElementPolyfillSupport, y = (e, t) => e, b = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? _ : null;
				break;
			case Object:
			case Array: e = e == null ? e : JSON.stringify(e);
		}
		return e;
	},
	fromAttribute(e, t) {
		let n = e;
		switch (t) {
			case Boolean:
				n = e !== null;
				break;
			case Number:
				n = e === null ? null : Number(e);
				break;
			case Object:
			case Array: try {
				n = JSON.parse(e);
			} catch {
				n = null;
			}
		}
		return n;
	}
}, x = (e, t) => !l(e, t), S = {
	attribute: !0,
	type: String,
	converter: b,
	reflect: !1,
	useDefault: !1,
	hasChanged: x
};
Symbol.metadata ??= Symbol("metadata"), h.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var C = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = S) {
		if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
			let n = Symbol(), r = this.getPropertyDescriptor(e, n, t);
			r !== void 0 && u(this.prototype, e, r);
		}
	}
	static getPropertyDescriptor(e, t, n) {
		let { get: r, set: i } = d(this.prototype, e) ?? {
			get() {
				return this[t];
			},
			set(e) {
				this[t] = e;
			}
		};
		return {
			get: r,
			set(t) {
				let a = r?.call(this);
				i?.call(this, t), this.requestUpdate(e, a, n);
			},
			configurable: !0,
			enumerable: !0
		};
	}
	static getPropertyOptions(e) {
		return this.elementProperties.get(e) ?? S;
	}
	static _$Ei() {
		if (this.hasOwnProperty(y("elementProperties"))) return;
		let e = m(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(y("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(y("properties"))) {
			let e = this.properties, t = [...f(e), ...p(e)];
			for (let n of t) this.createProperty(n, e[n]);
		}
		let e = this[Symbol.metadata];
		if (e !== null) {
			let t = litPropertyMetadata.get(e);
			if (t !== void 0) for (let [e, n] of t) this.elementProperties.set(e, n);
		}
		this._$Eh = /* @__PURE__ */ new Map();
		for (let [e, t] of this.elementProperties) {
			let n = this._$Eu(e, t);
			n !== void 0 && this._$Eh.set(n, e);
		}
		this.elementStyles = this.finalizeStyles(this.styles);
	}
	static finalizeStyles(e) {
		let t = [];
		if (Array.isArray(e)) {
			let n = new Set(e.flat(1 / 0).reverse());
			for (let e of n) t.unshift(c(e));
		} else e !== void 0 && t.push(c(e));
		return t;
	}
	static _$Eu(e, t) {
		let n = t.attribute;
		return !1 === n ? void 0 : typeof n == "string" ? n : typeof e == "string" ? e.toLowerCase() : void 0;
	}
	constructor() {
		super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
	}
	_$Ev() {
		this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
	}
	addController(e) {
		(this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
	}
	removeController(e) {
		this._$EO?.delete(e);
	}
	_$E_() {
		let e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
		for (let n of t.keys()) this.hasOwnProperty(n) && (e.set(n, this[n]), delete this[n]);
		e.size > 0 && (this._$Ep = e);
	}
	createRenderRoot() {
		let e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
		return s(e, this.constructor.elementStyles), e;
	}
	connectedCallback() {
		this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
	}
	enableUpdating(e) {}
	disconnectedCallback() {
		this._$EO?.forEach((e) => e.hostDisconnected?.());
	}
	attributeChangedCallback(e, t, n) {
		this._$AK(e, n);
	}
	_$ET(e, t) {
		let n = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, n);
		if (r !== void 0 && !0 === n.reflect) {
			let i = (n.converter?.toAttribute === void 0 ? b : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? b : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? x)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
			this.C(e, t, n);
		}
		!1 === this.isUpdatePending && (this._$ES = this._$EP());
	}
	C(e, t, { useDefault: n, reflect: r, wrapped: i }, a) {
		n && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), !0 !== i || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || n || (t = void 0), this._$AL.set(e, t)), !0 === r && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
	}
	async _$EP() {
		this.isUpdatePending = !0;
		try {
			await this._$ES;
		} catch (e) {
			Promise.reject(e);
		}
		let e = this.scheduleUpdate();
		return e != null && await e, !this.isUpdatePending;
	}
	scheduleUpdate() {
		return this.performUpdate();
	}
	performUpdate() {
		if (!this.isUpdatePending) return;
		if (!this.hasUpdated) {
			if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
				for (let [e, t] of this._$Ep) this[e] = t;
				this._$Ep = void 0;
			}
			let e = this.constructor.elementProperties;
			if (e.size > 0) for (let [t, n] of e) {
				let { wrapped: e } = n, r = this[t];
				!0 !== e || this._$AL.has(t) || r === void 0 || this.C(t, void 0, n, r);
			}
		}
		let e = !1, t = this._$AL;
		try {
			e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((e) => e.hostUpdate?.()), this.update(t)) : this._$EM();
		} catch (t) {
			throw e = !1, this._$EM(), t;
		}
		e && this._$AE(t);
	}
	willUpdate(e) {}
	_$AE(e) {
		this._$EO?.forEach((e) => e.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
	}
	_$EM() {
		this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
	}
	get updateComplete() {
		return this.getUpdateComplete();
	}
	getUpdateComplete() {
		return this._$ES;
	}
	shouldUpdate(e) {
		return !0;
	}
	update(e) {
		this._$Eq &&= this._$Eq.forEach((e) => this._$ET(e, this[e])), this._$EM();
	}
	updated(e) {}
	firstUpdated(e) {}
};
C.elementStyles = [], C.shadowRootOptions = { mode: "open" }, C[y("elementProperties")] = /* @__PURE__ */ new Map(), C[y("finalized")] = /* @__PURE__ */ new Map(), v?.({ ReactiveElement: C }), (h.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var w = globalThis, T = (e) => e, ee = w.trustedTypes, E = ee ? ee.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, te = "$lit$", D = `lit$${Math.random().toFixed(9).slice(2)}$`, ne = "?" + D, re = `<${ne}>`, ie = document, ae = () => ie.createComment(""), oe = (e) => e === null || typeof e != "object" && typeof e != "function", se = Array.isArray, ce = (e) => se(e) || typeof e?.[Symbol.iterator] == "function", le = "[ 	\n\f\r]", O = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ue = /-->/g, de = />/g, k = RegExp(`>|${le}(?:([^\\s"'>=/]+)(${le}*=${le}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), fe = /'/g, pe = /"/g, me = /^(?:script|style|textarea|title)$/i, he = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), A = he(1), j = he(2), ge = Symbol.for("lit-noChange"), M = Symbol.for("lit-nothing"), _e = /* @__PURE__ */ new WeakMap(), ve = ie.createTreeWalker(ie, 129);
function ye(e, t) {
	if (!se(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return E === void 0 ? t : E.createHTML(t);
}
var be = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = O;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === O ? c[1] === "!--" ? o = ue : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = k) : (me.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = k) : o = de : o === k ? c[0] === ">" ? (o = i ?? O, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? k : c[3] === "\"" ? pe : fe) : o === pe || o === fe ? o = k : o === ue || o === de ? o = O : (o = k, i = void 0);
		let d = o === k && e[t + 1].startsWith("/>") ? " " : "";
		a += o === O ? n + re : l >= 0 ? (r.push(s), n.slice(0, l) + te + n.slice(l) + D + d) : n + D + (l === -2 ? t : d);
	}
	return [ye(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, xe = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = be(t, n);
		if (this.el = e.createElement(l, r), ve.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = ve.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(te)) {
					let t = u[o++], n = i.getAttribute(e).split(D), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? Ee : r[1] === "?" ? De : r[1] === "@" ? Oe : Te
					}), i.removeAttribute(e);
				} else e.startsWith(D) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (me.test(i.tagName)) {
					let e = i.textContent.split(D), t = e.length - 1;
					if (t > 0) {
						i.textContent = ee ? ee.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], ae()), ve.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], ae());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === ne) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(D, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += D.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = ie.createElement("template");
		return n.innerHTML = e, n;
	}
};
function Se(e, t, n = e, r) {
	if (t === ge) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = oe(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = Se(e, i._$AS(e, t.values), i, r)), t;
}
var Ce = class {
	constructor(e, t) {
		this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
	}
	get parentNode() {
		return this._$AM.parentNode;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	u(e) {
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? ie).importNode(t, !0);
		ve.currentNode = r;
		let i = ve.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new we(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new ke(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = ve.nextNode(), a++);
		}
		return ve.currentNode = ie, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, we = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = M, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
	}
	get parentNode() {
		let e = this._$AA.parentNode, t = this._$AM;
		return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
	}
	get startNode() {
		return this._$AA;
	}
	get endNode() {
		return this._$AB;
	}
	_$AI(e, t = this) {
		e = Se(this, e, t), oe(e) ? e === M || e == null || e === "" ? (this._$AH !== M && this._$AR(), this._$AH = M) : e !== this._$AH && e !== ge && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? ce(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== M && oe(this._$AH) ? this._$AA.nextSibling.data = e : this.T(ie.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = xe.createElement(ye(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new Ce(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = _e.get(e.strings);
		return t === void 0 && _e.set(e.strings, t = new xe(e)), t;
	}
	k(t) {
		se(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(ae()), this.O(ae()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = T(e).nextSibling;
			T(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, Te = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = M, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = M;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = Se(this, e, t, 0), a = !oe(e) || e !== this._$AH && e !== ge, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = Se(this, r[n + o], t, o), s === ge && (s = this._$AH[o]), a ||= !oe(s) || s !== this._$AH[o], s === M ? e = M : e !== M && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === M ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, Ee = class extends Te {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === M ? void 0 : e;
	}
}, De = class extends Te {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== M);
	}
}, Oe = class extends Te {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = Se(this, e, t, 0) ?? M) === ge) return;
		let n = this._$AH, r = e === M && n !== M || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== M && (n === M || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, ke = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		Se(this, e);
	}
}, Ae = {
	M: te,
	P: D,
	A: ne,
	C: 1,
	L: be,
	R: Ce,
	D: ce,
	V: Se,
	I: we,
	H: Te,
	N: De,
	U: Oe,
	B: Ee,
	F: ke
}, je = w.litHtmlPolyfillSupport;
je?.(xe, we), (w.litHtmlVersions ??= []).push("3.3.3");
var Me = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new we(t.insertBefore(ae(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, Ne = globalThis, N = class extends C {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Me(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return ge;
	}
};
N._$litElement$ = !0, N.finalized = !0, Ne.litElementHydrateSupport?.({ LitElement: N });
var Pe = Ne.litElementPolyfillSupport;
Pe?.({ LitElement: N }), (Ne.litElementVersions ??= []).push("4.2.2");
// src/localize.ts
var Fe = {
	en: {
		panel: {
			title: "Smart Boiler",
			loading: "Loading…",
			not_running: "Smart Boiler is not running: check it under Settings → Devices & services.",
			error: "The page could not read Smart Boiler's data: {message}",
			reconnecting: "Reconnecting to Home Assistant…",
			stale: "Smart Boiler has been updated: this page is still the old version.",
			reload: "Reload",
			connection_lost: "the connection to Home Assistant dropped; try again",
			error_code: "error code {code}",
			unknown_error: "no details given",
			incomplete_answer: "the answer is incomplete: the page and the plugin may be of different versions; reload the page"
		},
		status: {
			monitoring: "Monitoring",
			monitoring_detail: "Control is not set up: the plugin watches the boiler and counts.",
			burner_on: "The burner is on.",
			burner_off: "The burner is off.",
			burner_not_seen: "The plugin does not see the burner.",
			heat_burning: "The burner is lit",
			heat_called: "Called for heat — the burner is not lit right now",
			heat_called_unknown: "Called for heat — the plugin does not see the burner",
			heat_off: "The boiler is not heating",
			heat_unknown: "The plugin does not see the burner",
			held: "VT calls — heating held off above {threshold} (outdoors {value})",
			held_threshold: "VT calls — heating held off above {threshold}",
			held_plain: "VT calls — heating held off by the outdoor cut-off",
			valves_held: "Heating waits: openings together {sum} %, {start} % needed to start",
			valves_held_start: "Heating waits: the openings together must reach {start} % to start",
			valves_held_plain: "Heating waits: too few valves are open",
			valves_locked: "Heating is locked: a valve cannot be read",
			valves_locked_unread: "Heating is locked: the plugin cannot tell whether a valve is open",
			valves_locked_named: "Heating is locked: a valve cannot be read ({valves})",
			valves_opening: "Heating starts once the valve is open",
			least_pause: "Heating waits: the least pause after heating is not over yet",
			only_held_valves: "Only valves held open for the pump would call",
			small_rooms_wait: "Heating waits: a room too small to heat alone waits for other rooms",
			stands_zone_boiler_demand: "Rooms call, Zone Boiler Demand does not ask for heat yet",
			names_more: "{names} and {count} more",
			control_heating: "Calls the boiler for heat",
			control_fallback: "Calls the boiler for heat — fallback setpoint"
		},
		control: {
			label: "Control",
			on: "On",
			off: "Off",
			settings: "Change in settings",
			hint_settings: "Switched in the plugin's settings: Control mode, Control on.",
			admin_only: "Only an administrator changes this, in the plugin's settings.",
			unavailable: "Not available now.",
			cancel: "Cancel",
			replay: "replay · {time}",
			replay_hint: "A past moment: nothing can be changed."
		},
		tiles: {
			water: "Water — setpoint",
			water_confirmed: "confirmed by the boiler",
			water_waiting: "waiting for the boiler to confirm",
			water_none: "nothing asked now",
			water_second: "for {name}, which the boiler mixes",
			flow: "Flow",
			flow_detail: "water leaving the boiler",
			return: "Return",
			return_detail: "water coming back",
			return_condensing: "below {value} — the boiler condenses",
			outdoor: "Outdoor",
			outdoor_sensor: "the boiler's sensor",
			outdoor_weather: "from the weather",
			flame: "Flame",
			flame_on: "On",
			flame_off: "Off",
			flame_hot_water: "hot water",
			flame_modulation: "modulation {value} %",
			rooms: "Rooms",
			rooms_detail: "calling for heat",
			rooms_named: "calling for heat: {names}",
			rooms_reload: "Versatile Thermostat has handed no room over yet: reload it once",
			rooms_link: "Rooms in Versatile Thermostat",
			mixing: "{name} — mixed water",
			mixing_detail: "setpoint {setpoint} · {state}",
			mixing_setpoint: "setpoint {setpoint}"
		},
		hot_water: {
			title: "Hot water",
			now: "Hot water now",
			now_tank: "in the tank",
			now_combi: "at the boiler's outlet",
			heating: "heating hot water",
			idle: "not heating hot water",
			setpoint: "Setpoint",
			confirmed: "as the boiler confirms it",
			from_entity: "as your entity shows it",
			waiting: "waiting for the boiler",
			not_confirmed: "not confirmed by the boiler",
			band: "Boiler's band",
			band_value: "{low} to {high}",
			band_detail: "starts below {low}, stops at the setpoint",
			seen: "Starts below the setpoint",
			seen_value: "about {value}",
			seen_detail: "seen at the last {count} charges, roughly (a reading may be a minute old)",
			seen_none: "seen from {count} charges on",
			disabled: "Hot water is switched off at the boiler or the gateway.",
			not_taken: "Your hot-water on/off says “{state}”, but the boiler does not show it.",
			last_tank: "Last charge",
			last_combi: "Last hot-water run",
			temperatures: "{from} → {to}",
			ongoing_tank_label: "Charging now",
			ongoing_combi_label: "Heating hot water now",
			ongoing_tank: "since {time}, starting at {from}",
			ongoing_combi: "since {time}",
			today: "Today",
			today_tank: "charges: {count}",
			today_combi: "runs: {count}",
			today_rooms: "the rooms got no heat meanwhile",
			none: "none yet",
			change: "Change the setpoint",
			change_hint: "through your entity {name}, from {min} to {max}",
			set: "Set",
			setpoint_why: {
				no_entity: "No entity to change the setpoint is picked in the settings (Hot water), so it is changed at the boiler or in its own integration.",
				unavailable: "Your setpoint entity {name} is unavailable, so the setpoint cannot be changed here now.",
				no_range: "Your setpoint entity {name} gives no range to set it in, so the setpoint cannot be changed here."
			},
			admin_only: "Only an administrator can change it.",
			enable: "Hot water on/off",
			on: "On",
			off: "Off",
			heat_now: "Heat hot water now",
			request_hint: "Asks your own automation to heat the water. The request goes off once the boiler starts heating hot water, or after {minutes} minutes. The plugin writes nothing to the boiler.",
			request_refusal: {
				no_hot_water: "Your boiler type heats no hot water.",
				already_on: "A request is on already.",
				charging: "The boiler is heating hot water already.",
				other: "The plugin refused it ({code})."
			},
			request_state: {
				asked: "Heat now asked at {asked}: waiting for the boiler to start heating hot water, at most {minutes} minutes.",
				charging: "Heat now asked at {asked}: heating hot water since {charge}.",
				charge_started: "Heat now asked at {asked}: the boiler started heating hot water at {charge}.",
				no_charge: "Heat now asked at {asked}: the boiler did not start heating hot water within {minutes} minutes. Check your automation on the request.",
				unknown: "Heat now asked at {asked}: no hot-water signal, so whether the boiler started within {minutes} minutes is not known.",
				cut_by_stop: "Heat now asked at {asked}: cut short as Home Assistant or the plugin stopped."
			},
			failed: "Home Assistant refused it: {message}",
			minutes: "{minutes} min",
			hours: "{hours} h {minutes} min"
		},
		schematic: {
			title: "Installation",
			boiler: "Boiler",
			burning_heating: "burning · heating",
			burning_no_call: "burning · no room calls",
			burning_hot_water: "burning · hot water",
			burning_unknown: "burning · heating or hot water not reported",
			hot_water_unlit: "hot water · the burner is not lit",
			called: "called · the burner is not lit",
			called_burner_unknown: "called · the plugin does not see the burner",
			held_cutoff: "VT calls · held off, warm outdoors",
			held_valves: "heating waits · too few valves open",
			held_locked: "heating locked · a valve cannot be read",
			held_opening: "heating starts once the valve is open",
			held_pause: "heating waits · the least pause after heating",
			held_only: "only valves held open for the pump would call",
			held_small: "heating waits · a small room waits for others",
			held_open: "held open for the pump",
			burner_unknown: "the plugin does not see the burner",
			idle: "idle",
			idle_pump: "idle · the pump runs",
			tank: "Tank",
			circuit_number: "Circuit {number}",
			hot_water: "hot water",
			cold_water: "cold",
			tank_hot_water: "Hot water",
			tank_cold_water: "Cold water",
			direct: "straight from the boiler",
			fixed_valve: "thermostatic valve {value}",
			other: "other automation",
			other_need: "other automation · needs {value}",
			boiler_mixed: "mixed by the boiler",
			plugin_valve: "mixing valve run by the plugin",
			plugin_valve_target: "mixing valve · setpoint {value}",
			plugin_valve_curve: "mixing valve · its own curve",
			emitter_radiator: "radiators",
			emitter_floor: "underfloor",
			takes_heat: "takes heat",
			no_heat: "takes no heat",
			circulates_not_heated: "circulates, not heated now",
			circulates_no_room: "circulates, no room the plugin sees takes heat",
			no_room_takes_heat: "no room the plugin sees takes heat",
			rooms_unknown: "the plugin does not see this circuit's rooms now",
			heat_unknown: "the plugin does not see whether this circuit takes heat",
			legend_hot: "hot water",
			legend_mixed: "mixed",
			legend_return: "return",
			legend_idle: "not heated",
			legend_heat_unknown: "heat not seen by the plugin",
			legend_moving: "white dashes — the water flows · green — a pump or valve at work",
			legend_no_pump: "No pump signal: water moves only while the burner burns, to circuits with an open room or to hot water, if the page knows which. Pick one in Settings → Heating and circuits → Pump running (Advanced settings).",
			legend_no_pump_relay: "No pump signal: water moves only while the burner burns, to circuits with an open room or to hot water, if the page knows which. For a relay, Advanced settings offer Pump running once you read the boiler through another integration.",
			legend_pump_unknown: "The pump signal is not known now: no water is drawn moving.",
			aria: "Installation: {status}. Circuits taking heat: {circuits}.",
			nobody: "none",
			mixing_warning: "{name}: {text}",
			circuit_supply: "flow {value}",
			circuit_return: "return {value}"
		},
		mixing: {
			state_off: "control does not drive it",
			state_recognition: "settling in: nothing new sent yet",
			state_idle: "closed: no room of this circuit calls",
			state_safety: "valve closed for safety",
			state_regulating: "regulating",
			state_held: "held: the boiler does not heat now",
			state_full_open: "fully open, still below its setpoint",
			state_no_value: "the controller takes no value up to the circuit's highest temperature",
			safety_too_hot: "valve closed for safety: the mixed water is too hot",
			safety_sensor_lost: "valve closed for safety: the mixed water's sensor is lost",
			not_closing: "the valve does not close: the boiler's water is held at this circuit's highest temperature",
			drive_failed: "the last command to the valve did not go through",
			mixed: "mixed {value}",
			command_target: "setpoint sent {value}",
			command_position: "valve open {value}",
			short_off: "not driven",
			short_recognition: "settling in",
			short_idle: "closed",
			short_safety: "closed for safety",
			short_regulating: "regulating",
			short_held: "held",
			short_full_open: "fully open",
			short_no_value: "no value",
			own_curve: "its own curve: slope {slope} · shift {shift}",
			own_curve_max: "its own curve: slope {slope} · shift {shift} · up to {max}",
			own_fixed: "fixed water {value}",
			own_fixed_max: "fixed water {value} · up to {max}",
			main_curve: "the main curve: slope {slope} · shift {shift}",
			kind: "mixing valve",
			mixed_label: "Mixed water",
			setpoint_label: "Setpoint",
			supply_label: "Flow",
			return_label: "Return"
		},
		second_circuit: {
			target: "mixed by the boiler · setpoint {value}",
			read_back: "its device reports {value}",
			phase_not_held: "control does not set it",
			phase_waiting: "waiting until its device takes the setpoint",
			phase_heating: "on",
			phase_idle: "off: no heat for this circuit now",
			phase_out_of_reach: "its device is out of reach",
			phase_giving_back: "being given back",
			phase_given_back: "given back",
			lost: "given back: the plugin no longer sets this circuit's water; see its alarm"
		},
		water_source: {
			title: "Whose water the boiler gives",
			main: "main curve",
			floor: "{name}: underfloor",
			calling: "Boiler water set by: {groups}. Calling now on this water: {rooms}.",
			calling_itself: "Boiler water set by: {groups}. The circuit asks for heat itself.",
			held: "Boiler water set by: {groups}. No room calls there now; the water is held after the last call from: {rooms}.",
			held_no_rooms: "Boiler water set by: {groups}. No room calls there now; the water is held a while longer.",
			nobody: "No call sets the boiler's water now; it waits.",
			second_alone: "The boiler heats only the circuit it mixes itself: {name}, setpoint {value}. The other circuits get no heat now.",
			second_alone_no_value: "The boiler heats only the circuit it mixes itself: {name}. The other circuits get no heat now.",
			second_alone_waiting: "Only the circuit the boiler mixes itself is to heat: {name}. Its device has not taken the setpoint yet.",
			unknown_rooms: "VT gives no data for: {rooms}.",
			in_use: "{name} · in use now",
			floor_setting: "its underfloor rooms — {setting}",
			set_calling: "the boiler's water is now set for it",
			set_calling_floor: "the boiler's water is now set for its underfloor rooms",
			set_held: "the boiler's water is still held for it, after the last call",
			set_held_floor: "the boiler's water is still held for its underfloor rooms, after the last call",
			brief_calling: "water set for it",
			brief_calling_floor: "water set for its floor",
			brief_held: "water held for it",
			brief_held_floor: "water held for its floor"
		},
		boiler_setpoint: {
			title: "What the boiler's water temperature shows",
			raised: "The boiler shows warmer water than asked: control asks once for {value} to see whether it follows. This takes a few minutes.",
			raised_plain: "The boiler shows warmer water than asked: control asks once for warmer water still to see whether it follows. This takes a few minutes.",
			returning: "The boiler took the warmer water asked for once: control asks for its own water temperature again and watches what the boiler holds.",
			lowest: "The boiler does not go below its own lowest water, {value}; control asks for cooler water and goes on."
		},
		sent_setpoint: {
			off: "Heating is off now: the boiler is not called to heat.",
			ramp: "The setpoint moves to {target} step by step, at most {rate} a minute.",
			ramp_plain: "The setpoint moves to {target} step by step."
		},
		curve: {
			title: "Heating curve",
			preview: "Preview changes",
			preview_close: "Close the preview",
			where: "Where we are",
			where_detail: "outdoors, as the curve reads it → water",
			where_none: "No water decided yet.",
			where_off: "Control off: {text}.",
			where_not_setting: "Control does not set the water now: {text}.",
			where_curve: "the curve gives {water} at {outdoor}",
			where_boiler: "the boiler sets {water} itself",
			where_mixing: "{name}: {water}",
			no_curve: "Control does not set the water here, so there is no curve.",
			legend_now: "where we are",
			legend_boiler: "the boiler's water now",
			legend_days: "the last 7 days",
			legend_days_boiler: "the boiler's water, last 7 days",
			legend_saved: "saved",
			legend_draft: "draft",
			legend_mixing: "{name}: its own water",
			legend_mixing_fixed: "{name}: fixed {value}",
			axis: "Outdoor temperature ({unit}), warmer to the right — up: water ({unit})",
			highest: "highest {value}",
			lowest: "lowest {value}",
			lowest_none: "lowest —: enter the value from your boiler's manual",
			lowest_missing: "Lowest water: enter the value from your boiler's manual.",
			design_point: "Water at the hardest frost",
			limits: "Lowest / highest water",
			mixing_fixed: "fixed {value}",
			mixing_curve: "slope {slope} · shift {shift}",
			mixing_max: "up to {value}",
			preview_hint: "Changes are drawn before you save: dashed, the saved curve; solid, the new one.",
			handle: "Water at the hardest frost: {outdoor} outdoors, {water} water. The up and down arrow keys change the slope.",
			preview_effect: "At {outdoor} outdoors: water {saved} → {draft}.",
			preview_note: "Nothing changes in the boiler until you save.",
			reset: "Back to the saved values",
			loading_error: "The curve could not be read: {message}",
			problem: {
				invalid_curve: "These values make no curve.",
				out_of_range: "a value is outside what the settings accept.",
				needs_settings: "the settings need you for this save — open them to finish.",
				other: "the settings refused it ({key})."
			},
			save: "Save",
			save_title: "Save these changes?",
			save_body: "The plugin's settings check them and save them, then the plugin reloads once.",
			save_point: "Water at the hardest frost",
			saving: "Saving…",
			saved: "Saved: the plugin reloads its settings.",
			refused: "Not saved: {reason}",
			open_settings: "Open the plugin's settings",
			admin_only: "Only an administrator can save these values.",
			pace: "How fast control moves",
			param: {
				slope: "Slope",
				shift: "Shift",
				ramp_k_per_min: "Setpoint ramp",
				decision_interval_min: "Decision interval"
			},
			help: {
				slope: "How much warmer the water gets for each degree colder outside. Too steep wastes gas; too flat leaves rooms cold in frost.",
				shift: "Moves the whole curve up or down by the same amount at every outdoor temperature. Too high wastes gas; too low leaves rooms cold.",
				ramp_k_per_min: "How fast the setpoint follows the curve, up and down, in {unit} per minute. When a circuit that needs warmer water starts to call, the setpoint goes almost there at once. Too fast makes the burner's power jump; too slow warms the rooms late.",
				decision_interval_min: "How often the plugin sets the water temperature again, in minutes. Too short moves the water often; too long follows the weather late."
			},
			which: "Curve to change",
			which_main: "Main",
			help_mixing: {
				slope: "How much warmer this circuit's water gets for each degree colder outside. Raise it slowly if its rooms are cold in frost; too steep makes a floor too warm in frost, though its highest water still caps it.",
				shift: "Moves this circuit's whole curve up or down by the same amount at every outdoor temperature. Raise it if its rooms are cold in mild weather too."
			},
			legend_mixing_draft: "{name}: draft",
			param_mixing: "{name}: {param}",
			preview_effect_mixing: "{name} at {outdoor} outdoors: water {saved} → {draft}."
		},
		timeline: {
			hint: "Scroll or play it back: the tiles, the schematic, the curve and the modulation show that moment. Tap a name to hide its line.",
			hint_alone: "Scroll or play it back: the charts, the boiler's states and the legends show that moment. Tap a name to hide its line.",
			play: "Play back",
			pause: "Stop",
			now: "Now",
			slider: "Moment shown",
			legend_setpoint: "setpoint",
			legend_flow: "flow",
			legend_return: "return",
			legend_dhw: "hot water",
			legend_dhw_setpoint: "hot-water setpoint",
			legend_dhw_charge: "heating hot water",
			chart_water: "Boiler water",
			chart_hot_water: "Hot water",
			chart_work: "What the boiler does",
			axis_now: "now",
			lane_demand: "VT asks for heat",
			lane_flame: "flame",
			lane_ch: "heating",
			lane_dhw: "hot water",
			lane_on: "on",
			lane_off: "off",
			loading: "Loading the history…",
			no_history: "No history: the recorder keeps none for these entities.",
			error: "The history could not be read: {message}",
			legend_mixed: "mixed water",
			legend_safety: "valve closed for safety",
			lane_mixing: "{name}: valve",
			chart_circuit: "{name}: its water"
		},
		tabs: {
			overview: "Overview",
			burner: "Burner",
			label: "Views of the page",
			use: "Use",
			analyses: "Analyses",
			journal: "Journal",
			status: "Status and alarms"
		},
		burner: {
			starts_per_hour: "Starts per hour",
			starts_per_hour_detail: "heating, the last 24 h",
			median_burn: "Typical burn",
			median_burn_detail: "the median heating burn",
			short_burn_share: "Short burns",
			short_burn_share_detail: "heating burns under {value} min",
			under_3_min: "under 3 min: {value} %",
			too_few_burns: "too few full burns to judge: {count} (at least {least})",
			counted: "The tiles count heating burns only; typical and short burns only complete ones, as a burn cut by the time shown, or by a gap in the boiler's record such as a restart of Home Assistant, has no true length. Heating starts: {starts} · complete heating burns: {complete} · burns on the timeline, of every kind: {shown}, of them begun before the time shown: {before}.",
			counted_days: "The tiles count heating burns only; typical and short burns only complete ones. Heating starts: {starts} · complete heating burns: {complete}.",
			burner_hours: "Burner hours",
			burner_hours_detail: "heating, the last 24 h",
			heating_shown: "heating, over the time shown",
			condensing_share: "Condensing",
			condensing_share_detail: "heating burn time with the return below {return}",
			timeline: "Burns",
			heat: "heating",
			dhw: "hot water",
			unknown: "unknown kind",
			burn: "{from}–{to} · {minutes} min · {kind}",
			summary: "{range}: burns {count} — heating {heat}, hot water {dhw}, of unknown kind {unknown}.",
			lengths: "How long the heating burns lasted",
			lengths_hint: "The complete burns of the time shown by length; short ones waste gas and wear the burner.",
			cut_left_out: "Heating burns left out, as their length is not known: {parts}.",
			cut_by_window: "cut by the time shown: {count}",
			cut_by_gap: "cut by a gap in the boiler's record, as when Home Assistant restarts: {count}",
			short: "{count} short (under {value} min)",
			minutes: "minutes",
			count: "{label} min: {count}",
			as_of: "As the monitor's analysis of {time} sees them.",
			worked_out: "Worked out at {time} by the monitor's own rules.",
			none: "No burns in the time shown.",
			no_analysis: "The monitor has not analysed the burns yet.",
			loading: "Reading the burns…",
			error: "The burns could not be read: {message}",
			by_day: "Day by day",
			by_day_hint: "Heating, from the plugin's daily summaries; today up to now, fainter. Pick a day to see its burns.",
			day_starts: "Starts",
			day_short: "Short burns (under {value} min)",
			day_mean: "Mean burn (min)",
			day_button: "{day}: starts {starts}, short burns {short}, mean burn {mean} min. Show its burns.",
			day_none: "{day}: no summary kept. Show its burns.",
			day_missing: "A day without bars has no summary: the plugin kept none of it, for example because it was not running."
		},
		range: {
			label: "Time range",
			last_24h: "Last 24 h",
			today: "Today",
			yesterday: "Yesterday",
			days_7: "7 days",
			days_14: "14 days",
			own: "Choose days",
			from: "From",
			to: "To",
			show: "Show",
			own_hint: "Day by day, up to {days} days back.",
			live: "Updates as it goes",
			heading: {
				last_24h: "The last 24 h",
				today: "Today",
				yesterday: "Yesterday",
				days_7: "The last 7 days",
				days_14: "The last 14 days",
				days: "{from} – {to}"
			},
			refused: {
				window_reversed: "The range ends before it starts.",
				window_too_long: "The range is longer than the {days} days the plugin keeps.",
				window_outside: "The range lies outside the last {days} days the plugin keeps."
			}
		},
		use: {
			gas_per_degree_day: "Gas per degree-day",
			gas_per_degree_day_detail: "the last 7 days — measured with a gas meter, else estimated",
			degree_days: "Degree-days",
			degree_days_detail: "the last 7 days: how many degrees colder than the heating threshold it was outside, day by day, added up",
			degree_days_detail_threshold: "the last 7 days: how many degrees colder than the heating threshold (now {threshold}) it was outside, day by day, added up",
			weeks: "Gas per degree-day — 12 weeks",
			weeks_hint: "Gas for each degree of cold, week by week; lower is better.",
			week: "Week of {date}: {value}",
			week_none: "Week of {date}: {why}",
			week_band: "Week of {date}: {value} (likely {low}–{high})",
			why: {
				no_week: "not known yet — the daily summaries are filled day by day",
				days: "not known yet — it needs 7 whole days of data",
				gas: "not known — no gas reading or estimate on at least one day",
				degree_days: "not known — the outdoor temperature is missing on at least one day",
				mild: "not known — the days were too mild to compare",
				other: "not known now — the monitor has no value for the last 7 days"
			},
			weeks_none: "No week yet: the daily summaries are filled day by day.",
			change: "Use against yesterday",
			change_hint: "Where the difference came from.",
			total: "{sign}{value} {unit} ({percent})",
			less: "less",
			more: "more",
			weather: "Weather",
			dhw: "Hot water",
			settings: "Room targets",
			other: "The rest",
			normal: "within normal day-to-day variation",
			not_judged: "not judged",
			no_report: "No report yet: it needs two days of data.",
			error: "The use could not be read: {message}"
		},
		checks: /* @__PURE__ */ JSON.parse("{\"diagnosis_title\":\"Boiler diagnosis\",\"history\":\"History\",\"not_known\":\"Not known\",\"since\":\"Monitoring since {date}\",\"since_read_back\":\"Monitoring since {date}; the days kept from before it ({count}) were read back from Home Assistant's history.\",\"under_control\":\"days under control: {count}\",\"diagnosis_hint\":\"The boiler's own figures, with or without control: what each means, and whether it is fine or worth a look. Only heating burns count.\",\"split_guessed\":\"No hot-water signal is linked, so which burns heated hot water is a guess.\",\"provisional\":\"Provisional: firm from 21 days with heating and 60 % of the heating season seen\",\"provisional_days_without_bands\":\"Provisional: some of its days were read back from Home Assistant's history without their heating hours by outdoor temperature, so how much of the heating season it has seen is not known yet.\",\"provisional_season_not_seen\":\"Provisional: less than 60 % of the heating season seen so far.\",\"provisional_too_few_days\":\"Provisional: fewer than 21 days with heating so far.\",\"heating_days\":\"days with heating: {count}\",\"season_unseen\":\"not seen yet: {value} of the heating season ({reference})\",\"reference_average_climate\":\"the average European season\",\"reference_own_year\":\"this house's own year\",\"under_3_min\":\"under 3 min: {value}\",\"under_10_min\":\"burns under 10 min: {value}\",\"mean_return\":\"mean return {value}\",\"mean_return_days\":\"mean return {value} (days: {days})\",\"span_window\":\" (days: {days})\",\"method_season\":\"Weighted to a whole heating season by the outdoor temperature.\",\"method_plain\":\"Not weighted to a season: some of these days were read back from Home Assistant's history, without their heating hours by outdoor temperature.\",\"last_24h\":\"in the last 24 h: {value} an hour\",\"sizing\":\"The boiler against the house\",\"sizing_min\":\"smallest output {value} kW\",\"sizing_max\":\"largest output {value} kW\",\"sizing_load\":\"the house needs about {value} kW at {outdoor} (its design load)\",\"sizing_fits\":\"The smallest output is {ratio} of what the house needs at {outdoor}: well matched (too large from {large}).\",\"sizing_too_large\":\"The smallest output is {ratio} of what the house needs at {outdoor}: too large for mild days (from {large}).\",\"breaks_title\":\"Breaks by outdoor temperature\",\"breaks_hint\":\"Each time the flame went out in the last days ({days}), by what ended the burn, at the outdoor temperature then. Burning: the hours the flame was on in that weather. Out: the flame went out while heat was still asked for.\",\"breaks_band\":\"Outdoor\",\"breaks_burning\":\"Burning\",\"breaks_rest\":\"Rests\",\"breaks_cycling_rooms_short\":\"Out, rooms short\",\"breaks_cycling_at_setpoint\":\"Out, rooms at setpoint\",\"breaks_short_gap\":\"Short call gaps\",\"breaks_hot_water\":\"Hot water\",\"breaks_hours\":\"{value} h\",\"breaks_range\":\"{low} to {high}\",\"breaks_no_outdoor\":\"not known\",\"breaks_crossover\":\"◆ holds {crossover}: above it the house needs less than the boiler's smallest flame.\",\"breaks_not_told\":\"Not told: {count}\",\"breaks_restart\":\"across a restart of Home Assistant: {count}\",\"breaks_interface_restart\":\"across a restart of the boiler's interface: {count}\",\"kind_problem\":\"worth a look\",\"kind_info\":\"information\",\"kind_missing\":\"not checked\",\"kind_data\":\"data still needed\",\"kind_fine\":\"fine\",\"why_monitored_days\":\"{value} of the {limit} days needed so far.\",\"why_heating_burns\":\"{value} of the {limit} heating burns needed so far.\",\"why_no_burner_signal\":\"Without the burner's on and off signal no burn can be counted. Link it in the settings.\",\"why_checks_made\":\"Only {value} of the checks below could be made; {limit} are needed to call the boiler fine.\",\"why_frequent_starts\":\"{value} starts an hour of heating{span}: frequent above {limit}. Each start costs a little fuel and wears the boiler.\",\"why_some_starts\":\"{value} starts an hour of heating{span}: few up to {limit}, frequent above {upper}.\",\"why_few_starts\":\"{value} starts an hour of heating{span}: few up to {limit}.\",\"why_start_loss_high\":\"About {value} of the fuel goes on starting and stopping{span}: much from {limit}. Short burns are judged by this loss.\",\"why_start_loss_low\":\"About {value} of the fuel goes on starting and stopping{span}: little below {limit}. Short burns are judged by this loss.\",\"why_low_condensing\":\"The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: little below {limit}. Cooler water saves fuel.\",\"why_some_condensing\":\"The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: good from {upper} for this fuel.\",\"why_good_condensing\":\"The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: good from {limit} for this fuel.\",\"why_condensing_unknown\":\"No return water temperature is linked, or too little of it so far.\",\"why_load_rounds\":\"Above about {crossover} the house needs less than the boiler's smallest flame ({power}), so the boiler heats in rounds: {value} of the heating time over the days kept ({season}).\",\"why_load_often_below_min_power\":\"In the last days the boiler went out under a call mostly above that temperature. Fine while the rounds are long: here about {burn} each on average over the last days ({window}).\",\"why_load_below_min_fast_cycles\":\"In the last days the boiler went out under a call mostly above that temperature, and the rounds are short: about {burn} each on average over the last days ({window}), with frequent starts or much fuel lost to starts.\",\"why_load_below_min_room_control\":\"But in the last days most breaks came from the rooms' control: the rooms were warm, or the call paused within a control period. Not mild days.\",\"why_load_below_min_warm_water\":\"But in the last days the boiler mostly went out on its own while heat was asked, the rooms at their setpoint, at or below that temperature, where it could match the house: the water is warmer than the rooms take. The heating curve may be set too high.\",\"why_load_below_min_cold_water\":\"But in the last days the boiler mostly went out on its own while heat was asked and a room was still short: the water is too cold for the boiler to run without breaks. At this water temperature the radiators cannot take the boiler's smallest flame. See the sensor Minimum flow temperature for mild weather.\",\"why_load_below_min_warm_water_main_curve\":\"But in the last days the boiler mostly went out on its own on the main curve's water, while heat was asked and its rooms were at their setpoint, at or below that temperature, where it could match the house: that water is warmer than its rooms take. The main curve may be set too high.\",\"why_load_below_min_cold_water_main_curve\":\"But in the last days the boiler mostly went out on its own on the main curve's water, while heat was asked and one of its rooms was still short: that water is too cold for the boiler to run without breaks. At this water temperature the radiators cannot take the boiler's smallest flame. See the sensor Minimum flow temperature for mild weather.\",\"why_load_below_min_cause_unknown\":\"What ended the burns of the last days is not known: the call for heat was not kept, or no cause leads.\",\"why_load_below_min_large_boiler\":\"Its smallest output is {ratio} of what the house needs at {outdoor}: too large for mild days (from {large}).\",\"why_load_sometimes_below_min_power\":\"Sometimes: rarely below {limit}, often from {upper}.\",\"why_load_rarely_below_min_power\":\"Rarely: below {limit}.\",\"why_load_unknown\":\"Needs the boiler's smallest output, the outdoor temperature, and the house's heat loss and heating threshold, both measured.\",\"load_waits\":\"Waiting for the house to be measured: {progress}.\",\"load_waits_accuracy\":\"Waiting for the house to be measured: not certain enough yet (heating days: {days}). More days help, colder and milder ones.\",\"load_waits_reset\":\"Days from before the reset on {date} do not count.\",\"alarms\":\"Alarms\",\"alarms_count\":\"{active} active of {all}\",\"no_alarm\":\"No alarm or warning is active.\",\"clear\":\"{count} clear\",\"not_applicable\":\"{count} not applicable\",\"alarms_hint\":\"Pick one for its history. The monitor's alarms only inform: they never change control.\",\"outdoor_silent_sensors\":\"Silent: {names}\",\"outdoor_silent_rooms\":\"Rooms whose heat VT has cut: {names}\",\"outdoor_silent_no_rooms\":\"VT has cut no room's heat so far\",\"shortfall_recent_readings\":\"still readings in the last {hours} h: {samples}, needed: {needed}\",\"shortfall_baseline_readings\":\"still readings from 4 to 8 days ago: {samples}, needed: {needed}\",\"shortfall_recent_pauses\":\"burner pauses while asked, last {hours} h: {samples}, needed: {needed}\",\"shortfall_baseline_pauses\":\"burner pauses while asked, 4 to 8 days ago: {samples}, needed: {needed}\",\"shortfall_recent_samples\":\"samples in the last {hours} h: {samples}, needed: {needed}\",\"shortfall_baseline_samples\":\"samples from 4 to 8 days ago: {samples}, needed: {needed}\",\"severity_alarm\":\"Alarm\",\"severity_warning\":\"Warning\",\"severity_unknown\":\"Not known\",\"severity_not_applicable\":\"Does not apply\",\"severity_clear\":\"Clear\",\"signals\":\"Signals\",\"link_on\":\"Boiler link fine\",\"link_off\":\"Boiler link lost\",\"signal_ok\":\"Fine\",\"signal_stale\":\"Not reported for long\",\"signal_unavailable\":\"Unavailable\",\"signal_not_mapped\":\"Not mapped\",\"no_signal\":\"No signal is mapped.\",\"not_mapped\":\"Not mapped: {names}\",\"building\":\"Building\",\"building_hint\":\"Values of the house that the plugin measures itself. There is nothing to enter here.\",\"entered\":\"entered {value}\",\"measured\":\"measured {value}, confidence {confidence} %\",\"measured_range\":\"measured {value} (likely {from}–{to}), confidence {confidence} %\",\"not_measured\":\"not measured yet\",\"mismatch\":\"Entered and measured disagree\",\"admin_only\":\"Only an administrator can reset a measured value or undo a reset.\",\"reset\":\"Reset\",\"cancel\":\"Cancel\",\"reset_failed\":\"The value could not be reset: {message}\",\"restore\":\"Undo the reset\",\"restore_failed\":\"The reset could not be undone: {message}\",\"reset_on\":\"Reset on {date}\",\"reset_confirm_loss\":\"The measured heat loss is set aside, and only days from now on are used. A first, rough value comes back after 3 heating days at the earliest; one the plugin uses after 3 weeks of heating at the earliest, often later. Until then the diagnosis cannot check the mild days. Nothing changes in control or in the settings. You can undo this for a year.\",\"reset_confirm_threshold\":\"The measured heating threshold is set aside, and only days from now on are used. A first, rough estimate comes back after 3 heating days at the earliest; one the plugin uses after 3 weeks of heating at the earliest, often later. Until then the default threshold is used, also for the degree-days. Nothing changes in control or in the settings. You can undo this for a year.\",\"restore_confirm\":\"The heating days from before the reset will be used again: {before}, and {since} since {date}. Do not undo it if the house has changed since: insulation, windows, an extension.\",\"restore_confirm_plain\":\"The heating days from before the reset will be used again, with those since. Do not undo it if the house has changed since: insulation, windows, an extension.\",\"early_range_accuracy\":\"likely {from}–{to} (±{accuracy} %)\",\"early_range\":\"likely {from}–{to}\",\"early_accuracy\":\"±{accuracy} %\",\"early_shown_only\":\"shown only, nothing uses it yet\",\"early_threshold\":\"so far the days point to about {value}, ±{accuracy}\",\"early_threshold_plain\":\"so far the days point to about {value}\",\"early_threshold_usual\":\"This rests mostly on what is usual for houses: few days yet.\",\"progress_days\":\"{days} of {needed} heating days\",\"progress_spread\":\"outdoors {spread} of {needed} {unit} apart\",\"progress_first_value\":\"{days} of {first} heating days for a first value; the plugin uses it from {needed} days\",\"progress_first_value_plain\":\"{days} of {first} heating days for a first value\",\"progress_first_threshold\":\"{days} of {first} heating days before the days can point to a threshold\",\"progress_too_mild\":\"{days} heating days so far; the weather was too mild or too even for a first value\",\"progress_waits_spread\":\"Colder or milder days are needed.\",\"progress_waits_accuracy\":\"The measurement is not certain enough yet: more days help, colder and milder ones.\",\"cutoff_title\":\"Outdoor cut-off\",\"cutoff_holding\":\"Holding central heating off: it is warmer outdoors than the threshold.\",\"cutoff_would_hold\":\"Would hold central heating off, but control does not run the boiler now.\",\"cutoff_below\":\"Not holding: not warm enough outdoors.\",\"cutoff_no_live_reading\":\"Not holding: no live outdoor reading, so heating follows VT.\",\"cutoff_invalid\":\"Not holding: the stored threshold or band cannot be used. Set them again in the settings.\",\"cutoff_threshold\":\"threshold {value}\",\"cutoff_band\":\"band {value}\",\"cutoff_outdoors\":\"outdoors {value}\",\"cutoff_source\":\"from: {source}\",\"cutoff_since\":\"since {time}\",\"cutoff_hint\":\"While VT calls and it is warmer outdoors than the threshold, control holds central heating off. It lets go once it is cooler by more than the band. Set in the settings, Control mode.\",\"valves_title\":\"Open valves\",\"valves_holding\":\"Heating waits: too few valves are open.\",\"valves_held\":\"Too few valves are open: heating would wait if it were called now.\",\"valves_small\":\"Heating waits: a room too small to heat alone waits for other rooms.\",\"valves_small_held\":\"Too little is open beside rooms too small to heat alone: heating would wait if it were called now.\",\"valves_locked\":\"Heating is locked: a valve cannot be read, and it counts as shut.\",\"valves_locked_unread\":\"Heating is locked: the plugin cannot tell whether a valve is open.\",\"valves_cutoff\":\"Heating is held off by the outdoor cut-off now, not by the valves.\",\"valves_pause\":\"Heating is held by the least pause after heating now, not by the valves.\",\"valves_only_held\":\"Only valves held open for the pump would call now: heating waits until a room calls.\",\"valves_open\":\"Not holding heating back now.\",\"valves_unknown\":\"Not known now.\",\"valves_sum\":\"openings together {value} %\",\"valves_start\":\"starts from {value} %\",\"valves_stop\":\"stops below {value} %\",\"valves_not_read\":\"valves that cannot be read: {count}\",\"valves_would_start\":\"would start now if VT called\",\"valves_would_not_start\":\"would not start now if VT called\",\"valves_lifted\":\"{sum} % open. The limits do not hold now: near freezing ({rooms}).\",\"valves_lifted_plain\":\"The limits do not hold now: near freezing ({rooms}).\",\"valves_hint\":\"Heating starts only once the openings of all valves together reach the start sum, and goes on until they stay below the stop sum for the wait set. A valve that cannot be read counts as shut. Near freezing, a room that asks for heat can lift these limits. Set in the settings, Control mode and Rooms and limits.\",\"valves_lock_rooms\":\"Rooms it is about: {names}\",\"valves_lock_valves\":\"Valves that cannot be read: {names}\",\"valves_lock_circuits\":\"Circuits whose way cannot be read: {names}\",\"valve_not_closed_valves\":\"Valves it is about: {names}\",\"lowest_water_hint\":\"The flow temperature below which the radiators cannot take the boiler's minimum output, so on mild days the boiler must keep stopping and starting. A value to consider for the curve's lowest water temperature in the settings; the plugin never sets it.\",\"lowest_water_why\":{\"no_data\":\"Nothing proposed yet: too few complete heating burns counted to judge.\",\"inactive\":\"Nothing proposed: a signal it needs is missing.\",\"good_enough\":\"Nothing proposed: most heating burns last long enough, so the boiler does not keep stopping.\",\"not_applicable\":\"Nothing proposed now: nothing heats, or no higher value fits under the water's maximum.\",\"short_everywhere\":\"The boiler stops early at every water temperature seen often enough. See the breaks in the diagnosis.\",\"undecided\":\"Nothing proposed: too many heating burns cannot be judged, so the evidence does not say whether the water is too cold.\"},\"lowest_water_no_change\":\"No change needed\",\"lowest_water_counting\":\"Counting\",\"lowest_water_no_value\":\"No value to propose\",\"lowest_water_cannot_tell\":\"Cannot tell\",\"lowest_water_undecided_band\":\"At {band}, {undecided} of {counted} burns could not be judged: most often they ended early because VT ended its call, or with throttled valves, or the water's setpoint moved.\",\"lowest_water_none\":\"Nothing to propose\",\"lowest_water_good_band\":\"At the coldest water seen often enough, {band}, most burns are long enough.\",\"lowest_water_counting_band\":\"{counted} of {needed} burns at {band}.\",\"lowest_water_estimate_at\":\"at {outdoor} outdoors, if the curve just keeps the rooms warm with the valves open\",\"lowest_water_estimate_if\":\"if the curve just keeps the rooms warm with the valves open\",\"by_trigger\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · not told {unknown}\",\"by_trigger_interface\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the boiler's interface restarted {interface} · not told {unknown}\",\"by_trigger_hold\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the limit of open valves let go {hold} · not told {unknown}\",\"by_trigger_interface_hold\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the boiler's interface restarted {interface} · after the limit of open valves let go {hold} · not told {unknown}\",\"by_trigger_pause\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the least pause {pause} · not told {unknown}\",\"by_trigger_interface_pause\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the boiler's interface restarted {interface} · after the least pause {pause} · not told {unknown}\",\"by_trigger_hold_pause\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the limit of open valves let go {hold} · after the least pause {pause} · not told {unknown}\",\"by_trigger_interface_hold_pause\":\"VT called {call} · lit again {restart} · after hot water {hot_water} · after the boiler's interface restarted {interface} · after the limit of open valves let go {hold} · after the least pause {pause} · not told {unknown}\",\"by_trigger_days\":\"days: {days} — {split}\",\"cause\":\"Likely cause: {cause}. {advice}\",\"mixing_signal\":\"{name}: mixed water\",\"mixing_lost\":\"Lost\"}"),
		gateway_health: {
			title: "The boiler and its interface",
			restarts: "Restarts",
			counts: "Last 24 h: {day} · last 7 days: {week}",
			none: "none",
			many: "200 or more",
			not_known_now: "Not known now",
			last_restart: "Last restart",
			counted_since: "Counted since {date}",
			ha_off: "Home Assistant was off for {hours} h in this time; restarts then are not counted",
			failed_ignitions: "Failed ignitions",
			flame_losses: "Flame losses",
			own_count: "The boiler's own count: {count}",
			count_zero: "A 0 may also mean that the boiler does not count this",
			nothing_set_up: "Nothing to show yet. In the plugin's settings pick the “Restart indicator” under “Boiler interface” (only with control), or the boiler's own counts under “Faults and safety” (advanced settings).",
			error: "This data could not be read: {message}"
		},
		journal: /* @__PURE__ */ JSON.parse("{\"title\":\"Journal\",\"hint\":\"What the plugin decided and why, over {days} days ({max} entries at most); drag across the lanes to zoom in.\",\"zoomed\":\"From {from} to {to}.\",\"unzoom\":\"Show the whole window\",\"error\":\"The journal could not be read: {message}\",\"lane_control\":\"Control\",\"lane_call\":\"Heat call\",\"lane_water\":\"Water\",\"lane_alarm\":\"Alarms\",\"lane_settings\":\"Settings\",\"summary\":\"Entries: {count}; heat calls: {calls}; alarms: {alarms}\",\"list\":\"Entries\",\"filter\":\"Show\",\"group_control\":\"Control\",\"group_call\":\"Heat call\",\"group_water\":\"Water\",\"group_alarm\":\"Alarms\",\"group_settings\":\"Settings\",\"empty\":\"Nothing in this time.\",\"more\":\"Show more ({count} left)\",\"started\":\"The plugin started\",\"stopped\":\"The plugin stopped\",\"call_on\":\"Heat call on\",\"call_off\":\"Heat call off\",\"water_first\":\"Water set to {value}\",\"water\":\"Water {value} (was {previous})\",\"circuit_need\":\"A circuit's need holds the water at {value}\",\"circuit_need_end\":\"A circuit's need no longer holds the water\",\"delay_hold\":\"Heating held on through VT's activation delay\",\"took_over\":\"Control holds the boiler\",\"handed_back\":\"Control handed the boiler back\",\"hand_back_unconfirmed\":\"Hand-back sent, not confirmed yet: sent again at the next start\",\"kept_at_save\":\"Control kept the boiler through the settings save (no hand-back)\",\"raised_alarm\":\"Alarm raised\",\"raised_warning\":\"Warning raised\",\"cleared\":\"Cleared\",\"started_home_assistant\":\"Home Assistant started\",\"started_reload\":\"After a reload\",\"started_settings\":\"After a settings save\",\"started_disabled\":\"The integration enabled again\",\"started_update\":\"A new version\",\"started_unknown\":\"Cause not known\",\"stopped_home_assistant\":\"Home Assistant stopping\",\"stopped_reload\":\"A reload\",\"stopped_settings\":\"A settings save\",\"stopped_disabled\":\"The integration disabled\",\"still_on\":\"Still on after the restart\",\"still_on_since\":\"Still on after the restart, on since {since}\",\"level_warning\":\"warning\",\"level_alarm\":\"alarm\",\"changed\":\"Changed: {from} → {to}\",\"changed_plain\":\"Changed\",\"no_finding\":\"nothing found\",\"ended_cleared\":\"Cleared\",\"ended_stopped\":\"Ended: the plugin stopped\",\"ended_settings\":\"Ended: the settings changed\",\"lasted\":\"after {duration}\",\"last_found\":\"last found: {finding}\",\"about_alarm_pressure_low\":\"The water pressure is below the \\\"add water\\\" level you set.\",\"about_alarm_pressure_high\":\"The water pressure is above the limit you set.\",\"about_alarm_pressure_falling\":\"The water pressure has been falling over days, its temperature allowed for.\",\"about_alarm_flue_gas_high\":\"The flue gas is hotter than the limit you set.\",\"about_alarm_flue_gas_rising\":\"The flue gas runs hotter above the return than days before, at like power.\",\"about_alarm_frequent_starts\":\"The burner starts more often than its limit.\",\"about_alarm_unstable_ignition\":\"Burns are lost soon after ignition, or the boiler counts failed starts.\",\"about_alarm_hysteresis_drift\":\"The boiler's on/off band drifts over time.\",\"about_alarm_low_flow\":\"All valves are closed while the pump runs.\",\"about_alarm_circuit_too_hot\":\"A circuit's water is above its alarm temperature for its time.\",\"about_alarm_outdoor_silent\":\"VT gets nothing new from the outdoor sensor: it cuts the heat of rooms that want much, or is about to.\",\"about_alarm_write_failed\":\"A write to the boiler did not go through; it is sent again every step.\",\"about_alarm_write_ignored\":\"The boiler never took a value control sent.\",\"about_alarm_outside_change\":\"Another device or automation wrote to the boiler.\",\"about_alarm_hand_back_failed\":\"The hand-back to the boiler is not confirmed.\",\"about_alarm_control_error\":\"An error in the plugin stopped control.\",\"about_alarm_boiler_link_lost\":\"The boiler's data is lost while control is on.\",\"about_alarm_correction_at_limit\":\"The comfort correction stays at its limit for hours.\",\"about_alarm_outdoor_sensor_suspect\":\"Control leaves the outdoor sensor out: it is stuck or far from the weather.\",\"about_alarm_monitor_failed\":\"The plugin's monitor keeps failing; control handed the boiler back.\",\"about_alarm_handed_back_in_frost\":\"Control does not hold the boiler and a room is near freezing.\",\"about_alarm_commands_lost\":\"Commands to the boiler were lost several times within a day.\",\"about_alarm_confirmation_missing\":\"The boiler does not show the setpoint back.\",\"about_alarm_no_zone_known\":\"No zone answers: nothing can ask for heat.\",\"about_alarm_vt_decision_unknown\":\"VT's decision to heat is not known: nothing can ask for heat.\",\"about_alarm_relay_unreachable\":\"The relay is out of reach.\",\"about_alarm_boiler_not_responding\":\"Heating is on, with no sign that the boiler heats.\",\"about_alarm_mixed_water_too_hot\":\"The mixed water stayed above its circuit's highest temperature for a minute: control closes the valve, as far as it can, until the water cools.\",\"about_alarm_mixed_sensor_lost\":\"The mixed water's sensor gives no usable reading: control closes the valve, as far as it can, until it does.\",\"about_alarm_mixing_valve_not_closing\":\"The mixed water stayed too hot after the valve was told to close, or the valve cannot be told to: the boiler's water is held at the circuit's highest temperature.\",\"about_alarm_second_circuit_lost\":\"The circuit the boiler mixes itself was given back alone; the other circuits go on.\",\"about_alarm_valves_not_known\":\"A valve or relay could not be read, so the limit of open valves counts it as shut.\",\"about_alarm_valve_not_closed\":\"A valve kept open for the boiler's pump did not close in time, or a late command may have shut one after VT had opened it.\",\"about_long_burn\":\"The burner ran for hours and the rooms did not warm.\",\"about_rooms_keep_calling\":\"A room called for hours and the boiler never rested.\",\"about_outdoor_sensor_problem\":\"The outdoor sensor is stuck or disagrees with the weather entity.\",\"settings\":\"Settings saved\",\"settings_page\":\"Settings saved from this page\",\"settings_unchanged\":\"nothing changed\",\"change\":\"{field}: {before} → {after}\",\"change_redacted\":\"{field}: changed\",\"changes_more\":\"{count} more\",\"value_none\":\"not set\",\"value_on\":\"on\",\"value_off\":\"off\",\"value_valves_hold\":\"yes, hold heating and alarm\",\"value_valves_alarm\":\"no, alarm only\",\"section_signals\":\"Signals\",\"section_weather\":\"Weather\",\"section_boiler\":\"Boiler\",\"section_parameters\":\"Boiler parameters\",\"section_circuits\":\"Circuits\",\"section_zones\":\"Zones\",\"section_building\":\"Building\",\"section_monitor\":\"Monitor\",\"section_freshness\":\"Freshness\",\"section_control\":\"Control\",\"section_curve\":\"Heating curve\",\"hot_water_request\":\"Heat hot water now: asked\",\"hot_water_request_end\":\"Heat hot water now: request ended\",\"request_end_charge_started\":\"the boiler started heating hot water\",\"request_end_no_charge\":\"no charge within {waited}\",\"request_end_unknown\":\"not known whether a charge started: no hot-water signal\",\"request_end_cut_by_stop\":\"cut short as Home Assistant or the plugin stopped\",\"asked_at\":\"asked at {time}\",\"interface_restart\":\"The boiler's interface restarted\",\"commands_again\":\"control sent its commands again after {duration}\",\"commands_not_sent\":\"control was off, so nothing had to be sent again\",\"vt_off_hold\":\"VT's \\\"off\\\" now held {value}\",\"vt_off_hold_at_once\":\"VT's \\\"off\\\" now followed at once\",\"vt_off_hold_plain\":\"The hold of VT's \\\"off\\\" changed\",\"vt_off_hold_was\":\"was {previous}\",\"vt_off_hold_default\":\"the default: too few samples yet, or VT's activation delay not known\",\"vt_off_hold_learned\":\"learned: how soon the rooms called again over the last week\",\"vt_off_hold_minimum\":\"the shortest: the rooms seldom called again soon, and VT has no activation delay\",\"vt_off_hold_none\":\"none: the rooms seldom called again soon, and VT's activation delay keeps it from coming back sooner\",\"mixing_circuit\":\"{circuit}: {text}\",\"mixing_target_first\":\"Mixed water setpoint set to {value}\",\"mixing_target\":\"Mixed water setpoint {value} (was {previous})\",\"mixing_target_plain\":\"The mixed water's setpoint changed\",\"mixing_target_detail\":\"the setpoint the plugin gives the mixing valve\",\"mixing_closed\":\"Mixing valve: safety close asked for\",\"mixing_closed_too_hot\":\"The mixed water was too hot.\",\"mixing_closed_sensor_lost\":\"The mixed water's sensor was lost.\",\"mixing_circuit_unknown\":\"A mixed circuit\",\"lowest_water_found\":\"The boiler has a lowest water temperature of its own\",\"probe_not_followed\":\"The boiler did not follow a warmer water asked for once\",\"boiler_shows\":\"the boiler shows {value}\",\"boiler_shows_asked\":\"the boiler shows {value}, asked for {asked}\",\"cutoff_start\":\"The outdoor cut-off holds central heating off\",\"cutoff_end\":\"The outdoor cut-off stopped holding central heating off\",\"cutoff_end_below\":\"It is cooler outdoors now.\",\"cutoff_end_no_live_reading\":\"No live outdoor reading: heating follows VT again.\",\"cutoff_figures\":\"outdoors {value}, threshold {threshold}\",\"cutoff_outdoors\":\"outdoors {value}\",\"valves_held\":\"The limit of open valves holds heating back\",\"valves_held_end\":\"The limit of open valves stopped holding heating back\",\"valves_held_too_closed\":\"Too few valves open.\",\"valves_held_small_rooms\":\"A room too small to heat alone waited for other rooms.\",\"valves_held_not_known\":\"A valve cannot be read: heating locked.\",\"valves_held_figures\":\"openings together {value} %, {threshold} % needed\",\"valves_held_sum\":\"openings together {value} %\",\"valves_held_for\":\"held for {duration}\",\"valve_hold_room\":\"{room}: {text}\",\"valve_hold\":\"Valve held open for the boiler's pump\",\"valve_hold_end\":\"Valve no longer held open for the boiler's pump\",\"valve_hold_end_not_offered\":\"The setting is off, or this room's valve can no longer be held.\",\"valve_hold_end_no_control\":\"Smart Boiler no longer controls the boiler.\",\"valve_hold_end_fault\":\"The boiler reports a fault.\",\"valve_hold_end_stopped\":\"VT's central mode is “Stopped”.\",\"valve_hold_end_hot_water\":\"The boiler heats hot water.\",\"valve_hold_end_cutoff\":\"The outdoor cut-off holds heating off.\",\"valve_hold_end_boiler_unknown\":\"Neither the pump, the burner nor the relay can be read.\",\"valve_hold_end_room_off\":\"The room no longer heats: it was switched off or its mode changed.\",\"valve_hold_end_window\":\"A window is open.\",\"valve_hold_end_shed\":\"VT holds the room off to save power.\",\"valve_hold_end_not_trusted\":\"The room's temperature or its setpoint is not known.\",\"valve_hold_end_too_warm\":\"The room got too warm.\",\"valve_hold_end_others_heated\":\"The boiler heats other rooms or circuits.\",\"valve_hold_end_others_open\":\"Other valves are open enough.\",\"valve_hold_end_pump_stopped\":\"The pump stopped.\",\"valve_hold_end_time_up\":\"20 minutes since heating stopped.\",\"valve_hold_end_announced_over\":\"The longest time a valve is held is over.\",\"valve_hold_end_vt_opened\":\"VT opened the valve.\",\"valve_hold_end_vt_closed\":\"VT closes the valve itself.\",\"valve_hold_end_room_gone\":\"VT no longer has the room, or it is being reloaded.\",\"valve_hold_end_unloaded\":\"Smart Boiler or Home Assistant stops.\",\"valve_not_held_not_regulation\":\"VT closes the valve for another reason than the room's temperature.\",\"valve_not_held_not_closing\":\"VT does not close the valve fully.\",\"valve_not_held_still_closing\":\"Smart Boiler is still closing this valve from before.\",\"valve_not_held_first_writing\":\"Since the last start VT has not opened this valve yet.\",\"valve_not_held_no_reading\":\"The valve's opening cannot be read.\",\"valve_not_held_out_of_range\":\"The valve does not take the value VT closes it with.\",\"valve_not_held_nearly_shut\":\"The valve is almost shut already.\",\"valve_not_held_no_run\":\"The boiler has not just heated the rooms, or its water no longer moves.\",\"valve_not_held_not_stored\":\"Smart Boiler could not store that it holds this valve.\",\"building_reset\":\"{value}: measured value reset\",\"building_restored\":\"{value}: reset undone\",\"building_of\":{\"loss_coefficient\":\"Heat loss\",\"heating_threshold\":\"Heating threshold\"},\"building_unknown\":\"A measured building value\",\"building_was\":\"was {value}\",\"building_was_none\":\"had no value\",\"building_by\":\"by {user}\",\"building_by_automation\":\"by an automation\",\"building_by_removed\":\"by a user since removed\"}"),
		analyses: {
			sections: {
				label: "Parts of the analyses",
				burner: "Burner activity",
				energy: "Energy",
				diagnostics: "Diagnostics"
			},
			signature: "Energy signature",
			observing: "Without control",
			control: "Under control",
			not_fitted: "Not fitted (warm, or no heating gas)",
			signature_hint: "Each day's heating gas against its outdoor temperature, the days under control apart, so the two compare at similar outdoor temperatures.",
			no_days: "No day yet: a day shows once its gas and outdoor temperature are known.",
			y_unit: "Up: heating gas per day ({unit}). Across: the day's mean outdoor temperature.",
			y_estimated: "Up: heating gas per day, estimated from the modulation. Across: the day's mean outdoor temperature.",
			day: "{date}: {outdoor}, {gas} — {group}",
			signature_summary: "Days: {count}. {result}",
			y_no_unit: "Up: heating gas per day, by the gas meter. Across: the day's mean outdoor temperature.",
			slope_observing: "Without control: {gas} more gas a day for each degree colder.",
			slope_control: "Under control: {gas} more gas a day for each degree colder.",
			result_less: "Under control the house takes about {percent} % less gas than without it at similar outdoor temperatures.",
			result_more: "Under control the house takes about {percent} % more gas than without it at similar outdoor temperatures.",
			result_range_less: "Likely {from}–{to} % less.",
			result_range_more: "Likely {from}–{to} % more.",
			result_none: "So far no clear difference in gas with and without control.",
			result_no_overlap: "No comparison yet: the days without control and under control had no outdoor temperature in common.",
			result_unknown: "No comparison yet.",
			result_too_few_days_both: "Not enough heating days to compare: without control {observing}, under control {control}, and each needs {need}. A day without control comes only while control is off or not set up.",
			result_too_few_days_observing: "Not enough heating days without control to compare: {observing}, and {need} are needed. Such a day comes only while control is off or not set up.",
			result_too_few_days_control: "Not enough heating days under control to compare: {control}, and {need} are needed. Such a day comes only when the plugin controls the boiler for an hour or more.",
			result_too_little_spread_observing: "The days without control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed.",
			result_too_little_spread_control: "The days under control are too alike to compare: their outdoor temperatures spread over {spread}, and {need} is needed.",
			result_not_heating_observing: "No comparison: on the colder days without control the boiler took no more gas than on the milder ones.",
			result_not_heating_control: "No comparison: on the colder days under control the boiler took no more gas than on the milder ones.",
			result_too_scattered_observing: "No comparison: the days without control differ too much in gas at similar outdoor temperatures.",
			result_too_scattered_control: "No comparison: the days under control differ too much in gas at similar outdoor temperatures.",
			left_out: "Days left out: {count}. Their gas was measured with another meter or other gas settings.",
			empty_no_flame: "The plugin does not see the burner. In the settings, under “Heating”, pick “Flame”.",
			empty_gas_off: "Gas use is not estimated. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power”, switch on “Gas use estimates”, then pick the “Gas meter”.",
			empty_gas_none: "The gas has no source yet. In the settings, at the “Advanced” level of detail (set under “General”), open “Gas and power” and pick the “Gas meter”.",
			empty_gas_rates: "Without a meter: pick “Modulation” under “Heating”, then enter “Gas at minimum power” and “Gas at maximum power” under “Gas and power”.",
			empty_gas_not_offered: "The plugin does not work out the fuel of an oil boiler, so there is nothing to compare here.",
			empty_no_outdoor: "The outdoor temperature is not known. In the settings, under “Heating”, pick the “Outdoor temperature sensor” or the “Weather entity”.",
			starts: "Burner starts",
			starts_hint: "Starts for heating, without hot water. Point at a day, or pick it, to see its hours below.",
			starts_week_one: "Last 7 days: {count} start a day on average.",
			starts_week_few: "Last 7 days: {count} starts a day on average.",
			starts_week_many: "Last 7 days: {count} starts a day on average.",
			starts_week_other: "Last 7 days: {count} starts a day on average.",
			starts_week_before_one: "Last 7 days: {count} start a day on average, {before} the week before.",
			starts_week_before_few: "Last 7 days: {count} starts a day on average, {before} the week before.",
			starts_week_before_many: "Last 7 days: {count} starts a day on average, {before} the week before.",
			starts_week_before_other: "Last 7 days: {count} starts a day on average, {before} the week before.",
			starts_too_few_days: "Not enough whole days in the last 7 for an average: {days}, and {need} are needed.",
			starts_weather: "Outdoors {now} on average in these days, {before} the week before. The weather alone changes the number of starts.",
			starts_weather_only: "The weather alone changes the number of starts.",
			no_starts: "No day yet: a day shows once it is over and the plugin has kept its summary.",
			hours_zone: "Days and hours in Home Assistant's time zone ({zone}).",
			legend_recent: "Last 7 days",
			legend_earlier: "Earlier days",
			legend_mean: "Average: {count}",
			legend_part: "Part of the data missing",
			legend_none: "No data",
			days_label: "Starts of each day",
			day_starts_one: "{date}: {count} start",
			day_starts_few: "{date}: {count} starts",
			day_starts_many: "{date}: {count} starts",
			day_starts_other: "{date}: {count} starts",
			day_outdoor: "outdoors {outdoor} on average",
			day_part: "data for part of the day only",
			day_none: "{date}: no data",
			hours_mean: "Average starts by hour, last 4 weeks",
			hours_day: "Starts by hour, {date}",
			hour: "{date} {hour}:00 — starts: {count}",
			hour_part: "{date} {hour}:00 — starts: {count}, data for part of the hour only",
			hour_none: "{date} {hour}:00 — no data",
			hour_mean: "{hour}:00 — starts on average: {count}",
			hour_mean_none: "{hour}:00 — not enough days with data for an average",
			error: "The analyses could not be read: {message}"
		},
		modulation: {
			title: "Burner modulation",
			highest: "Highest",
			mean: "Mean while burning",
			off: "Burner off",
			hint: "{range}. The line breaks while the burner is off.",
			hint_no_flame: "{range}, the values as the boiler reports them; without the flame signal, the burner's off times and the mean are not known.",
			not_mapped: "The boiler's modulation signal is not picked: pick it in the plugin's settings, under Heating.",
			loading: "Loading the history…",
			no_history: "Nothing recorded in the time shown.",
			error: "The history could not be read: {message}",
			aria: "Burner modulation, {range}: highest {highest}, mean while burning {mean}."
		},
		cards: {
			status: "Boiler: status",
			status_detail: "Smart Boiler's status with its reasons, whether control is on, and the tiles.",
			schematic: "Boiler: schematic",
			schematic_detail: "The heating installation drawn from Smart Boiler's settings, with the circuits taking heat now.",
			curve: "Boiler: heating curve",
			curve_detail: "The heating curve, where it stands now and its last 7 days; an administrator can change it.",
			timeline: "Boiler: last 24 h",
			timeline_detail: "The last 24 hours from the recorder as three charts on one time axis — the boiler's water, hot water and what the boiler does — with a scrubber and play.",
			modulation: "Boiler: burner modulation",
			modulation_detail: "The burner's modulation now, today's highest and mean, and the last 24 hours."
		},
		vt_thresholds: {
			title: "VT thresholds",
			devices: "Devices on",
			power: "Power",
			hint: "Versatile Thermostat starts the boiler when one of these is reached; a threshold of 0 is off.",
			hint_one: "With a device threshold of 1, a single valve held slightly open keeps the boiler running.",
			off: "off (0)",
			alone_rest: "{count} more did not wait at full heating in the last 7 days, or their wait is not known yet.",
			alone_none_waited: "None of them ({count}) waited at full heating in the last 7 days, or their wait is not known yet.",
			alone_show_all: "Show all",
			alone_show_fewer: "Show fewer",
			alone_delay: "Each wait leaves out its first {delay}: VT's activation delay, which VT always waits before it starts the boiler.",
			none: "Pick VT's two thresholds in the plugin's settings, under “Link with Versatile Thermostat”, to see them here.",
			settings: "Open the plugin's settings",
			missing: "not found",
			new_value: "New value for {name}",
			set: "Set",
			failed: "Not changed: {message}",
			alone_title: "Rooms that cannot start the boiler alone",
			alone_never: "never alone",
			alone_marked: "only with others (your mark)",
			alone_from: "alone only from {percent} % heating",
			alone_above: "alone only above {percent} % heating",
			alone_wait: "waited at full heating: {day} in 24 h, {week} in 7 days",
			alone_wait_unknown: "its waiting time is not known yet",
			alone_hint: "VT starts the boiler only once a threshold above is reached: these rooms heat when other rooms call too. Information only.",
			alone_partial_devices: "Judged by the power threshold alone: the device threshold is not picked or cannot be read.",
			alone_partial_power: "Judged by the device threshold alone: the power threshold is not picked or cannot be read.",
			hours: "{hours} h {minutes} min",
			minutes: "{minutes} min"
		},
		zone_boiler_demand: {
			title: "Zone Boiler Demand",
			heat: "Heat",
			no_heat: "No heat",
			asked: "The zones that call by power together ask for {asked}.",
			asked_start: "The zones that call by power together ask for {asked}; together they start the boiler from {start}.",
			asked_end: "The zones that call by power together ask for {asked}; their call ends below {end}.",
			zones: "Zones that count now",
			zone_short: "{value} short",
			power: "Power threshold in VT",
			device: "Device threshold: {value}. It is only a reserve, for when Zone Boiler Demand gives no answer.",
			aside: "Zone Boiler Demand does not decide now; VT's thresholds do.",
			aside_plain: "Zone Boiler Demand does not decide now.",
			unseen: "Zone Boiler Demand's answer cannot be read now. While it gives none, VT's thresholds decide.",
			past: "Its answer is shown only for now, not for a past moment."
		},
		why: {
			show: "Why",
			hide: "Hide",
			show_on_chart: "Show on the chart",
			rooms: "Rooms",
			room: "Room",
			rule: "The rule",
			cut: "{count} more rooms not shown",
			duration_s: "{s} s",
			duration_min: "{m} min",
			duration_h: "{h} h",
			duration_h_min: "{h} h {m} min",
			duration_d_h: "{d} d {h} h",
			finding: "Found",
			finding_power_limit: "The boiler at its power limit",
			finding_water_too_cool: "Water too cool for the rooms",
			finding_room_not_warming: "One room not warming",
			finding_water_too_hot: "Water too hot",
			water_of: "Whose water",
			water_of_main_curve: "the main curve's",
			run_start: "Burning since",
			run_length: "Burning for",
			flame_on: "Flame on without a break",
			outdoor: "Outdoors",
			flow_mean: "Flow, 30-min mean",
			setpoint_mean: "Its setpoint, 30-min mean",
			flow_under_mean: "Flow under its setpoint, on average",
			flow_under_mean_negative: "Flow over its setpoint, on average",
			flow_under_closest: "Flow under its setpoint, at its closest",
			flow_under_closest_negative: "Flow over its setpoint, at its highest",
			modulation_mean: "Modulation, 30-min mean",
			hot_since: "Every room too warm since",
			flow: "Flow",
			setpoint: "Its setpoint",
			paused_by: "“Water too cool” paused by a window in",
			humidity_rose: "Humidity rose quickly — cooking, a bath, drying or airing may be at play — in",
			rule_humidity_rise: "Humidity named when it rises within an hour by more than",
			quiet_thermometers: "No reading for longer than the VT safety delay from the thermometer in",
			rule_run: "Judged after burning for",
			rule_rise: "A room warming rises at least",
			rule_reached: "The water reached its setpoint: within",
			rule_modulation: "The burner near its top: from",
			rule_too_hot: "Too warm: over its setpoint by",
			rule_too_hot_for: "Too warm for at least",
			rule_calling: "Named after calling without a break for",
			rule_below: "Calling: under its setpoint by at least",
			rule_rest: "A stop: nothing asks for heat for over",
			emitter: "Heats with",
			emitter_radiator: "radiators",
			emitter_underfloor: "underfloor",
			emitter_convector: "convectors",
			deficit: "Short by",
			demand: "Demand",
			rise: "Rise",
			over: "Over",
			since: "Calling since",
			quiet: "Thermometer quiet for",
			last_measured: "No reading for",
			status: "How it stood",
			status_short_not_warming: "short, not warming",
			status_short_warming: "short, warming",
			status_short: "short, its rise not known yet",
			status_neighbour_window: "short, perhaps a neighbour's window",
			status_fine: "fine",
			status_too_warm: "too warm",
			status_window: "left out: window open",
			status_window_pausing: "left out: window open long, pauses “water too cool”",
			status_window_hold: "left out: back after its window",
			status_window_hold_pausing: "left out: back after a long airing, pauses “water too cool”",
			status_raised: "left out: target just raised",
			status_not_trusted: "left out: thermometer not trusted",
			finding_vt_setup: "VT's set-up: short calls from one or two rooms",
			finding_vt_calls: "VT's frequent calls",
			finding_boiler_minimum: "The boiler's smallest flame above the house's need",
			finding_water: "The water warmer than the rooms take",
			finding_water_main_curve: "The main curve's water warmer than its rooms take",
			finding_water_other: "The water warmer than the rooms take, not known to be the main curve's",
			finding_restarts: "The boiler's own restarts",
			finding_hot_water: "Right after hot water",
			finding_holds: "The limit of open valves stopping heating and letting go again",
			finding_pauses: "The least pause: the boiler starts again as soon as it is over",
			finding_unknown: "Cause not told",
			finding_mixed: "No one cause",
			advice: "What to look at",
			advice_vt_setup: "Raise VT's device or power threshold, set its activation delay, or lengthen the rooms' cycle — see the VT thresholds tile on the Overview tab.",
			advice_vt_calls: "Set VT's activation delay or lengthen the rooms' cycle. With Zone Boiler Demand, a higher power threshold in VT or a larger hysteresis in its settings also means fewer starts.",
			advice_boiler_minimum: "The boiler can only switch on and off while the house needs less than its smallest flame. Nothing to change in VT.",
			advice_water: "The burner stops on its own water temperature: the heating curve may be set too high.",
			advice_water_main_curve: "On the main curve's water the burner stops on its own water temperature: the main curve may be set too high.",
			advice_water_other: "The burner stops on its own water temperature, but most of these stops are not known to be on the main curve's water. Look first at the circuits with water of their own.",
			advice_restarts: "Either the boiler's smallest flame is above the house's need, or the water is warmer than the rooms take. The house's heat loss, once known, tells which.",
			advice_hot_water: "Nothing to change for heating.",
			advice_holds: "“Start only with enough valves open” stops heating and lets go again. Lengthen “Wait before the stop”, or lower “Start from a sum of”, in Control mode. With relays, wait one cycle or more. With everything shut it stops after 3 minutes at the latest, even with a longer wait.",
			advice_pauses: "The boiler starts again as soon as the least pause is over, so VT calls almost without a break. A longer pause saves more starts. Look also at the thresholds and the activation delay of VT's central boiler, or at Zone Boiler Demand's settings if you use it.",
			advice_unknown: "VT's call or hot water was not seen around most starts.",
			advice_mixed: "See the starts below.",
			window: "Starts counted over",
			starts: "Starts",
			by_call: "VT called",
			by_restart: "The burner lit again",
			by_hot_water: "After hot water",
			by_hold: "After the limit of open valves let go",
			by_pause: "After the least pause",
			by_unknown: "Not told",
			short_calls: "Short calls from one or two rooms",
			vt_devices: "VT's device threshold",
			vt_power: "VT's power threshold",
			vt_delay: "VT's activation delay",
			min_power: "The boiler's smallest flame",
			crossover: "The house needs less from",
			stop_flow_over: "Flow over its setpoint as the burner stopped, on average",
			stop_flow_over_negative: "Flow under its setpoint as the burner stopped, on average",
			stop_modulation: "Modulation as the burner stopped, on average",
			rule_link: "“Shortly before”, “right after”: within",
			rule_short_call: "A short call: under",
			rule_few_rooms: "Few rooms: at most",
			rule_dominant: "A trigger stands out with more than",
			calls: "Calls",
			alone: "Alone",
			answer: "Starts the boiler alone",
			answer_yes: "yes",
			answer_from: "from its share",
			answer_above: "above its share",
			answer_never: "never",
			answer_marked: "only with others (your mark)",
			answer_unknown: "not known",
			from: "Its share",
			cycle: "Cycle",
			min_on: "Shortest on",
			at: "Time",
			trigger: "Why it started",
			trigger_call: "VT called",
			trigger_restart: "lit again",
			trigger_hot_water: "after hot water",
			trigger_interface_restart: "after the boiler's interface restarted",
			trigger_hold: "after the limit of open valves let go",
			trigger_pause: "after the least pause",
			trigger_unknown: "not told",
			call: "Call lasted",
			pause: "Pause before",
			flow_over: "Flow over setpoint",
			modulation: "Modulation",
			after: "After hot water by",
			starts_cut: "Earlier starts, not shown: {count}"
		},
		dashboard: {
			tab: {
				title: "Smart Boiler",
				overview: "Overview",
				burner: "Burner",
				use: "Use",
				analyses: "Burner activity",
				analyses_energy: "Energy signature",
				analyses_diagnostics: "Diagnostics",
				journal: "Journal",
				status: "Status and alarms",
				settings: "Settings"
			},
			tab_group: {
				burner: "Burner",
				energy: "Energy",
				diagnostics: "Diagnostics",
				configuration: "Configuration"
			},
			widget: {
				room: {
					title: "This room and the boiler",
					calling: "Calls for heat now",
					held_open: "No, held open for the pump",
					held_open_only: "held open for the pump",
					counted: "Counted by VT's central boiler",
					circuit: "Circuit",
					water: "Water for this room",
					water_main_curve: "The main curve",
					water_own_curve: "A curve of its own",
					water_fixed: "A fixed temperature",
					floor_own_curve: "Underfloor: a curve of its own",
					floor_fixed: "Underfloor: a fixed temperature",
					boiler_water: "The boiler's water now",
					boiler_water_calling: "Set for the rooms with this water",
					boiler_water_held: "Still held for the rooms with this water, after the last call",
					boiler_water_other: "For others in the house, not for this room",
					boiler_water_nobody: "Waits: no call sets it",
					boiler_water_apart: "Not for this room: the boiler sets its circuit's water separately",
					vt_data: "Data from VT",
					vt_data_none: "None now",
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
					summary_attention: "No alarm or warning — needs a look: {names}",
					summary_unknown: "No alarm or warning — some things cannot be checked now",
					summary_unknown_checks: "No alarm or warning — cannot be checked now: {names}",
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
					sent: "Setpoint sent to the boiler",
					pressure: "Water pressure",
					hot_water: "Hot water",
					hot_water_on: "Heating hot water",
					hot_water_off: "Not now",
					control: "Control",
					no_alarm: "No alarm or warning",
					group_boiler: "Boiler",
					group_water: "Water",
					group_outside: "Outdoor",
					group_outside_rooms: "Outdoor and rooms",
					group_circuits: "Circuits",
					rooms_calling: "Rooms calling",
					rooms_of: "{calling} of {total}",
					room_calls: "calls",
					no_rooms: "No room"
				}
			},
			config: {
				title: "Smart Boiler",
				group: "Plugins"
			}
		},
		settings: {
			loading: "Reading the settings…",
			error: "The settings could not be read: {message}",
			not_configured: "Smart Boiler is not set up: add it under Settings → Devices & services.",
			no_controls: "Home Assistant's form fields could not be loaded here, so the settings are only shown. Change them in Home Assistant: Settings → Devices & services → Smart Boiler → Configure.",
			search: "Search the settings",
			no_match: "No setting matches “{query}”.",
			advanced: "Advanced settings",
			advanced_help: "Shows every setting, as the level of detail “Advanced” in General does. Saved with your other changes.",
			hidden_advanced: "Some hidden advanced settings are active: they still apply.",
			groups: {
				boiler: "Boiler and connection",
				heating: "Heating and circuits",
				hot_water: "Hot water",
				safety: "Safety and use",
				control: "Control",
				other: "Other settings"
			},
			state: {
				ok: "OK",
				missing: "Something missing",
				off: "Off"
			},
			missing_count: "Missing: {count}",
			changed: "Changed",
			nothing_set: "Nothing set",
			asks_nothing: "Nothing to set here: the connection decides it.",
			on: "on",
			off: "off",
			changed_sections: "Changed sections: {count} ({names})",
			circuit_named: "Circuit: {name}",
			circuit_unnamed: "Circuit {number} · {kind}",
			circuit_number: "Circuit {number}",
			save: "Save",
			discard: "Discard",
			saved: "Saved. Smart Boiler reloads with the new settings.",
			stop: {
				errors: "Not saved: correct what is marked in “{item}”.",
				warning: "Not saved yet: “{item}” warns about your answer. Keep it to save anyway.",
				more: "Not saved yet: “{item}” has more to answer. Check it, then save again.",
				confirm: "Not saved yet: confirm below first.",
				refused: "Not saved.",
				not_offered: "Not saved: “{item}” no longer applies after your other changes. Discard its changes to save the rest.",
				aborted: "Not saved: {text}",
				not_saved: "Nothing was saved."
			},
			keep: "Keep my answer and save",
			confirm: "Confirm and save",
			cancel: "Cancel",
			discard_item: "Discard this section's changes",
			reload: "Read the settings again"
		}
	},
	pl: {
		panel: {
			title: "Smart Boiler",
			loading: "Wczytywanie…",
			not_running: "Smart Boiler nie działa: sprawdź go w Ustawienia → Urządzenia oraz usługi.",
			error: "Strona nie mogła odczytać danych Smart Boiler: {message}",
			reconnecting: "Ponowne łączenie z Home Assistant…",
			stale: "Smart Boiler został zaktualizowany: ta strona to jeszcze stara wersja.",
			reload: "Odśwież",
			connection_lost: "połączenie z Home Assistant zostało przerwane, spróbuj ponownie",
			error_code: "błąd o kodzie {code}",
			unknown_error: "brak szczegółów",
			incomplete_answer: "odpowiedź jest niepełna: strona i wtyczka mogą być z różnych wersji; odśwież stronę"
		},
		status: {
			monitoring: "Obserwacja",
			monitoring_detail: "Sterowanie nie jest skonfigurowane: wtyczka obserwuje kocioł i liczy.",
			burner_on: "Palnik pali.",
			burner_off: "Palnik nie pali.",
			burner_not_seen: "Wtyczka nie widzi palnika.",
			heat_burning: "Palnik pali",
			heat_called: "Kocioł wezwany do grzania — palnik w tej chwili nie pali",
			heat_called_unknown: "Kocioł wezwany do grzania — wtyczka nie widzi palnika",
			heat_off: "Kocioł nie grzeje",
			heat_unknown: "Wtyczka nie widzi palnika",
			held: "VT woła — ogrzewanie wstrzymane powyżej {threshold} (na zewnątrz {value})",
			held_threshold: "VT woła — ogrzewanie wstrzymane powyżej {threshold}",
			held_plain: "VT woła — ogrzewanie wstrzymane przez odcięcie zewnętrzne",
			valves_held: "Grzanie czeka: otwarcia razem {sum} %, do startu potrzeba {start} %",
			valves_held_start: "Grzanie czeka: otwarcia razem muszą sięgnąć {start} %, by ruszyło",
			valves_held_plain: "Grzanie czeka: za mało otwartych zaworów",
			valves_locked: "Grzanie zablokowane: nie da się odczytać zaworu",
			valves_locked_unread: "Grzanie zablokowane: wtyczka nie wie, czy jakiś zawór jest otwarty",
			valves_locked_named: "Grzanie zablokowane: nie da się odczytać zaworu ({valves})",
			valves_opening: "Grzanie ruszy, gdy zawór się otworzy",
			least_pause: "Grzanie czeka: najkrótsza przerwa po grzaniu jeszcze trwa",
			only_held_valves: "Wołają już tylko zawory trzymane otwarte dla pompy",
			small_rooms_wait: "Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne",
			stands_zone_boiler_demand: "Pokoje wołają, Zone Boiler Demand jeszcze nie każe grzać",
			names_more: "{names} i jeszcze {count}",
			control_heating: "Wzywa kocioł do grzania",
			control_fallback: "Wzywa kocioł do grzania — temperatura awaryjna"
		},
		control: {
			label: "Sterowanie",
			on: "Włączone",
			off: "Wyłączone",
			settings: "Zmień w ustawieniach",
			hint_settings: "Przełącza się w ustawieniach wtyczki: Tryb sterowania, Sterowanie włączone.",
			admin_only: "Zmienić to może tylko administrator, w ustawieniach wtyczki.",
			unavailable: "Teraz niedostępne.",
			cancel: "Anuluj",
			replay: "odtwarzanie · {time}",
			replay_hint: "Chwila z przeszłości: nic nie da się zmienić."
		},
		tiles: {
			water: "Woda — zadana",
			water_confirmed: "kocioł potwierdził",
			water_waiting: "czeka na potwierdzenie kotła",
			water_none: "teraz bez prośby",
			water_second: "dla obiegu {name}, który miesza kocioł",
			flow: "Zasilanie",
			flow_detail: "woda wychodząca z kotła",
			return: "Powrót",
			return_detail: "woda wracająca",
			return_condensing: "poniżej {value} — kocioł kondensuje",
			outdoor: "Na zewnątrz",
			outdoor_sensor: "czujnik kotła",
			outdoor_weather: "z pogody",
			flame: "Płomień",
			flame_on: "Pali",
			flame_off: "Nie pali",
			flame_hot_water: "ciepła woda",
			flame_modulation: "modulacja {value} %",
			rooms: "Pokoje",
			rooms_detail: "wołające o ciepło",
			rooms_named: "wołające o ciepło: {names}",
			rooms_reload: "Versatile Thermostat nie przekazał jeszcze pokoi: przeładuj go raz",
			rooms_link: "Pokoje w Versatile Thermostat",
			mixing: "{name} — woda zmieszana",
			mixing_detail: "zadana {setpoint} · {state}",
			mixing_setpoint: "zadana {setpoint}"
		},
		hot_water: {
			title: "Ciepła woda",
			now: "Ciepła woda teraz",
			now_tank: "w zasobniku",
			now_combi: "na wyjściu z kotła",
			heating: "kocioł grzeje wodę",
			idle: "kocioł nie grzeje wody",
			setpoint: "Zadana",
			confirmed: "potwierdzona przez kocioł",
			from_entity: "według Twojej encji",
			waiting: "czekam na kocioł",
			not_confirmed: "kocioł nie potwierdził",
			band: "Zakres kotła",
			band_value: "od {low} do {high}",
			band_detail: "zaczyna poniżej {low}, kończy na zadanej",
			seen: "Start poniżej zadanej",
			seen_value: "około {value}",
			seen_detail: "widziane przy ostatnich ładowaniach ({count}), w przybliżeniu (odczyt może mieć minutę)",
			seen_none: "widać od {count} ładowań",
			disabled: "Ciepła woda jest wyłączona w kotle albo w bramce.",
			not_taken: "Twoje włączanie wody mówi „{state}”, ale kocioł tego nie pokazuje.",
			last_tank: "Ostatnie ładowanie",
			last_combi: "Ostatnie grzanie wody",
			temperatures: "{from} → {to}",
			ongoing_tank_label: "Ładuje teraz",
			ongoing_combi_label: "Grzeje wodę teraz",
			ongoing_tank: "od {time}, start przy {from}",
			ongoing_combi: "od {time}",
			today: "Dziś",
			today_tank: "ładowania: {count}",
			today_combi: "grzania wody: {count}",
			today_rooms: "przez ten czas pokoje nie dostawały ciepła",
			none: "jeszcze żadnego",
			change: "Zmień zadaną",
			change_hint: "przez Twoją encję {name}, od {min} do {max}",
			set: "Ustaw",
			setpoint_why: {
				no_entity: "W ustawieniach (Ciepła woda) nie wybrano encji, która zmienia zadaną, więc zmienia się ją w kotle albo w jego własnej integracji.",
				unavailable: "Twoja encja zadanej {name} jest niedostępna, więc teraz nie można tu zmienić zadanej.",
				no_range: "Twoja encja zadanej {name} nie podaje zakresu, w jakim można ją ustawić, więc nie można tu zmienić zadanej."
			},
			admin_only: "Zmienić może tylko administrator.",
			enable: "Włączanie ciepłej wody",
			on: "Włącz",
			off: "Wyłącz",
			heat_now: "Grzej wodę teraz",
			request_hint: "Prosi Twoją automatyzację o nagrzanie wody. Prośba gaśnie, gdy kocioł zacznie grzać ciepłą wodę, albo po {minutes} minutach. Wtyczka nic nie zapisuje do kotła.",
			request_refusal: {
				no_hot_water: "Twój typ kotła nie grzeje ciepłej wody.",
				already_on: "Prośba już trwa.",
				charging: "Kocioł już grzeje ciepłą wodę.",
				other: "Wtyczka odmówiła ({code})."
			},
			request_state: {
				asked: "Grzej wodę teraz, prośba o {asked}: czekam, aż kocioł zacznie grzać ciepłą wodę, najwyżej {minutes} min.",
				charging: "Grzej wodę teraz, prośba o {asked}: kocioł grzeje ciepłą wodę od {charge}.",
				charge_started: "Grzej wodę teraz, prośba o {asked}: kocioł zaczął grzać ciepłą wodę o {charge}.",
				no_charge: "Grzej wodę teraz, prośba o {asked}: kocioł nie zaczął grzać ciepłej wody w ciągu {minutes} min. Sprawdź swoją automatyzację na tej prośbie.",
				unknown: "Grzej wodę teraz, prośba o {asked}: bez sygnału ciepłej wody nie wiadomo, czy kocioł zaczął grzać w ciągu {minutes} min.",
				cut_by_stop: "Grzej wodę teraz, prośba o {asked}: przerwana, bo Home Assistant albo wtyczka się zatrzymały."
			},
			failed: "Home Assistant odmówił: {message}",
			minutes: "{minutes} min",
			hours: "{hours} godz. {minutes} min"
		},
		schematic: {
			title: "Instalacja",
			boiler: "Kocioł",
			burning_heating: "pali · ogrzewanie",
			burning_no_call: "pali · żaden pokój nie woła",
			burning_hot_water: "pali · ciepła woda",
			burning_unknown: "pali · nie wiadomo, czy na ogrzewanie, czy na ciepłą wodę",
			hot_water_unlit: "ciepła woda · palnik nie pali",
			called: "wezwany · palnik nie pali",
			called_burner_unknown: "wezwany · wtyczka nie widzi palnika",
			held_cutoff: "VT woła · wstrzymane, na zewnątrz ciepło",
			held_valves: "grzanie czeka · za mało otwartych zaworów",
			held_locked: "grzanie zablokowane · nie da się odczytać zaworu",
			held_opening: "grzanie ruszy, gdy zawór się otworzy",
			held_pause: "grzanie czeka · najkrótsza przerwa po grzaniu",
			held_only: "wołają już tylko zawory trzymane otwarte dla pompy",
			held_small: "grzanie czeka · mały pokój czeka na inne",
			held_open: "otwarty dla pompy",
			burner_unknown: "wtyczka nie widzi palnika",
			idle: "stoi",
			idle_pump: "stoi · pompa pracuje",
			tank: "Zasobnik",
			circuit_number: "Obieg {number}",
			hot_water: "c.w.u.",
			cold_water: "zimna",
			tank_hot_water: "Ciepła woda (c.w.u.)",
			tank_cold_water: "Zimna woda",
			direct: "prosto z kotła",
			fixed_valve: "zawór termostatyczny {value}",
			other: "inna automatyka",
			other_need: "inna automatyka · potrzeba {value}",
			boiler_mixed: "mieszany przez kocioł",
			plugin_valve: "zawór mieszający prowadzony przez wtyczkę",
			plugin_valve_target: "zawór mieszający · zadana {value}",
			plugin_valve_curve: "zawór mieszający · własna krzywa",
			emitter_radiator: "grzejniki",
			emitter_floor: "podłogówka",
			takes_heat: "bierze ciepło",
			no_heat: "nie bierze ciepła",
			circulates_not_heated: "woda krąży, teraz niepodgrzana",
			circulates_no_room: "woda krąży, żaden znany wtyczce pokój nie bierze ciepła",
			no_room_takes_heat: "żaden znany wtyczce pokój nie bierze ciepła",
			rooms_unknown: "wtyczka teraz nie widzi pokoi tego obiegu",
			heat_unknown: "wtyczka nie widzi, czy ten obieg bierze ciepło",
			legend_hot: "gorąca woda",
			legend_mixed: "zmieszana",
			legend_return: "powrót",
			legend_idle: "niepodgrzana",
			legend_heat_unknown: "wtyczka nie wie, czy woda jest grzana",
			legend_moving: "białe kreski — woda płynie · zielone — pompa lub zawór pracuje",
			legend_no_pump: "Brak sygnału pompy: woda płynie tylko, gdy palnik pali: do obiegów z otwartym pokojem lub na c.w.u., jeśli wiadomo, dokąd. Wybierz go w Ustawieniach → Ogrzewanie i obiegi → Pompa pracuje (Ustawienia zaawansowane).",
			legend_no_pump_relay: "Brak sygnału pompy: woda płynie tylko, gdy palnik pali: do obiegów z otwartym pokojem lub na c.w.u., jeśli wiadomo, dokąd. Przy przekaźniku pole Pompa pracuje (Ustawienia zaawansowane) pojawi się, gdy odczytujesz kocioł przez inną integrację.",
			legend_pump_unknown: "Sygnał pompy jest teraz nieznany: nie rysuje się płynącej wody.",
			aria: "Instalacja: {status}. Ciepło biorą obiegi: {circuits}.",
			nobody: "żaden",
			mixing_warning: "{name}: {text}",
			circuit_supply: "zasilanie {value}",
			circuit_return: "powrót {value}"
		},
		mixing: {
			state_off: "sterowanie go nie prowadzi",
			state_recognition: "rozpoznanie: na razie nic nowego nie wysyła",
			state_idle: "zamknięty: żaden pokój tego obiegu nie prosi o ciepło",
			state_safety: "zawór zamknięty dla bezpieczeństwa",
			state_regulating: "reguluje",
			state_held: "wstrzymany: kocioł teraz nie grzeje",
			state_full_open: "otwarty w pełni, wciąż poniżej zadanej",
			state_no_value: "regulator nie przyjmuje żadnej wartości do najwyższej temperatury obiegu",
			safety_too_hot: "zawór zamknięty dla bezpieczeństwa: woda zmieszana za gorąca",
			safety_sensor_lost: "zawór zamknięty dla bezpieczeństwa: utracony czujnik wody zmieszanej",
			not_closing: "zawór się nie zamyka: woda kotła ograniczona do najwyższej temperatury tego obiegu",
			drive_failed: "ostatnie polecenie do zaworu nie przeszło",
			mixed: "zmieszana {value}",
			command_target: "wysłana zadana {value}",
			command_position: "zawór otwarty {value}",
			short_off: "nie prowadzi",
			short_recognition: "rozpoznanie",
			short_idle: "zamknięty",
			short_safety: "zamknięty dla bezpieczeństwa",
			short_regulating: "reguluje",
			short_held: "wstrzymany",
			short_full_open: "otwarty w pełni",
			short_no_value: "brak wartości",
			own_curve: "własna krzywa: nachylenie {slope} · przesunięcie {shift}",
			own_curve_max: "własna krzywa: nachylenie {slope} · przesunięcie {shift} · do {max}",
			own_fixed: "stała woda {value}",
			own_fixed_max: "stała woda {value} · do {max}",
			main_curve: "krzywa główna: nachylenie {slope} · przesunięcie {shift}",
			kind: "zawór mieszający",
			mixed_label: "Woda zmieszana",
			setpoint_label: "Zadana",
			supply_label: "Zasilanie",
			return_label: "Powrót"
		},
		second_circuit: {
			target: "mieszany przez kocioł · zadana {value}",
			read_back: "jego urządzenie zgłasza {value}",
			phase_not_held: "sterowanie go nie ustawia",
			phase_waiting: "czeka, aż urządzenie przyjmie zadaną",
			phase_heating: "włączony",
			phase_idle: "wyłączony: teraz bez ciepła dla tego obiegu",
			phase_out_of_reach: "jego urządzenie jest poza zasięgiem",
			phase_giving_back: "w trakcie oddawania",
			phase_given_back: "oddany",
			lost: "oddany: wtyczka nie ustawia już wody tego obiegu; zobacz jego alarm"
		},
		water_source: {
			title: "Dla kogo jest woda z kotła",
			main: "krzywa główna",
			floor: "{name}: podłogówka",
			calling: "Woda z kotła według: {groups}. Na tej wodzie wołają teraz: {rooms}.",
			calling_itself: "Woda z kotła według: {groups}. Obieg sam prosi o ciepło.",
			held: "Woda z kotła według: {groups}. Żaden pokój tam teraz nie woła; woda jest trzymana po ostatnim wołaniu z: {rooms}.",
			held_no_rooms: "Woda z kotła według: {groups}. Żaden pokój tam teraz nie woła; woda jest jeszcze chwilę trzymana.",
			nobody: "Teraz żadne wołanie nie ustala wody z kotła; woda czeka.",
			second_alone: "Kocioł grzeje tylko obieg, który sam miesza: {name}, zadana {value}. Pozostałe obiegi teraz nie dostają ciepła.",
			second_alone_no_value: "Kocioł grzeje tylko obieg, który sam miesza: {name}. Pozostałe obiegi teraz nie dostają ciepła.",
			second_alone_waiting: "Grzać ma tylko obieg, który kocioł sam miesza: {name}. Jego urządzenie nie przyjęło jeszcze zadanej.",
			unknown_rooms: "VT nie podaje danych dla: {rooms}.",
			in_use: "{name} · teraz w użyciu",
			floor_setting: "pokoje z podłogówką — {setting}",
			set_calling: "woda z kotła jest teraz ustawiona dla niego",
			set_calling_floor: "woda z kotła jest teraz ustawiona dla jego podłogówki",
			set_held: "woda z kotła jest jeszcze trzymana dla niego, po ostatnim wołaniu",
			set_held_floor: "woda z kotła jest jeszcze trzymana dla jego podłogówki, po ostatnim wołaniu",
			brief_calling: "woda ustawiona dla niego",
			brief_calling_floor: "woda dla podłogówki",
			brief_held: "woda trzymana dla niego",
			brief_held_floor: "trzymana dla podłogówki"
		},
		boiler_setpoint: {
			title: "Co pokazuje temperatura wody kotła",
			raised: "Kocioł pokazuje cieplejszą wodę, niż ma ustawioną: sterowanie raz prosi o {value}, żeby zobaczyć, czy kocioł za tym idzie. To trwa kilka minut.",
			raised_plain: "Kocioł pokazuje cieplejszą wodę, niż ma ustawioną: sterowanie raz prosi o jeszcze cieplejszą, żeby zobaczyć, czy kocioł za tym idzie. To trwa kilka minut.",
			returning: "Kocioł przyjął cieplejszą wodę, o którą sterowanie raz poprosiło: sterowanie znów prosi o swoją temperaturę wody i patrzy, co kocioł trzyma.",
			lowest: "Kocioł nie schodzi poniżej własnej najniższej temperatury wody, {value}; sterowanie prosi o chłodniejszą wodę i działa dalej."
		},
		sent_setpoint: {
			off: "Ogrzewanie jest teraz wyłączone: kocioł nie jest wezwany do grzania.",
			ramp: "Nastawa dochodzi do {target} stopniowo, najwyżej o {rate} na minutę.",
			ramp_plain: "Nastawa dochodzi do {target} stopniowo."
		},
		curve: {
			title: "Krzywa grzewcza",
			preview: "Podgląd zmian",
			preview_close: "Zamknij podgląd",
			where: "Gdzie jesteśmy",
			where_detail: "na zewnątrz, jak odczytuje krzywa → woda",
			where_none: "Woda nie jest jeszcze ustalona.",
			where_off: "Sterowanie wyłączone: {text}.",
			where_not_setting: "Sterowanie nie ustawia teraz wody: {text}.",
			where_curve: "krzywa daje {water} przy {outdoor}",
			where_boiler: "kocioł sam ustawia {water}",
			where_mixing: "{name}: {water}",
			no_curve: "Sterowanie nie ustawia tu wody, więc nie ma krzywej.",
			legend_now: "gdzie jesteśmy",
			legend_boiler: "woda kotła teraz",
			legend_days: "ostatnie 7 dni",
			legend_days_boiler: "woda kotła, ostatnie 7 dni",
			legend_saved: "zapisana",
			legend_draft: "robocza",
			legend_mixing: "{name}: własna woda",
			legend_mixing_fixed: "{name}: stała {value}",
			axis: "Temperatura na zewnątrz ({unit}), cieplej w prawo — w górę: woda ({unit})",
			highest: "najwyższa {value}",
			lowest: "najniższa {value}",
			lowest_none: "najniższa —: wpisz wartość z instrukcji kotła",
			lowest_missing: "Najniższa woda: wpisz wartość z instrukcji kotła.",
			design_point: "Woda przy największym mrozie",
			limits: "Najniższa / najwyższa woda",
			mixing_fixed: "stała {value}",
			mixing_curve: "nachylenie {slope} · przesunięcie {shift}",
			mixing_max: "do {value}",
			preview_hint: "Zmiany są rysowane przed zapisem: przerywana linia to zapisana krzywa, ciągła to nowa.",
			handle: "Woda przy największym mrozie: {outdoor} na zewnątrz, woda {water}. Strzałki w górę i w dół zmieniają nachylenie.",
			preview_effect: "Przy {outdoor} na zewnątrz: woda {saved} → {draft}.",
			preview_note: "Nic nie zmienia się w kotle, dopóki nie zapiszesz.",
			reset: "Wróć do zapisanych wartości",
			loading_error: "Nie udało się odczytać krzywej: {message}",
			problem: {
				invalid_curve: "Z tych wartości nie da się zrobić krzywej.",
				out_of_range: "wartość jest poza tym, co przyjmują ustawienia.",
				needs_settings: "ustawienia potrzebują przy tym zapisie Ciebie — otwórz je, żeby dokończyć.",
				other: "ustawienia odmówiły ({key})."
			},
			save: "Zapisz",
			save_title: "Zapisać te zmiany?",
			save_body: "Ustawienia wtyczki je sprawdzą i zapiszą, a potem wtyczka raz się przeładuje.",
			save_point: "Woda przy największym mrozie",
			saving: "Zapisywanie…",
			saved: "Zapisano: wtyczka przeładowuje ustawienia.",
			refused: "Nie zapisano: {reason}",
			open_settings: "Otwórz ustawienia wtyczki",
			admin_only: "Te wartości może zapisać tylko administrator.",
			pace: "Jak szybko działa sterowanie",
			param: {
				slope: "Nachylenie",
				shift: "Przesunięcie",
				ramp_k_per_min: "Rampa nastawy",
				decision_interval_min: "Odstęp decyzji"
			},
			help: {
				slope: "O ile cieplejsza jest woda na każdy stopień chłodniej na zewnątrz. Za strome marnuje gaz; za płaskie zostawia pokoje zimne w mrozy.",
				shift: "Przesuwa całą krzywą w górę albo w dół o tyle samo przy każdej temperaturze na zewnątrz. Za wysoko marnuje gaz; za nisko zostawia pokoje zimne.",
				ramp_k_per_min: "Jak szybko nastawa idzie za krzywą, w górę i w dół, w {unit} na minutę. Gdy zaczyna wołać obieg, który potrzebuje cieplejszej wody, nastawa od razu dochodzi prawie do niej. Za szybko daje skoki mocy palnika; za wolno pokoje nagrzewają się późno.",
				decision_interval_min: "Jak często wtyczka od nowa ustala temperaturę wody, w minutach. Za krótko często zmienia wodę; za długo późno idzie za pogodą."
			},
			which: "Zmieniana krzywa",
			which_main: "Główna",
			help_mixing: {
				slope: "O ile cieplejsza jest woda tego obiegu na każdy stopień chłodniej na zewnątrz. Podnoś powoli, jeśli jego pokoje marzną w mrozy; za strome daje za ciepłą podłogę w mróz, choć i tak ogranicza ją najwyższa woda.",
				shift: "Przesuwa całą krzywą tego obiegu w górę albo w dół o tyle samo przy każdej temperaturze na zewnątrz. Podnieś, jeśli jego pokoje marzną także w łagodną pogodę."
			},
			legend_mixing_draft: "{name}: robocza",
			param_mixing: "{name}: {param}",
			preview_effect_mixing: "{name} przy {outdoor} na zewnątrz: woda {saved} → {draft}."
		},
		timeline: {
			hint: "Przewiń albo odtwórz: kafelki, schemat, krzywa i modulacja pokażą tamtą chwilę. Dotknij nazwy, by ukryć jej linię.",
			hint_alone: "Przewiń albo odtwórz: wykresy, stany kotła i legendy pokażą tamtą chwilę. Dotknij nazwy, by ukryć jej linię.",
			play: "Odtwórz",
			pause: "Zatrzymaj",
			now: "Teraz",
			slider: "Pokazana chwila",
			legend_setpoint: "zadana",
			legend_flow: "zasilanie",
			legend_return: "powrót",
			legend_dhw: "ciepła woda",
			legend_dhw_setpoint: "zadana ciepłej wody",
			legend_dhw_charge: "grzanie ciepłej wody",
			chart_water: "Woda kotła",
			chart_hot_water: "Ciepła woda",
			chart_work: "Praca kotła",
			axis_now: "teraz",
			lane_demand: "VT woła o ciepło",
			lane_flame: "płomień",
			lane_ch: "ogrzewanie",
			lane_dhw: "ciepła woda",
			lane_on: "wł.",
			lane_off: "wył.",
			loading: "Wczytywanie historii…",
			no_history: "Brak historii: recorder nie zapisuje tych encji.",
			error: "Nie udało się odczytać historii: {message}",
			legend_mixed: "woda zmieszana",
			legend_safety: "zawór zamknięty dla bezpieczeństwa",
			lane_mixing: "{name}: zawór",
			chart_circuit: "{name}: woda obiegu"
		},
		tabs: {
			overview: "Przegląd",
			burner: "Palnik",
			label: "Widoki strony",
			use: "Zużycie",
			analyses: "Analizy",
			journal: "Dziennik",
			status: "Stan i alarmy"
		},
		burner: {
			starts_per_hour: "Starty na godzinę",
			starts_per_hour_detail: "ogrzewanie, ostatnie 24 h",
			median_burn: "Typowe palenie",
			median_burn_detail: "mediana palenia ogrzewania",
			short_burn_share: "Krótkie palenia",
			short_burn_share_detail: "palenia ogrzewania krótsze niż {value} min",
			under_3_min: "poniżej 3 min: {value} %",
			too_few_burns: "za mało pełnych paleń, by ocenić: {count} (co najmniej {least})",
			counted: "Kafelki liczą tylko palenia ogrzewania; typowe i krótkie palenia tylko pełne, bo palenie ucięte przez pokazany czas albo przez przerwę w zapisie kotła, np. restart Home Assistanta, nie ma prawdziwej długości. Starty ogrzewania: {starts} · pełne palenia ogrzewania: {complete} · palenia na osi czasu, każdego rodzaju: {shown}, z tego zaczęte przed pokazanym czasem: {before}.",
			counted_days: "Kafelki liczą tylko palenia ogrzewania; typowe i krótkie palenia tylko pełne. Starty ogrzewania: {starts} · pełne palenia ogrzewania: {complete}.",
			burner_hours: "Godziny palnika",
			burner_hours_detail: "ogrzewanie, ostatnie 24 h",
			heating_shown: "ogrzewanie, w pokazanym czasie",
			condensing_share: "Kondensacja",
			condensing_share_detail: "czasu palenia ogrzewania z powrotem poniżej {return}",
			timeline: "Palenia",
			heat: "ogrzewanie",
			dhw: "ciepła woda",
			unknown: "nieznany rodzaj",
			burn: "{from}–{to} · {minutes} min · {kind}",
			summary: "{range}: palenia {count} — ogrzewanie {heat}, ciepła woda {dhw}, nieznany rodzaj {unknown}.",
			lengths: "Jak długo trwały palenia ogrzewania",
			lengths_hint: "Pełne palenia z pokazanego czasu według długości; krótkie marnują gaz i zużywają palnik.",
			cut_left_out: "Pominięte palenia ogrzewania, bo ich długość nie jest znana: {parts}.",
			cut_by_window: "ucięte przez pokazany czas: {count}",
			cut_by_gap: "ucięte przez przerwę w zapisie kotła, np. restart Home Assistanta: {count}",
			short: "krótkie (poniżej {value} min): {count}",
			minutes: "minuty",
			count: "{label} min: {count}",
			as_of: "Tak, jak widzi je analiza monitora z {time}.",
			worked_out: "Wyliczone o {time} według reguł monitora.",
			none: "Brak paleń w pokazanym czasie.",
			no_analysis: "Monitor nie przeanalizował jeszcze paleń.",
			loading: "Wczytuję palenia…",
			error: "Nie udało się odczytać paleń: {message}",
			by_day: "Dzień po dniu",
			by_day_hint: "Ogrzewanie, z dziennych podsumowań wtyczki; dziś do tej chwili, bledsze. Wybierz dzień, żeby zobaczyć jego palenia.",
			day_starts: "Starty",
			day_short: "Krótkie palenia (poniżej {value} min)",
			day_mean: "Średnie palenie (min)",
			day_button: "{day}: startów {starts}, krótkich paleń {short}, średnie palenie {mean} min. Pokaż jego palenia.",
			day_none: "{day}: brak podsumowania. Pokaż jego palenia.",
			day_missing: "Dzień bez słupków nie ma podsumowania: wtyczka go nie zachowała, na przykład bo wtedy nie działała."
		},
		range: {
			label: "Zakres czasu",
			last_24h: "Ostatnie 24 h",
			today: "Dziś",
			yesterday: "Wczoraj",
			days_7: "7 dni",
			days_14: "14 dni",
			own: "Wybierz dni",
			from: "Od",
			to: "Do",
			show: "Pokaż",
			own_hint: "Dzień po dniu, do {days} dni wstecz.",
			live: "Na bieżąco",
			heading: {
				last_24h: "Ostatnie 24 h",
				today: "Dziś",
				yesterday: "Wczoraj",
				days_7: "Ostatnie 7 dni",
				days_14: "Ostatnie 14 dni",
				days: "{from} – {to}"
			},
			refused: {
				window_reversed: "Zakres kończy się, zanim się zaczyna.",
				window_too_long: "Zakres jest dłuższy niż {days} dni, które przechowuje wtyczka.",
				window_outside: "Zakres leży poza ostatnimi {days} dniami, które przechowuje wtyczka."
			}
		},
		use: {
			gas_per_degree_day: "Gaz na stopniodzień",
			gas_per_degree_day_detail: "ostatnie 7 dni — z licznika gazu albo oszacowane",
			degree_days: "Stopniodni",
			degree_days_detail: "ostatnie 7 dni: o ile stopni na dworze było zimniej niż próg grzania, dzień po dniu, zsumowane",
			degree_days_detail_threshold: "ostatnie 7 dni: o ile stopni na dworze było zimniej niż próg grzania (teraz {threshold}), dzień po dniu, zsumowane",
			weeks: "Gaz na stopniodzień — 12 tygodni",
			weeks_hint: "Gaz na każdy stopień chłodu, tydzień po tygodniu; niżej znaczy lepiej.",
			week: "Tydzień od {date}: {value}",
			week_none: "Tydzień od {date}: {why}",
			week_band: "Tydzień od {date}: {value} (prawdopodobnie {low}–{high})",
			why: {
				no_week: "jeszcze nieznane — podsumowania dni przybywają dzień po dniu",
				days: "jeszcze nieznane — potrzeba 7 pełnych dni danych",
				gas: "nieznane — w któryś dzień brak odczytu gazu i oszacowania",
				degree_days: "nieznane — w któryś dzień brakuje temperatury zewnętrznej",
				mild: "nieznane — dni były za ciepłe, żeby je porównać",
				other: "teraz nieznane — monitor nie ma wartości z ostatnich 7 dni"
			},
			weeks_none: "Jeszcze żadnego tygodnia: podsumowania dni przybywają dzień po dniu.",
			change: "Zużycie wobec wczoraj",
			change_hint: "Skąd wzięła się różnica.",
			total: "{sign}{value} {unit} ({percent})",
			less: "mniej",
			more: "więcej",
			weather: "Pogoda",
			dhw: "Ciepła woda",
			settings: "Temperatury w pokojach",
			other: "Reszta",
			normal: "w granicach zwykłej zmienności dzień do dnia",
			not_judged: "nie oceniono",
			no_report: "Jeszcze bez raportu: potrzebuje dwóch dni danych.",
			error: "Nie udało się odczytać zużycia: {message}"
		},
		checks: /* @__PURE__ */ JSON.parse("{\"diagnosis_title\":\"Diagnoza kotła\",\"history\":\"Historia\",\"not_known\":\"Nieznany\",\"since\":\"Obserwacja od {date}\",\"since_read_back\":\"Obserwacja od {date}; zachowane dni sprzed niej ({count}) odczytano z historii Home Assistanta.\",\"under_control\":\"dni pod sterowaniem: {count}\",\"diagnosis_hint\":\"Liczby samego kotła, ze sterowaniem i bez: co każda znaczy i czy jest w porządku, czy warto się przyjrzeć. Liczą się tylko palenia na ogrzewanie.\",\"split_guessed\":\"Nie wskazano sygnału ciepłej wody, więc to, które palenia grzały ciepłą wodę, jest zgadywane.\",\"provisional\":\"Wstępna: pewna od 21 dni z ogrzewaniem i 60 % sezonu grzewczego\",\"provisional_days_without_bands\":\"Wstępna: część dni odczytano z historii Home Assistanta bez godzin grzania według temperatury na zewnątrz, więc nie wiadomo jeszcze, ile sezonu grzewczego widać.\",\"provisional_season_not_seen\":\"Wstępna: dotąd widać mniej niż 60 % sezonu grzewczego.\",\"provisional_too_few_days\":\"Wstępna: dotąd mniej niż 21 dni z ogrzewaniem.\",\"heating_days\":\"dni z ogrzewaniem: {count}\",\"season_unseen\":\"jeszcze niewidziane: {value} sezonu grzewczego ({reference})\",\"reference_average_climate\":\"przeciętny sezon europejski\",\"reference_own_year\":\"własny rok tego domu\",\"under_3_min\":\"poniżej 3 min: {value}\",\"under_10_min\":\"palenia poniżej 10 min: {value}\",\"mean_return\":\"średni powrót {value}\",\"mean_return_days\":\"średni powrót {value} (dni: {days})\",\"span_window\":\" (dni: {days})\",\"method_season\":\"Ważone do całego sezonu grzewczego według temperatury na zewnątrz.\",\"method_plain\":\"Bez ważenia do sezonu: część tych dni odczytano z historii Home Assistanta, bez godzin grzania według temperatury na zewnątrz.\",\"last_24h\":\"w ostatnich 24 h: {value} na godzinę\",\"sizing\":\"Kocioł a dom\",\"sizing_min\":\"najmniejsza moc {value} kW\",\"sizing_max\":\"największa moc {value} kW\",\"sizing_load\":\"dom potrzebuje około {value} kW przy {outdoor} (obciążenie projektowe)\",\"sizing_fits\":\"Najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: dobrze dobrana (za duża od {large}).\",\"sizing_too_large\":\"Najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: za duża na łagodne dni (od {large}).\",\"breaks_title\":\"Przerwy według temperatury na zewnątrz\",\"breaks_hint\":\"Każde zgaśnięcie płomienia w ostatnich dniach ({days}) według tego, co zakończyło palenie, przy ówczesnej temperaturze na zewnątrz. Palenie: godziny z płomieniem przy takiej pogodzie. Zgasł: płomień zgasł, choć ciepło było jeszcze wzywane.\",\"breaks_band\":\"Na zewnątrz\",\"breaks_burning\":\"Palenie\",\"breaks_rest\":\"Odpoczynki\",\"breaks_cycling_rooms_short\":\"Zgasł, pomieszczenia niedogrzane\",\"breaks_cycling_at_setpoint\":\"Zgasł, pomieszczenia w nastawie\",\"breaks_short_gap\":\"Krótkie przerwy wezwania\",\"breaks_hot_water\":\"Ciepła woda\",\"breaks_hours\":\"{value} h\",\"breaks_range\":\"od {low} do {high}\",\"breaks_no_outdoor\":\"nieznana\",\"breaks_crossover\":\"◆ obejmuje {crossover}: powyżej dom potrzebuje mniej niż najmniejszy płomień kotła.\",\"breaks_not_told\":\"Nieustalone: {count}\",\"breaks_restart\":\"przez restart Home Assistanta: {count}\",\"breaks_interface_restart\":\"przez restart interfejsu kotła: {count}\",\"kind_problem\":\"warto się przyjrzeć\",\"kind_info\":\"informacja\",\"kind_missing\":\"nie sprawdzono\",\"kind_data\":\"potrzeba jeszcze danych\",\"kind_fine\":\"w porządku\",\"why_monitored_days\":\"{value} z {limit} potrzebnych dni.\",\"why_heating_burns\":\"{value} z {limit} potrzebnych paleń c.o.\",\"why_no_burner_signal\":\"Bez sygnału włączenia i wyłączenia palnika nie da się policzyć paleń. Wskaż go w ustawieniach.\",\"why_checks_made\":\"Udało się zrobić tylko {value} ze sprawdzeń poniżej; żeby uznać, że kocioł jest w porządku, potrzeba {limit}.\",\"why_frequent_starts\":\"Starty na godzinę grzania{span}: {value} — często powyżej {limit}. Każdy start kosztuje trochę paliwa i zużywa kocioł.\",\"why_some_starts\":\"Starty na godzinę grzania{span}: {value} — mało do {limit}, często powyżej {upper}.\",\"why_few_starts\":\"Starty na godzinę grzania{span}: {value} — mało do {limit}.\",\"why_start_loss_high\":\"Około {value} paliwa idzie na rozruchy i wyłączenia{span}: dużo od {limit}. Krótkie palenia ocenia się po tej stracie.\",\"why_start_loss_low\":\"Około {value} paliwa idzie na rozruchy i wyłączenia{span}: mało poniżej {limit}. Krótkie palenia ocenia się po tej stracie.\",\"why_low_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: mało poniżej {limit}. Chłodniejsza woda oszczędza paliwo.\",\"why_some_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: dobrze od {upper} dla tego paliwa.\",\"why_good_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: dobrze od {limit} dla tego paliwa.\",\"why_condensing_unknown\":\"Nie wskazano temperatury powrotu albo jest jej jeszcze za mało.\",\"why_load_rounds\":\"Powyżej około {crossover} dom potrzebuje mniej niż najmniejszy płomień kotła ({power}), więc kocioł grzeje z przerwami: {value} czasu grzania w zachowanych dniach ({season}).\",\"why_load_often_below_min_power\":\"W ostatnich dniach kocioł gasł przy wezwaniu głównie powyżej tej temperatury. To w porządku, dopóki palenia są długie: tu średnio około {burn} każde w ostatnich dniach ({window}).\",\"why_load_below_min_fast_cycles\":\"W ostatnich dniach kocioł gasł przy wezwaniu głównie powyżej tej temperatury, a palenia są krótkie: średnio około {burn} każde w ostatnich dniach ({window}), przy częstych startach albo dużej stracie paliwa na starty.\",\"why_load_below_min_room_control\":\"Ale w ostatnich dniach większość przerw dało sterowanie w pomieszczeniach: pomieszczenia były ciepłe albo wezwanie przerwało się w jednym okresie sterowania. To nie łagodne dni.\",\"why_load_below_min_warm_water\":\"Ale w ostatnich dniach kocioł gasł głównie sam, gdy ciepło było potrzebne, a pomieszczenia miały swoją nastawę, w tej temperaturze lub niżej, gdzie mógłby dopasować się do domu: woda jest cieplejsza, niż pomieszczenia odbierają. Krzywa grzewcza może być ustawiona za wysoko.\",\"why_load_below_min_cold_water\":\"Ale w ostatnich dniach kocioł gasł głównie sam, gdy ciepło było potrzebne, a któreś pomieszczenie było niedogrzane: woda jest za zimna, by kocioł pracował bez przerw. Przy tej temperaturze wody grzejniki nie odbiorą najmniejszego płomienia kotła. Zobacz czujnik Minimalna temperatura zasilania na łagodne dni.\",\"why_load_below_min_warm_water_main_curve\":\"Ale w ostatnich dniach kocioł gasł głównie sam na wodzie krzywej głównej, gdy ciepło było potrzebne, a jej pomieszczenia miały swoją nastawę, w tej temperaturze lub niżej, gdzie mógłby dopasować się do domu: ta woda jest cieplejsza, niż jej pomieszczenia odbierają. Krzywa główna może być ustawiona za wysoko.\",\"why_load_below_min_cold_water_main_curve\":\"Ale w ostatnich dniach kocioł gasł głównie sam na wodzie krzywej głównej, gdy ciepło było potrzebne, a któreś z jej pomieszczeń było niedogrzane: ta woda jest za zimna, by kocioł pracował bez przerw. Przy tej temperaturze wody grzejniki nie odbiorą najmniejszego płomienia kotła. Zobacz czujnik Minimalna temperatura zasilania na łagodne dni.\",\"why_load_below_min_cause_unknown\":\"Nie wiadomo, co kończyło palenia w ostatnich dniach: wezwanie ciepła nie było zapisane albo żadna przyczyna nie przeważa.\",\"why_load_below_min_large_boiler\":\"Jego najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: za duży na łagodne dni (od {large}).\",\"why_load_sometimes_below_min_power\":\"Czasem: rzadko poniżej {limit}, często od {upper}.\",\"why_load_rarely_below_min_power\":\"Rzadko: poniżej {limit}.\",\"why_load_unknown\":\"Potrzebne: najmniejsza moc kotła, temperatura zewnętrzna oraz zmierzone straty ciepła i próg grzania domu.\",\"load_waits\":\"Czekam na pomiar domu: {progress}.\",\"load_waits_accuracy\":\"Czekam na pomiar domu: nie jest jeszcze dość pewny (dni grzania: {days}). Pomogą kolejne dni, chłodniejsze i cieplejsze.\",\"load_waits_reset\":\"Dni sprzed resetu {date} się nie liczą.\",\"alarms\":\"Alarmy\",\"alarms_count\":\"aktywne: {active} z {all}\",\"no_alarm\":\"Żaden alarm ani ostrzeżenie nie jest aktywne.\",\"clear\":\"W porządku: {count}\",\"not_applicable\":\"Nie dotyczy: {count}\",\"alarms_hint\":\"Wybierz jeden, by zobaczyć jego historię. Alarmy obserwacji tylko informują: nigdy nie zmieniają sterowania.\",\"outdoor_silent_sensors\":\"Milczy: {names}\",\"outdoor_silent_rooms\":\"Pokoje ograniczone przez VT: {names}\",\"outdoor_silent_no_rooms\":\"VT nie ograniczył jeszcze żadnego pokoju\",\"shortfall_recent_readings\":\"spokojne odczyty z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_readings\":\"spokojne odczyty sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"shortfall_recent_pauses\":\"przerwy palnika w trakcie wezwania z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_pauses\":\"przerwy palnika w trakcie wezwania sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"shortfall_recent_samples\":\"próbki z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_samples\":\"próbki sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"severity_alarm\":\"Alarm\",\"severity_warning\":\"Ostrzeżenie\",\"severity_unknown\":\"Nieznany\",\"severity_not_applicable\":\"Nie dotyczy\",\"severity_clear\":\"W porządku\",\"signals\":\"Sygnały\",\"link_on\":\"Łącze z kotłem działa\",\"link_off\":\"Łącze z kotłem utracone\",\"signal_ok\":\"Działa\",\"signal_stale\":\"Długo bez odczytu\",\"signal_unavailable\":\"Niedostępny\",\"signal_not_mapped\":\"Nieprzypisany\",\"no_signal\":\"Żaden sygnał nie jest przypisany.\",\"not_mapped\":\"Nieprzypisane: {names}\",\"building\":\"Budynek\",\"building_hint\":\"Wartości domu, które wtyczka mierzy sama. Niczego się tu nie wpisuje.\",\"entered\":\"wpisana {value}\",\"measured\":\"zmierzona {value}, pewność {confidence} %\",\"measured_range\":\"zmierzona {value} (prawdopodobnie {from}–{to}), pewność {confidence} %\",\"not_measured\":\"jeszcze niezmierzona\",\"mismatch\":\"Wpisana i zmierzona się różnią\",\"admin_only\":\"Tylko administrator może zresetować zmierzoną wartość albo cofnąć reset.\",\"reset\":\"Zresetuj\",\"cancel\":\"Anuluj\",\"reset_failed\":\"Nie udało się zresetować wartości: {message}\",\"restore\":\"Cofnij reset\",\"restore_failed\":\"Nie udało się cofnąć resetu: {message}\",\"reset_on\":\"Reset: {date}\",\"reset_confirm_loss\":\"Zmierzona strata ciepła zostaje odłożona na bok i brane są pod uwagę tylko dni od teraz. Pierwsza, przybliżona wartość wróci najwcześniej po 3 dniach grzania; wartość, której używa wtyczka — najwcześniej po 3 tygodniach grzania, często później. Do tego czasu diagnoza nie sprawdzi łagodnych dni. Sterowanie i ustawienia się nie zmieniają. Możesz to cofnąć przez rok.\",\"reset_confirm_threshold\":\"Zmierzony próg grzania zostaje odłożony na bok i brane są pod uwagę tylko dni od teraz. Pierwsze, przybliżone oszacowanie wróci najwcześniej po 3 dniach grzania; wartość, której używa wtyczka — najwcześniej po 3 tygodniach grzania, często później. Do tego czasu obowiązuje próg domyślny, także w stopniodniach. Sterowanie i ustawienia się nie zmieniają. Możesz to cofnąć przez rok.\",\"restore_confirm\":\"Dni grzania sprzed resetu będą znów brane pod uwagę: {before}, oraz {since} od {date}. Nie cofaj, jeśli dom się od tego czasu zmienił: ocieplenie, okna, rozbudowa.\",\"restore_confirm_plain\":\"Dni grzania sprzed resetu będą znów brane pod uwagę, razem z tymi od resetu. Nie cofaj, jeśli dom się od tego czasu zmienił: ocieplenie, okna, rozbudowa.\",\"early_range_accuracy\":\"prawdopodobnie {from}–{to} (±{accuracy} %)\",\"early_range\":\"prawdopodobnie {from}–{to}\",\"early_accuracy\":\"±{accuracy} %\",\"early_shown_only\":\"tylko do wglądu, nic jeszcze z tego nie korzysta\",\"early_threshold\":\"na razie dni wskazują około {value}, ±{accuracy}\",\"early_threshold_plain\":\"na razie dni wskazują około {value}\",\"early_threshold_usual\":\"Opiera się głównie na tym, co zwykle w domach: dni jest jeszcze mało.\",\"progress_days\":\"{days} z {needed} dni grzania\",\"progress_spread\":\"na zewnątrz {spread} z {needed} {unit} różnicy\",\"progress_first_value\":\"{days} z {first} dni grzania na pierwszą wartość; wtyczka używa jej od {needed} dni\",\"progress_first_value_plain\":\"{days} z {first} dni grzania na pierwszą wartość\",\"progress_first_threshold\":\"{days} z {first} dni grzania, zanim dni wskażą próg\",\"progress_too_mild\":\"Dni grzania do tej pory: {days}; pogoda była za łagodna albo za równa na pierwszą wartość\",\"progress_waits_spread\":\"Potrzeba chłodniejszych albo cieplejszych dni.\",\"progress_waits_accuracy\":\"Pomiar nie jest jeszcze dość pewny: pomogą kolejne dni, chłodniejsze i cieplejsze.\",\"cutoff_title\":\"Odcięcie zewnętrzne\",\"cutoff_holding\":\"Wstrzymuje centralne ogrzewanie: na zewnątrz jest cieplej niż próg.\",\"cutoff_would_hold\":\"Wstrzymałoby centralne ogrzewanie, ale sterowanie nie prowadzi teraz kotła.\",\"cutoff_below\":\"Nie wstrzymuje: na zewnątrz nie jest dość ciepło.\",\"cutoff_no_live_reading\":\"Nie wstrzymuje: brak bieżącego odczytu temperatury zewnętrznej, więc ogrzewanie idzie za VT.\",\"cutoff_invalid\":\"Nie wstrzymuje: zapisanego progu lub pasma nie da się użyć. Ustaw je ponownie w ustawieniach.\",\"cutoff_threshold\":\"próg {value}\",\"cutoff_band\":\"pasmo {value}\",\"cutoff_outdoors\":\"na zewnątrz {value}\",\"cutoff_source\":\"źródło: {source}\",\"cutoff_since\":\"od {time}\",\"cutoff_hint\":\"Gdy VT woła, a na zewnątrz jest cieplej niż próg, sterowanie wstrzymuje centralne ogrzewanie. Puszcza, gdy zrobi się chłodniej o więcej niż pasmo. Ustawia się je w ustawieniach, w „Trybie sterowania”.\",\"valves_title\":\"Otwarte zawory\",\"valves_holding\":\"Grzanie czeka: za mało otwartych zaworów.\",\"valves_held\":\"Za mało otwartych zaworów: gdyby teraz zawołano o ciepło, grzanie by czekało.\",\"valves_small\":\"Grzanie czeka: pokój za mały na samodzielne grzanie czeka na inne.\",\"valves_small_held\":\"Poza pokojami za małymi na samodzielne grzanie otwarte jest za mało: gdyby teraz zawołano o ciepło, grzanie by czekało.\",\"valves_locked\":\"Grzanie zablokowane: nie da się odczytać zaworu, więc liczy się jako zamknięty.\",\"valves_locked_unread\":\"Grzanie zablokowane: wtyczka nie wie, czy jakiś zawór jest otwarty.\",\"valves_cutoff\":\"Ogrzewanie wstrzymuje teraz odcięcie zewnętrzne, nie zawory.\",\"valves_pause\":\"Ogrzewanie wstrzymuje teraz najkrótsza przerwa po grzaniu, nie zawory.\",\"valves_only_held\":\"Wołają już tylko zawory trzymane otwarte dla pompy: grzanie czeka, aż zawoła jakiś pokój.\",\"valves_open\":\"Teraz nie wstrzymuje grzania.\",\"valves_unknown\":\"Teraz nie wiadomo.\",\"valves_sum\":\"otwarcia razem {value} %\",\"valves_start\":\"start od {value} %\",\"valves_stop\":\"stop poniżej {value} %\",\"valves_not_read\":\"zawory, których nie da się odczytać: {count}\",\"valves_would_start\":\"ruszyłoby teraz na wezwanie VT\",\"valves_would_not_start\":\"nie ruszyłoby teraz na wezwanie VT\",\"valves_lifted\":\"Otwarcie: {sum} %. Limity teraz nie obowiązują: blisko zamarzania ({rooms}).\",\"valves_lifted_plain\":\"Limity teraz nie obowiązują: blisko zamarzania ({rooms}).\",\"valves_hint\":\"Grzanie rusza dopiero, gdy otwarcia wszystkich zaworów razem sięgną sumy startu, i trwa, dopóki nie zostaną poniżej sumy stopu przez ustawiony czas. Zawór, którego nie da się odczytać, liczy się jako zamknięty. Blisko zamarzania pokój, który prosi o ciepło, może zdjąć te limity. Ustawia się to w ustawieniach: w „Trybie sterowania” i w zakładce „Pokoje i limity”.\",\"valves_lock_rooms\":\"Pokoje, których to dotyczy: {names}\",\"valves_lock_valves\":\"Zawory, których nie da się odczytać: {names}\",\"valves_lock_circuits\":\"Obiegi, których drogi nie da się odczytać: {names}\",\"valve_not_closed_valves\":\"Zawory, których to dotyczy: {names}\",\"lowest_water_hint\":\"Temperatura zasilania, poniżej której grzejniki nie odbiorą minimalnej mocy kotła, więc w łagodne dni kocioł musi się raz za razem wyłączać i włączać. Wartość do rozważenia jako najniższa temperatura wody krzywej w ustawieniach; wtyczka nigdy jej sama nie ustawia.\",\"lowest_water_why\":{\"no_data\":\"Na razie bez propozycji: policzono za mało pełnych cykli grzania, by ocenić.\",\"inactive\":\"Bez propozycji: brakuje potrzebnego sygnału.\",\"good_enough\":\"Bez propozycji: większość cykli grzania trwa dość długo, więc kocioł nie wyłącza się raz za razem.\",\"not_applicable\":\"Teraz bez propozycji: nic nie grzeje albo wyższa wartość nie mieści się pod maksimum wody.\",\"short_everywhere\":\"Kocioł wyłącza się za wcześnie przy każdej temperaturze wody widzianej dość często. Zobacz przerwy w diagnozie.\",\"undecided\":\"Bez propozycji: za wiele cykli grzania nie da się ocenić, więc nie wiadomo, czy woda jest za zimna.\"},\"lowest_water_no_change\":\"Bez zmian\",\"lowest_water_counting\":\"Liczenie\",\"lowest_water_no_value\":\"Brak wartości do zaproponowania\",\"lowest_water_cannot_tell\":\"Nie da się ocenić\",\"lowest_water_undecided_band\":\"Przy {band} nie da się ocenić {undecided} z {counted} cykli: najczęściej skończyły się wcześnie, bo VT zakończył wezwanie, albo przy przymkniętych zaworach, albo nastawa wody się zmieniła.\",\"lowest_water_none\":\"Nic do zaproponowania\",\"lowest_water_good_band\":\"Przy najzimniejszej wodzie widzianej dość często, {band}, większość cykli trwa dość długo.\",\"lowest_water_counting_band\":\"{counted} z {needed} cykli przy {band}.\",\"lowest_water_estimate_at\":\"przy {outdoor} na zewnątrz, jeśli krzywa po prostu utrzymuje ciepło w pokojach przy otwartych zaworach\",\"lowest_water_estimate_if\":\"jeśli krzywa po prostu utrzymuje ciepło w pokojach przy otwartych zaworach\",\"by_trigger\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · nie wiadomo {unknown}\",\"by_trigger_interface\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po restarcie interfejsu kotła {interface} · nie wiadomo {unknown}\",\"by_trigger_hold\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po zwolnieniu przez limit otwartych zaworów {hold} · nie wiadomo {unknown}\",\"by_trigger_interface_hold\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po restarcie interfejsu kotła {interface} · po zwolnieniu przez limit otwartych zaworów {hold} · nie wiadomo {unknown}\",\"by_trigger_pause\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po najkrótszej przerwie {pause} · nie wiadomo {unknown}\",\"by_trigger_interface_pause\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po restarcie interfejsu kotła {interface} · po najkrótszej przerwie {pause} · nie wiadomo {unknown}\",\"by_trigger_hold_pause\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po zwolnieniu przez limit otwartych zaworów {hold} · po najkrótszej przerwie {pause} · nie wiadomo {unknown}\",\"by_trigger_interface_hold_pause\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po restarcie interfejsu kotła {interface} · po zwolnieniu przez limit otwartych zaworów {hold} · po najkrótszej przerwie {pause} · nie wiadomo {unknown}\",\"by_trigger_days\":\"dni: {days} — {split}\",\"cause\":\"Prawdopodobna przyczyna: {cause}. {advice}\",\"mixing_signal\":\"{name}: woda zmieszana\",\"mixing_lost\":\"Utracony\"}"),
		gateway_health: {
			title: "Kocioł i jego interfejs",
			restarts: "Restarty",
			counts: "Ostatnie 24 h: {day} · ostatnie 7 dni: {week}",
			none: "brak",
			many: "200 lub więcej",
			not_known_now: "Teraz nieznane",
			last_restart: "Ostatni restart",
			counted_since: "Liczone od {date}",
			ha_off: "Home Assistant był w tym czasie wyłączony przez {hours} h; restarty z tych godzin nie są policzone",
			failed_ignitions: "Nieudane zapłony",
			flame_losses: "Zaniki płomienia",
			own_count: "Licznik w kotle: {count}",
			count_zero: "0 może też znaczyć, że kocioł tego nie liczy",
			nothing_set_up: "Na razie nie ma czego pokazać. W ustawieniach wtyczki wybierz „Wskaźnik restartu” w „Interfejs kotła” (tylko ze sterowaniem) albo liczniki kotła w „Usterki i bezpieczeństwo” (ustawienia zaawansowane).",
			error: "Nie udało się odczytać tych danych: {message}"
		},
		journal: /* @__PURE__ */ JSON.parse("{\"title\":\"Dziennik\",\"hint\":\"Co wtyczka zdecydowała i dlaczego, z {days} dni (najwyżej {max} wpisów); przeciągnij po pasach, by przybliżyć.\",\"zoomed\":\"Od {from} do {to}.\",\"unzoom\":\"Pokaż cały czas\",\"error\":\"Nie udało się odczytać dziennika: {message}\",\"lane_control\":\"Sterowanie\",\"lane_call\":\"Wezwanie ciepła\",\"lane_water\":\"Woda\",\"lane_alarm\":\"Alarmy\",\"lane_settings\":\"Ustawienia\",\"summary\":\"Wpisy: {count}; wezwania ciepła: {calls}; alarmy: {alarms}\",\"list\":\"Wpisy\",\"filter\":\"Pokaż\",\"group_control\":\"Sterowanie\",\"group_call\":\"Wezwanie ciepła\",\"group_water\":\"Woda\",\"group_alarm\":\"Alarmy\",\"group_settings\":\"Ustawienia\",\"empty\":\"W tym czasie nic.\",\"more\":\"Pokaż więcej (zostało {count})\",\"started\":\"Wtyczka wystartowała\",\"stopped\":\"Wtyczka się zatrzymała\",\"call_on\":\"Wezwanie ciepła włączone\",\"call_off\":\"Wezwanie ciepła wyłączone\",\"water_first\":\"Woda ustawiona na {value}\",\"water\":\"Woda {value} (było {previous})\",\"circuit_need\":\"Potrzeba obiegu trzyma wodę na {value}\",\"circuit_need_end\":\"Potrzeba obiegu już nie trzyma wody\",\"delay_hold\":\"Grzanie podtrzymane przez opóźnienie włączenia VT\",\"took_over\":\"Sterowanie trzyma kocioł\",\"handed_back\":\"Sterowanie oddało kocioł\",\"hand_back_unconfirmed\":\"Oddanie kotła wysłane, jeszcze niepotwierdzone: wtyczka ponowi je po starcie\",\"kept_at_save\":\"Sterowanie trzymało kocioł przez zapis ustawień (bez oddania)\",\"raised_alarm\":\"Alarm\",\"raised_warning\":\"Ostrzeżenie\",\"cleared\":\"Ustąpił\",\"started_home_assistant\":\"Home Assistant wystartował\",\"started_reload\":\"Po przeładowaniu\",\"started_settings\":\"Po zapisaniu ustawień\",\"started_disabled\":\"Integracja znów włączona\",\"started_update\":\"Nowa wersja\",\"started_unknown\":\"Przyczyna nieznana\",\"stopped_home_assistant\":\"Home Assistant się zatrzymuje\",\"stopped_reload\":\"Przeładowanie\",\"stopped_settings\":\"Zapisanie ustawień\",\"stopped_disabled\":\"Integracja wyłączona\",\"still_on\":\"Nadal trwa po ponownym starcie\",\"still_on_since\":\"Nadal trwa po ponownym starcie, od {since}\",\"level_warning\":\"ostrzeżenie\",\"level_alarm\":\"alarm\",\"changed\":\"Zmiana: {from} → {to}\",\"changed_plain\":\"Zmiana\",\"no_finding\":\"nic nie ustalono\",\"ended_cleared\":\"Ustąpił\",\"ended_stopped\":\"Koniec: wtyczka się zatrzymała\",\"ended_settings\":\"Koniec: zmieniono ustawienia\",\"lasted\":\"po {duration}\",\"last_found\":\"ostatnio ustalono: {finding}\",\"about_alarm_pressure_low\":\"Ciśnienie wody jest poniżej ustawionego progu „dolej wody”.\",\"about_alarm_pressure_high\":\"Ciśnienie wody jest powyżej ustawionej granicy.\",\"about_alarm_pressure_falling\":\"Ciśnienie wody spada od kilku dni, z poprawką na jej temperaturę.\",\"about_alarm_flue_gas_high\":\"Spaliny są gorętsze niż ustawiona granica.\",\"about_alarm_flue_gas_rising\":\"Spaliny są cieplejsze od powrotu bardziej niż kilka dni temu, przy podobnej mocy.\",\"about_alarm_frequent_starts\":\"Palnik startuje częściej, niż pozwala granica.\",\"about_alarm_unstable_ignition\":\"Płomień gaśnie zaraz po zapłonie albo kocioł liczy nieudane starty.\",\"about_alarm_hysteresis_drift\":\"Próg włączania i wyłączania kotła przesuwa się z czasem.\",\"about_alarm_low_flow\":\"Wszystkie zawory są zamknięte, a pompa pracuje.\",\"about_alarm_circuit_too_hot\":\"Woda w obiegu jest powyżej jego temperatury alarmowej przez jego czas.\",\"about_alarm_outdoor_silent\":\"VT nie dostaje nic nowego z czujnika zewnętrznego: ogranicza ogrzewanie pokoi, które potrzebują dużo ciepła, albo zaraz to zrobi.\",\"about_alarm_write_failed\":\"Zapis do kotła nie przeszedł; jest ponawiany co krok.\",\"about_alarm_write_ignored\":\"Kocioł nie przyjął wartości wysłanej przez sterowanie.\",\"about_alarm_outside_change\":\"Inne urządzenie lub automatyka zapisała coś do kotła.\",\"about_alarm_hand_back_failed\":\"Oddanie kotła nie jest potwierdzone.\",\"about_alarm_control_error\":\"Błąd we wtyczce zatrzymał sterowanie.\",\"about_alarm_boiler_link_lost\":\"Dane kotła zniknęły, gdy sterowanie jest włączone.\",\"about_alarm_correction_at_limit\":\"Korekta komfortu od godzin stoi na swojej granicy.\",\"about_alarm_outdoor_sensor_suspect\":\"Sterowanie pomija czujnik zewnętrzny: stoi w miejscu albo odbiega od pogody.\",\"about_alarm_monitor_failed\":\"Monitor wtyczki stale zawodzi; sterowanie oddało kocioł.\",\"about_alarm_handed_back_in_frost\":\"Sterowanie nie trzyma kotła, a w pomieszczeniu grozi zamarznięcie.\",\"about_alarm_commands_lost\":\"Polecenia do kotła zginęły kilka razy w ciągu doby.\",\"about_alarm_confirmation_missing\":\"Kocioł nie odsyła nastawy.\",\"about_alarm_no_zone_known\":\"Żadna strefa nie odpowiada: nic nie może wezwać ciepła.\",\"about_alarm_vt_decision_unknown\":\"Decyzja VT o grzaniu jest nieznana: nic nie może wezwać ciepła.\",\"about_alarm_relay_unreachable\":\"Przekaźnik jest poza zasięgiem.\",\"about_alarm_boiler_not_responding\":\"Grzanie jest włączone, a nie widać, by kocioł grzał.\",\"about_alarm_mixed_water_too_hot\":\"Woda zmieszana przez minutę była powyżej najwyższej temperatury obiegu: sterowanie zamyka zawór, na ile może, aż woda ostygnie.\",\"about_alarm_mixed_sensor_lost\":\"Czujnik wody zmieszanej nie daje użytecznego odczytu: sterowanie zamyka zawór, na ile może, aż czujnik znów go da.\",\"about_alarm_mixing_valve_not_closing\":\"Woda zmieszana została za gorąca, choć zawór dostał polecenie zamknięcia, albo nie da się go zamknąć: woda kotła jest ograniczona do najwyższej temperatury obiegu.\",\"about_alarm_second_circuit_lost\":\"Obieg mieszany przez kocioł został oddany; pozostałe obiegi działają dalej.\",\"about_alarm_valves_not_known\":\"Nie udało się odczytać zaworu lub przekaźnika, więc limit otwartych zaworów liczy go jako zamknięty.\",\"about_alarm_valve_not_closed\":\"Zawór trzymany otwarty dla pompy kotła nie zamknął się na czas albo spóźnione polecenie mogło zamknąć zawór już po tym, jak otworzył go VT.\",\"about_long_burn\":\"Palnik pali się od godzin, a pomieszczenia się nie nagrzewają.\",\"about_rooms_keep_calling\":\"Pokój wołał godzinami, a kocioł ani razu nie odpoczął.\",\"about_outdoor_sensor_problem\":\"Czujnik zewnętrzny stoi w miejscu albo odbiega od encji pogody.\",\"settings\":\"Zapisano ustawienia\",\"settings_page\":\"Zapisano ustawienia z tej strony\",\"settings_unchanged\":\"nic się nie zmieniło\",\"change\":\"{field}: {before} → {after}\",\"change_redacted\":\"{field}: zmieniono\",\"changes_more\":\"jeszcze {count}\",\"value_none\":\"nie ustawiono\",\"value_on\":\"wł.\",\"value_off\":\"wył.\",\"value_valves_hold\":\"tak, blokada i alarm\",\"value_valves_alarm\":\"nie, tylko alarm\",\"section_signals\":\"Sygnały\",\"section_weather\":\"Pogoda\",\"section_boiler\":\"Kocioł\",\"section_parameters\":\"Parametry kotła\",\"section_circuits\":\"Obiegi\",\"section_zones\":\"Strefy\",\"section_building\":\"Budynek\",\"section_monitor\":\"Obserwacja\",\"section_freshness\":\"Świeżość\",\"section_control\":\"Sterowanie\",\"section_curve\":\"Krzywa grzewcza\",\"hot_water_request\":\"Grzej wodę teraz: prośba\",\"hot_water_request_end\":\"Grzej wodę teraz: koniec prośby\",\"request_end_charge_started\":\"kocioł zaczął grzać ciepłą wodę\",\"request_end_no_charge\":\"kocioł nie zaczął grzać w ciągu {waited}\",\"request_end_unknown\":\"nie wiadomo, czy kocioł zaczął grzać: brak sygnału ciepłej wody\",\"request_end_cut_by_stop\":\"przerwana, bo Home Assistant albo wtyczka się zatrzymały\",\"asked_at\":\"prośba o {time}\",\"interface_restart\":\"Interfejs kotła uruchomił się ponownie\",\"commands_again\":\"sterowanie wysłało polecenia ponownie po {duration}\",\"commands_not_sent\":\"sterowanie było wyłączone, więc nie trzeba było nic wysyłać\",\"vt_off_hold\":\"„Wyłącz” VT przytrzymywane teraz {value}\",\"vt_off_hold_at_once\":\"„Wyłącz” VT wykonywane teraz od razu\",\"vt_off_hold_plain\":\"Zmieniło się przytrzymanie „wyłącz” VT\",\"vt_off_hold_was\":\"było {previous}\",\"vt_off_hold_default\":\"domyślne: jeszcze za mało próbek albo nieznane opóźnienie włączenia VT\",\"vt_off_hold_learned\":\"wyuczone: jak szybko pokoje wołały znowu w ostatnim tygodniu\",\"vt_off_hold_minimum\":\"najkrótsze: pokoje rzadko wołały znowu szybko, a VT nie ma opóźnienia włączenia\",\"vt_off_hold_none\":\"brak: pokoje rzadko wołały znowu szybko, a opóźnienie włączenia VT i tak nie pozwala mu wrócić wcześniej\",\"mixing_circuit\":\"{circuit}: {text}\",\"mixing_target_first\":\"Zadana wody zmieszanej ustawiona na {value}\",\"mixing_target\":\"Zadana wody zmieszanej {value} (było {previous})\",\"mixing_target_plain\":\"Zmieniła się zadana wody zmieszanej\",\"mixing_target_detail\":\"zadana, którą wtyczka daje zaworowi mieszającemu\",\"mixing_closed\":\"Zawór mieszający: żądanie zamknięcia dla bezpieczeństwa\",\"mixing_closed_too_hot\":\"Woda zmieszana była za gorąca.\",\"mixing_closed_sensor_lost\":\"Utracono czujnik wody zmieszanej.\",\"mixing_circuit_unknown\":\"Obieg mieszany\",\"lowest_water_found\":\"Kocioł ma własną najniższą temperaturę wody\",\"probe_not_followed\":\"Kocioł nie poszedł za cieplejszą wodą, o którą sterowanie raz poprosiło\",\"boiler_shows\":\"kocioł pokazuje {value}\",\"boiler_shows_asked\":\"kocioł pokazuje {value}, żądane {asked}\",\"cutoff_start\":\"Odcięcie zewnętrzne wstrzymuje centralne ogrzewanie\",\"cutoff_end\":\"Odcięcie zewnętrzne przestało wstrzymywać centralne ogrzewanie\",\"cutoff_end_below\":\"Na zewnątrz zrobiło się chłodniej.\",\"cutoff_end_no_live_reading\":\"Brak bieżącego odczytu temperatury zewnętrznej: ogrzewanie znów idzie za VT.\",\"cutoff_figures\":\"na zewnątrz {value}, próg {threshold}\",\"cutoff_outdoors\":\"na zewnątrz {value}\",\"valves_held\":\"Limit otwartych zaworów wstrzymuje grzanie\",\"valves_held_end\":\"Limit otwartych zaworów przestał wstrzymywać grzanie\",\"valves_held_too_closed\":\"Za mało otwartych zaworów.\",\"valves_held_small_rooms\":\"Pokój za mały na samodzielne grzanie czekał na inne.\",\"valves_held_not_known\":\"Nie da się odczytać zaworu: grzanie zablokowane.\",\"valves_held_figures\":\"otwarcia razem {value} %, potrzeba {threshold} %\",\"valves_held_sum\":\"otwarcia razem {value} %\",\"valves_held_for\":\"wstrzymane przez {duration}\",\"valve_hold_room\":\"{room}: {text}\",\"valve_hold\":\"Zawór trzymany otwarty dla pompy kotła\",\"valve_hold_end\":\"Zawór nie jest już trzymany otwarty dla pompy kotła\",\"valve_hold_end_not_offered\":\"Ustawienie jest wyłączone albo zaworu w tym pokoju nie da się już trzymać.\",\"valve_hold_end_no_control\":\"Smart Boiler nie steruje już kotłem.\",\"valve_hold_end_fault\":\"Kocioł zgłasza usterkę.\",\"valve_hold_end_stopped\":\"Tryb centralny VT to „Stopped”.\",\"valve_hold_end_hot_water\":\"Kocioł grzeje ciepłą wodę.\",\"valve_hold_end_cutoff\":\"Odcięcie zewnętrzne wstrzymuje ogrzewanie.\",\"valve_hold_end_boiler_unknown\":\"Nie da się odczytać ani pompy, ani palnika, ani przekaźnika.\",\"valve_hold_end_room_off\":\"Pokój już nie grzeje: wyłączono go albo zmieniono jego tryb.\",\"valve_hold_end_window\":\"Okno jest otwarte.\",\"valve_hold_end_shed\":\"VT wyłącza pokój, by ograniczyć pobór mocy.\",\"valve_hold_end_not_trusted\":\"Nie jest znana temperatura pokoju albo jego nastawa.\",\"valve_hold_end_too_warm\":\"W pokoju zrobiło się za ciepło.\",\"valve_hold_end_others_heated\":\"Kocioł grzeje inne pokoje albo obiegi.\",\"valve_hold_end_others_open\":\"Inne zawory są wystarczająco otwarte.\",\"valve_hold_end_pump_stopped\":\"Pompa się zatrzymała.\",\"valve_hold_end_time_up\":\"Minęło 20 minut od końca grzania.\",\"valve_hold_end_announced_over\":\"Minął najdłuższy czas trzymania zaworu.\",\"valve_hold_end_vt_opened\":\"VT otworzył zawór.\",\"valve_hold_end_vt_closed\":\"VT sam zamyka zawór.\",\"valve_hold_end_room_gone\":\"VT nie ma już tego pokoju albo właśnie go przeładowuje.\",\"valve_hold_end_unloaded\":\"Smart Boiler albo Home Assistant kończy pracę.\",\"valve_not_held_not_regulation\":\"VT zamyka zawór z innego powodu niż temperatura pokoju.\",\"valve_not_held_not_closing\":\"VT nie zamyka zaworu do końca.\",\"valve_not_held_still_closing\":\"Smart Boiler jeszcze domyka ten zawór po poprzednim razie.\",\"valve_not_held_first_writing\":\"Od ostatniego startu VT jeszcze nie otworzył tego zaworu.\",\"valve_not_held_no_reading\":\"Nie da się odczytać otwarcia zaworu.\",\"valve_not_held_out_of_range\":\"Zawór nie przyjmuje wartości, którą VT go zamyka.\",\"valve_not_held_nearly_shut\":\"Zawór jest już prawie zamknięty.\",\"valve_not_held_no_run\":\"Kocioł przed chwilą nie grzał pokoi albo woda już nie płynie.\",\"valve_not_held_not_stored\":\"Smart Boiler nie zdołał zapisać, że trzyma ten zawór.\",\"building_reset\":\"{value}: zmierzona wartość zresetowana\",\"building_restored\":\"{value}: reset cofnięty\",\"building_of\":{\"loss_coefficient\":\"Strata ciepła\",\"heating_threshold\":\"Próg grzania\"},\"building_unknown\":\"Zmierzona wartość budynku\",\"building_was\":\"była {value}\",\"building_was_none\":\"bez wartości\",\"building_by\":\"przez {user}\",\"building_by_automation\":\"przez automatyzację\",\"building_by_removed\":\"przez usuniętego już użytkownika\"}"),
		analyses: {
			sections: {
				label: "Części analiz",
				burner: "Praca palnika",
				energy: "Energia",
				diagnostics: "Diagnostyka"
			},
			signature: "Sygnatura energetyczna",
			observing: "Bez sterowania",
			control: "Pod sterowaniem",
			not_fitted: "Poza linią (ciepło albo bez gazu na grzanie)",
			signature_hint: "Gaz na grzanie każdego dnia wobec temperatury zewnętrznej, dni pod sterowaniem osobno, więc oba zestawy da się porównać przy podobnej temperaturze.",
			no_days: "Jeszcze żadnego dnia: dzień pojawia się, gdy znany jest jego gaz i temperatura zewnętrzna.",
			y_unit: "W górę: gaz na grzanie na dzień ({unit}). W poprzek: średnia temperatura zewnętrzna dnia.",
			y_estimated: "W górę: gaz na grzanie na dzień, oszacowany z modulacji. W poprzek: średnia temperatura zewnętrzna dnia.",
			day: "{date}: {outdoor}, {gas} — {group}",
			signature_summary: "Dni: {count}. {result}",
			y_no_unit: "W górę: gaz na grzanie na dzień, z licznika gazu. W poprzek: średnia temperatura zewnętrzna dnia.",
			slope_observing: "Bez sterowania: o {gas} więcej gazu na dzień na każdy stopień chłodniej.",
			slope_control: "Pod sterowaniem: o {gas} więcej gazu na dzień na każdy stopień chłodniej.",
			result_less: "Pod sterowaniem dom zużywa około {percent} % mniej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
			result_more: "Pod sterowaniem dom zużywa około {percent} % więcej gazu niż bez niego przy podobnej temperaturze na zewnątrz.",
			result_range_less: "Prawdopodobnie o {from}–{to} % mniej.",
			result_range_more: "Prawdopodobnie o {from}–{to} % więcej.",
			result_none: "Na razie nie widać wyraźnej różnicy w zużyciu gazu ze sterowaniem i bez niego.",
			result_no_overlap: "Jeszcze bez porównania: dni bez sterowania i pod sterowaniem nie miały wspólnych temperatur zewnętrznych.",
			result_unknown: "Jeszcze bez porównania.",
			result_too_few_days_both: "Za mało dni grzania, by porównać: bez sterowania {observing}, pod sterowaniem {control}, a po każdej stronie potrzeba {need}. Dzień bez sterowania przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
			result_too_few_days_observing: "Za mało dni grzania bez sterowania, by porównać: {observing}, a potrzeba {need}. Taki dzień przybywa tylko, gdy sterowanie jest wyłączone albo nieustawione.",
			result_too_few_days_control: "Za mało dni grzania pod sterowaniem, by porównać: {control}, a potrzeba {need}. Taki dzień przybywa tylko, gdy wtyczka steruje kotłem godzinę lub dłużej.",
			result_too_little_spread_observing: "Dni bez sterowania są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}.",
			result_too_little_spread_control: "Dni pod sterowaniem są zbyt podobne, by porównać: ich temperatury zewnętrzne różnią się o {spread}, a potrzeba {need}.",
			result_not_heating_observing: "Bez porównania: w chłodniejsze dni bez sterowania kocioł nie zużył więcej gazu niż w cieplejsze.",
			result_not_heating_control: "Bez porównania: w chłodniejsze dni pod sterowaniem kocioł nie zużył więcej gazu niż w cieplejsze.",
			result_too_scattered_observing: "Bez porównania: dni bez sterowania za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
			result_too_scattered_control: "Bez porównania: dni pod sterowaniem za bardzo różnią się zużyciem gazu przy podobnej temperaturze zewnętrznej.",
			left_out: "Pominięte dni: {count}. Ich gaz zmierzono innym licznikiem albo przy innych ustawieniach gazu.",
			empty_no_flame: "Wtyczka nie widzi palnika. W ustawieniach, w „Ogrzewanie”, wybierz „Płomień”.",
			empty_gas_off: "Zużycie gazu nie jest szacowane. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc”, włącz „Szacowanie zużycia gazu”, a potem wybierz „Licznik gazu”.",
			empty_gas_none: "Gaz nie ma jeszcze źródła. W ustawieniach, na poziomie szczegółowości „Zaawansowany” (wybierasz go w „Ogólne”), otwórz „Gaz i moc” i wybierz „Licznik gazu”.",
			empty_gas_rates: "Bez licznika: wybierz „Modulacja” w „Ogrzewanie”, a potem podaj „Gaz przy mocy minimalnej” i „Gaz przy mocy maksymalnej” w „Gaz i moc”.",
			empty_gas_not_offered: "Wtyczka nie wylicza paliwa kotła olejowego, więc nie ma tu czego porównać.",
			empty_no_outdoor: "Nie jest znana temperatura zewnętrzna. W ustawieniach, w „Ogrzewanie”, wybierz „Czujnik temperatury zewnętrznej” albo „Encja pogody”.",
			starts: "Starty palnika",
			starts_hint: "Starty na ogrzewanie, bez ciepłej wody. Wskaż dzień albo go wybierz, a niżej zobaczysz jego godziny.",
			starts_week_one: "Ostatnie 7 dni: średnio {count} start dziennie.",
			starts_week_few: "Ostatnie 7 dni: średnio {count} starty dziennie.",
			starts_week_many: "Ostatnie 7 dni: średnio {count} startów dziennie.",
			starts_week_other: "Ostatnie 7 dni: średnio {count} startu dziennie.",
			starts_week_before_one: "Ostatnie 7 dni: średnio {count} start dziennie, tydzień wcześniej {before}.",
			starts_week_before_few: "Ostatnie 7 dni: średnio {count} starty dziennie, tydzień wcześniej {before}.",
			starts_week_before_many: "Ostatnie 7 dni: średnio {count} startów dziennie, tydzień wcześniej {before}.",
			starts_week_before_other: "Ostatnie 7 dni: średnio {count} startu dziennie, tydzień wcześniej {before}.",
			starts_too_few_days: "Za mało pełnych dni z ostatnich 7, by podać średnią: {days}, a potrzeba {need}.",
			starts_weather: "Na zewnątrz średnio {now}, tydzień wcześniej {before}. Sama pogoda zmienia liczbę startów.",
			starts_weather_only: "Sama pogoda zmienia liczbę startów.",
			no_starts: "Jeszcze żadnego dnia: dzień pojawia się, gdy się skończy i wtyczka zapisze jego podsumowanie.",
			hours_zone: "Dni i godziny w strefie czasowej Home Assistanta ({zone}).",
			legend_recent: "Ostatnie 7 dni",
			legend_earlier: "Wcześniejsze dni",
			legend_mean: "Średnia: {count}",
			legend_part: "Brak części danych",
			legend_none: "Brak danych",
			days_label: "Starty każdego dnia",
			day_starts_one: "{date}: {count} start",
			day_starts_few: "{date}: {count} starty",
			day_starts_many: "{date}: {count} startów",
			day_starts_other: "{date}: {count} startu",
			day_outdoor: "na zewnątrz średnio {outdoor}",
			day_part: "dane tylko z części dnia",
			day_none: "{date}: brak danych",
			hours_mean: "Średnia liczba startów w każdej godzinie, ostatnie 4 tygodnie",
			hours_day: "Starty według godzin, {date}",
			hour: "{date} {hour}:00 — starty: {count}",
			hour_part: "{date} {hour}:00 — starty: {count}, dane tylko z części godziny",
			hour_none: "{date} {hour}:00 — brak danych",
			hour_mean: "{hour}:00 — starty, średnio: {count}",
			hour_mean_none: "{hour}:00 — za mało dni z danymi, by podać średnią",
			error: "Nie udało się odczytać analiz: {message}"
		},
		modulation: {
			title: "Modulacja palnika",
			highest: "Najwyższa",
			mean: "Średnia przy paleniu",
			off: "Palnik nie pali",
			hint: "{range}. Linia urywa się, gdy palnik nie pali.",
			hint_no_flame: "{range}, wartości tak, jak podaje je kocioł; bez sygnału płomienia nie wiadomo, kiedy palnik nie palił, ani jaka jest średnia.",
			not_mapped: "Sygnał modulacji kotła nie jest wybrany: wybierz go w ustawieniach wtyczki, w Ogrzewanie.",
			loading: "Wczytuję historię…",
			no_history: "Nic nie zapisano w pokazanym czasie.",
			error: "Nie udało się odczytać historii: {message}",
			aria: "Modulacja palnika, {range}: najwyższa {highest}, średnia przy paleniu {mean}."
		},
		cards: {
			status: "Kocioł: stan",
			status_detail: "Stan Smart Boilera z przyczynami, czy sterowanie jest włączone, i kafelki.",
			schematic: "Kocioł: schemat",
			schematic_detail: "Instalacja grzewcza narysowana z ustawień Smart Boilera, z obiegami, które teraz biorą ciepło.",
			curve: "Kocioł: krzywa grzewcza",
			curve_detail: "Krzywa grzewcza, gdzie jest teraz i jej ostatnie 7 dni; administrator może ją zmienić.",
			timeline: "Kocioł: ostatnie 24 h",
			timeline_detail: "Ostatnie 24 godziny z recordera jako trzy wykresy na jednej osi czasu — woda kotła, ciepła woda i praca kotła — z suwakiem i odtwarzaniem.",
			modulation: "Kocioł: modulacja palnika",
			modulation_detail: "Modulacja palnika teraz, dzisiejsza najwyższa i średnia oraz ostatnie 24 godziny."
		},
		vt_thresholds: {
			title: "Progi VT",
			devices: "Włączone urządzenia",
			power: "Moc",
			hint: "Versatile Thermostat włącza kocioł, gdy któryś z nich zostanie osiągnięty; próg 0 jest wyłączony.",
			hint_one: "Przy progu urządzeń 1 jeden lekko uchylony zawór podtrzymuje pracę kotła.",
			off: "wyłączony (0)",
			alone_rest: "Pozostałe ({count}) nie czekały przy pełnym grzaniu w ostatnich 7 dniach albo ich czas nie jest jeszcze znany.",
			alone_none_waited: "Żaden z nich ({count}) nie czekał przy pełnym grzaniu w ostatnich 7 dniach albo jego czas nie jest jeszcze znany.",
			alone_show_all: "Pokaż wszystkie",
			alone_show_fewer: "Pokaż mniej",
			alone_delay: "Każde czekanie liczone bez pierwszych {delay}: to opóźnienie aktywacji w VT, które VT zawsze odczekuje przed włączeniem kotła.",
			none: "Wybierz dwa progi VT w ustawieniach wtyczki, w „Połączenie z Versatile Thermostat”, by widzieć je tutaj.",
			settings: "Otwórz ustawienia wtyczki",
			missing: "nie znaleziono",
			new_value: "Nowa wartość: {name}",
			set: "Ustaw",
			failed: "Nie zmieniono: {message}",
			alone_title: "Pokoje, które same nie włączą kotła",
			alone_never: "nigdy samodzielnie",
			alone_marked: "tylko z innymi (Twoje oznaczenie)",
			alone_from: "samodzielnie dopiero od {percent} % grzania",
			alone_above: "samodzielnie dopiero powyżej {percent} % grzania",
			alone_wait: "czekanie przy pełnym grzaniu: {day} w 24 h, {week} w 7 dni",
			alone_wait_unknown: "czas czekania jeszcze nieznany",
			alone_hint: "VT włącza kocioł dopiero po osiągnięciu któregoś progu powyżej: te pokoje grzeją, gdy wołają też inne. Tylko informacja.",
			alone_partial_devices: "Ocena tylko według progu mocy: progu urządzeń nie wybrano albo nie da się go odczytać.",
			alone_partial_power: "Ocena tylko według progu urządzeń: progu mocy nie wybrano albo nie da się go odczytać.",
			hours: "{hours} h {minutes} min",
			minutes: "{minutes} min"
		},
		zone_boiler_demand: {
			title: "Zone Boiler Demand",
			heat: "Grzać",
			no_heat: "Nie grzać",
			asked: "Strefy według mocy proszą razem o {asked}.",
			asked_start: "Strefy według mocy proszą razem o {asked}; razem uruchamiają kocioł od {start}.",
			asked_end: "Strefy według mocy proszą razem o {asked}; ich wezwanie kończy się poniżej {end}.",
			zones: "Strefy, które się teraz liczą",
			zone_short: "brakuje {value}",
			power: "Próg mocy w VT",
			device: "Próg liczby urządzeń: {value}. To tylko rezerwa, gdy Zone Boiler Demand nie odpowiada.",
			aside: "Zone Boiler Demand teraz nie decyduje; decydują progi VT.",
			aside_plain: "Zone Boiler Demand teraz nie decyduje.",
			unseen: "Odpowiedzi Zone Boiler Demand nie da się teraz odczytać. Gdy jej nie daje, decydują progi VT.",
			past: "Jej odpowiedź widać tylko dla chwili obecnej, nie dla minionej."
		},
		why: {
			show: "Dlaczego",
			hide: "Zwiń",
			show_on_chart: "Pokaż na wykresie",
			rooms: "Pokoje",
			room: "Pokój",
			rule: "Reguła",
			cut: "Pozostałe pokoje, niepokazane: {count}",
			duration_s: "{s} s",
			duration_min: "{m} min",
			duration_h: "{h} h",
			duration_h_min: "{h} h {m} min",
			duration_d_h: "{d} d {h} h",
			finding: "Ustalenie",
			finding_power_limit: "Kocioł na granicy mocy",
			finding_water_too_cool: "Za chłodna woda dla pokoi",
			finding_room_not_warming: "Jeden pokój się nie nagrzewa",
			finding_water_too_hot: "Za ciepła woda",
			water_of: "Czyja woda",
			water_of_main_curve: "krzywej głównej",
			run_start: "Pali się od",
			run_length: "Pali się już",
			flame_on: "Płomień bez przerwy",
			outdoor: "Na zewnątrz",
			flow_mean: "Zasilanie, średnio z 30 min",
			setpoint_mean: "Jego nastawa, średnio z 30 min",
			flow_under_mean: "Zasilanie poniżej nastawy, średnio",
			flow_under_mean_negative: "Zasilanie powyżej nastawy, średnio",
			flow_under_closest: "Zasilanie poniżej nastawy, najbliżej niej",
			flow_under_closest_negative: "Zasilanie powyżej nastawy, najwyżej",
			modulation_mean: "Modulacja, średnio z 30 min",
			hot_since: "Wszystkie pokoje za ciepłe od",
			flow: "Zasilanie",
			setpoint: "Jego nastawa",
			paused_by: "„Za chłodna woda” wstrzymana przez okno w",
			humidity_rose: "Wilgotność szybko wzrosła — może to gotowanie, kąpiel, suszenie lub wietrzenie — w",
			rule_humidity_rise: "Wilgotność wskazana, gdy w ciągu godziny wzrośnie o więcej niż",
			quiet_thermometers: "Termometr bez odczytu dłużej niż opóźnienie bezpieczeństwa VT w",
			rule_run: "Ocena po paleniu przez",
			rule_rise: "Pokój, który się nagrzewa, zyskuje co najmniej",
			rule_reached: "Woda osiągnęła nastawę: z dokładnością do",
			rule_modulation: "Palnik blisko maksimum: od",
			rule_too_hot: "Za ciepło: ponad nastawę o",
			rule_too_hot_for: "Za ciepło przez co najmniej",
			rule_calling: "Wskazany po wołaniu bez przerwy przez",
			rule_below: "Woła: poniżej nastawy o co najmniej",
			rule_rest: "Zatrzymanie: nic nie prosi o ciepło dłużej niż",
			emitter: "Grzeje przez",
			emitter_radiator: "grzejniki",
			emitter_underfloor: "podłogówka",
			emitter_convector: "konwektory",
			deficit: "Brakuje",
			demand: "Zapotrzebowanie",
			rise: "Wzrost",
			over: "W ciągu",
			since: "Woła od",
			quiet: "Termometr milczy już",
			last_measured: "Bez odczytu przez",
			status: "Stan",
			status_short_not_warming: "za zimno, nie nagrzewa się",
			status_short_warming: "za zimno, nagrzewa się",
			status_short: "za zimno, wzrost jeszcze nieznany",
			status_neighbour_window: "za zimno, może przez okno obok",
			status_fine: "w porządku",
			status_too_warm: "za ciepło",
			status_window: "pominięty: okno otwarte",
			status_window_pausing: "pominięty: okno otwarte długo, wstrzymuje „za chłodną wodę”",
			status_window_hold: "pominięty: wraca do ciepła po oknie",
			status_window_hold_pausing: "pominięty: wraca po długim wietrzeniu, wstrzymuje „za chłodną wodę”",
			status_raised: "pominięty: cel właśnie podniesiony",
			status_not_trusted: "pominięty: termometr niepewny",
			finding_vt_setup: "Ustawienia VT: krótkie wezwania z jednego lub dwóch pomieszczeń",
			finding_vt_calls: "Częste wezwania VT",
			finding_boiler_minimum: "Najmniejszy płomień kotła ponad potrzeby domu",
			finding_water: "Woda cieplejsza, niż pomieszczenia odbierają",
			finding_water_main_curve: "Woda krzywej głównej cieplejsza, niż jej pomieszczenia odbierają",
			finding_water_other: "Woda cieplejsza, niż pomieszczenia odbierają, i nie wiadomo, czy krzywej głównej",
			finding_restarts: "Samodzielne starty kotła",
			finding_hot_water: "Zaraz po ciepłej wodzie",
			finding_holds: "Limit otwartych zaworów wstrzymuje grzanie i znów je zwalnia",
			finding_pauses: "Najkrótsza przerwa: kocioł rusza znów, gdy tylko się skończy",
			finding_unknown: "Przyczyna nieznana",
			finding_mixed: "Brak jednej przyczyny",
			advice: "Na co spojrzeć",
			advice_vt_setup: "Podnieś w VT próg urządzeń albo mocy, ustaw opóźnienie załączenia albo wydłuż cykl pomieszczeń — zobacz kafelek „Progi VT” w zakładce Przegląd.",
			advice_vt_calls: "Ustaw w VT opóźnienie załączenia albo wydłuż cykl pomieszczeń. Z Zone Boiler Demand mniej startów da też wyższy próg mocy w VT albo większa histereza w jej ustawieniach.",
			advice_boiler_minimum: "Kocioł może tylko włączać się i wyłączać, gdy dom potrzebuje mniej niż jego najmniejszy płomień. W VT nie ma czego zmieniać.",
			advice_water: "Palnik gaśnie sam, na temperaturze wody: krzywa grzewcza może być ustawiona za wysoko.",
			advice_water_main_curve: "Na wodzie krzywej głównej palnik gaśnie sam, na temperaturze wody: krzywa główna może być ustawiona za wysoko.",
			advice_water_other: "Palnik gaśnie sam, na temperaturze wody, ale nie wiadomo, czy większość tych zgaśnięć była na wodzie krzywej głównej. Najpierw sprawdź obiegi z własną wodą.",
			advice_restarts: "Albo najmniejszy płomień kotła przewyższa potrzeby domu, albo woda jest cieplejsza, niż pomieszczenia odbierają. Rozstrzygną to straty ciepła domu, gdy będą znane.",
			advice_hot_water: "Dla ogrzewania nie ma czego zmieniać.",
			advice_holds: "„Start dopiero przy otwartych zaworach” wstrzymuje grzanie i znów je zwalnia. Wydłuż „Czekanie przed zatrzymaniem” albo obniż „Start od sumy” w Trybie sterowania. Przy przekaźnikach czekaj co najmniej jeden cykl. Gdy wszystko zamknięte, grzanie staje najpóźniej po 3 minutach, także przy dłuższym czekaniu.",
			advice_pauses: "Kocioł rusza znów, gdy tylko skończy się najkrótsza przerwa, więc VT wzywa prawie bez przerwy. Dłuższa przerwa oszczędza więcej startów. Spójrz też na progi i opóźnienie załączenia kotła centralnego VT albo, jeśli używasz Zone Boiler Demand, na jej ustawienia.",
			advice_unknown: "Przy większości startów nie było widać wezwania VT ani ciepłej wody.",
			advice_mixed: "Zobacz starty poniżej.",
			window: "Starty liczone z",
			starts: "Starty",
			by_call: "Wezwał VT",
			by_restart: "Palnik zapalił się ponownie",
			by_hot_water: "Po ciepłej wodzie",
			by_hold: "Po zwolnieniu przez limit otwartych zaworów",
			by_pause: "Po najkrótszej przerwie",
			by_unknown: "Nie wiadomo",
			short_calls: "Krótkie wezwania z jednego lub dwóch pomieszczeń",
			vt_devices: "Próg urządzeń VT",
			vt_power: "Próg mocy VT",
			vt_delay: "Opóźnienie załączenia VT",
			min_power: "Najmniejszy płomień kotła",
			crossover: "Dom potrzebuje mniej od",
			stop_flow_over: "Zasilanie powyżej nastawy, gdy palnik gasł, średnio",
			stop_flow_over_negative: "Zasilanie poniżej nastawy, gdy palnik gasł, średnio",
			stop_modulation: "Modulacja, gdy palnik gasł, średnio",
			rule_link: "„Tuż przed”, „zaraz po”: w ciągu",
			rule_short_call: "Krótkie wezwanie: poniżej",
			rule_few_rooms: "Mało pomieszczeń: najwyżej",
			rule_dominant: "Przyczyna przeważa, gdy ma ponad",
			calls: "Wezwania",
			alone: "Samo",
			answer: "Samo uruchamia kocioł",
			answer_yes: "tak",
			answer_from: "od swojego udziału",
			answer_above: "powyżej swojego udziału",
			answer_never: "nigdy",
			answer_marked: "tylko z innymi (Twoje oznaczenie)",
			answer_unknown: "nie wiadomo",
			from: "Udział",
			cycle: "Cykl",
			min_on: "Najkrótsze grzanie",
			at: "Godzina",
			trigger: "Dlaczego ruszył",
			trigger_call: "wezwał VT",
			trigger_restart: "zapalił się ponownie",
			trigger_hot_water: "po ciepłej wodzie",
			trigger_interface_restart: "po restarcie interfejsu kotła",
			trigger_hold: "po zwolnieniu przez limit otwartych zaworów",
			trigger_pause: "po najkrótszej przerwie",
			trigger_unknown: "nie wiadomo",
			call: "Wezwanie trwało",
			pause: "Przerwa przed",
			flow_over: "Zasilanie ponad nastawą",
			modulation: "Modulacja",
			after: "Po ciepłej wodzie o",
			starts_cut: "Wcześniejsze starty, niepokazane: {count}"
		},
		dashboard: {
			tab: {
				title: "Smart Boiler",
				overview: "Przegląd",
				burner: "Palnik",
				use: "Zużycie",
				analyses: "Praca palnika",
				analyses_energy: "Sygnatura energetyczna",
				analyses_diagnostics: "Diagnostyka",
				journal: "Dziennik",
				status: "Stan i alarmy",
				settings: "Ustawienia"
			},
			tab_group: {
				burner: "Palnik",
				energy: "Energia",
				diagnostics: "Diagnostyka",
				configuration: "Konfiguracja"
			},
			widget: {
				room: {
					title: "Ten pokój i kocioł",
					calling: "Woła o ciepło teraz",
					held_open: "Nie, zawór otwarty dla pompy",
					held_open_only: "zawór otwarty dla pompy",
					counted: "Liczony przez kocioł centralny VT",
					circuit: "Obieg",
					water: "Woda dla tego pokoju",
					water_main_curve: "Krzywa główna",
					water_own_curve: "Własna krzywa",
					water_fixed: "Stała temperatura",
					floor_own_curve: "Podłogówka: własna krzywa",
					floor_fixed: "Podłogówka: stała temperatura",
					boiler_water: "Woda z kotła teraz",
					boiler_water_calling: "Ustawiona dla pokoi z tą wodą",
					boiler_water_held: "Jeszcze trzymana dla pokoi z tą wodą, po ostatnim wołaniu",
					boiler_water_other: "Dla innych w domu, nie dla tego pokoju",
					boiler_water_nobody: "Czeka: żadne wołanie jej nie ustala",
					boiler_water_apart: "Nie dla tego pokoju: wodę jego obiegu kocioł ustawia osobno",
					vt_data: "Dane z VT",
					vt_data_none: "Teraz brak",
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
					summary_attention: "Brak alarmów i ostrzeżeń — wymaga uwagi: {names}",
					summary_unknown: "Brak alarmów i ostrzeżeń — części nie da się teraz sprawdzić",
					summary_unknown_checks: "Brak alarmów i ostrzeżeń — nie da się teraz sprawdzić: {names}",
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
					sent: "Nastawa wysłana do kotła",
					pressure: "Ciśnienie wody",
					hot_water: "Ciepła woda",
					hot_water_on: "Grzeje ciepłą wodę",
					hot_water_off: "Nie teraz",
					control: "Sterowanie",
					no_alarm: "Brak alarmów i ostrzeżeń",
					group_boiler: "Kocioł",
					group_water: "Woda",
					group_outside: "Na zewnątrz",
					group_outside_rooms: "Na zewnątrz i pokoje",
					group_circuits: "Obiegi",
					rooms_calling: "Pokoje wołają",
					rooms_of: "{calling} z {total}",
					room_calls: "woła",
					no_rooms: "Brak pokoi"
				}
			},
			config: {
				title: "Smart Boiler",
				group: "Wtyczki"
			}
		},
		settings: {
			loading: "Odczytuję ustawienia…",
			error: "Nie udało się odczytać ustawień: {message}",
			not_configured: "Smart Boiler nie jest skonfigurowany: dodaj go w Ustawienia → Urządzenia i usługi.",
			no_controls: "Nie udało się tu wczytać pól formularza Home Assistanta, więc ustawienia są tylko pokazane. Zmień je w Home Assistancie: Ustawienia → Urządzenia i usługi → Smart Boiler → Konfiguruj.",
			search: "Szukaj w ustawieniach",
			no_match: "Żadne ustawienie nie pasuje do „{query}”.",
			advanced: "Ustawienia zaawansowane",
			advanced_help: "Pokazuje wszystkie ustawienia, jak poziom szczegółów „Zaawansowany” w sekcji Ogólne. Zapisuje się razem z innymi zmianami.",
			hidden_advanced: "Część ukrytych ustawień zaawansowanych jest aktywna: nadal działają.",
			groups: {
				boiler: "Kocioł i połączenie",
				heating: "Ogrzewanie i obiegi",
				hot_water: "Ciepła woda",
				safety: "Bezpieczeństwo i zużycie",
				control: "Sterowanie",
				other: "Inne ustawienia"
			},
			state: {
				ok: "W porządku",
				missing: "Czegoś brakuje",
				off: "Wyłączone"
			},
			missing_count: "Brakuje: {count}",
			changed: "Zmienione",
			nothing_set: "Nic nie ustawiono",
			asks_nothing: "Tu nie ma czego ustawiać: decyduje połączenie.",
			on: "wł.",
			off: "wył.",
			changed_sections: "Zmienione sekcje: {count} ({names})",
			circuit_named: "Obieg: {name}",
			circuit_unnamed: "Obieg {number} · {kind}",
			circuit_number: "Obieg {number}",
			save: "Zapisz",
			discard: "Odrzuć",
			saved: "Zapisano. Smart Boiler uruchamia się ponownie z nowymi ustawieniami.",
			stop: {
				errors: "Nie zapisano: popraw to, co zaznaczono w „{item}”.",
				warning: "Jeszcze nie zapisano: „{item}” ostrzega przed Twoją odpowiedzią. Zostaw ją, by mimo to zapisać.",
				more: "Jeszcze nie zapisano: w „{item}” jest więcej do odpowiedzenia. Sprawdź i zapisz ponownie.",
				confirm: "Jeszcze nie zapisano: najpierw potwierdź poniżej.",
				refused: "Nie zapisano.",
				not_offered: "Nie zapisano: „{item}” po Twoich innych zmianach już nie obowiązuje. Odrzuć zmiany tej sekcji, by zapisać resztę.",
				aborted: "Nie zapisano: {text}",
				not_saved: "Niczego nie zapisano."
			},
			keep: "Zostaw moją odpowiedź i zapisz",
			confirm: "Potwierdź i zapisz",
			cancel: "Anuluj",
			discard_item: "Odrzuć zmiany tej sekcji",
			reload: "Odczytaj ustawienia ponownie"
		}
	}
};
function Ie(e) {
	if (!e) return Fe.en;
	let t = e.toLowerCase();
	return Fe[t] ?? Fe[t.split("-")[0]] ?? Fe.en;
}
function Le(e, t) {
	let n = e;
	for (let e of t.split(".")) {
		if (typeof n != "object") return;
		n = n[e];
	}
	return typeof n == "string" ? n : void 0;
}
function P(e, t, n) {
	let r = Le(Ie(e), t) ?? Le(Fe.en, t) ?? t;
	return n ? r.replace(/\{(\w+)\}/g, (e, t) => n[t] ?? e) : r;
}
function Re(e, t, n) {
	try {
		if (!Intl.PluralRules.supportedLocalesOf(t).length) return "other";
		let r = {
			minimumFractionDigits: n,
			maximumFractionDigits: n
		}, i = new Intl.PluralRules(t, r).select(e);
		return i === "one" || i === "few" || i === "many" ? i : "other";
	} catch {
		return "other";
	}
}
// src/time.ts
var ze = 6e4, Be = 1440;
function Ve(e) {
	try {
		let t = new Intl.DateTimeFormat(e, { hour: "numeric" }).resolvedOptions().hourCycle;
		return t === "h12" || t === "h11";
	} catch {
		return !1;
	}
}
function F(e) {
	let t = e?.locale?.language ?? e?.language ?? "en", n = e?.locale?.time_format, r = n === "12" ? !0 : n === "24" ? !1 : n === "system" ? Ve(void 0) : null;
	if (r === null || t.includes("-u-")) return t;
	let i = `${t}-u-hc-${r ? "h12" : "h23"}`;
	try {
		return Intl.getCanonicalLocales(i)[0] ?? t;
	} catch {
		return t;
	}
}
function I(e) {
	return e?.locale?.time_zone === "server" ? e.config?.time_zone : void 0;
}
function L(e) {
	return e?.config?.time_zone;
}
function He(e) {
	let t = L(e);
	return t ? (I(e) ?? new Intl.DateTimeFormat().resolvedOptions().timeZone) !== t : !1;
}
var Ue = /* @__PURE__ */ new Map();
function We(e) {
	let t = e ?? "", n = Ue.get(t);
	if (!n) {
		let r = {
			hourCycle: "h23",
			year: "numeric",
			month: "numeric",
			day: "numeric",
			hour: "numeric",
			minute: "numeric"
		};
		try {
			n = new Intl.DateTimeFormat("en-US", {
				...r,
				timeZone: e
			});
		} catch {
			n = new Intl.DateTimeFormat("en-US", r);
		}
		Ue.set(t, n);
	}
	return n;
}
function Ge(e, t) {
	let n = Object.fromEntries(We(t).formatToParts(e).map((e) => [e.type, e.value])), r = (e) => e.padStart(2, "0");
	return {
		date: `${n.year}-${r(n.month)}-${r(n.day)}`,
		day: Number(n.day),
		hour: Number(n.hour),
		minute: Number(n.minute)
	};
}
function Ke(e, t) {
	return Ge(e, t).date;
}
function qe(e, t) {
	return Ge(e, t).hour;
}
function Je(e, t) {
	return Ge(e, t).day;
}
function Ye(e, t) {
	let { hour: n, minute: r } = Ge(e, t);
	return `${String(n).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
function Xe(e, t) {
	let n = Ge(e, t), r = Math.floor(e / ze) * ze + (Be - n.hour * 60 - n.minute) * ze, i = Ge(r, t), a = i.hour * 60 + i.minute;
	return a !== 0 && (r += (a > Be / 2 ? Be - a : -a) * ze), Ge(r, t).date === n.date && (r += 60 * ze), r;
}
function Ze(e, t) {
	let n = Xe(e - 1560 * ze, t);
	for (let r = Xe(n, t); r <= e; r = Xe(n, t)) n = r;
	return n;
}
var Qe = 864e5, $e = [
	"last_24h",
	"today",
	"yesterday",
	"days_7"
], et = [...$e, "days_14"], tt = {
	kind: "preset",
	preset: "last_24h"
}, nt = [
	"window_reversed",
	"window_too_long",
	"window_outside"
];
function rt(e, t, n = 8) {
	let r = [], i = Ze(e, t), a = Xe(e, t);
	for (let e = 0; e < n; e += 1) r.unshift({
		date: Ke(i, t),
		start: i,
		end: a
	}), a = i, i = Ze(i - 1, t);
	return r;
}
function it(e, t) {
	return t.find((t) => t.date === e) ?? (e < t[0].date ? t[0] : t[t.length - 1]);
}
function at(e, t, n, r, i = 8) {
	let a = rt(n, r, i), [o, s] = [it(e, a).date, it(t, a).date].sort();
	return {
		kind: "days",
		from: o,
		to: s
	};
}
function ot(e, t, n, r = 8) {
	let i = rt(t, n, r), a = i[i.length - 1], o = (e) => i[Math.max(0, i.length - e)];
	if (e.kind === "days") {
		let [n, o] = [it(e.from, i), it(e.to, i)].sort((e, t) => e.start - t.start), s = o === a;
		return {
			start: Math.max(n.start, t - r * Qe),
			end: s ? t : o.end,
			live: s
		};
	}
	switch (e.preset) {
		case "today": return {
			start: a.start,
			end: t,
			live: !0
		};
		case "yesterday": {
			let e = i[i.length - 2];
			return {
				start: e.start,
				end: e.end,
				live: !1
			};
		}
		case "days_7": return {
			start: o(7).start,
			end: t,
			live: !0
		};
		case "days_14": return {
			start: o(14).start,
			end: t,
			live: !0
		};
		default: return {
			start: t - Qe,
			end: t,
			live: !0
		};
	}
}
function st(e, t) {
	return e.kind === "preset" ? t.kind === "preset" && e.preset === t.preset : t.kind === "days" && e.from === t.from && e.to === t.to;
}
function ct(e, t) {
	return t.end <= t.start ? null : e.kind === "preset" && e.preset === "last_24h" ? {} : {
		start: t.start / 1e3,
		end: t.end / 1e3
	};
}
function lt(e, t) {
	let n = [];
	for (let r = e.start; r < e.end;) {
		let i = Math.min(Xe(r, t), e.end);
		n.push({
			date: Ke(r, t),
			start: r,
			end: i
		}), r = i;
	}
	return n;
}
function ut(e) {
	return {
		kind: "days",
		from: e,
		to: e
	};
}
function dt(e, t, n) {
	return e.kind === "preset" && e.preset === "last_24h" ? !1 : lt(t, n).length > 1;
}
var ft = /* @__PURE__ */ new Set([1, 3]);
function pt(e, t = 0) {
	if (typeof e == "number") return Number.isFinite(e) ? { code: e } : {};
	if (typeof e == "string") return e.trim() ? { message: e } : {};
	if (typeof e != "object" || !e) return {};
	let n = e.error;
	if (n != null && t < 3) {
		let e = pt(n, t + 1);
		if (e.code !== void 0 || e.message !== void 0) return e;
	}
	let r = e.code, i = e.message, a = {};
	return (typeof r == "string" || typeof r == "number" && Number.isFinite(r)) && (a.code = r), typeof i == "string" && i.trim() && (a.message = i), a;
}
function mt(e) {
	let t = pt(e).code;
	return typeof t == "number" && ft.has(t);
}
function R(e, t) {
	if (e instanceof z) return P(t, "panel.incomplete_answer");
	if (mt(e)) return P(t, "panel.connection_lost");
	let { code: n, message: r } = pt(e);
	return typeof n == "string" && nt.includes(n) ? P(t, `range.refused.${n}`, { days: "8" }) : r || (n === void 0 ? P(t, "panel.unknown_error") : P(t, "panel.error_code", { code: String(n) }));
}
var z = class extends Error {
	constructor(e) {
		super(`The answer has no ${e}`), this.part = e, this.name = "IncompleteAnswer";
	}
};
function ht(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function gt(e, t) {
	let n = ht(e) ? e[t] : void 0;
	if (!Array.isArray(n)) throw new z(t);
	return n;
}
function _t(e) {
	if (!(ht(e) && ht(e.entities) && ht(e.signals) && ht(e.boiler) && Array.isArray(e.circuits))) throw new z("installation");
	return e;
}
// src/reconnect.ts
var vt = 2e3, yt = 3e4, B = class {
	constructor(e, t) {
		this.reads = /* @__PURE__ */ new Map(), this.running = 0, this.attempt = 0, this.live = !0, this.host = e, this.connection = t, e.addController(this);
	}
	get waiting() {
		return this.reads.size > 0 || this.running > 0;
	}
	dropped(e, t, n) {
		return mt(e) ? (this.reads.set(t, n), this.arm(), this.host.requestUpdate(), !0) : (this.done(t), !1);
	}
	done(e) {
		this.reads.delete(e) && this.settle();
	}
	hostConnected() {
		this.live = !0, this.reads.size && this.arm();
	}
	hostDisconnected() {
		this.live = !1, this.disarm();
	}
	arm() {
		if (!this.live || this.timer !== void 0) return;
		let e = this.connection();
		if (typeof e?.addEventListener == "function") {
			let t = () => queueMicrotask(() => this.again());
			e.addEventListener("ready", t), this.listening = {
				connection: e,
				listener: t
			};
		}
		let t = Math.min(yt, vt * 2 ** this.attempt);
		this.attempt += 1, this.timer = setTimeout(() => this.again(), t);
	}
	disarm() {
		this.timer !== void 0 && clearTimeout(this.timer), this.timer = void 0;
		let e = this.listening;
		this.listening = void 0, e && queueMicrotask(() => e.connection.removeEventListener?.("ready", e.listener));
	}
	again() {
		if (this.timer === void 0) return;
		this.disarm();
		let e = [...this.reads.values()];
		this.reads.clear(), this.running += e.length;
		for (let t of e) Promise.resolve().then(t).catch(() => void 0).finally(() => {
			--this.running, this.settle();
		});
	}
	settle() {
		this.waiting || (this.disarm(), this.attempt = 0), this.host.requestUpdate();
	}
};
// src/refetch.ts
function bt(e) {
	return e?.code === "not_running";
}
async function xt(e, t) {
	let n = Math.max(1, Math.floor(t.withinMs / t.everyMs));
	for (let r = 1; r <= n; r += 1) {
		await t.wait(t.everyMs);
		try {
			return {
				kind: "ready",
				value: await e()
			};
		} catch (e) {
			if (!bt(e)) return {
				kind: "error",
				error: e
			};
		}
	}
	return { kind: "not_running" };
}
// src/analyses.ts
function St(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function Ct(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function wt(e) {
	return typeof e == "number" && Number.isInteger(e) && e >= 0;
}
var Tt = 864e13;
function Et(e) {
	let t = Ct(e);
	return t !== null && Math.abs(t * 1e3) <= Tt ? t * 1e3 : null;
}
function Dt(e) {
	let { change_low: t, change_high: n } = e;
	return !e.shown || t == null || n == null ? null : e.change <= 0 ? [Math.abs(n), Math.abs(t)] : [t, n];
}
function Ot(e, t, n = 5) {
	t > e || (t = e + 1);
	let r = (t - e) / n, i = 10 ** Math.floor(Math.log10(r)), a = [
		1,
		2,
		2.5,
		5,
		10
	].map((e) => e * i).find((e) => e >= r) ?? 10 * i;
	return {
		low: Math.floor(e / a) * a,
		high: Math.ceil(t / a) * a,
		step: a
	};
}
function kt(e) {
	let t = e.days.map((e) => e.outdoor), n = e.days.map((e) => e.gas);
	for (let r of [e.observing, e.control]) r.line && (t.push(r.line.low, r.line.high), n.push(r.line.intercept + r.line.slope * r.line.low));
	if (!t.length) return {
		x: [-10, 20],
		y: [0, 10]
	};
	let r = Ot(Math.min(...t) - 1, Math.max(...t) + 1), i = Ot(0, Math.max(...n, .1));
	return {
		x: [r.low, r.high],
		y: [0, i.high]
	};
}
function At(e, t, n = 5) {
	let { step: r } = Ot(e, t, n), i = [];
	for (let n = Math.ceil(e / r - 1e-9) * r; n <= t + 1e-9; n += r) i.push(Math.round(n * 1e6) / 1e6 || 0);
	return i;
}
function jt(e) {
	let t = 0;
	for (; t < 6 && Math.abs(e * 10 ** t - Math.round(e * 10 ** t)) > 1e-6;) t += 1;
	return t;
}
var Mt = [
	1,
	1.2,
	1.5,
	2,
	2.5,
	3,
	4,
	5,
	6,
	8,
	10
];
function Nt(e) {
	if (!(e > 1)) return [0, 1];
	let t = 10 ** Math.floor(Math.log10(e / 2)), n = [t, t * 10].flatMap((e) => Mt.map((t) => Math.round(t * e * 10) / 10)).find((t) => t >= 1 && Number.isInteger(t) && t * 2 >= e) ?? Math.ceil(e / 2);
	return [
		0,
		n,
		n * 2
	];
}
function Pt(e) {
	let [t, n] = [Ct(e.observed_s), Ct(e.end)];
	return t === null || n === null || n <= e.start ? "part" : t >= .9 * (n - e.start) ? "whole" : "part";
}
function Ft(e, t, n) {
	let r = rt(t, n, 30).slice(0, -1), i = r.map(() => null);
	for (let t of e) {
		if (!St(t) || !wt(t.starts)) continue;
		let e = Et(t.start);
		if (e === null) continue;
		let n = r.findIndex((t) => e >= t.start && e < t.end);
		if (n < 0) continue;
		let a = i[n];
		(a === null || e === r[n].start || a.start * 1e3 !== r[n].start && t.start > a.start) && (i[n] = t);
	}
	let a = i[r.length - 1] ? r.length : r.length - 1, o = i.findIndex((e, t) => t >= a - 28 && t < a && e !== null);
	return o < 0 ? [] : r.slice(o, a).map((e, t) => {
		let n = i[o + t];
		return {
			date: e.date,
			start: e.start,
			state: n ? Pt(n) : "none",
			starts: n ? n.starts : null,
			outdoor: n ? Ct(n.outdoor_mean) : null,
			day: n
		};
	});
}
function It(e) {
	return e.length < 4 ? null : e.reduce((e, t) => e + t, 0) / e.length;
}
function Lt(e) {
	let t = e.filter((e) => e.state === "whole"), n = (e) => e.filter((e) => e !== null);
	return {
		whole: t.length,
		starts: It(n(t.map((e) => e.starts))),
		outdoor: It(n(t.map((e) => e.outdoor)))
	};
}
function Rt(e) {
	return e.slice(-7);
}
function zt(e) {
	return e.slice(-14, -7);
}
function Bt(e) {
	return e >= 9.95 || e === 0 ? 0 : e < .05 ? 2 : 1;
}
var Vt = 26, Ht = 25, Ut = () => Array.from({ length: 24 }, () => ({
	count: null,
	state: "none"
}));
function Wt(e) {
	if (!Array.isArray(e)) return null;
	let t = new Set(e);
	return t.size === e.length && e.every((e) => wt(e) && e <= Ht) ? t : null;
}
function Gt(e, t) {
	let n = Ut(), r = e.day?.hourly_starts;
	if (!e.day || !Array.isArray(r) || r.length > Vt || !r.every(wt)) return n;
	let i = Wt(e.day.unseen_hours), a = (t) => i ? !i.has(t) : e.state === "whole", o = /* @__PURE__ */ new Map();
	for (let [n, i] of r.entries()) {
		let r = qe((e.day.start + n * 3600) * 1e3, t), s = o.get(r);
		o.set(r, {
			count: (s?.count ?? 0) + i,
			whole: (s?.whole ?? !0) && a(n)
		});
	}
	for (let [e, { count: t, whole: r }] of o) r ? n[e] = {
		count: t,
		state: "known"
	} : t > 0 && (n[e] = {
		count: t,
		state: "part"
	});
	return n;
}
function Kt(e, t) {
	let n = e.filter((e) => e.state === "whole").map((e) => Gt(e, t));
	return Ut().map((e, t) => {
		let r = It(n.map((e) => e[t]).filter((e) => e.state === "known").map((e) => e.count ?? 0));
		return r === null ? e : {
			count: r,
			state: "known"
		};
	});
}
var qt = ["observing", "control"];
function Jt(e) {
	let t = e?.line;
	return t && [
		t.slope,
		t.intercept,
		t.low,
		t.high
	].every((e) => Ct(e) !== null) ? t : null;
}
function Yt(e) {
	if (!St(e) || !Array.isArray(e.days)) return null;
	let t = e.days.filter((e) => St(e) && Et(e.start) !== null && Ct(e.outdoor) !== null && Ct(e.gas) !== null);
	if (!t.length) return null;
	let n = (t) => ({
		...e[t],
		reason: e[t]?.reason ?? null,
		line: Jt(e[t])
	});
	return {
		...e,
		days: t,
		observing: n("observing"),
		control: n("control"),
		comparison: e.comparison ?? null
	};
}
function Xt(e) {
	let t = St(e) ? e.left_out : null;
	return wt(t) ? t : 0;
}
function Zt(e) {
	let t = e.comparison;
	if (t) {
		let e = Dt(t), n = Math.round(Math.abs(t.change) * 100);
		if (!e || !(n > 0) || !e.every((e) => Ct(e) !== null)) return { kind: "none" };
		let [r, i] = e.map((e) => Math.round(e * 100));
		if (t.change > 0) return {
			kind: "more",
			percent: n,
			from: r,
			to: i
		};
		let a = (e) => Math.min(100, e);
		return {
			kind: "less",
			percent: a(n),
			from: a(r),
			to: a(i)
		};
	}
	let n = {
		observing: Jt(e.observing),
		control: Jt(e.control)
	};
	return n.observing && n.control ? { kind: Math.max(n.observing.low, n.control.low) <= Math.min(n.observing.high, n.control.high) ? "unknown" : "no_overlap" } : Qt(e, qt.filter((e) => !n[e]));
}
function Qt(e, t) {
	let n = (n) => t.filter((t) => e[t]?.reason === n), r = n("too_few_days");
	if (r.length) {
		let [t, n] = qt.map((t) => Ct(e[t]?.days)), i = r.length > 1 ? "both" : r[0];
		return i !== "control" && t === null || i !== "observing" && n === null ? { kind: "unknown" } : {
			kind: "too_few_days",
			group: i,
			observing: t ?? 0,
			control: n ?? 0
		};
	}
	let [i] = n("too_little_spread");
	if (i) {
		let t = Ct(e[i].spread_k);
		return t === null ? { kind: "unknown" } : {
			kind: "too_little_spread",
			group: i,
			spread: t
		};
	}
	for (let e of ["not_heating", "too_scattered"]) {
		let [t] = n(e);
		if (t) return {
			kind: e,
			group: t
		};
	}
	return { kind: "unknown" };
}
function $t(e, t) {
	if (!t.signals?.flame) return ["empty_no_flame"];
	let n = [], r = e.gas_source;
	return r === "off" || r === "none" ? (n.push(`empty_gas_${r}`), e.gas_rates_offered === !0 && n.push("empty_gas_rates")) : r === "not_offered" && n.push("empty_gas_not_offered"), !t.signals.outdoor && !t.weather && n.push("empty_no_outdoor"), n.length || n.push("no_days"), Xt(e.signature) > 0 && n.push("left_out"), n;
}
// src/analyses-sections.ts
var en = [
	"burner",
	"energy",
	"diagnostics"
];
function tn(e) {
	return en.find((t) => t === e) ?? en[0];
}
var nn = { section: en[0] }, rn = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, an = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), on = class {
	constructor(e) {}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AT(e, t, n) {
		this._$Ct = e, this._$AM = t, this._$Ci = n;
	}
	_$AS(e, t) {
		return this.update(e, t);
	}
	update(e, t) {
		return this.render(...t);
	}
}, { I: sn } = Ae, cn = (e) => e, ln = () => document.createComment(""), un = (e, t, n) => {
	let r = e._$AA.parentNode, i = t === void 0 ? e._$AB : t._$AA;
	if (n === void 0) n = new sn(r.insertBefore(ln(), i), r.insertBefore(ln(), i), e, e.options);
	else {
		let t = n._$AB.nextSibling, a = n._$AM, o = a !== e;
		if (o) {
			let t;
			n._$AQ?.(e), n._$AM = e, n._$AP !== void 0 && (t = e._$AU) !== a._$AU && n._$AP(t);
		}
		if (t !== i || o) {
			let e = n._$AA;
			for (; e !== t;) {
				let t = cn(e).nextSibling;
				cn(r).insertBefore(e, i), e = t;
			}
		}
	}
	return n;
}, dn = (e, t, n = e) => (e._$AI(t, n), e), fn = {}, pn = (e, t = fn) => e._$AH = t, mn = (e) => e._$AH, hn = (e) => {
	e._$AR(), e._$AA.remove();
}, gn = (e, t, n) => {
	let r = /* @__PURE__ */ new Map();
	for (let i = t; i <= n; i++) r.set(e[i], i);
	return r;
}, _n = an(class extends on {
	constructor(e) {
		if (super(e), e.type !== rn.CHILD) throw Error("repeat() can only be used in text expressions");
	}
	dt(e, t, n) {
		let r;
		n === void 0 ? n = t : t !== void 0 && (r = t);
		let i = [], a = [], o = 0;
		for (let t of e) i[o] = r ? r(t, o) : o, a[o] = n(t, o), o++;
		return {
			values: a,
			keys: i
		};
	}
	render(e, t, n) {
		return this.dt(e, t, n).values;
	}
	update(e, [t, n, r]) {
		let i = mn(e), { values: a, keys: o } = this.dt(t, n, r);
		if (!Array.isArray(i)) return this.ut = o, a;
		let s = this.ut ??= [], c = [], l, u, d = 0, f = i.length - 1, p = 0, m = a.length - 1;
		for (; d <= f && p <= m;) if (i[d] === null) d++;
		else if (i[f] === null) f--;
		else if (s[d] === o[p]) c[p] = dn(i[d], a[p]), d++, p++;
		else if (s[f] === o[m]) c[m] = dn(i[f], a[m]), f--, m--;
		else if (s[d] === o[m]) c[m] = dn(i[d], a[m]), un(e, c[m + 1], i[d]), d++, m--;
		else if (s[f] === o[p]) c[p] = dn(i[f], a[p]), un(e, i[d], i[f]), f--, p++;
		else if (l === void 0 && (l = gn(o, p, m), u = gn(s, d, f)), l.has(s[d])) {
			if (l.has(s[f])) {
				let t = u.get(o[p]), n = t === void 0 ? null : i[t];
				if (n === null) {
					let t = un(e, i[d]);
					dn(t, a[p]), c[p] = t;
				} else c[p] = dn(n, a[p]), un(e, i[d], n), i[t] = null;
				p++;
			} else hn(i[f]), f--;
		} else hn(i[d]), d++;
		for (; p <= m;) {
			let t = un(e, c[m + 1]);
			dn(t, a[p]), c[p++] = t;
		}
		for (; d <= f;) {
			let e = i[d++];
			e !== null && hn(e);
		}
		return this.ut = o, pn(e, c), ge;
	}
}), vn = /* @__PURE__ */ new Set([
	"unknown",
	"unavailable",
	"none",
	""
]);
function yn(e) {
	if (e == null || vn.has(e)) return null;
	let t = Number(e);
	return Number.isFinite(t) ? t : null;
}
var bn = "°C";
function xn(e) {
	bn = e?.config?.unit_system?.temperature === "°F" ? "°F" : "°C";
}
function V() {
	return bn;
}
var Sn = 9 / 5;
function Cn(e) {
	return bn === "°F" ? e * Sn + 32 : e;
}
function wn(e) {
	return bn === "°F" ? (e - 32) / Sn : e;
}
function Tn(e) {
	return bn === "°F" ? e * Sn : e;
}
function En(e) {
	return bn === "°F" ? e / Sn : e;
}
function Dn(e, t) {
	if (e == null || !Number.isFinite(e)) return null;
	let n = t == null || t === "" ? bn === "°C" ? "°C" : null : t;
	return n === "°C" || n === "C" ? e : n === "°F" || n === "F" ? (e - 32) / Sn : n === "K" ? e - 273.15 : null;
}
function H(e) {
	return e ? Dn(yn(e.state), e.attributes.unit_of_measurement) : null;
}
function U(e, t) {
	return Dn(typeof e == "number" ? e : yn(typeof e == "string" ? e : null), t ?? bn);
}
function On(e) {
	return e ? U(e.attributes.temperature, e.attributes.temperature_unit) : null;
}
// src/format.ts
var kn = /* @__PURE__ */ new Set([
	"unknown",
	"unavailable",
	"none",
	""
]);
function W(e) {
	if (e == null || kn.has(e)) return null;
	let t = Number(e);
	return Number.isFinite(t) ? t : null;
}
function An(e) {
	return typeof e == "string" && e.trim().length > 0;
}
function G(e, t, n = 1) {
	if (e == null || !Number.isFinite(e)) return "—";
	Number(e.toFixed(n)) === 0 && (e = 0);
	try {
		return new Intl.NumberFormat(t, {
			minimumFractionDigits: n,
			maximumFractionDigits: n
		}).format(e);
	} catch {
		return e.toFixed(n);
	}
}
function K(e, t, n = 1) {
	return e == null || !Number.isFinite(e) ? "—" : `${G(Cn(e), t, n)} ${V()}`;
}
function jn(e, t, n = 1) {
	return e == null || !Number.isFinite(e) ? "—" : `${G(Tn(e), t, n)} ${V()}`;
}
// src/mixing.ts
var Mn = [
	"off",
	"recognition",
	"idle",
	"safety",
	"regulating",
	"held",
	"full_open",
	"no_value"
], Nn = ["too_hot", "sensor_lost"], Pn = [20, 70], Fn = [20, 90], In = [.2, 4], Ln = [-15, 15], Rn = [10, 95], zn = [-40, 120];
function Bn(e, [t, n]) {
	return typeof e == "number" && Number.isFinite(e) && e >= t && e <= n ? e : null;
}
function Vn(e) {
	return typeof e != "number" || !Number.isFinite(e) ? null : Bn(U(e), zn);
}
function Hn(e) {
	return e.control === "mixing_valve";
}
function Un(e) {
	if (!Hn(e)) return null;
	let t = e.mixing_target === "fixed" || e.mixing_target === "curve" ? e.mixing_target : null, n = e.mixing_drive === "target" || e.mixing_drive === "position" ? e.mixing_drive : null;
	return {
		mode: t,
		fixed: Bn(e.mixing_temperature, Pn),
		slope: Bn(e.mixing_slope, In),
		shift: Bn(e.mixing_shift, Ln),
		drive: n,
		maximum: Bn(e.max_flow, Rn)
	};
}
function Wn(e, t) {
	let n = e.control === "unmixed_shared", r = e.control === "separate" && typeof e.has_mixer == "boolean", i = e.control === "passive_fixed" || e.control === "through_boiler";
	if (!(n || t === "water" && (r || i))) return null;
	let a = t === "water" ? e.water_choice : e.floor_choice;
	return a === "main_curve" || a === "own_curve" || a === "fixed" ? a : null;
}
function Gn(e, t) {
	let n = Wn(e, t);
	if (n !== "own_curve" && n !== "fixed") return null;
	let [r, i, a] = t === "water" ? [
		e.water_slope,
		e.water_shift,
		e.water_temperature
	] : [
		e.floor_slope,
		e.floor_shift,
		e.floor_temperature
	];
	return {
		mode: n === "fixed" ? "fixed" : "curve",
		fixed: Bn(a, t === "water" && e.control === "separate" ? Fn : Pn),
		slope: Bn(r, In),
		shift: Bn(i, Ln),
		drive: null,
		maximum: Bn(e.control === "passive_fixed" ? e.fixed_temperature : e.max_flow, Rn)
	};
}
function Kn(e) {
	if (typeof e != "object" || !e || Array.isArray(e)) return null;
	let t = e;
	if (typeof t.circuit != "string" || !t.circuit) return null;
	let n = t.drive === "target" || t.drive === "position" ? t.drive : null, r = (e) => n === "target" ? Vn(e) : n === "position" ? Bn(e, [0, 100]) : null, i = Mn.find((e) => e === t.state) ?? null;
	return {
		circuit: t.circuit,
		drive: n,
		target: Vn(t.target),
		mixed: Vn(t.mixed_water),
		command: r(t.command),
		readBack: r(t.read_back),
		state: i,
		safety: Nn.find((e) => e === t.safety) ?? null,
		notClosing: t.valve_not_closing === !0,
		driveFailed: t.drive_failed === !0
	};
}
function qn(e) {
	let t = e?.attributes.mixing_circuits;
	if (!Array.isArray(t)) return [];
	let n = /* @__PURE__ */ new Set();
	return t.flatMap((e) => {
		let t = Kn(e);
		return !t || n.has(t.circuit) ? [] : (n.add(t.circuit), [t]);
	});
}
function Jn(e, t) {
	return e.find((e) => e.circuit === t) ?? null;
}
function Yn(e) {
	return (e % 3 + 3) % 3;
}
function Xn(e, t) {
	return e.notClosing ? t("mixing.not_closing") : e.state === "no_value" ? t("mixing.state_no_value") : e.state === "safety" || e.safety ? e.safety ? t(`mixing.safety_${e.safety}`) : t("mixing.state_safety") : e.state ? t(`mixing.state_${e.state}`) : null;
}
function Zn(e, t, n) {
	return e.command == null ? null : e.drive === "position" ? n("mixing.command_position", { value: `${G(e.command, t, 0)} %` }) : n("mixing.command_target", { value: K(e.command, t) });
}
function Qn(e) {
	return e != null && (e.notClosing || e.state === "safety" || e.safety != null || e.driveFailed);
}
function $n(e, t, n, r) {
	let i = t?.target ?? null, a = i ?? (e?.mode === "fixed" ? e.fixed : null), o = a == null ? e?.mode === "curve" ? r("schematic.plugin_valve_curve") : r("schematic.plugin_valve") : r("schematic.plugin_valve_target", { value: K(a, n, i == null ? 0 : 1) }), s = [], c = [];
	if (t) {
		t.mixed != null && s.push(r("mixing.mixed", { value: K(t.mixed, n) }));
		let e = Zn(t, n, r);
		e && (s.push(e), t.drive === "target" && t.target != null && Math.abs((t.command ?? 0) - t.target) < .05 || c.push(e));
		let i = Xn(t, r);
		i && !Qn(t) && (s.push(i), c.push(t.state ? r(`mixing.short_${t.state}`) : i));
	}
	return {
		fed: o,
		parts: s,
		brief: c,
		warning: t ? t.notClosing || t.state === "safety" || t.safety ? Xn(t, r) : t.driveFailed ? r("mixing.drive_failed") : null : null
	};
}
function er(e, t, n) {
	let r = (e) => nr(t, e), i = e.mixing_setpoint ? t[e.mixing_setpoint] : void 0, a = e.mixing_setpoint ? i?.attributes.drive_state : n?.state;
	return {
		mixed: e.mixing_sensor ? r(e.mixing_sensor) : n?.mixed ?? null,
		setpoint: e.mixing_setpoint ? r(e.mixing_setpoint) : n?.target ?? null,
		state: Mn.find((e) => e === a) ?? null
	};
}
function tr(e) {
	return typeof e.own_water == "boolean" ? e.own_water : e.control !== "unmixed_shared";
}
function nr(e, t) {
	let n = t ? e[t] : void 0;
	return n ? Bn(H(n), zn) : null;
}
function rr(e, t, n) {
	if (!e) return null;
	let r = e.maximum == null ? null : K(e.maximum, t, 0);
	if (e.mode === "curve" && e.slope != null && e.shift != null) {
		let i = {
			slope: G(e.slope, t, 2),
			shift: jn(e.shift, t, 1)
		};
		return r == null ? n("mixing.own_curve", i) : n("mixing.own_curve_max", {
			...i,
			max: r
		});
	}
	if (e.mode === "fixed" && e.fixed != null) {
		let i = K(e.fixed, t, 0);
		return r == null ? n("mixing.own_fixed", { value: i }) : n("mixing.own_fixed_max", {
			value: i,
			max: r
		});
	}
	return null;
}
function ir(e, t, n) {
	let r = qn(t);
	return e.filter(Hn).map((e) => {
		let t = Jn(r, e.id), i = typeof e.mixing_sensor == "string" && e.mixing_sensor ? e.mixing_sensor : null, a = i ? n[i]?.state : void 0, o = t?.safety === "sensor_lost" || a === "unavailable" ? "unavailable" : t?.mixed == null ? "unknown" : "ok";
		return {
			id: e.id,
			name: e.name,
			entity: i,
			status: o
		};
	});
}
// src/timeline.ts
var ar = 36e5;
function or(e) {
	let t = [
		"control_state",
		"control_setpoint",
		"demand_count",
		"boiler_called",
		"control"
	].map((t) => e.entities[t]).filter(An), n = e.circuits.flatMap((e) => [...Hn(e) ? [e.mixing_sensor, e.mixing_setpoint] : [], ...tr(e) ? [e.supply_sensor, e.return_sensor] : []]), r = e.hot_water_controls ?? {}, i = [r.dhw_setpoint_control, r.dhw_enable_control].filter(An);
	return [...new Set([
		...Object.values(e.signals),
		...t,
		e.weather,
		e.heat_demand,
		...i,
		...n
	].filter(An))];
}
function sr(e, t) {
	let n = e.signals, r = e.hot_water_controls?.dhw_setpoint_control, i = n.dhw_setpoint ? vr(t[n.dhw_setpoint]) : r?.startsWith("water_heater.") || r?.startsWith("climate.") ? vr(t[r], "temperature") : [];
	return {
		temperature: n.dhw_temperature ? vr(t[n.dhw_temperature]) : [],
		setpoint: i
	};
}
function cr(e, t, n, r, i) {
	let a = [
		["demand", e.heat_demand ?? e.entities.boiler_called],
		["flame", e.signals.flame],
		["ch", e.signals.ch_active],
		["dhw", e.signals.dhw_active]
	], o = [];
	for (let [e, s] of a) {
		if (!s) continue;
		let a = t[s], c = hr(a, i)?.state;
		o.push({
			key: e,
			stretches: Cr(a, n, r, (e) => e === "on"),
			on: c === "on" || c !== "off" && null
		});
	}
	return o;
}
var lr = /* @__PURE__ */ new Set([
	"regulating",
	"full_open",
	"held"
]);
function ur(e, t, n, r, i) {
	return e.circuits.filter(Hn).map((e, a) => {
		let o = typeof e.mixing_sensor == "string" ? t[e.mixing_sensor] : void 0, s = typeof e.mixing_setpoint == "string" ? t[e.mixing_setpoint] : void 0, c = (e) => e.attributes.drive_state, l = hr(s, i), u = l ? c(l) : null;
		return {
			id: e.id,
			name: e.name,
			colour: Yn(a),
			mixed: vr(o),
			setpoint: vr(s),
			driven: wr(s, n, r, (e) => lr.has(String(c(e)))),
			safety: wr(s, n, r, (e) => c(e) === "safety"),
			state: Mn.find((e) => e === u) ?? null,
			recorded: typeof e.mixing_setpoint == "string" && e.mixing_setpoint.length > 0
		};
	});
}
function dr(e, t, n, r, i) {
	let a = new Map(ur(e, t, n, r, i).map((e) => [e.id, e])), o = a.size, s = (e) => typeof e == "string" && e.length > 0;
	return e.circuits.flatMap((e) => {
		if (!tr(e)) return [];
		let n = a.get(e.id) ?? null, r = s(e.supply_sensor) ? e.supply_sensor : e.mixing_sensor, i = e.return_sensor;
		return !s(r) && !s(i) && !n ? [] : [{
			id: e.id,
			name: e.name,
			colour: n ? n.colour : Yn(o++),
			supply: s(r) ? vr(t[r]) : [],
			ret: s(i) ? vr(t[i]) : [],
			supplyNamed: s(r),
			returnNamed: s(i),
			mixing: n
		}];
	});
}
function fr(e) {
	return {
		key: "mixing",
		stretches: e.driven,
		on: e.state == null ? null : lr.has(e.state),
		circuit: {
			id: e.id,
			name: e.name,
			colour: e.colour,
			safety: e.safety,
			state: e.state
		}
	};
}
function pr(e) {
	let t = {};
	for (let [n, r] of Object.entries(e)) {
		let e = {};
		t[n] = [...r].sort((e, t) => e.lu - t.lu).map((t) => (t.a && (e = t.a), {
			t: t.lu * 1e3,
			state: t.s,
			attributes: e
		}));
	}
	return t;
}
function mr(e, t, n, r) {
	let i = null, a = (t, n) => {
		i ??= { ...e }, i[t] = n;
	};
	for (let r of n) {
		let n = t[r];
		if (!n) continue;
		let i = Date.parse(n.last_updated), o = e[r] ?? [];
		Number.isFinite(i) && (!o.length || i > o[o.length - 1].t) && a(r, [...o, {
			t: i,
			state: n.state,
			attributes: n.attributes
		}]);
	}
	for (let [t, n] of Object.entries(i ?? e)) {
		let e = 0;
		for (; e + 1 < n.length && n[e + 1].t <= r;) e++;
		e && a(t, n.slice(e));
	}
	return i ?? e;
}
function hr(e, t) {
	if (!e?.length || e[0].t > t) return;
	let n = 0, r = e.length - 1;
	for (; n < r;) {
		let i = n + r + 1 >> 1;
		e[i].t <= t ? n = i : r = i - 1;
	}
	return e[n];
}
function gr(e, t, n) {
	let r = { ...n };
	for (let [i, a] of Object.entries(e)) {
		if (!a.length) continue;
		let e = hr(a, t), o = new Date(e?.t ?? t).toISOString();
		r[i] = {
			entity_id: i,
			state: e?.state ?? "unknown",
			attributes: e?.attributes ?? n[i]?.attributes ?? {},
			last_changed: o,
			last_updated: o
		};
	}
	return r;
}
function _r(e, t) {
	return (e ?? []).map((e) => {
		let n = t ? e.attributes[t] : e.state, r = typeof n == "number" ? n : W(typeof n == "string" ? n : null);
		return [e.t, Number.isFinite(r) ? r : null];
	});
}
function vr(e, t) {
	return (e ?? []).map((e) => t ? [e.t, U(e.attributes[t])] : [e.t, Dn(W(e.state), e.attributes.unit_of_measurement)]);
}
function yr(e) {
	return (e ?? []).map((e) => "requested" in e.attributes ? [e.t, U(e.attributes.requested)] : [e.t, Dn(W(e.state), e.attributes.unit_of_measurement)]);
}
function br(e) {
	return e.map(([e, t]) => [e, t == null ? null : Cn(t)]);
}
function xr(e) {
	return e.some(([, e]) => e != null);
}
function Sr(e, t) {
	let n = null;
	for (let [r, i] of e) {
		if (r > t) break;
		n = i;
	}
	return n;
}
function Cr(e, t, n, r) {
	return wr(e, t, n, (e) => r(e.state));
}
function wr(e, t, n, r) {
	let i = [], a = null, o = e ?? [], s = hr(o, t);
	s && r(s) && (a = t);
	for (let e of o) e.t <= t || e.t > n || (r(e) && a == null && (a = e.t), !r(e) && a != null && (i.push([a, e.t]), a = null));
	return a != null && i.push([a, n]), i;
}
function Tr(e, t, n, r, i, a, o) {
	let s = (e) => (Math.min(n, Math.max(t, e)) - t) / (n - t) * a, c = (e) => (i - e) / (i - r) * o, l = "", u = !1;
	for (let r = 0; r < e.length; r++) {
		let [i, a] = e[r], o = r + 1 < e.length ? e[r + 1][0] : n;
		o <= t || i >= n || (a == null ? u = !1 : (l += `${u ? "L" : "M"}${s(Math.max(i, t)).toFixed(1)} ${c(a).toFixed(1)}L${s(o).toFixed(1)} ${c(a).toFixed(1)}`, u = !0));
	}
	return l;
}
function Er(e, t, n, r, i) {
	let a = [], o = Math.ceil(e / (n * ar)) * n * ar;
	for (let e = o; e <= t; e += n * ar) a.push({
		t: e,
		label: q(e, r, i)
	});
	return a;
}
function q(e, t, n) {
	try {
		let r = Ve(t) ? "numeric" : "2-digit";
		return new Intl.DateTimeFormat(t, {
			hour: r,
			minute: "2-digit",
			timeZone: n
		}).format(e);
	} catch {
		return Ye(e, n);
	}
}
function Dr(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			weekday: "short",
			day: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return String(Je(e, n));
	}
}
function Or(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			day: "numeric",
			month: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return String(Je(e, n));
	}
}
function kr(e, t, n, r, i) {
	let a = (t - e) * .04, o = (n) => n.t >= e + a && n.t <= t - a;
	if (t - e <= 1296e5) return Er(e, t, n ? 8 : 4, r, i).filter(o);
	let s = n && t - e > 3456e5 ? 2 : 1, c = [], l = 0;
	for (let n = Xe(e, i); n < t; n = Xe(n, i), l++) l % s === 0 && c.push({
		t: n,
		label: Dr(n, r, i)
	});
	return c.filter(o);
}
function Ar(e) {
	let t = Math.min(100, Math.max(0, e)).toFixed(3);
	return `left: ${t}%; transform: translateX(-${t}%)`;
}
var jr = .25;
function Mr(e, t, n, r, i = 0) {
	let a = r - n, o = (e) => {
		if (!(a > 0)) return 0;
		let t = (e - n) / a * 100;
		return Number.isNaN(t) ? 0 : Math.min(100, Math.max(0, t));
	}, s = o(e), c = Math.min(100, Math.max(jr, o(t) - s));
	return s + c >= 100 ? `right: 0%; width: ${c.toFixed(3)}%` : `left: ${Number.isFinite(i) && i > 0 ? `min(${s.toFixed(3)}%, calc(100% - ${i.toFixed(3)}px))` : `${s.toFixed(3)}%`}; width: ${c.toFixed(3)}%`;
}
function Nr(e, t, n, r) {
	let i = q(e, n, r);
	return t.live && t.to - t.from <= 1296e5 ? i : `${Dr(e, n, r)} ${i}`;
}
// src/analyses-starts.ts
function Pr(e, t, n) {
	let r = Ft(e, t, n);
	return {
		slots: r,
		week: Lt(Rt(r)),
		before: Lt(zt(r)),
		all: Lt(r),
		profile: Kt(r, n)
	};
}
function Fr(e, t) {
	return G(e, t.language, Bt(e));
}
function Ir(e, t) {
	let { week: n, before: r } = e;
	if (n.starts === null) return t.t("starts_too_few_days", {
		days: String(n.whole),
		need: "4"
	});
	let i = Fr(n.starts, t), a = Re(n.starts, t.textLanguage, Bt(n.starts));
	return r.starts === null ? t.t(`starts_week_${a}`, { count: i }) : t.t(`starts_week_before_${a}`, {
		count: i,
		before: Fr(r.starts, t)
	});
}
function Lr(e, t) {
	let { week: n, before: r } = e;
	if (n.starts === null || r.starts === null) return null;
	if (n.outdoor === null || r.outdoor === null) return t.t("starts_weather_only");
	let i = (e) => K(e, t.language).replace(" ", "\xA0");
	return t.t("starts_weather", {
		now: i(n.outdoor),
		before: i(r.outdoor)
	});
}
function Rr(e, t) {
	return Dr(e.start, t.language, t.zone);
}
function zr(e, t) {
	let n = Rr(e, t);
	if (e.starts === null) return t.t("day_none", { date: n });
	let r = Re(e.starts, t.textLanguage, 0), i = [t.t(`day_starts_${r}`, {
		date: n,
		count: G(e.starts, t.language, 0)
	})];
	return e.outdoor !== null && i.push(t.t("day_outdoor", { outdoor: K(e.outdoor, t.language) })), e.state === "part" && i.push(t.t("day_part")), i.join(", ");
}
var Br = (e) => String(e).padStart(2, "0");
function Vr(e, t, n, r) {
	let i = Br(t);
	return n === null ? e.count === null ? r.t("hour_mean_none", { hour: i }) : r.t("hour_mean", {
		hour: i,
		count: Fr(e.count, r)
	}) : e.count === null ? r.t("hour_none", {
		date: n,
		hour: i
	}) : r.t(e.state === "part" ? "hour_part" : "hour", {
		date: n,
		hour: i,
		count: G(e.count, r.language, 0)
	});
}
function Hr(e) {
	return e.pointed ?? e.held;
}
function Ur(e) {
	if (e.altKey || e.ctrlKey || e.metaKey) return;
	let t = [...e.currentTarget.querySelectorAll("button")], n = t.findIndex((t) => t === e.target.closest("button"));
	if (n < 0) return;
	let r = t.length - 1, i = {
		ArrowLeft: Math.max(0, n - 1),
		ArrowRight: Math.min(r, n + 1),
		Home: 0,
		End: r
	};
	Object.hasOwn(i, e.key) && (e.preventDefault(), t[i[e.key]].focus());
}
function Wr(e) {
	try {
		return e.matches(":focus-visible");
	} catch {
		return !0;
	}
}
var Gr = 56, Kr = 500;
function qr(e, t, n) {
	let r = Math.floor((t - e.left) / Math.min(Gr, e.width / n));
	return Math.max(0, Math.min(n - 1, r));
}
function Jr(e, t) {
	let n = (e) => qr(e.currentTarget.getBoundingClientRect(), e.clientX, t.length), r = (t) => e.finger?.id === t.pointerId && e.finger.lifted === null ? e.finger : null;
	return {
		down: (t) => {
			e.finger = t.pointerType === "touch" ? {
				id: t.pointerId,
				x: t.clientX,
				y: t.clientY,
				bar: n(t),
				slid: !1,
				lifted: null
			} : null;
		},
		move: (i) => {
			let a = r(i);
			if (!a) return;
			let o = n(i);
			if (!a.slid) {
				if (o === a.bar || Math.abs(i.clientX - a.x) <= Math.abs(i.clientY - a.y)) return;
				a.slid = !0;
			}
			e.held = t[o], e.pointed = null;
		},
		up: (e) => {
			let t = r(e);
			t && (t.lifted = Date.now());
		},
		cancel: (t) => {
			r(t) && (e.finger = null);
		}
	};
}
function Yr(e) {
	let t = e.finger;
	return e.finger = null, t !== null && t.slid && Date.now() - (t.lifted ?? Date.now()) <= Kr;
}
function Xr(e) {
	let { picked: t, value: n } = e, r = () => {
		t.pointed === n && (t.pointed = null);
	}, i = t.held === n;
	return A`<button
    type="button"
    class=${[
		`${e.kind}-col`,
		e.classes,
		e.count === 0 ? "zero" : "",
		i ? "held" : "",
		Hr(t) === n ? "shown" : ""
	].filter(Boolean).join(" ")}
    data-date=${e.kind === "day" ? n : M}
    data-hour=${e.kind === "hour" ? n : M}
    tabindex=${e.stop ? "0" : "-1"}
    aria-pressed=${i ? "true" : "false"}
    aria-label=${e.text}
    @pointerenter=${(e) => {
		e.pointerType !== "touch" && (t.pointed = n);
	}}
    @pointerleave=${r}
    @focus=${(e) => {
		t.stop = n, Wr(e.currentTarget) && (t.pointed = n);
	}}
    @blur=${r}
    @click=${() => {
		Yr(t) || (t.stop = n, t.held = t.held === n ? null : n, t.pointed = null);
	}}
  >${e.count === null ? M : A`<i class="${e.kind}-bar" style="height: ${(e.count / e.top * 100).toFixed(1)}%"></i>`}</button>`;
}
function Zr(e, t, n) {
	return A`<span class="rule" style="bottom: ${(e / t * 100).toFixed(1)}%" aria-hidden="true"><b>${n}</b></span>`;
}
var Qr = (e) => `grid-template-columns: repeat(${e}, minmax(0, ${Gr}px))`;
function $r(e, t, n) {
	let { slots: r } = e, i = Nt(Math.max(0, ...r.map((e) => e.starts ?? 0))), a = i[i.length - 1], o = r.length - 1, s = (r.find((e) => e.date === n.stop) ?? r[o]).date, c = new Set(Rt(r)), l = e.all.starts, u = Qr(r.length), d = Jr(n, r.map((e) => e.date));
	return A`<div class="days-plot" role="group" aria-label=${t.t("days_label")}>
    <div class="area">
      ${i.map((e) => Zr(e, a, G(e, t.language, 0)))}
      <div
        class="cols"
        style=${u}
        @keydown=${Ur}
        @pointerdown=${d.down}
        @pointermove=${d.move}
        @pointerup=${d.up}
        @pointercancel=${d.cancel}
      >
        ${_n(r, (e) => e.date, (e) => Xr({
		picked: n,
		value: e.date,
		stop: e.date === s,
		kind: "day",
		classes: [c.has(e) ? "recent" : "", e.state === "whole" ? "" : e.state].filter(Boolean).join(" "),
		count: e.starts,
		top: a,
		text: zr(e, t)
	}))}
      </div>
      ${l === null ? M : A`<div class="mean-line" style="bottom: ${(l / a * 100).toFixed(1)}%"></div>`}
    </div>
    <div class="places" style=${u} aria-hidden="true">
      ${r.map((e, n) => A`<span>${(o - n) % 7 == 0 ? Or(e.start, t.language, t.zone) : M}</span>`)}
    </div>
  </div>`;
}
function ei(e, t, n, r, i) {
	let a = Math.max(0, ...e.map((e) => e.count ?? 0)), o = t === null ? a || 1 : Math.max(1, a), s = t === null && a ? Fr(o, r) : G(o, r.language, 0), c = i.stop ?? 0, l = Qr(e.length), u = Jr(i, e.map((e, t) => t));
	return A`<div class="hours-plot" role="group" aria-label=${n}>
    <div class="area">
      ${Zr(0, o, G(0, r.language, 0))}${Zr(o, o, s)}
      <div
        class="cols"
        style=${l}
        @keydown=${Ur}
        @pointerdown=${u.down}
        @pointermove=${u.move}
        @pointerup=${u.up}
        @pointercancel=${u.cancel}
      >
        ${e.map((e, n) => Xr({
		picked: i,
		value: n,
		stop: n === c,
		kind: "hour",
		classes: e.state === "known" ? "" : e.state,
		count: e.count,
		top: o,
		text: Vr(e, n, t, r)
	}))}
      </div>
    </div>
    <div class="places" style=${l} aria-hidden="true">
      ${e.map((e, t) => A`<span>${t % 3 == 0 ? Br(t) : M}</span>`)}
    </div>
  </div>`;
}
function ti(e, t) {
	let { slots: n } = e, r = Rt(n), i = e.all.starts;
	return A`<div class="legend">
    ${[
		[
			"recent",
			t.t("legend_recent"),
			r.some((e) => e.starts !== null)
		],
		[
			"earlier",
			t.t("legend_earlier"),
			n.slice(0, -r.length).some((e) => e.starts !== null)
		],
		[
			"average",
			i === null ? "" : t.t("legend_mean", { count: Fr(i, t) }),
			i !== null
		],
		[
			"part",
			t.t("legend_part"),
			n.some((e) => e.state === "part")
		],
		[
			"none",
			t.t("legend_none"),
			n.some((e) => e.state === "none")
		]
	].filter(([, , e]) => e).map(([e, t]) => A`<span><i class="mark ${e}"></i>${t}</span>`)}
  </div>`;
}
function ni(e, t, n, r) {
	let i = e.slots.find((e) => e.date === Hr(n)) ?? null, a = i && Rr(i, t), o = i ? Gt(i, t.zone) : e.profile, s = r.pointed ?? (n.pointed === null ? r.held : null), c = s === null ? i ? zr(i, t) : "\xA0" : Vr(o[s], s, a, t), l = a === null ? t.t("hours_mean") : t.t("hours_day", { date: a }), u = Lr(e, t);
	return A`<section class="card starts-card" @keydown=${(e) => {
		e.key !== "Escape" || Hr(n) === null && Hr(r) === null || (n.pointed = n.held = null, r.pointed = r.held = null, e.stopPropagation());
	}}>
    <h3>${t.t("starts")}</h3>
    <p class="starts-sentence">${Ir(e, t)}</p>
    ${u === null ? M : A`<p class="starts-weather muted small">${u}</p>`}
    <p class="muted small">${t.t("starts_hint")}</p>
    ${t.zoneNote === null ? M : A`<p class="muted small">${t.zoneNote}</p>`}
    ${ti(e, t)} ${$r(e, t, n)}
    <p class="starts-line">${c}</p>
    <h4>${l}</h4>
    ${ei(o, a, l, t, r)}
  </section>`;
}
var ri = o`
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
`, ii = 36e5, ai = 24 * ii, oi = [
	"control",
	"call",
	"water",
	"alarm",
	"settings"
], si = {
	started: "control",
	stopped: "control",
	took_over: "control",
	handed_back: "control",
	hand_back_unconfirmed: "control",
	kept_at_save: "control",
	call_on: "call",
	call_off: "call",
	delay_hold: "call",
	water: "water",
	circuit_need: "water",
	circuit_need_end: "water",
	alarm_on: "alarm",
	alarm_changed: "alarm",
	alarm_off: "alarm",
	settings: "settings",
	hot_water_request: "call",
	hot_water_request_end: "call",
	interface_restart: "control",
	vt_off_hold: "control",
	mixing_target: "water",
	mixing_closed: "control",
	cutoff_start: "call",
	cutoff_end: "call",
	valves_held: "call",
	valves_held_end: "call",
	valve_hold: "control",
	valve_hold_end: "control",
	lowest_water_found: "water",
	probe_not_followed: "control",
	building_reset: "settings",
	building_restored: "settings"
};
function ci(e) {
	return si[e.kind] ?? "control";
}
var li = /* @__PURE__ */ new Set(["mqtt_top", "mqtt_node"]);
function ui(e) {
	let t = e.changes;
	return Array.isArray(t) ? t.flatMap((e) => {
		if (typeof e != "object" || !e || Array.isArray(e)) return [];
		let t = e, n = t.field;
		if (typeof n != "string" || !n.trim()) return [];
		let r = t.redacted === !0 || li.has(n.split(".").pop() ?? "");
		return [{
			field: n,
			before: r ? null : t.before,
			after: r ? null : t.after,
			unit: typeof t.unit == "string" && t.unit.trim() ? t.unit : null,
			redacted: r
		}];
	}) : null;
}
var di = {
	K: ["{u}", 1],
	"K/min": ["{u}/min", 1],
	K·d: ["{u}·d", 1],
	"kW/K": ["kW/{u}", -1],
	"/K·d": ["/{u}·d", -1],
	"/K": ["/{u}", -1]
};
function fi(e, t) {
	let n = t ?? "", r = V() === "°F";
	if (n === "°C") return {
		value: Cn(e),
		unit: V(),
		digits: r ? 1 : 3
	};
	let i = di[n];
	if (!i) return {
		value: e,
		unit: t,
		digits: 3
	};
	let [a, o] = i;
	return {
		value: o === 1 ? Tn(e) : En(e),
		unit: a.replace("{u}", V()),
		digits: n === "K" && r ? 1 : 3
	};
}
function pi(e, t, n) {
	if (e == null || e === "") return n.t("journal.value_none");
	if (typeof e == "boolean") return n.t(e ? "journal.value_on" : "journal.value_off");
	if (typeof e == "number") {
		if (!Number.isFinite(e)) return "—";
		let r = fi(e, t), i = new Intl.NumberFormat(n.language, { maximumFractionDigits: r.digits }).format(r.value);
		return r.unit ? `${i} ${r.unit}` : i;
	}
	if (typeof e == "string") return e;
	if (Array.isArray(e)) return e.length ? e.map((e) => pi(e, null, n)).join(", ") : n.t("journal.value_none");
	let r = JSON.stringify(e) ?? "—";
	return r.length > 80 ? `${r.slice(0, 79)}…` : r;
}
function mi(e, t, n, r) {
	return e === "control.valve_guard" && typeof t == "boolean" ? r.t(t ? "journal.value_valves_hold" : "journal.value_valves_alarm") : pi(t, n, r);
}
var hi = [
	"connection",
	"mode",
	"room_limits",
	"interface",
	"heating",
	"hot_water",
	"faults",
	"gas_power",
	"wired_thermostat",
	"level",
	"circuit",
	"control",
	"control_entity",
	"control_curve",
	"control_behaviour",
	"control_alarms",
	"control_relay"
];
function gi(e, t, n) {
	let r = e.split(".").filter(Boolean), i = r.pop() ?? e, a = n(i) || i.replace(/_/g, " ");
	return [...r.map((e, n) => n === 0 ? t(e) ?? e : e), a].join(" · ");
}
var _i = (e) => e.at * 1e3;
function vi(e, t, n, r, i) {
	let a = [], o = null;
	for (let s of e) {
		let e = _i(s);
		if (e > n) break;
		o == null && r(s) ? o = e : o != null && (i(s) || s.kind === "stopped") && (e >= t && a.push({
			start: Math.max(o, t),
			end: e,
			open: !1
		}), o = null);
	}
	return o != null && a.push({
		start: Math.max(o, t),
		end: n,
		open: !0
	}), a;
}
function yi(e, t, n) {
	return vi(e, t, n, (e) => e.kind === "call_on", (e) => e.kind === "call_off");
}
function bi(e, t, n) {
	return vi(e, t, n, (e) => e.kind === "took_over", (e) => e.kind === "handed_back");
}
var xi = /* @__PURE__ */ new Set([
	"alarm_on",
	"alarm_changed",
	"alarm_off"
]);
function Si(e, t, n) {
	return [...new Set(e.filter((e) => xi.has(e.kind) && e.subject != null).map((e) => e.subject ?? ""))].flatMap((r) => {
		let i = [], a = null, o = "warning", s = null, c = (e) => {
			a != null && e >= t && i.push({
				subject: r,
				level: o,
				span: {
					start: Math.max(a, t),
					end: e,
					open: !1
				}
			}), a = null;
		};
		for (let i of e) {
			let e = _i(i);
			if (e > n) break;
			let l = i.subject === r;
			i.kind === "stopped" || i.kind === "started" ? (c(e), i.kind === "started" && (s = e)) : l && (i.kind === "alarm_on" || i.kind === "alarm_changed") ? a == null ? (a = e, o = i.level ?? "alarm") : i.level !== "warning" && (o = "alarm") : l && i.kind === "alarm_off" && (a ?? (a = typeof i.duration == "number" ? e - i.duration * 1e3 : s ?? t, o = i.level ?? "warning"), c(e));
		}
		return a != null && i.push({
			subject: r,
			level: o,
			span: {
				start: Math.max(a, t),
				end: n,
				open: !0
			}
		}), i;
	});
}
function Ci(e, t, n) {
	let r = [], i = null;
	for (let a of e) {
		let e = _i(a);
		if (e > n) break;
		let o = i;
		if (a.kind === "water" && typeof a.value == "number") o = a.value;
		else if (a.kind === "handed_back" || a.kind === "stopped" || a.kind === "started") o = null;
		else continue;
		e < t || (r.length || r.push([t, i]), r.push([e, o])), i = o;
	}
	return r.length || r.push([t, i]), r.push([n, i]), r;
}
function wi(e, t, n, r) {
	return e.filter((e) => _i(e) >= t && _i(e) <= n && r.has(ci(e))).reverse();
}
function Ti(e, t, n, r = !1, i) {
	let a = t - e;
	if (a <= 1296e5) {
		let o = (a <= 432e5 ? 2 : r ? 6 : 3) * ii, s = [];
		for (let r = Math.ceil(e / o) * o; r <= t; r += o) s.push({
			t: r,
			label: q(r, n, i)
		});
		return s;
	}
	let o = a / ai, s = o > 8 ? r ? 4 : 2 : r && o > 4 ? 2 : 1, c = [], l = 0;
	for (let r = Xe(e, i); r <= t; r = Xe(r, i), l++) l % s || c.push({
		t: r,
		label: Dr(r, n, i)
	});
	return c;
}
function Ei(e) {
	let t = e.flatMap(([, e]) => e == null ? [] : [e]);
	if (!t.length) return [20, 60];
	let n = Math.floor((Math.min(...t) - 1) / 5) * 5, r = Math.ceil((Math.max(...t) + 1) / 5) * 5;
	return r - n < 10 && (r = n + 10), [n, r];
}
// src/why.ts
function Di(e, t, n) {
	let r = e.t(t, n);
	return r === t ? null : r;
}
function Oi(e, t) {
	let [n, r, i] = e;
	if (i === "difference" && typeof r == "number" && r < 0) {
		let e = Di(t, `why.${n}_negative`);
		if (e) return e;
	}
	return Di(t, `why.${n}`) ?? n;
}
function ki(e, t) {
	if (e < 60) return t.t("why.duration_s", { s: String(Math.round(e)) });
	let n = Math.round(e / 60);
	if (n < 60) return t.t("why.duration_min", { m: String(n) });
	let r = Math.floor(n / 60);
	if (r >= 48) return t.t("why.duration_d_h", {
		d: String(Math.floor(r / 24)),
		h: String(r % 24)
	});
	let i = n % 60;
	return i ? t.t("why.duration_h_min", {
		h: String(r),
		m: String(i)
	}) : t.t("why.duration_h", { h: String(r) });
}
function Ai(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			day: "numeric",
			month: "short",
			hour: Ve(t) ? "numeric" : "2-digit",
			minute: "2-digit",
			timeZone: n
		}).format(e);
	} catch {
		return `${Dr(e, t, n)} ${q(e, t, n)}`;
	}
}
function ji(e, t) {
	return e < 1e3 ? `${G(e, t, 0)} W` : `${G(e / 1e3, t, 1)} kW`;
}
function Mi(e, t, n = []) {
	let [r, i, a] = e;
	if (i == null) return "—";
	let o = t.language;
	switch (a) {
		case "temperature": return typeof i == "number" ? K(i, o) : "—";
		case "difference": return typeof i == "number" ? jn(i < 0 && Di(t, `why.${r}_negative`) ? -i : i, o) : "—";
		case "duration": return typeof i == "number" ? ki(i, t) : "—";
		case "percent": return typeof i == "number" ? `${G(i, o, 0)} %` : "—";
		case "moment": return typeof i == "number" ? Ai(i * 1e3, o, t.timeZone) : "—";
		case "count": return typeof i == "number" ? G(i, o, 0) : "—";
		case "power": return typeof i == "number" ? ji(i, o) : "—";
		case "code": return typeof i == "string" ? Di(t, `why.${r}_${i}`) ?? i : "—";
		case "rows": {
			let e = new Map(n.map((e) => [e.key, e.label || e.key]));
			return Array.isArray(i) ? i.map((t) => e.get(t) ?? t).join(", ") : "—";
		}
		default: return String(i);
	}
}
function Ni(e) {
	let t = e.facts.filter(([e]) => e.startsWith("rule_"));
	return {
		told: e.facts.filter(([e]) => !e.startsWith("rule_")),
		rule: t
	};
}
function Pi(e) {
	let t = [];
	for (let n of e.rows) for (let [e] of n.facts) t.includes(e) || t.push(e);
	return t;
}
function Fi(e) {
	return Pi({
		facts: [],
		rows: e.starts ?? []
	}).filter((e) => e !== "at");
}
function Ii(e, t) {
	let n = Li(e, "at")?.[1];
	return typeof n == "number" ? q(n * 1e3, t.language, t.timeZone) : e.key;
}
function Li(e, t) {
	return e.facts.find(([e]) => e === t);
}
var Ri = /* @__PURE__ */ new Set([
	"window",
	"window_pausing",
	"window_hold",
	"window_hold_pausing",
	"raised",
	"not_trusted"
]);
function zi(e) {
	let t = Li(e, "status")?.[1];
	return typeof t == "string" && Ri.has(t);
}
function Bi(e, t) {
	let n = e.at * 1e3;
	return n <= t && t - n <= 864e5;
}
function Vi(e) {
	return `${e.at}|${e.kind}|${e.subject ?? ""}|${(e.reasons ?? []).join(",")}`;
}
// src/gateway-health.ts
var Hi = "vtherm-smart-boiler-gateway-health", Ui = 6e4, Wi = ["failed_ignitions", "flame_losses"];
function Gi(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function Ki(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function qi(e) {
	return typeof e == "number" && Number.isInteger(e) && e >= 0 ? e : null;
}
function Ji(e) {
	if (!Gi(e) || !("gateway" in e)) throw new z("gateway");
	let t = e.gateway;
	if (t === null) return null;
	if (!Gi(t)) throw new z("gateway");
	let { state: n, facts: r, notes: i } = t;
	if (n !== null && typeof n != "string") throw new z("gateway.state");
	if (r !== null && !Gi(r)) throw new z("gateway.facts");
	if (!Array.isArray(i)) throw new z("gateway.notes");
	return {
		state: n,
		facts: r,
		notes: Xi(i)
	};
}
function Yi(e) {
	if (!Gi(e)) throw new z("ignition");
	let t = e.ignition;
	if (t == null) return null;
	if (!Gi(t)) throw new z("ignition");
	let { readings: n, facts: r, notes: i } = t;
	if (!Array.isArray(n)) throw new z("ignition.readings");
	if (r !== null && !Gi(r)) throw new z("ignition.facts");
	if (!Array.isArray(i)) throw new z("ignition.notes");
	return {
		readings: n.flatMap((e) => Gi(e) && typeof e.signal == "string" ? [{
			signal: e.signal,
			state: typeof e.state == "string" ? e.state : null,
			value: qi(e.value)
		}] : []),
		facts: r,
		notes: Xi(i)
	};
}
function Xi(e) {
	return e.flatMap((e) => Gi(e) && typeof e.code == "string" ? [{
		code: e.code,
		signal: typeof e.signal == "string" ? e.signal : null,
		values: Gi(e.values) ? e.values : {}
	}] : []);
}
function Zi(e, t, n, r, i = !1) {
	let a = qi(t), o = qi(n);
	if (e !== "ok" || a === null || o === null) return r.t("not_known_now");
	if (a === 0 && o === 0) return r.t("none");
	let s = (e) => G(e, r.language, 0);
	return r.t("counts", {
		day: s(a),
		week: i ? r.t("many") : s(o)
	});
}
function Qi(e, t) {
	if (e.code === "counted_since") {
		let n = Ki(e.values.at);
		return n === null ? null : t.t("counted_since", { date: Ai(n * 1e3, t.language, t.timeZone) });
	}
	if (e.code === "ha_off") {
		let n = Ki(e.values.hours);
		return n === null ? null : t.t("ha_off", { hours: G(n, t.language, +!Number.isInteger(n)) });
	}
	return e.code === "zero" ? t.t("count_zero") : null;
}
function $i(e, t) {
	let { state: n, facts: r, notes: i } = e, a = Ki(r?.last_restart);
	return {
		restarts: Zi(n, r?.restarts_24h, r?.restarts_7d, t, r?.more === !0),
		last: a === null ? null : Ai(a * 1e3, t.language, t.timeZone),
		notes: i.map((e) => Qi(e, t)).filter((e) => e !== null)
	};
}
function ea(e, t) {
	return e.readings.filter(({ signal: e }) => Wi.includes(e)).map(({ signal: n, state: r, value: i }) => ({
		signal: n,
		rises: Zi(r, e.facts?.[`${n}_24h`], e.facts?.[`${n}_7d`], t),
		notes: [i === null ? null : t.t("own_count", { count: G(i, t.language, 0) }), ...e.notes.filter((e) => e.signal === n).map((e) => Qi(e, t))].filter((e) => e !== null)
	}));
}
var ta = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 }
		};
	}
	constructor() {
		super(), this.started = !1, this.retry = new B(this, () => this.hass?.connection), this.answer = null, this.error = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.ask(), Ui);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	willUpdate() {
		this.toggleAttribute("hidden", !this.answer && !this.error);
	}
	updated() {
		!this.hass || this.started && this.asked === this.installation || (this.started = !0, this.asked = this.installation, this.ask());
	}
	async ask() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/gateway" }), t = [], n = (n) => {
				try {
					return n(e);
				} catch (e) {
					return t.push(e), null;
				}
			};
			this.answer = {
				gateway: n(Ji),
				ignition: n(Yi)
			}, this.error = t.length ? this.t("error", { message: R(t[0], this.hass?.language) }) : "", this.retry.done("gateway");
		} catch (e) {
			if (this.retry.dropped(e, "gateway", () => this.ask())) return;
			this.answer = null, this.error = this.t("error", { message: R(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return P(this.hass?.language, `gateway_health.${e}`, t);
	}
	render() {
		return !this.hass || !this.answer && !this.error ? M : A`<section class="card">
      <h3>${this.t("title")}</h3>
      ${this.parts({
			t: (e, t) => this.t(e, t),
			language: F(this.hass),
			timeZone: I(this.hass)
		})}
      ${this.error ? A`<p class="error" role="alert">${this.error}</p>` : M}
    </section>`;
	}
	parts(e) {
		let { gateway: t = null, ignition: n = null } = this.answer ?? {}, r = n ? ea(n, e) : [];
		return !t && !n ? this.error ? M : A`<p class="muted small" data-empty>${this.t("nothing_set_up")}</p>` : !t && !r.length ? A`<p class="muted small">${this.t("not_known_now")}</p>` : A`${t ? this.restarts($i(t, e)) : M}
    ${r.length ? this.counts(r) : M}`;
	}
	restarts(e) {
		return A`<dl>
        <div data-row="restarts">
          <dt>${this.t("restarts")}</dt>
          <dd>${e.restarts}</dd>
        </div>
        ${e.last === null ? M : A`<div data-row="last_restart">
              <dt>${this.t("last_restart")}</dt>
              <dd>${e.last}</dd>
            </div>`}
      </dl>
      ${e.notes.map((e) => A`<p class="muted small">${e}</p>`)}`;
	}
	counts(e) {
		return A`<dl>
      ${e.map((e) => A`<div data-row=${e.signal}>
          <dt>${this.t(e.signal)}</dt>
          <dd>${e.rises}</dd>
          ${e.notes.length ? A`<dd class="notes" data-count=${e.signal}>
                ${e.notes.map((e) => A`<p class="muted small">${e}</p>`)}
              </dd>` : M}
        </div>`)}
    </dl>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
    }
    :host([hidden]) {
      display: none;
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
    h3 {
      margin: 0 0 8px;
      font-size: 16px;
      font-weight: 600;
    }
    dl {
      margin: 8px 0 0;
    }
    dl > div {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 2px 12px;
      padding: 8px 0;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    dd {
      margin: 0;
      font-variant-numeric: tabular-nums;
    }
    /* A count's muted lines, below its row. */
    dd.notes {
      flex-basis: 100%;
    }
    dd.notes p {
      margin: 0;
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
      color: var(--error-color, #db4437);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-gateway-health") || customElements.define(Hi, ta);
// src/analyses-view.ts
var na = "vtherm-smart-boiler-analyses", ra = 18e5, ia = 300, J = {
	left: 44,
	right: 20,
	top: 12,
	bottom: 30
}, aa = 7, oa = 8, sa = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			only: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 },
			width: { state: !0 },
			section: { state: !0 },
			pointedDay: { state: !0 },
			heldDay: { state: !0 },
			pointedHour: { state: !0 },
			heldHour: { state: !0 },
			stopDay: { state: !0 },
			stopHour: { state: !0 },
			pointedDot: { state: !0 }
		};
	}
	constructor() {
		super(), this.retry = new B(this, () => this.hass?.connection), this.readAt = null, this.watched = null, this.only = null, this.answer = null, this.error = "", this.width = 640, this.section = tn(nn.section), this.pointedDay = null, this.heldDay = null, this.pointedHour = null, this.heldHour = null, this.stopDay = null, this.stopHour = null, this.pointedDot = null;
		let e = this;
		this.days = {
			finger: null,
			get pointed() {
				return e.pointedDay;
			},
			set pointed(t) {
				e.pointedDay = t;
			},
			get held() {
				return e.heldDay;
			},
			set held(t) {
				e.heldDay = t;
			},
			get stop() {
				return e.stopDay;
			},
			set stop(t) {
				e.stopDay = t;
			}
		}, this.hours = {
			finger: null,
			get pointed() {
				return e.pointedHour;
			},
			set pointed(t) {
				e.pointedHour = t;
			},
			get held() {
				return e.heldHour;
			},
			set held(t) {
				e.heldHour = t;
			},
			get stop() {
				return e.stopHour;
			},
			set stop(t) {
				e.stopHour = t;
			}
		};
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchDays(), ra), this.hasUpdated && (this.requestUpdate(), this.outdated() && this.fetchDays());
	}
	outdated() {
		let [e, t, n] = [
			this.readAt,
			Date.now(),
			L(this.hass)
		];
		return e === null || this.error !== "" || t - e >= ra || Ke(e, n) !== Ke(t, n);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer), this.watch(null);
	}
	firstUpdated() {
		this.fetchDays();
	}
	willUpdate() {
		if (this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0), !this.answer) return;
		let { slots: e } = this.startsOf(this.answer), t = (t) => t !== null && !e.some((e) => e.date === t);
		t(this.heldDay) && (this.heldDay = null), t(this.pointedDay) && (this.pointedDay = null);
	}
	updated() {
		this.watch(this.isConnected ? this.renderRoot.querySelector(".plot") : null);
	}
	watch(e) {
		e !== this.watched && (this.resize?.disconnect(), this.resize = void 0, this.watched = e, e && (this.resize = new ResizeObserver(([e]) => {
			let t = Math.round(e.contentRect.width);
			t > 0 && Math.abs(t - this.width) > 1 && (this.width = t);
		}), this.resize.observe(e)));
	}
	fetchDays() {
		return this.only === "diagnostics" ? Promise.resolve() : (this.reading ??= this.readDays().finally(() => this.reading = void 0), this.reading);
	}
	async readDays() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/days" });
			gt(e, "days"), this.answer = e, this.readAt = Date.now(), this.error = "", this.retry.done("days");
		} catch (e) {
			if (this.retry.dropped(e, "days", () => this.fetchDays())) return;
			this.error = this.t("analyses.error", { message: R(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	get textLanguage() {
		let e = this.hass?.language;
		return e && Ie(e) !== Fe.en ? e : "en";
	}
	choose(e) {
		this.section = e, nn.section = e;
	}
	empty(e, ...t) {
		return A`<p class="empty"><b>${e}</b>${t.map((e) => A` <span class="muted">${e}</span>`)}</p>`;
	}
	startsOf(e) {
		let t = Date.now(), n = L(this.hass), r = Ke(t, n), i = this.starts;
		if (i && i.answer === e && i.zone === n && i.today === r) return i.data;
		let a = Pr(e.days, t, n);
		return this.starts = {
			answer: e,
			zone: n,
			today: r,
			data: a
		}, a;
	}
	startsBox(e) {
		let t = this.startsOf(e);
		if (!t.slots.length) return this.empty(this.t("analyses.starts"), this.t(this.installation?.signals?.flame ? "analyses.no_starts" : "analyses.empty_no_flame"));
		let n = L(this.hass);
		return ni(t, {
			t: (e, t) => this.t(`analyses.${e}`, t),
			language: this.language,
			textLanguage: this.textLanguage,
			zone: n,
			zoneNote: n && He(this.hass) ? this.t("analyses.hours_zone", { zone: n }) : null
		}, this.days, this.hours);
	}
	gas(e, t) {
		return `${G(e, this.language, e < 10 ? 2 : 1)}${t ? ` ${t}` : ""}`;
	}
	dotText(e, t) {
		return this.t("analyses.day", {
			date: Or(e.start * 1e3, this.language, L(this.hass)),
			outdoor: K(e.outdoor, this.language),
			gas: this.gas(e.gas, t),
			group: this.t(e.controlled ? "analyses.control" : "analyses.observing")
		});
	}
	resultText(e, t) {
		let n = (e, t) => this.t(`analyses.result_${e}`, t), r = (e) => G(e, this.language, 0);
		switch (e.kind) {
			case "less":
			case "more": return n(e.kind, { percent: r(e.percent) });
			case "too_few_days": return n(`too_few_days_${e.group}`, {
				observing: r(e.observing),
				control: r(e.control),
				need: r(t.min_days ?? aa)
			});
			case "too_little_spread": {
				let r = Tn(t.min_spread_k ?? oa), i = (e, t) => `${G(e, this.language, t)} ${V()}`;
				return n(`too_little_spread_${e.group}`, {
					spread: i(Math.floor(Tn(e.spread) * 10) / 10, 1),
					need: i(r, Math.abs(r - Math.round(r)) < 1e-6 ? 0 : 1)
				});
			}
			case "not_heating":
			case "too_scattered": return n(`${e.kind}_${e.group}`);
			default: return n(e.kind);
		}
	}
	rangeText(e) {
		return e.kind !== "less" && e.kind !== "more" ? null : this.t(`analyses.result_range_${e.kind}`, {
			from: G(e.from, this.language, 0),
			to: G(e.to, this.language, 0)
		});
	}
	plot(e, t, n) {
		let r = Math.max(260, this.width), { x: [i, a], y: [o, s] } = kt(e), [c, l] = [Cn(i), Cn(a)], u = (e) => J.left + (e - c) / (l - c) * (r - J.left - J.right), d = (e) => u(Cn(e)), f = (e) => ia - J.bottom - (e - o) / (s - o) * (ia - J.top - J.bottom), p = qt.flatMap((t) => {
			let n = e[t].line;
			if (!n) return [];
			let r = (e) => n.intercept + n.slope * e;
			return [j`<line class="fit ${t}" x1=${d(n.low)} y1=${f(r(n.low))} x2=${d(n.high)} y2=${f(r(n.high))}></line>`];
		}), m = (e) => j`<circle
        class="day ${e.controlled ? "control" : "observing"} ${e.fitted ? "" : "hollow"}"
        cx=${d(e.outdoor)}
        cy=${f(e.gas)}
        r="4.5"
        @mouseenter=${() => this.pointedDot = e.start}
        @mouseleave=${() => this.pointedDot = null}
      ><title>${this.dotText(e, t)}</title></circle>`, h = (e, t, n) => {
			let r = jt(Ot(e, t, n).step);
			return At(e, t, n).map((e) => ({
				v: e,
				text: G(e, this.language, r)
			}));
		};
		return A`<svg
      class="signature"
      width=${r}
      height=${ia}
      viewBox="0 0 ${r} ${ia}"
      role="img"
      aria-label=${this.t("analyses.signature_summary", {
			count: String(e.days.length),
			result: n
		})}
    >
      ${h(o, s).map(({ v: e, text: t }) => j`<line class="grid" x1=${J.left} x2=${r - J.right} y1=${f(e)} y2=${f(e)}></line>
          <text class="tick" x=${J.left - 6} y=${f(e) + 4} text-anchor="end">${t}</text>`)}
      ${h(c, l, r < 420 ? 4 : 6).map(({ v: e, text: t }) => j`<line class="grid" x1=${u(e)} x2=${u(e)} y1=${J.top} y2=${ia - J.bottom}></line>
          <text class="tick" x=${u(e)} y=${ia - J.bottom + 16} text-anchor=${u(e) > r - J.right - 20 ? "end" : "middle"}>${t} ${V()}</text>`)}
      ${p}
      ${e.days.filter((e) => !e.controlled).map(m)}
      ${e.days.filter((e) => e.controlled).map(m)}
    </svg>`;
	}
	axisNote(e, t) {
		return t ? this.t("analyses.y_unit", { unit: t }) : this.t(e.gas_source === "meter" ? "analyses.y_no_unit" : "analyses.y_estimated");
	}
	slope(e, t, n) {
		let r = t[e].line;
		if (!r) return M;
		let i = this.gas(-r.slope * En(1), n);
		return A`<p class="slope muted small">${this.t(`analyses.slope_${e}`, { gas: i })}</p>`;
	}
	signatureBox(e, t) {
		let n = this.t("analyses.signature"), r = Yt(e.signature), i = Xt(e.signature), a = this.t("analyses.left_out", { count: G(i, this.language, 0) });
		if (!r) {
			let r = $t(e, t).map((e) => e === "left_out" ? a : this.t(`analyses.${e}`));
			return this.empty(n, ...r);
		}
		let o = e.gas_unit ?? "", s = Zt(r), c = this.resultText(s, r), l = this.rangeText(s), u = r.days.find((e) => e.start === this.pointedDot);
		return A`<section class="card signature-card">
      <h3>${n}</h3>
      <p class="result">${c}</p>
      ${l === null ? M : A`<p class="result-range muted small">${l}</p>`}
      ${i > 0 ? A`<p class="left-out muted small">${a}</p>` : M}
      <p class="muted small">${this.t("analyses.signature_hint")}</p>
      <div class="legend">
        <span><i class="dot observing"></i>${this.t("analyses.observing")}</span>
        <span><i class="dot control"></i>${this.t("analyses.control")}</span>
        <span><i class="dot hollow"></i>${this.t("analyses.not_fitted")}</span>
      </div>
      <div class="plot">${this.plot(r, o, c)}</div>
      <p class="muted small axis-note">${this.axisNote(e, o)}</p>
      <p class="signature-line">${u ? this.dotText(u, o) : "\xA0"}</p>
      ${qt.map((e) => this.slope(e, r, o))}
    </section>`;
	}
	fromDays(e) {
		let t = this.retry.waiting, n = this.error ? A`<p class="error card" role="alert">${this.error}</p>` : this.answer ? e(this.answer) : t ? M : A`<p class="muted small loading">${this.t("panel.loading")}</p>`;
		return A`${t ? A`<p class="muted small reconnecting">${this.t("panel.reconnecting")}</p>` : M}${n}`;
	}
	box(e, t) {
		switch (e) {
			case "burner": return this.fromDays((e) => this.startsBox(e));
			case "energy": return this.fromDays((e) => this.signatureBox(e, t));
			case "diagnostics": return A`<vtherm-smart-boiler-gateway-health .hass=${this.hass} .installation=${t}></vtherm-smart-boiler-gateway-health>`;
		}
	}
	render() {
		let e = this.installation;
		if (!this.hass || !e) return M;
		let t = this.only;
		return t ? A`<div class="box" data-section=${t}>${this.box(t, e)}</div>` : A`<nav class="sections" aria-label=${this.t("analyses.sections.label")}>
        ${en.map((e) => A`<button
            type="button"
            class="section"
            data-section=${e}
            aria-current=${this.section === e ? "page" : "false"}
            @click=${() => this.choose(e)}
          >
            ${this.t(`analyses.sections.${e}`)}
          </button>`)}
      </nav>
      ${en.map((t) => A`<div class="box" data-section=${t} ?hidden=${this.section !== t}>${this.box(t, e)}</div>`)}`;
	}
	static {
		this.styles = [o`
      :host {
        display: flex;
        flex-direction: column;
        gap: 16px;
        container-type: inline-size;
        --sb-observing: #2a78d6;
        --sb-control: #eb6834;
        --sb-bar: #2a78d6;
        --sb-bar-earlier: #84b9f3;
        --sb-hatch: var(--divider-color, rgba(0, 0, 0, 0.12));
        --sb-no-data: repeating-linear-gradient(45deg, transparent 0 3px, var(--sb-hatch) 3px 5px);
      }
      :host([dark]) {
        --sb-observing: #5b9cf0;
        --sb-control: #f08a5d;
        --sb-bar: #5b9cf0;
        --sb-bar-earlier: #2d5f9c;
      }
      [hidden] {
        display: none !important;
      }
      /* The sub-tabs, quieter than the page's own tabs above them. */
      .sections {
        display: flex;
        gap: 4px;
        overflow-x: auto;
        white-space: nowrap;
        box-shadow: inset 0 -1px 0 var(--divider-color, rgba(0, 0, 0, 0.12));
      }
      .section {
        appearance: none;
        flex: none;
        height: 40px;
        margin: 0;
        padding: 0 10px;
        border: 0;
        border-bottom: 2px solid transparent;
        background: none;
        font: inherit;
        font-size: 14px;
        color: var(--secondary-text-color);
        cursor: pointer;
      }
      .section[aria-current="page"] {
        color: var(--primary-text-color);
        font-weight: 600;
        border-bottom-color: var(--primary-color, #03a9f4);
      }
      .section:focus-visible {
        outline: 2px solid var(--primary-color, #03a9f4);
        outline-offset: -3px;
        border-radius: 4px;
      }
      /* The browser's forced colours draw a transparent line too. */
      @media (forced-colors: active) {
        .section:not([aria-current="page"]) {
          border-bottom-color: Canvas;
        }
      }
      .box {
        display: flex;
        flex-direction: column;
        gap: 12px;
        min-width: 0;
      }
      .empty {
        margin: 0;
        font-size: 14px;
        line-height: 1.45;
      }
      .empty span {
        display: block;
        margin-top: 4px;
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
      /* The title steps back: the sentence with the result is what is read first. */
      h3 {
        margin: 0;
        font-size: 14px;
        font-weight: 500;
        color: var(--secondary-text-color);
      }
      p {
        margin: 6px 0;
      }
      .box > p {
        margin: 0;
      }
      .muted {
        color: var(--secondary-text-color);
      }
      .small {
        font-size: 12px;
        line-height: 1.45;
      }
      .error {
        color: var(--error-color, #db4437);
      }
      .legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 14px;
        font-size: 12px;
        font-variant-numeric: tabular-nums;
        color: var(--secondary-text-color);
      }
      .legend span {
        display: inline-flex;
        align-items: center;
        gap: 6px;
      }
      .dot {
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 50%;
      }
      .dot.observing {
        background: var(--sb-observing);
      }
      .dot.control {
        background: var(--sb-control);
      }
      .dot.hollow {
        box-shadow: inset 0 0 0 2px var(--secondary-text-color);
      }
      .result {
        margin: 6px 0 4px;
        font-size: 16px;
        font-weight: 600;
        line-height: 1.35;
      }
      .result-range,
      .left-out {
        margin: 0 0 6px;
      }
      .plot {
        width: 100%;
        overflow: hidden;
        margin-top: 10px;
      }
      svg.signature {
        display: block;
        max-width: 100%;
      }
      .grid {
        stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
        stroke-width: 1;
      }
      .tick {
        fill: var(--secondary-text-color);
        font-size: 11px;
        font-variant-numeric: tabular-nums;
      }
      .fit {
        stroke-width: 2.5;
        stroke-linecap: round;
      }
      .fit.observing {
        stroke: var(--sb-observing);
      }
      .fit.control {
        stroke: var(--sb-control);
      }
      circle.day {
        stroke: var(--card-background-color, #fff);
        stroke-width: 2;
        cursor: default;
      }
      circle.day.observing {
        fill: var(--sb-observing);
      }
      circle.day.control {
        fill: var(--sb-control);
      }
      circle.day.hollow {
        fill: var(--card-background-color, #fff);
        stroke-width: 2;
      }
      circle.day.hollow.observing {
        stroke: var(--sb-observing);
      }
      circle.day.hollow.control {
        stroke: var(--sb-control);
      }
      circle.day:hover {
        r: 6.5;
      }
      .axis-note {
        margin-top: 2px;
      }
      .signature-line {
        min-height: 1.4em;
        font-size: 13px;
        line-height: 1.4;
        font-variant-numeric: tabular-nums;
      }
      .slope {
        margin: 2px 0;
        font-variant-numeric: tabular-nums;
      }
      @container (max-width: 560px) {
        .signature-line {
          min-height: 2.8em;
        }
      }
    `, ri];
	}
};
customElements.get("vtherm-smart-boiler-analyses") || customElements.define(na, sa);
// src/burner.ts
var ca = [
	0,
	5,
	10,
	15,
	20,
	30,
	45
];
function la(e, t, n) {
	return e.filter((e) => e.end > t - n && e.start <= t).sort((e, t) => e.start - t.start);
}
function ua(e) {
	let t = e?.attributes.under_3_min;
	return typeof t == "number" && Number.isFinite(t) ? t : null;
}
function da(e) {
	return e.start_seen && e.end_seen;
}
function fa(e, t, n) {
	let r = 0, i = 0;
	for (let a of e) a.kind !== "ch" || da(a) || (!a.start_seen && a.start > t + 60 || !a.end_seen && a.end < n - 60 ? i += 1 : r += 1);
	return {
		window: r,
		gap: i
	};
}
function pa(e, t) {
	let n = [.../* @__PURE__ */ new Set([...ca, t])].filter((e) => e >= 0).sort((e, t) => e - t), r = n.map((e, r) => ({
		from: e,
		to: r + 1 < n.length ? n[r + 1] : Infinity,
		count: 0,
		short: e < t
	}));
	for (let t of e) {
		if (t.kind !== "ch" || !da(t)) continue;
		let e = (t.end - t.start) / 60, n = r.find((t) => e >= t.from && e < t.to);
		n && (n.count += 1);
	}
	return r;
}
var ma = /* @__PURE__ */ new Set(["median_burn", "short_burn_share"]);
function ha(e, t) {
	return t != null && ma.has(e) && t.complete < 5;
}
function ga(e, t) {
	if (e.heating) return {
		starts: e.heating.starts,
		complete: e.heating.complete_burns,
		shown: t
	};
	let n = e.burns.filter((e) => e.kind === "ch");
	return {
		starts: n.filter((e) => e.start_seen).length,
		complete: n.filter(da).length,
		shown: t
	};
}
function _a(e, t) {
	return e.filter((e) => e.start < t).length;
}
function va(e) {
	return Math.max(1, Math.round((e.end - e.start) / 60));
}
function ya(e, t, n, r, i) {
	let a = new Map(t.map((e) => [Ke(e.start * 1e3, i), e]));
	return e.map((e) => {
		let t = e.date === r, i = t ? n?.heating : a.get(e.date), o = i?.starts ?? null, s = i?.burn_s ?? null;
		return {
			date: e.date,
			start: e.start,
			today: t,
			starts: o,
			short: i?.short_burns ?? null,
			meanMin: o && s != null ? s / o / 60 : null
		};
	});
}
// src/alarms.ts
var ba = (e) => typeof e == "number" && Number.isInteger(e) && e >= 0;
function xa(e) {
	if (typeof e != "object" || !e || Array.isArray(e)) return null;
	let { window: t, samples: n, needed: r, hours: i } = e;
	if (t !== "recent" && t !== "baseline" || !ba(n) || !ba(r) || r <= n) return null;
	let a = typeof i == "number" && Number.isFinite(i) && i > 0 ? i : null;
	return i != null && a == null ? null : {
		window: t,
		samples: n,
		needed: r,
		hours: a
	};
}
var Sa = (e) => typeof e == "string" ? e : null;
function Ca(e) {
	let t = gt(e, "alarms"), n = gt(e, "unknown"), r = gt(e, "checks");
	if (!t.every((e) => typeof e?.key == "string" && (e.level === "alarm" || e.level === "warning"))) throw new z("alarms");
	if (!r.every((e) => typeof e?.key == "string" && typeof e.state == "string" && Array.isArray(e.codes))) throw new z("checks");
	let i = e.shortfalls, a = {};
	if (typeof i == "object" && i && !Array.isArray(i)) for (let [e, t] of Object.entries(i)) {
		let r = n.includes(e) ? xa(t) : null;
		r && (a[e] = r);
	}
	return {
		alarms: t.map((e) => ({
			...e,
			reason: Sa(e.reason),
			finding: Sa(e.finding)
		})),
		unknown: n,
		shortfalls: a,
		checks: r
	};
}
function wa(e, t, n) {
	let r = t === "alarm_pressure_falling" ? "readings" : t === "alarm_hysteresis_drift" ? "pauses" : "samples", i = {
		samples: String(n.samples),
		needed: String(n.needed)
	};
	return n.window === "baseline" ? e(`checks.shortfall_baseline_${r}`, i) : e(`checks.shortfall_recent_${r}`, {
		...i,
		hours: String(Math.round(n.hours ?? 24))
	});
}
function Ta(e) {
	let t = e.alarms.filter((e) => e.level === "alarm").length;
	return {
		alarms: t,
		warnings: e.alarms.length - t
	};
}
function Ea(e) {
	let { alarms: t, warnings: n } = Ta(e);
	return t ? "alarm" : n ? "warning" : e.checks.some((e) => e.state === "problem") ? "attention" : e.unknown.length || e.checks.some((e) => e.state === "unknown") ? "unknown" : "well";
}
// src/circuit-name.ts
function Da(e, t) {
	return /^\d+$/.test(e) ? t("schematic.circuit_number", { number: e }) : e;
}
// src/water-source.ts
var Oa = [
	"calling",
	"held",
	"nobody"
], ka = "main";
function Aa(e) {
	return e === "main" ? `circuit:${ka}` : e;
}
function ja(e) {
	return `${e}:floor`;
}
function Ma(e) {
	return Array.isArray(e) && e.every((e) => typeof e == "string" && e !== "") ? [...new Set(e)] : null;
}
function Na(e) {
	let t = e?.attributes, n = Oa.find((e) => e === t?.water_basis), r = Ma(t?.water_groups), i = Ma(t?.water_rooms), a = Ma(t?.water_unknown_rooms);
	return !n || !r || !i || !a || n === "nobody" != (r.length === 0) || n === "nobody" && i.length > 0 ? null : {
		basis: n,
		groups: r,
		rooms: i,
		unknownRooms: a
	};
}
function Pa(e, t) {
	return {
		...e.room_names,
		...Object.fromEntries(e.circuits.flatMap((e) => {
			let n = Da(e.name, t), r = [[Aa(e.id), n]];
			return e.control === "unmixed_shared" && r.push([ja(e.id), t("water_source.floor", { name: n })]), r;
		}))
	};
}
function Fa(e, t, n, r) {
	let i = (e) => n?.[e] ?? e, a = (e) => [...new Set(e.map(i))].join(", "), o = t.groups.map((t) => t === "main" ? e("water_source.main") : i(t)).join(", "), s = a(t.rooms), c = (t.basis === "nobody" ? r : null) || e(`water_source.${t.basis === "nobody" ? "nobody" : t.basis === "held" ? s ? "held" : "held_no_rooms" : s ? "calling" : "calling_itself"}`, {
		groups: o,
		rooms: s
	});
	return t.unknownRooms.length ? `${c} ${e("water_source.unknown_rooms", { rooms: a(t.unknownRooms) })}` : c;
}
// src/curve.ts
function Ia(e) {
	let t = [
		e.hard_max,
		e.circuit_max,
		e.boiler_max
	].filter((e) => typeof e == "number" && Number.isFinite(e)), n = Math.min(...t);
	return {
		lowest: typeof e.hard_min == "number" ? Math.min(e.hard_min, n) : null,
		highest: n
	};
}
function La(e) {
	let { lowest: t, highest: n } = Ia(e), r = t ?? e.room;
	return {
		outdoorFrom: Math.min(-20, Math.floor(e.design_outdoor / 5) * 5 - 5),
		outdoorTo: 20,
		waterFrom: Math.max(0, Math.floor(r / 5) * 5 - 5),
		waterTo: Math.ceil(Math.max(n, e.design_flow) / 5) * 5 + 5
	};
}
function Ra(e, t, n) {
	return {
		x: (t - e.outdoorFrom) / (e.outdoorTo - e.outdoorFrom),
		y: (e.waterTo - n) / (e.waterTo - e.waterFrom)
	};
}
function za(e, t, n, r) {
	return t.map(([t, i], a) => {
		let { x: o, y: s } = Ra(e, t, i);
		return `${a ? "L" : "M"}${(o * n).toFixed(1)} ${(s * r).toFixed(1)}`;
	}).join("");
}
function Ba(e, t, n) {
	let r = [];
	for (let i = Math.ceil(e / n) * n; i <= t + 1e-9; i += n) r.push(Math.round(i * 10) / 10);
	return r;
}
function Va(e, t, n) {
	return V() === "°C" ? Ba(e, t, n).map((e) => ({
		at: e,
		label: e + 0
	})) : Ba(Cn(e), Cn(t), n * 2).map((e) => ({
		at: wn(e),
		label: e + 0
	}));
}
function Ha(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function Ua(e) {
	let t = e?.attributes ?? {}, n = Ha(t.curve_outdoor) == null ? null : U(t.curve_outdoor), r = Ha(t.target) == null ? null : U(t.target);
	return n == null || r == null ? null : {
		outdoor: n,
		water: r
	};
}
function Wa(e) {
	let t = e?.attributes.curve_outdoor_now;
	return Ha(t) == null ? null : U(t);
}
function Ga(e, t) {
	return H(e) ?? U(t?.attributes.read_back);
}
function Ka(e, t, n) {
	let r = e == null || !t ? null : bo(t, e);
	return r == null && n == null ? null : {
		outdoor: e,
		water: r,
		boiler: n
	};
}
function qa(e) {
	let { entities: t, signals: n } = e;
	return {
		control: t.control_state,
		setpoint: t.control_setpoint,
		boilerSetpoint: n.ch_setpoint,
		outdoor: n.outdoor,
		weather: e.weather ?? void 0,
		flame: n.flame,
		hotWater: n.dhw_active,
		heating: n.ch_active
	};
}
function Ja(e) {
	return [...new Set(Object.values(e).filter((e) => !!e))];
}
function Ya(e, t) {
	let n = hr(e, t);
	return n ? Dn(W(n.state), n.attributes.unit_of_measurement) : null;
}
function Xa(e, t, n) {
	let r = t.outdoor ? Ya(e[t.outdoor], n) : null;
	if (r != null) return r;
	let i = t.weather ? hr(e[t.weather], n) : void 0;
	return i ? U(i.attributes.temperature, i.attributes.temperature_unit) : null;
}
function Za(e, t) {
	let n = [], r = -Infinity;
	for (let i of [...new Set(e)].sort((e, t) => e - t)) {
		let e = Math.floor(i / 36e5);
		if (e === r) continue;
		let a = t(i);
		a && (r = e, n.push(a));
	}
	return n;
}
function Qa(e, t) {
	let n = t.control ? e[t.control] ?? [] : [];
	return Za(n.filter((e) => e.state === "heating").map((e) => e.t), (r) => {
		let i = hr(n, r)?.attributes ?? {}, a = Ha(i.curve_outdoor) == null ? null : U(i.curve_outdoor), o = (t.setpoint ? Ya(e[t.setpoint], r) : null) ?? (t.boilerSetpoint ? Ya(e[t.boilerSetpoint], r) : null) ?? (Ha(i.target) == null ? null : U(i.target));
		return a == null || o == null ? null : [a, o];
	});
}
var $a = /* @__PURE__ */ new Set([
	"disabled",
	"not_allowed",
	"handed_back"
]);
function eo(e, t) {
	let { boilerSetpoint: n, heating: r, flame: i, hotWater: a, control: o } = t;
	if (!n || !(r || i)) return [];
	let s = (t, n) => t ? hr(e[t], n)?.state === "on" : !1, c = (e) => r ? s(r, e) : s(i, e) && !s(a, e), l = (t) => {
		let n = o ? hr(e[o], t)?.state : void 0;
		return n != null && $a.has(n);
	};
	return Za(Ja(t).flatMap((t) => (e[t] ?? []).map((e) => e.t)), (r) => {
		if (!c(r) || !l(r)) return null;
		let i = Ya(e[n], r), a = Xa(e, t, r);
		return i == null || a == null ? null : [a, i];
	});
}
var to = {
	min: .2,
	max: 4,
	step: .05
}, no = {
	min: -15,
	max: 15,
	step: .5
}, ro = [
	"slope",
	"shift",
	"ramp_k_per_min",
	"decision_interval_min"
], io = ["slope", "shift"], ao = (e, t, n) => Math.min(n, Math.max(t, e));
function oo(e) {
	let t = e.page;
	return t ? ro.filter((e) => e in t) : [...io];
}
function so(e, t) {
	let n = e.page?.[t];
	if (n) return n;
	if (t === "slope") return {
		...to,
		unit: null
	};
	let r = V() === "°F";
	return {
		min: Tn(no.min),
		max: Tn(no.max),
		step: r ? 1 : no.step,
		unit: V()
	};
}
function co(e) {
	return e.unit?.startsWith("°F") ? 9 / 5 : 1;
}
function lo(e, t) {
	return e * co(t);
}
function uo(e, t) {
	return e / co(t);
}
function fo(e, t) {
	let n = {};
	for (let [r, i] of Object.entries(go(e, t))) {
		let t = so(e, r);
		n[r] = po(lo(i, t), t);
	}
	return n;
}
function po(e, t) {
	let n = Math.max(0, -Math.floor(Math.log10(t.step)) + 1), r = Math.round((e - t.min) / t.step) * t.step + t.min;
	return ao(Number(r.toFixed(n)), t.min, t.max);
}
function mo(e, t) {
	let n = e[t];
	return typeof n == "number" && Number.isFinite(n) ? n : null;
}
function ho(e) {
	let t = {
		slope: e.slope,
		shift: e.shift
	};
	for (let n of oo(e)) {
		let r = mo(e, n);
		r != null && (t[n] = r);
	}
	return t;
}
function go(e, t) {
	let n = {};
	for (let r of oo(e)) {
		let i = t[r];
		i != null && i !== mo(e, r) && (n[r] = i);
	}
	return n;
}
function _o(e) {
	return ao(Number((Math.round(e / to.step) * to.step).toFixed(2)), to.min, to.max);
}
function vo(e, t) {
	return e.room + t.slope * (e.room - e.design_outdoor) + t.shift;
}
function yo(e, t, n, r) {
	return { slope: _o((e.waterTo - ao(t, 0, 1) * (e.waterTo - e.waterFrom) - r.shift - n.room) / (n.room - n.design_outdoor)) };
}
function bo(e, t) {
	for (let n = 1; n < e.length; n++) {
		let [r, i] = e[n - 1], [a, o] = e[n];
		if (t >= r && t <= a) return a === r ? i : i + (o - i) * (t - r) / (a - r);
	}
	return null;
}
function xo(e, t) {
	let n = qn(t);
	return e.circuits.filter(Hn).map((e, t) => ({
		id: e.id,
		name: e.name,
		control: e.control,
		colour: Yn(t),
		settings: Un(e),
		target: Jn(n, e.id)?.target ?? null
	}));
}
function So(e, t) {
	let n = e.curve ? Ia(e.curve).highest : null, r = [];
	for (let i of e.circuits) for (let e of ["water", "floor"]) {
		let a = Gn(i, e);
		if (!a) continue;
		let o = [a.maximum, n].filter((e) => e != null && Number.isFinite(e));
		r.push({
			id: e === "floor" ? ja(i.id) : Aa(i.id),
			name: i.name,
			control: i.control,
			colour: Yn(t + r.length),
			settings: {
				...a,
				maximum: o.length ? Math.min(...o) : null
			},
			target: null,
			own: e,
			circuit: i.id
		});
	}
	return r;
}
function Co(e) {
	return e.own ? e.id : Aa(e.id);
}
function wo(e) {
	return [ka, ...e.circuits.filter((e) => (e.control === "separate" || e.control === "through_boiler") && Wn(e, "water") === "main_curve").map((e) => Aa(e.id))];
}
function To(e) {
	let { mode: t, slope: n, shift: r, maximum: i } = e;
	return t !== "curve" || n == null || r == null || i == null || i <= 10 ? null : {
		slope: n,
		shift: r,
		hard_min: 10,
		hard_max: i
	};
}
function Eo(e, t) {
	if (t.mode !== "fixed" || t.fixed == null) return null;
	let n = t.maximum == null ? t.fixed : Math.min(t.fixed, t.maximum);
	return [[e.outdoorFrom, n], [e.outdoorTo, n]];
}
function Do(e, t, n) {
	if (e == null) return null;
	let r = t ?? (n ? bo(n, e) : null);
	return r == null ? null : {
		outdoor: e,
		water: r
	};
}
function Oo(e, t) {
	let n = Math.min(...t.filter((e) => Number.isFinite(e)));
	return !Number.isFinite(n) || n - 2 >= e.waterFrom ? e : {
		...e,
		waterFrom: Math.max(0, Math.floor(n / 5) * 5 - 5)
	};
}
function ko(e) {
	return typeof e == "number" && Number.isFinite(e) && Math.abs(e) <= 40;
}
function Ao(e, t) {
	if (!Number.isFinite(e.outdoorFrom) || !Number.isFinite(e.outdoorTo) || !(e.outdoorFrom < e.outdoorTo)) return e;
	let n = t.filter((e) => Number.isFinite(e));
	if (!n.length) return e;
	let r = Math.max(...n), i = Math.min(...n), { outdoorFrom: a, outdoorTo: o } = e;
	return r > o && (o = Math.max(o, Math.min(40, Math.floor(r / 5) * 5 + 5))), i < a && (a = Math.min(a, Math.max(-40, Math.ceil(i / 5) * 5 - 5))), a === e.outdoorFrom && o === e.outdoorTo ? e : {
		...e,
		outdoorFrom: a,
		outdoorTo: o
	};
}
var jo = ["slope", "shift"];
function Mo(e, t, n = "mixing") {
	return `${n}_${t}.${e}`;
}
function No(e, t) {
	let n = e.page;
	return n ? t.filter((e) => e.settings.mode === "curve" && e.settings.slope != null && e.settings.shift != null && jo.every((t) => Mo(e.circuit ?? e.id, t, e.own) in n)) : [];
}
function Po(e, t, n, r = "mixing") {
	return e.page?.[Mo(t, n, r)] ?? so({
		...e,
		page: void 0
	}, n);
}
function Fo(e, t, n) {
	return Po(e, t.circuit ?? t.id, n, t.own);
}
function Io(e) {
	let t = {};
	for (let n of e) {
		let { slope: e, shift: r } = n.settings;
		e != null && r != null && (t[n.id] = {
			slope: e,
			shift: r
		});
	}
	return t;
}
function Lo(e, t) {
	let n = {};
	if (!t) return n;
	for (let r of jo) t[r] !== e.settings[r] && (n[r] = t[r]);
	return n;
}
function Ro(e, t, n) {
	let r = {};
	for (let i of t) {
		let t = Lo(i, n[i.id]);
		for (let [n, a] of Object.entries(t)) {
			let t = Fo(e, i, n), o = `${i.own ?? "mixing"}_${n}`;
			(r[i.circuit ?? i.id] ??= {})[o] = po(lo(a, t), t);
		}
	}
	return r;
}
// src/status.ts
var Y = "vtherm_smart_boiler";
function X(e, t, n, r, i) {
	return e?.(`component.vtherm_smart_boiler.entity.${t}.${n}.${r}`) || i;
}
var zo = (e) => typeof e == "number" && Number.isFinite(e) && e >= 0;
function Bo(e) {
	if (typeof e != "object" || !e) return null;
	let t = e, n = [
		"call",
		"restart",
		"hot_water",
		"unknown",
		"short_calls"
	];
	return n.every((e) => zo(t[e])) ? {
		...Object.fromEntries(n.map((e) => [e, t[e]])),
		interface_restart: zo(t.interface_restart) ? t.interface_restart : 0,
		hold: zo(t.hold) ? t.hold : 0,
		pause: zo(t.pause) ? t.pause : 0
	} : null;
}
var Vo = [
	"problem",
	"info",
	"missing",
	"data",
	"fine"
], Ho = [
	"upper",
	"very_short_share",
	"short_share",
	"mean_return",
	"condensing_return",
	"min_to_design",
	"crossover",
	"min_power_kw",
	"mean_burn_min",
	"season_days",
	"window_days",
	"mean_return_days",
	"triggers_days"
], Uo = {
	monitored_days: "days",
	heating_burns: "count",
	checks_made: "count",
	frequent_starts: "per_hour",
	some_starts: "per_hour",
	few_starts: "per_hour",
	start_loss_high: "loss",
	start_loss_low: "loss",
	low_condensing: "share",
	some_condensing: "share",
	good_condensing: "share",
	load_often_below_min_power: "share",
	load_below_min_fast_cycles: "share",
	load_below_min_large_boiler: "share",
	load_below_min_room_control: "share",
	load_below_min_warm_water: "share",
	load_below_min_cold_water: "share",
	load_below_min_warm_water_main_curve: "share",
	load_below_min_cold_water_main_curve: "share",
	load_below_min_cause_unknown: "share",
	load_sometimes_below_min_power: "share",
	load_rarely_below_min_power: "share"
};
function Wo(e) {
	let t = e?.attributes.reasons;
	if (!Array.isArray(t)) return [];
	let n = t.flatMap((e) => {
		if (typeof e != "object" || !e) return [];
		let t = e;
		if (typeof t.code != "string" || !Vo.includes(t.kind)) return [];
		let n = Bo(t.triggers);
		return [{
			code: t.code,
			kind: t.kind,
			value: typeof t.value == "number" ? t.value : null,
			limit: typeof t.limit == "number" ? t.limit : null,
			...typeof t.detail == "string" ? { detail: t.detail } : {},
			...Object.fromEntries(Ho.flatMap((e) => typeof t[e] == "number" ? [[e, t[e]]] : [])),
			...n ? { triggers: n } : {},
			...typeof t.cause == "string" ? { cause: t.cause } : {}
		}];
	});
	return Vo.flatMap((e) => n.filter((t) => t.kind === e));
}
var Go = [
	"days_without_bands",
	"season_not_seen",
	"too_few_days"
], Ko = ["plain", "season"];
function qo(e, t) {
	return typeof e == "string" && t.includes(e) ? e : null;
}
function Jo(e) {
	let t = e?.attributes;
	if (!t) return null;
	let n = t.days_read_back, r = {
		provisional: t.provisional === !0,
		heatingDays: Z(t.heating_days),
		unseen: Z(t.season_unseen),
		reference: typeof t.season_reference == "string" ? t.season_reference : null,
		underControl: Z(t.days_under_control),
		splitGuessed: t.burn_split_guessed === !0,
		provisionalCause: qo(t.provisional_cause, Go),
		startsMethod: qo(t.starts_method, Ko),
		daysReadBack: zo(n) ? Math.round(n) : null
	}, i = r.heatingDays != null || r.unseen != null || r.underControl != null;
	return r.provisional || r.splitGuessed || i ? r : null;
}
function Yo(e) {
	let t = e?.attributes.days_read_back;
	return zo(t) && Math.round(t) > 0 ? Math.round(t) : null;
}
function Xo(e, t) {
	return e.window_days == null ? t.find((e) => e.window_days != null)?.window_days ?? null : e.window_days;
}
var Zo = /* @__PURE__ */ new Set([
	"frequent_starts",
	"some_starts",
	"few_starts",
	"start_loss_high",
	"start_loss_low",
	"low_condensing",
	"some_condensing",
	"good_condensing"
]), Qo = /* @__PURE__ */ new Set([
	"frequent_starts",
	"some_starts",
	"few_starts"
]), $o = {
	window: null,
	method: null,
	day: null
};
function es(e) {
	let t = e?.attributes.sizing;
	if (typeof t != "object" || !t) return null;
	let n = t, r = {
		minPower: Z(n.min_power_kw),
		maxPower: Z(n.max_power_kw),
		designLoad: Z(n.design_load_kw),
		designOutdoor: Z(n.design_outdoor),
		minToDesign: Z(n.min_to_design),
		largeFrom: Z(n.large_from),
		tooLarge: typeof n.too_large == "boolean" ? n.too_large : null
	};
	return r.minPower == null && r.maxPower == null && r.designLoad == null ? null : r;
}
var ts = "—";
function ns(e, t, n, r = $o) {
	let i = Uo[e.code], a = (e) => e == null ? ts : `${n.number(e * 100, 0)} %`, o = (e) => e == null ? ts : i === "share" ? a(e) : i === "loss" ? `${n.number(e * 100, 1)} %` : i === "per_hour" || i === "days" ? n.number(e, 1) : n.number(e, 0), s = Zo.has(e.code) && r.window != null, c = {
		value: o(e.value),
		limit: o(e.limit),
		upper: o(e.upper),
		line: e.condensing_return == null ? ts : n.temperature(e.condensing_return),
		crossover: e.crossover == null ? ts : n.temperature(e.crossover),
		power: e.min_power_kw == null ? ts : `${n.number(e.min_power_kw, 1)} kW`,
		burn: e.mean_burn_min == null ? ts : `${n.number(e.mean_burn_min, 0)} min`,
		season: e.season_days == null ? ts : n.number(e.season_days, 0),
		window: e.window_days == null ? ts : n.number(e.window_days, 0),
		ratio: a(e.min_to_design),
		outdoor: t?.designOutdoor == null ? ts : n.temperature(t.designOutdoor),
		large: a(t?.largeFrom),
		span: s ? n.t("checks.span_window", { days: n.number(r.window, 0) }) : ""
	}, l = n.t(`checks.why_${e.code}`, c);
	return e.code.startsWith("load_") && e.code !== "load_unknown" ? `${n.t("checks.why_load_rounds", c)} ${l}` : Qo.has(e.code) && r.method ? `${l} ${n.t(`checks.method_${r.method}`)}` : l;
}
function rs(e, t, n = $o) {
	let r = (e) => `${t.number(e * 100, 0)} %`, i = (e) => e == null ? null : t.number(e, 0), a = [];
	if (Qo.has(e.code) && n.day != null && a.push(t.t("checks.last_24h", { value: t.number(n.day, 1) })), e.short_share != null && a.push(t.t("checks.under_10_min", { value: r(e.short_share) })), e.very_short_share != null && a.push(t.t("checks.under_3_min", { value: r(e.very_short_share) })), e.mean_return != null) {
		let n = t.temperature(e.mean_return), r = i(e.mean_return_days);
		a.push(r == null ? t.t("checks.mean_return", { value: n }) : t.t("checks.mean_return_days", {
			value: n,
			days: r
		}));
	}
	let o = e.triggers, s = o && zo(o.hold) ? o.hold : 0, c = o && zo(o.pause) ? o.pause : 0;
	if (o && o.call + o.restart + o.hot_water + o.interface_restart + s + c + o.unknown > 0) {
		let n = (e) => t.number(e, 0), r = {
			call: n(o.call),
			restart: n(o.restart),
			hot_water: n(o.hot_water),
			interface: n(o.interface_restart),
			hold: n(s),
			pause: n(c),
			unknown: n(o.unknown)
		}, l = `checks.by_trigger${o.interface_restart > 0 ? "_interface" : ""}${s > 0 ? "_hold" : ""}${c > 0 ? "_pause" : ""}`, u = t.t(l, r), d = i(e.triggers_days);
		a.push(d == null ? u : t.t("checks.by_trigger_days", {
			days: d,
			split: u
		}));
	}
	return a;
}
function is(e, t) {
	return e.cause ? t.t("checks.cause", {
		cause: t.t(`why.finding_${e.cause}`),
		advice: t.t(`why.advice_${e.cause}`)
	}) : "";
}
var as = [
	"rest",
	"cycling_rooms_short",
	"cycling_at_setpoint",
	"short_gap",
	"hot_water",
	"restart",
	"unknown"
];
function os(e) {
	if (typeof e != "object" || !e) return [];
	let t = e;
	if (!zo(t.burn_h) || !as.every((e) => zo(t[e]))) return [];
	let n = (e) => t[e];
	return [{
		low: Z(t.low),
		high: Z(t.high),
		burnHours: t.burn_h,
		rest: n("rest"),
		cyclingRoomsShort: n("cycling_rooms_short"),
		cyclingAtSetpoint: n("cycling_at_setpoint"),
		shortGap: n("short_gap"),
		hotWater: n("hot_water"),
		restart: n("restart"),
		interfaceRestart: zo(t.interface_restart) ? t.interface_restart : 0,
		unknown: n("unknown"),
		crossover: t.crossover === !0
	}];
}
function ss(e) {
	let t = e?.attributes.breaks;
	if (typeof t != "object" || !t) return null;
	let n = t, r = Array.isArray(n.bands) ? n.bands.flatMap(os) : [], i = (e) => e.burnHours + e.rest + e.cyclingRoomsShort + e.cyclingAtSetpoint + e.shortGap + e.hotWater + e.restart + e.interfaceRestart + e.unknown;
	if (!r.some((e) => i(e) > 0)) return null;
	let a = Z(n.span_h);
	return {
		days: a == null || !(a >= 0) ? null : a / 24,
		crossover: Z(n.crossover),
		rows: r,
		restart: r.reduce((e, t) => e + t.restart, 0),
		interfaceRestart: r.reduce((e, t) => e + t.interfaceRestart, 0),
		unknown: r.reduce((e, t) => e + t.unknown, 0)
	};
}
function cs(e, t) {
	let n = (e) => t.number(e, 0);
	return [
		e.unknown ? t.t("checks.breaks_not_told", { count: n(e.unknown) }) : "",
		e.restart ? t.t("checks.breaks_restart", { count: n(e.restart) }) : "",
		e.interfaceRestart ? t.t("checks.breaks_interface_restart", { count: n(e.interfaceRestart) }) : ""
	].filter(Boolean).join(" · ");
}
function ls(e, t) {
	return e.low == null || e.high == null ? t.t("checks.breaks_no_outdoor") : t.t("checks.breaks_range", {
		low: t.temperature(e.low),
		high: t.temperature(e.high)
	});
}
var us = [
	"connection",
	"long_burn",
	"outdoor_sensor_problem"
], ds = /* @__PURE__ */ new Set(["outdoor_sensor_problem", "alarm_second_circuit_lost"]);
function fs(e, t, n) {
	if (t !== "alarm_circuit_too_hot" || typeof n != "string") return null;
	let r = X(e, "binary_sensor", t, "state_attributes.circuits.name", "");
	return r ? `${r}: ${n}` : n;
}
var ps = (e) => e.filter((e) => typeof e == "string" && e.trim() !== "");
function ms(e, t, n, r) {
	let i = n === "alarm_outdoor_silent" && r ? t[r] : void 0;
	if (i?.state !== "on") return [];
	let { sensors: a, rooms_held: o } = i.attributes, s = [], c = Array.isArray(a) ? ps(a) : [];
	if (c.length) {
		let n = c.map((e) => {
			let n = t[e]?.attributes.friendly_name;
			return typeof n == "string" && n.trim() ? n : e;
		});
		s.push(e("checks.outdoor_silent_sensors", { names: n.join(", ") }));
	}
	if (Array.isArray(o)) {
		let t = ps(o);
		t.length ? s.push(e("checks.outdoor_silent_rooms", { names: t.join(", ") })) : o.length || s.push(e("checks.outdoor_silent_no_rooms"));
	}
	return s;
}
var hs = [
	"alarm",
	"warning",
	"unknown",
	"not_applicable",
	"clear"
], gs = /* @__PURE__ */ new Set(["burns_follow_call", "circuit_not_measured"]);
function _s(e, t) {
	let n = t.state;
	if (n === "unavailable" || n === "unknown") return "unknown";
	if (e === "connection") return n === "off" ? "alarm" : "clear";
	let r = t.attributes.reason;
	return n === "off" && typeof r == "string" && gs.has(r) ? "not_applicable" : n === "on" ? t.attributes.level === "warning" || e === "long_burn" || e === "outdoor_sensor_problem" ? "warning" : "alarm" : "clear";
}
function vs(e, t, n = {}) {
	let r = Object.keys(e).filter((e) => e.startsWith("alarm_") || us.includes(e)), i = t[e.features ?? ""]?.attributes ?? {}, a = (e, t) => t.state === "unavailable" && n[e] != null && i[n[e]] === "inactive";
	return r.flatMap((n) => {
		let r = t[e[n]];
		if (!r || a(n, r)) return [];
		let i = r.attributes, o = typeof i.reason == "string" ? i.reason : ds.has(n) && typeof i.status == "string" ? i.status : null, s = Array.isArray(i.circuits) ? i.circuits.filter((e) => typeof e == "string") : [];
		return [{
			key: n,
			entityId: r.entity_id,
			...s.length ? { circuits: s } : {},
			...typeof i.water_of == "string" ? { waterOf: i.water_of } : {},
			severity: _s(n, r),
			reason: o,
			limit: typeof i.limit == "number" ? i.limit : null,
			cause: typeof i.cause == "string" ? i.cause : null,
			shortfall: i.samples_window == null ? null : xa({
				window: i.samples_window,
				samples: i.samples,
				needed: i.samples_needed,
				hours: i.samples_hours
			})
		}];
	}).sort((e, t) => hs.indexOf(e.severity) - hs.indexOf(t.severity) || e.key.localeCompare(t.key));
}
var ys = [
	"unavailable",
	"stale",
	"ok",
	"not_mapped"
];
function bs(e) {
	let t = e?.attributes.signals;
	if (typeof t != "object" || !t || Array.isArray(t)) return [];
	let n = Object.entries(t).flatMap(([e, t]) => ys.includes(t) ? [{
		signal: e,
		status: t
	}] : []);
	return ys.flatMap((e) => n.filter((t) => t.status === e));
}
var xs = [
	"days",
	"spread",
	"accuracy"
], Ss = [
	"measured",
	"learned",
	"entered"
], Cs = {
	house_not_measured: ["loss_coefficient", "heating_threshold"],
	heat_loss_not_measured: ["loss_coefficient"],
	heating_threshold_not_measured: ["heating_threshold"]
};
function ws(e, t) {
	let n = e != null && Object.hasOwn(Cs, e) ? Cs[e] : [], r = null, i = Infinity;
	for (let e of n) {
		let n = t(e), a = n?.progress?.days;
		a == null || a >= i || (r = n, i = a);
	}
	return r;
}
var Z = (e) => typeof e == "number" && Number.isFinite(e) ? e : null;
function Ts(e) {
	if (!Array.isArray(e) || e.length !== 2) return null;
	let [t, n] = e, r = Z(t), i = Z(n);
	return r == null || i == null ? null : r <= i ? [r, i] : [i, r];
}
var Es = (e) => {
	let t = Z(e);
	return t != null && t >= 0 ? t : null;
};
function Ds(e) {
	if (!e) return null;
	let t = e.attributes, n = typeof t.source == "string" ? t.source : null, r = typeof t.waits_for == "string" ? t.waits_for : null, i = r == null && (n == null || Ss.includes(n)), a = r == null ? null : {
		waitsFor: xs.includes(r) ? r : null,
		days: Es(t.heating_days),
		daysNeeded: Es(t.heating_days_needed),
		spread: Es(t.outdoor_spread),
		spreadNeeded: Es(t.outdoor_spread_needed),
		accuracy: Es(t.accuracy),
		likelyRange: Ts(t.likely_range),
		early: Z(t.early)
	}, o = typeof t.reset_at == "string" ? Date.parse(t.reset_at) : NaN;
	return {
		value: W(e.state),
		unit: typeof t.unit_of_measurement == "string" ? t.unit_of_measurement : "",
		source: n,
		confidence: Z(t.confidence),
		entered: Z(t.entered),
		measured: i ? Z(t.measured) : null,
		measuredConfidence: i ? Z(t.measured_confidence) : null,
		measuredRange: i ? Ts(t.measured_range) : null,
		mismatch: t.mismatch === !0,
		early: n === "early",
		progress: a,
		reset: Number.isFinite(o) ? {
			at: o,
			daysBefore: Es(t.reset_days_before),
			daysSince: Es(t.reset_days_since)
		} : null
	};
}
function Os(e) {
	let t = e.progress;
	return e.measured != null || e.early || t != null && ((t.days ?? 0) > 0 || t.early != null);
}
var ks = [
	"no_data",
	"inactive",
	"good_enough",
	"not_applicable",
	"short_everywhere",
	"undecided"
];
function As(e) {
	let t = e?.attributes.state;
	return typeof t == "string" && ks.includes(t) ? `checks.lowest_water_why.${t}` : null;
}
var js = {
	good_enough: "checks.lowest_water_no_change",
	no_data: "checks.lowest_water_counting",
	short_everywhere: "checks.lowest_water_no_value",
	undecided: "checks.lowest_water_cannot_tell",
	inactive: "checks.lowest_water_none",
	not_applicable: "checks.lowest_water_none"
};
function Ms(e) {
	let t = e?.attributes.state;
	return typeof t == "string" ? js[t] ?? null : null;
}
function Ns(e) {
	let t = e?.attributes ?? {}, n = Z(t.reference), r = Z(t.reference_to);
	return {
		band: n != null && r != null && r > n ? [n, r] : null,
		counted: Es((Array.isArray(t.bands) ? t.bands : []).find((e) => typeof e == "object" && !!e && !Array.isArray(e) && e.from === n)?.counted),
		needed: Es(t.band_burns_needed),
		undecided: Es(t.undecided_burns),
		outdoor: Z(t.estimate_outdoor)
	};
}
var Ps = [
	"off",
	"holding",
	"below",
	"no_live_reading",
	"invalid"
], Fs = [
	"sensor",
	"weather",
	"held",
	"average_24h",
	"cold_day"
], Is = [
	"heating",
	"idle",
	"fallback"
];
function Ls(e) {
	if (typeof e != "number") return null;
	let t = U(e);
	return ko(t) ? t : null;
}
function Rs(e) {
	let t = e?.attributes;
	if (!e || typeof t != "object" || !t) return null;
	let n = t.outdoor_cutoff;
	if (typeof n != "string" || !Ps.includes(n)) return null;
	let r = typeof t.outdoor_cutoff_since == "string" ? Date.parse(t.outdoor_cutoff_since) : NaN, i = typeof t.outdoor_cutoff_band == "number" && Number.isFinite(t.outdoor_cutoff_band) && t.outdoor_cutoff_band >= 0 ? En(t.outdoor_cutoff_band) : null;
	return {
		status: n,
		controlling: Is.includes(e.state),
		since: Number.isFinite(r) ? r : null,
		threshold: Ls(t.outdoor_cutoff_threshold),
		band: i,
		outdoor: Ls(t.curve_outdoor_now),
		source: typeof t.outdoor_source == "string" && Fs.includes(t.outdoor_source) ? t.outdoor_source : null
	};
}
// src/valves.ts
var zs = [
	"least_pause",
	"valves_not_known",
	"valves_too_closed",
	"small_rooms_wait",
	"valves_opening",
	"only_held_valves"
];
function Bs(e) {
	return typeof e == "string" && zs.includes(e) ? e : null;
}
function Vs(e, t) {
	return (e?.state === "on" || e?.state === "off" ? e : t)?.attributes?.call_reason;
}
function Hs(e) {
	return typeof e == "number" && Number.isFinite(e) && e >= 0 ? e : null;
}
function Us(e) {
	return typeof e == "number" && Number.isFinite(e) && e > 0 ? e : null;
}
function Ws(e) {
	return typeof e == "number" && Number.isInteger(e) && e >= 0 ? e : null;
}
function Gs(e) {
	return Array.isArray(e) ? e.filter((e) => typeof e == "string" && e.trim() !== "").map((e) => e.trim()) : [];
}
function Ks(e) {
	if (!e || typeof e.attributes != "object" || e.attributes === null) return null;
	let t = e.attributes, n = Us(t.start_above);
	if (n == null) return null;
	let r = Bs(t.reason);
	return {
		held: e.state === "on" || e.state !== "off" && null,
		reason: r != null && r !== "valves_opening" ? r : t.reason === "outdoor_cutoff" ? "outdoor_cutoff" : null,
		mayStart: typeof t.may_start == "boolean" ? t.may_start : null,
		start: n,
		stop: Us(t.stop_below),
		sum: Hs(t.openings_sum),
		notKnown: Ws(t.openings_not_known),
		liftedBy: [...new Set(Gs(t.limits_lifted_by))]
	};
}
function qs(e, t) {
	let n = e?.entities?.heating_held;
	if (!n || !e?.entities?.alarm_valves_not_known) return !1;
	let r = t[n]?.state;
	return r !== void 0 && r !== "on" && r !== "off";
}
function Js(e) {
	if (e?.state !== "on" || typeof e.attributes != "object" || e.attributes === null) return null;
	let t = e.attributes;
	return {
		rooms: Gs(t.rooms),
		valves: Gs(t.valves),
		circuits: Gs(t.circuits)
	};
}
function Ys(e, t, n) {
	let r = Bs(e);
	if (r == null) return null;
	let i = {
		reason: r,
		sum: null,
		start: null,
		valves: []
	};
	if (r === "valves_not_known") {
		i.valves = Js(n)?.valves ?? [];
		let e = Ks(t);
		return e?.held === !0 && e.reason === r && e.notKnown != null && (i.notKnown = e.notKnown), i;
	}
	if (r !== "valves_too_closed") return i;
	let a = Ks(t);
	return a?.held === !0 && a.reason === r && (a.sum != null && a.sum >= a.start || (i.sum = a.sum, i.start = a.start)), i;
}
function Xs(e, t) {
	let n = t[e.entities?.valve_held ?? ""];
	if (n && n.state !== "on") return /* @__PURE__ */ new Set();
	let r = t[e.entities?.demand_count ?? ""], i = r?.state;
	if (typeof i != "string" || i.trim() === "" || !Number.isFinite(Number(i))) return /* @__PURE__ */ new Set();
	let a = r?.attributes?.calling_zones, o = n?.attributes?.zones, s = n?.attributes?.rooms, c = e.room_names ?? {}, l = Array.isArray(s) ? new Set(Gs(s)) : null, u = (e) => Array.isArray(o) ? o.includes(e.entity_id) : l ? l.has((c[e.entity_id] ?? e.entity_id).trim()) : e.held_open === !0, d = /* @__PURE__ */ new Set(), f = /* @__PURE__ */ new Map();
	for (let t of Array.isArray(e.circuits) ? e.circuits : []) {
		let e = (Array.isArray(t?.zones) ? t.zones : []).filter((e) => typeof e?.entity_id == "string");
		for (let t of new Set(e.map((e) => e.entity_id))) f.set(t, (f.get(t) ?? 0) + 1);
		for (let t of e) u(t) && d.add(t.entity_id);
	}
	return new Set([...d].filter((e) => f.get(e) === 1 && !(Array.isArray(a) && a.includes(e))));
}
function Zs(e, t, n, r) {
	if (n !== "alarm_valves_not_known" && n !== "alarm_valve_not_closed" || !r) return [];
	let i = Js(t[r]);
	return i ? (n === "alarm_valve_not_closed" ? [["checks.valves_lock_rooms", i.rooms], ["checks.valve_not_closed_valves", i.valves]] : [
		["checks.valves_lock_rooms", i.rooms],
		["checks.valves_lock_valves", i.valves],
		["checks.valves_lock_circuits", i.circuits]
	]).filter(([, e]) => e.length).map(([t, n]) => e(t, { names: n.join(", ") })) : [];
}
function Qs(e, t) {
	return t.length <= 3 ? t.join(", ") : e("status.names_more", {
		names: t.slice(0, 3).join(", "),
		count: String(t.length - 3)
	});
}
// src/boiler-now.ts
var $s = [
	"flame",
	"dhw_active",
	"ch_active",
	"pump_running"
], ec = [
	"single_tank",
	"combi",
	"combi_tank",
	"single"
], tc = [
	"floor",
	"radiator",
	"unknown"
];
function nc(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function rc(e, t) {
	return Object.prototype.hasOwnProperty.call(e, t);
}
function Q(e, t) {
	if (!nc(e)) return null;
	let n = e[t];
	return typeof n == "string" && n !== "" ? n : null;
}
function $(e, t) {
	return t == null || !nc(e.states) ? void 0 : e.states[t];
}
function ic(e) {
	return typeof e == "string" && e.trim() !== "" && Number.isFinite(Number(e));
}
function ac(e, t) {
	let n = $s.map((t) => Q(e.installation.signals, t)), r = /* @__PURE__ */ new Map();
	for (let e of n) e != null && r.set(e, (r.get(e) ?? 0) + 1);
	let i = t ? $(e, Q(e.installation.entities, "signal_problems")) : void 0, a = i && i.state !== "unavailable" && i.state !== "unknown" && nc(i.attributes?.signals) ? i.attributes.signals : null, o = {};
	return $s.forEach((t, i) => {
		let s = n[i];
		if (s == null) {
			o[t] = "none";
			return;
		}
		let c = $(e, s)?.state;
		(r.get(s) ?? 0) > 1 || c !== "on" && c !== "off" || a && rc(a, t) && a[t] !== "ok" ? o[t] = "unknown" : o[t] = c;
	}), o;
}
function oc(e) {
	let t = $(e, Q(e.installation.entities, "boiler_called"));
	if (t?.state === "on" || t?.state === "off") return t.state;
	let n = $(e, Q(e.installation.entities, "control_state"));
	if (n) {
		let e = n.state;
		return e === "heating" || e === "fallback" ? "on" : typeof e != "string" || e === "unavailable" || e === "unknown" || e === "" ? "unknown" : "off";
	}
	return t ? "unknown" : "none";
}
function sc(e, t) {
	if (t !== "off") return null;
	let n = $(e, Q(e.installation.entities, "control_state"));
	if (lc(e) !== "outdoor_cutoff") return null;
	let r = Rs(n);
	return r && r.status !== "holding" ? null : {
		threshold: r?.threshold ?? null,
		outdoor: r?.outdoor ?? null
	};
}
function cc(e, t, n) {
	if (t !== "off") return null;
	let r = e.installation.entities;
	return Ys(lc(e), n ? $(e, Q(r, "heating_held")) : void 0, n ? $(e, Q(r, "alarm_valves_not_known")) : void 0);
}
function lc(e) {
	return Vs($(e, Q(e.installation.entities, "boiler_called")), $(e, Q(e.installation.entities, "control_state")));
}
var uc = [
	"below_threshold",
	"activation_delay",
	"boiler_fault"
];
function dc(e, t, n) {
	if (t !== "off" || n == null || !(n > 0)) return null;
	let r = lc(e);
	return typeof r == "string" && uc.includes(r) ? r : null;
}
function fc(e) {
	return Array.isArray(e) && e.every((e) => typeof e == "string") ? e : null;
}
function pc(e) {
	if (!nc(e)) return !1;
	let t = e.type;
	return t === "single" || !(typeof t == "string" && ec.includes(t)) && e.dhw === "none";
}
function mc(e, t, n, r, i) {
	return e !== "on" && e !== "off" ? "unknown" : e === "off" ? t === "on" ? "hot_water_unlit" : r === "on" ? "waiting" : "idle" : t === "on" ? "hot_water" : t === "off" ? n === "off" ? "lit_unknown" : "heating" : n === "on" ? "heating" : n === "off" ? "lit_unknown" : i ? "heating" : "lit_unknown";
}
function hc(e, t, n) {
	return t === "on" ? "hot_water" : n || t === "off" || e === "heating" ? "heating" : "unknown";
}
function gc(e) {
	return Array.isArray(e.zones) ? e.zones.flatMap((e) => nc(e) && typeof e.entity_id == "string" ? [{
		id: e.entity_id,
		kind: e.emitter === "underfloor" ? "floor" : "radiator"
	}] : []) : [];
}
function _c(e, t) {
	if (!nc(e) || !rc(e, t)) return null;
	let n = e[t];
	if (!Array.isArray(n) || n.length === 0) return "bad";
	let r = /* @__PURE__ */ new Set();
	for (let e of n) {
		if (typeof e != "string" || !tc.includes(e) || r.has(e)) return "bad";
		r.add(e);
	}
	return r;
}
var vc = {
	radiator: "closed",
	floor: "closed"
}, yc = {
	radiator: "unknown",
	floor: "unknown"
};
function bc(e, t, n, r, i) {
	if (e === "hot_water" || e === "hot_water_unlit") return "none";
	if (e === "waiting" || e === "idle") {
		if (n === "on" && t === "heating") {
			if (r === "open") return "flows";
			if (r === "closed") return "bypass";
		}
		return "none";
	}
	return e === "heating" ? r === "open" ? n === "off" ? "heat_unknown" : "heat" : r === "closed" ? n === "on" ? "bypass" : "no_room" : i ? "heat_unknown" : "rooms_unknown" : r === "open" ? "heat_unknown" : r === "closed" ? n === "on" && t === "heating" ? "bypass" : "no_room" : i ? "heat_unknown" : "rooms_unknown";
}
function xc(e, t, n, r) {
	return (t === "on" || t === "none" && n === e) && r === e;
}
function Sc(e, t) {
	let { installation: n } = e, r = ac(e, t), i = oc(e), a = r.flame, o = r.dhw_active, s = r.ch_active, c = r.pump_running, l = pc(n.boiler), u = mc(a, o, s, i, l), d = hc(u, o, l), f = u === "heating", p = u === "hot_water", m = xc("heating", c, u, d), h = xc("hot_water", c, u, d), g = n.entities, _ = $(e, Q(g, "demand_count")), v = _ != null && ic(_.state), y = v ? Number(_.state) : null, b = $(e, Q(g, "control_state")), x = b != null && typeof b.state == "string" && ![
		"",
		"unavailable",
		"unknown"
	].includes(b.state) ? fc(b.attributes?.unknown_zones) : null, S = Array.isArray(n.circuits) ? n.circuits : [], C = new Set(S.map((e) => e.id)), w = _?.attributes ?? {}, T = /* @__PURE__ */ new Set();
	if (Array.isArray(w.calling_circuits)) for (let e of w.calling_circuits) typeof e == "string" && C.has(e) && T.add(e);
	let ee = Array.isArray(w.calling_zones) ? new Set(w.calling_zones.filter((e) => typeof e == "string")) : null, E = /* @__PURE__ */ new Map();
	for (let e of S) for (let t of new Set(gc(e).map((e) => e.id))) E.set(t, (E.get(t) ?? 0) + 1);
	let te = (e) => (E.get(e.id) ?? 0) > 1, D = qn(e.states[Q(g, "control_state") ?? ""]);
	function ne(e) {
		let t = gc(e), n = t.some((e) => e.kind === "floor") && t.some((e) => e.kind === "radiator"), r = t.some((e) => e.kind === "floor") ? "floor" : "radiator", i = (e, t, i = !1) => {
			if (e === "closed") return {
				open: e,
				branches: vc,
				safetyClosed: i
			};
			if (n) return {
				open: e,
				branches: t ?? yc,
				safetyClosed: i
			};
			let a = e;
			return {
				open: e,
				branches: r === "floor" ? {
					radiator: "closed",
					floor: a
				} : {
					radiator: a,
					floor: "closed"
				},
				safetyClosed: i
			};
		}, a = !1;
		if (Hn(e)) {
			let t = Jn(D, e.id);
			a = t != null && (t.state === "safety" || t.safety != null) && !t.notClosing && t.state !== "no_value";
		}
		if (!v) return i("unknown", null, a);
		if (a) return i("closed", null, !0);
		if (!T.has(e.id)) return i("closed", null);
		let o = _c(w.calling_emitters, e.id);
		if (o instanceof Set) {
			let e = o.has("floor") || o.has("radiator") ? "open" : "unknown", t = (t) => o.has(t) ? e : o.has("unknown") ? "unknown" : "closed";
			return i(e, {
				radiator: t("radiator"),
				floor: t("floor")
			});
		}
		if (ee) {
			let e = t.filter((e) => ee.has(e.id)), n = e.filter((e) => !te(e)), r = n.length ? "open" : "unknown", a = (t) => n.some((e) => e.kind === t) ? "open" : e.length === n.length && e.length > 0 ? "closed" : "unknown";
			return i(r, o === "bad" ? null : {
				radiator: a("radiator"),
				floor: a("floor")
			});
		}
		return i(t.some(te) ? "unknown" : "open", null);
	}
	let re = fc(w.calling_circuits), ie = fc(w.calling_zones), ae = ie == null && w.calling_zones != null || (ie ?? []).some((e) => !E.has(e)) || t && (x ?? []).some((e) => !E.has(e));
	function oe(e, n) {
		return n.safetyClosed ? !0 : ae || !v || n.open === "open" || re == null || re.includes(e.id) ? !1 : !t || x != null && !gc(e).some((e) => x.includes(e.id));
	}
	let se = t ? Xs(n, e.states) : /* @__PURE__ */ new Set();
	function ce(e, t) {
		let n = t.safetyClosed ? [] : gc(e).filter((e) => se.has(e.id)), r = (e) => t.branches[e] !== "open" && n.some((t) => t.kind === e), i = {
			radiator: r("radiator"),
			floor: r("floor")
		};
		if (!i.radiator && !i.floor) return t;
		let a = (e) => i[e] ? "open" : t.branches[e];
		return {
			...t,
			open: "open",
			branches: {
				radiator: a("radiator"),
				floor: a("floor")
			},
			heldOpen: i
		};
	}
	let le = /* @__PURE__ */ new Set(), O = [];
	for (let e of S) {
		if (le.has(e.id)) continue;
		le.add(e.id);
		let t = ne(e), n = ce(e, t), r = n.heldOpen && t.open === "closed" ? "held_open" : bc(u, d, c, t.open, v);
		O.push({
			id: e.id,
			open: n.open,
			branches: n.branches,
			...n.heldOpen ? { heldOpen: n.heldOpen } : {},
			safetyClosed: n.safetyClosed,
			state: r,
			heated: r === "heat",
			moving: m && n.open === "open",
			knownClosed: oe(e, n)
		});
	}
	let ue = m && O.some((e) => e.open === "open" || !e.knownClosed), de = n.heat_demand, k = $(e, typeof de == "string" && de !== "" ? de : null), fe = t && y === 0 && fc(w.calling_zones)?.length === 0 && re?.length === 0 && x?.length === 0 && k?.state === "off";
	return {
		live: t,
		call: i,
		flame: a,
		hotWater: o,
		chMode: s,
		pump: c,
		pumpOffered: n.pump_offered !== !1,
		noHotWater: l,
		cutoff: sc(e, i),
		valves: cc(e, i, t),
		burner: u,
		valve: d,
		heatingHeated: f,
		heatingMoving: ue,
		pumpAtWork: c === "on" || m || h,
		noRoomCalls: fe,
		stands: dc(e, i, y),
		tankHeated: p,
		tankMoving: h,
		roomsKnown: v,
		circuits: O
	};
}
function Cc(e) {
	switch (e.burner) {
		case "heating":
		case "hot_water":
		case "lit_unknown": return "burning";
		case "waiting": return "called";
		case "unknown": return e.call === "on" ? "called_unknown" : "unknown";
		default: return "off";
	}
}
// src/boiler-setpoint.ts
var wc = ["raised", "returning"], Tc = 130;
function Ec(e) {
	if (typeof e != "number") return null;
	let t = U(e);
	return t != null && t > 0 && t <= Tc ? t : null;
}
function Dc(e) {
	let t = e?.attributes, n = wc.find((e) => e === t?.setpoint_probe) ?? null, r = Ec(t?.boiler_lowest_water);
	return !n && r == null ? null : {
		probe: n,
		asked: n ? Ec(t?.setpoint_probe_value) : null,
		lowest: r
	};
}
function Oc(e, t, n) {
	return t.probe === "returning" ? e("boiler_setpoint.returning") : t.probe === "raised" ? t.asked == null ? e("boiler_setpoint.raised_plain") : e("boiler_setpoint.raised", { value: K(t.asked, n) }) : e("boiler_setpoint.lowest", { value: K(t.lowest, n) });
}
// src/second-circuit.ts
var kc = [
	"not_held",
	"waiting",
	"heating",
	"idle",
	"out_of_reach",
	"giving_back",
	"given_back"
], Ac = [-40, 120];
function jc(e) {
	if (typeof e != "number" || !Number.isFinite(e)) return null;
	let t = U(e);
	return t != null && t >= Ac[0] && t <= Ac[1] ? t : null;
}
function Mc(e) {
	let t = e?.attributes.second_circuit;
	if (typeof t != "object" || !t || Array.isArray(t)) return null;
	let n = t;
	return typeof n.circuit != "string" || !n.circuit ? null : {
		circuit: n.circuit,
		phase: kc.find((e) => e === n.phase) ?? null,
		target: jc(n.target),
		readBack: jc(n.read_back),
		lost: typeof n.fault == "string" && n.fault !== ""
	};
}
function Nc(e, t) {
	if (e?.state !== "heating" || e.attributes.heating_on !== !1 || Na(e)?.basis !== "nobody") return null;
	let n = Mc(e);
	return n == null || n.phase !== "waiting" && n.phase !== "heating" ? null : {
		name: t?.[Aa(n.circuit)] ?? n.circuit,
		phase: n.phase,
		target: n.target
	};
}
function Pc(e, t, n) {
	let r = { name: t.name };
	return t.phase === "waiting" ? e("water_source.second_alone_waiting", r) : t.target == null ? e("water_source.second_alone_no_value", r) : e("water_source.second_alone", {
		...r,
		value: K(t.target, n, 1)
	});
}
function Fc(e, t, n) {
	let r = (e) => K(e, t, 1), i = [e.target == null ? n("schematic.boiler_mixed") : n("second_circuit.target", { value: r(e.target) })];
	return e.readBack != null && (e.target == null || Math.abs(e.readBack - e.target) >= .5) && i.push(n("second_circuit.read_back", { value: r(e.readBack) })), e.phase && i.push(n(`second_circuit.phase_${e.phase}`)), {
		fed: i.join(" · "),
		warning: e.lost ? n("second_circuit.lost") : null
	};
}
// src/zone-boiler-demand.ts
var Ic = [
	"active",
	"waiting",
	"unsupported",
	"taken",
	"not_configured"
], Lc = {
	on: "heat",
	off: "idle"
}, Rc = [
	"heat",
	"idle",
	"defer"
], zc = /^[a-z_]+$/, Bc = ["°C", "°F"];
function Vc(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function Hc(e) {
	return typeof e == "number" && Number.isFinite(e) && e >= 0 ? e : null;
}
function Uc(e, t) {
	if (!Array.isArray(e)) return [];
	let n = typeof t == "string" && Bc.includes(t) ? t : "";
	return e.flatMap((e) => {
		if (!Vc(e) || typeof e.zone != "string" || e.zone.trim() === "") return [];
		let t = e.way === "percent", r = t || !n ? null : Hc(e.shortfall);
		return [{
			name: e.zone,
			watts: t ? Hc(e.asked_w) : null,
			short: r,
			unit: r == null ? "" : n
		}];
	});
}
function Wc(e, t) {
	let n = e.zone_boiler_demand;
	if (!Vc(n) || typeof n.domain != "string" || n.domain.trim() === "") return null;
	let r = {
		kind: "unseen",
		domain: n.domain,
		heat: null,
		control: null,
		reason: null,
		askedW: null,
		startW: null,
		endW: null,
		zones: []
	}, i = typeof n.heat_call == "string" ? t?.[n.heat_call] : void 0, a = Vc(i?.attributes) ? i.attributes : {}, o = i?.state, s = o === "on" || o === "off", c = Ic.find((e) => e === a.control);
	if (!s && o !== "unknown" || c === void 0) return r;
	let l = typeof a.reason == "string" && zc.test(a.reason) ? a.reason : null;
	if (c !== "active" || !s) return {
		...r,
		kind: "aside",
		control: c,
		reason: l
	};
	let u = Rc.find((e) => e === a.answer);
	if (u !== void 0 && u !== Lc[o]) return r;
	let d = o === "on", f = Hc(a.vt_power_threshold) || null, p = d ? Hc(a.end_w) : null;
	return {
		kind: "decides",
		domain: n.domain,
		heat: d,
		control: c,
		reason: l,
		askedW: Hc(a.asked_w),
		startW: f,
		endW: p != null && f != null && p > f ? null : p,
		zones: Uc(a.zones_calling, a.temperature_unit)
	};
}
function Gc(e) {
	return e.askedW == null || e.startW == null ? null : Math.min(1, e.askedW / e.startW);
}
// src/live.ts
var Kc = "/config/integrations/integration/versatile_thermostat", qc = [30, 70];
function Jc(e) {
	let t = e.boiler?.condensing_return, [n, r] = qc;
	return typeof t == "number" && Number.isFinite(t) && t >= n && t <= r ? t : 55;
}
function Yc(e, t) {
	return t ? e.states[t] : void 0;
}
function Xc(e, t) {
	return Yc(e, e.installation.signals[t]);
}
function Zc(e, t) {
	return Yc(e, e.installation.entities[t]);
}
function Qc(e, t, n) {
	return e === "heating" ? n("status.control_heating") : e === "fallback" ? n("status.control_fallback") : t;
}
function $c(e, t, n, r) {
	let i = e.attributes[`${t}_text`], a = typeof i == "string" && r === void 0 ? i : "", o = e.attributes[t];
	if (!n || !Array.isArray(o) || !o.length) return a;
	let s = o.filter((e) => e !== r).map((e) => n(String(e)));
	return s.every(Boolean) ? s.join(", ") : a;
}
function el(e, t, n, r) {
	if (t.state === "not_allowed") {
		let n = $c(t, "blockers", e.blockerText);
		if (n) return n;
	}
	let i = n == null ? r?.skip : n.skip, a = $c(t, "reasons", e.reasonText, i), o = n?.text ?? r?.text ?? null;
	return o == null ? a : [o, a].filter(Boolean).join(" · ");
}
var tl = {
	below_threshold: "no_demand",
	activation_delay: "activation_delay",
	boiler_fault: "boiler_fault"
};
function nl(e, t) {
	if (t.stands == null) return null;
	let n = tl[t.stands];
	if (t.stands === "below_threshold" && e.past !== !0 && Wc(e.installation, e.states)?.heat === !1) return {
		text: e.t("status.stands_zone_boiler_demand"),
		skip: n
	};
	let r = e.callReasonText?.(t.stands);
	return typeof r == "string" && r.trim() !== "" ? {
		text: r,
		skip: n
	} : null;
}
function rl(e, t) {
	let { cutoff: n } = t;
	if (!n) return il(e, t);
	let { t: r, language: i } = e, a = "outdoor_cutoff";
	if (n.threshold == null) return {
		text: r("status.held_plain"),
		skip: a
	};
	let o = K(n.threshold, i);
	return {
		text: n.outdoor == null ? r("status.held_threshold", { threshold: o }) : r("status.held", {
			threshold: o,
			value: K(n.outdoor, i)
		}),
		skip: a
	};
}
function il(e, t) {
	let { valves: n } = t;
	if (!n) return null;
	let { t: r, language: i } = e, a = n.reason;
	if (n.reason === "valves_opening") return {
		text: r("status.valves_opening"),
		skip: a
	};
	if (n.reason === "least_pause") return {
		text: r("status.least_pause"),
		skip: a
	};
	if (n.reason === "only_held_valves") return {
		text: r("status.only_held_valves"),
		skip: a
	};
	if (n.reason === "small_rooms_wait") return {
		text: r("status.small_rooms_wait"),
		skip: a
	};
	if (n.reason === "valves_not_known") {
		let e = Qs(r, n.valves), t = n.notKnown === 0 ? "status.valves_locked_unread" : "status.valves_locked";
		return {
			text: e ? r("status.valves_locked_named", { valves: e }) : r(t),
			skip: a
		};
	}
	if (n.start == null) return {
		text: r("status.valves_held_plain"),
		skip: a
	};
	let o = G(n.start, i, 0);
	return {
		text: n.sum == null ? r("status.valves_held_start", { start: o }) : r("status.valves_held", {
			sum: G(n.sum, i, 0),
			start: o
		}),
		skip: a
	};
}
function al(e, t) {
	return e.held ?? e.stands ?? t(`status.heat_${e.heat}`);
}
function ol(e) {
	let { t } = e, n = Sc(e, e.past !== !0), r = Cc(n), i = r === "off" || r === "unknown", a = i ? rl(e, n) : null, o = i && a == null ? nl(e, n) : null, s = Zc(e, "control_state");
	if (s && s.state !== "unavailable") {
		let n = e.past === !0 ? null : Na(s), i = e.past === !0 ? null : Dc(s), c = Pa(e.installation, t), l = e.past === !0 ? null : Nc(s, c), u = [n == null ? "" : Fa(t, n, c, l == null ? null : Pc(t, l, e.language)), i == null ? "" : Oc(t, i, e.language)].filter(Boolean);
		return {
			title: Qc(s.state, e.stateText(s), t),
			detail: el(e, s, a, o),
			heat: r,
			...a == null ? {} : { held: a.text },
			...o == null ? {} : { stands: o.text },
			...u.length ? { water: u.join(" ") } : {},
			code: s.state
		};
	}
	let c = n.flame === "none" ? t("status.monitoring_detail") : n.flame === "on" ? t("status.burner_on") : n.flame === "off" ? t("status.burner_off") : t("status.burner_not_seen");
	return {
		title: t("status.monitoring"),
		detail: c,
		heat: r,
		code: "monitoring"
	};
}
function sl(e) {
	let t = e.installation.entities.control, n = Yc(e, t);
	return !t || !n ? null : {
		entityId: t,
		on: n.state === "on",
		available: n.state !== "unavailable"
	};
}
function cl(e) {
	let { t, language: n, installation: r } = e, i = [], a = Zc(e, "control_setpoint");
	if (a) {
		let o = !("requested" in a.attributes), s = o ? H(a) : U(a.attributes.requested), c = U(a.attributes.read_back), l = s != null && (o || c != null && Math.abs(s - c) < .5), u = Zc(e, "control_state"), d = e.past === !0 ? null : Nc(u, Pa(r, t));
		i.push({
			key: "water",
			label: t("tiles.water"),
			value: K(d ? d.target : s, n),
			detail: d ? t("tiles.water_second", { name: d.name }) : t(s == null ? "tiles.water_none" : l ? "tiles.water_confirmed" : "tiles.water_waiting")
		});
	}
	let o = Xc(e, "flow");
	o && i.push({
		key: "flow",
		label: t("tiles.flow"),
		value: K(H(o), n),
		detail: t("tiles.flow_detail")
	});
	let s = Xc(e, "return");
	if (s) {
		let e = H(s), a = Jc(r), o = r.boiler.condensing && e != null && e < a;
		i.push({
			key: "return",
			label: t("tiles.return"),
			value: K(e, n),
			detail: o ? t("tiles.return_condensing", { value: K(a, n, 0) }) : t("tiles.return_detail")
		});
	}
	let c = Xc(e, "outdoor"), l = On(Yc(e, r.weather));
	if (c || l != null) {
		let e = H(c);
		i.push({
			key: "outdoor",
			label: t("tiles.outdoor"),
			value: K(e ?? l, n),
			detail: t(e == null ? "tiles.outdoor_weather" : "tiles.outdoor_sensor")
		});
	}
	let u = Xc(e, "flame");
	if (u) {
		let r = u.state === "on", a = W(Xc(e, "modulation")?.state), o = Xc(e, "dhw_active")?.state === "on";
		i.push({
			key: "flame",
			label: t("tiles.flame"),
			value: t(r ? "tiles.flame_on" : "tiles.flame_off"),
			detail: r && o ? t("tiles.flame_hot_water") : r && a != null ? t("tiles.flame_modulation", { value: G(a, n, 0) }) : ""
		});
	}
	i.push(...ll(e));
	let d = Zc(e, "demand_count"), f = r.vt_reload_needed === !0;
	if (d || f) {
		let e = ul(r, d), a = f ? null : W(d?.state);
		i.push({
			key: "rooms",
			label: t("tiles.rooms"),
			value: G(a == null ? null : e?.length ?? a, n, 0),
			detail: f ? t("tiles.rooms_reload") : e?.length ? t("tiles.rooms_named", { names: e.join(", ") }) : t("tiles.rooms_detail"),
			link: {
				path: Kc,
				text: t("tiles.rooms_link")
			}
		});
	}
	return i;
}
function ll(e) {
	let { t, language: n, installation: r, states: i } = e, a = qn(Zc(e, "control_state"));
	return r.circuits.filter(Hn).map((e) => {
		let { mixed: r, setpoint: o, state: s } = er(e, i, Jn(a, e.id)), c = s ? t(`mixing.short_${s}`) : null, l = K(o, n);
		return {
			key: `mixing:${e.id}`,
			label: t("tiles.mixing", { name: Da(e.name, t) }),
			value: K(r, n),
			detail: o != null && c ? t("tiles.mixing_detail", {
				setpoint: l,
				state: c
			}) : o == null ? c ?? "" : t("tiles.mixing_setpoint", { setpoint: l })
		};
	});
}
function ul(e, t) {
	let n = e.room_names, r = t?.attributes.calling_zones;
	if (!n || !Array.isArray(r)) return null;
	let i = r.filter((e) => typeof e == "string").map((e) => n[e] ?? e);
	return [...new Set(i)];
}
function dl(e) {
	return {
		status: ol(e),
		control: sl(e),
		tiles: cl(e)
	};
}
// src/range-picker.ts
var fl = "vtherm-smart-boiler-range";
function pl(e, t) {
	let [n, r, i] = e.split("-").map(Number), a = Date.UTC(n, r - 1, i, 12);
	try {
		return new Intl.DateTimeFormat(t, {
			weekday: "short",
			day: "numeric",
			month: "short",
			timeZone: "UTC"
		}).format(a);
	} catch {
		return e;
	}
}
function ml(e, t, n) {
	if (e.kind === "preset") return n(`range.heading.${e.preset}`);
	let r = pl(e.from, t);
	return e.from === e.to ? r : n("range.heading.days", {
		from: r,
		to: pl(e.to, t)
	});
}
function hl(e) {
	return new CustomEvent("range-changed", {
		detail: e,
		bubbles: !0,
		composed: !0
	});
}
var gl = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			range: { attribute: !1 },
			presets: { attribute: !1 },
			keep: { attribute: !1 },
			open: { state: !0 },
			from: { state: !0 },
			to: { state: !0 }
		};
	}
	constructor() {
		super(), this.known = {
			key: "",
			live: !1,
			days: []
		}, this.range = {
			kind: "preset",
			preset: "last_24h"
		}, this.presets = $e, this.keep = 8, this.open = !1, this.from = "", this.to = "";
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	pick(e) {
		this.open = !1, st(e, this.range) || this.dispatchEvent(hl(e));
	}
	toggleOwn() {
		if (this.open = !this.open, !this.open) return;
		let e = L(this.hass), t = Date.now(), n = lt(ot(this.range, t, e, this.keep), e), r = rt(t, e, this.keep).at(-1);
		this.from = n[0]?.date ?? r.date, this.to = n.at(-1)?.date ?? r.date;
	}
	showOwn() {
		let e = L(this.hass);
		this.pick(at(this.from, this.to, Date.now(), e, this.keep));
	}
	daysNow() {
		let e = L(this.hass), t = Date.now(), n = `${JSON.stringify(this.range)}|${e}|${this.keep}|${Math.floor(t / 6e4)}`;
		return this.known.key !== n && (this.known = {
			key: n,
			live: ot(this.range, t, e, this.keep).live,
			days: rt(t, e, this.keep)
		}), this.known;
	}
	render() {
		let { live: e, days: t } = this.daysNow(), n = this.language, r = (e) => [...t].reverse().map((t) => A`<option value=${t.date} ?selected=${t.date === e}>${pl(t.date, n)}</option>`);
		return A`
      <div class="bar" role="group" aria-label=${this.t("range.label")}>
        ${this.presets.map((e) => {
			let t = this.range.kind === "preset" && this.range.preset === e;
			return A`<button
            class="pill preset ${t ? "on" : ""}"
            aria-pressed=${t ? "true" : "false"}
            @click=${() => this.pick({
				kind: "preset",
				preset: e
			})}
          >
            ${this.t(`range.${e}`)}
          </button>`;
		})}
        <button
          class="pill own ${this.range.kind === "days" ? "on" : ""}"
          aria-pressed=${this.range.kind === "days" ? "true" : "false"}
          aria-expanded=${this.open ? "true" : "false"}
          @click=${() => this.toggleOwn()}
        >
          ${this.range.kind === "days" ? ml(this.range, n, (e, t) => this.t(e, t)) : this.t("range.own")}
        </button>
        ${e ? A`<span class="note"><i class="dot" aria-hidden="true"></i>${this.t("range.live")}</span>` : M}
      </div>
      ${this.open ? A`<form
            class="days"
            aria-label=${this.t("range.own")}
            @submit=${(e) => {
			e.preventDefault(), this.showOwn();
		}}
          >
            <label
              >${this.t("range.from")}
              <select @change=${(e) => this.from = e.target.value}>
                ${r(this.from)}
              </select></label
            >
            <label
              >${this.t("range.to")}
              <select @change=${(e) => this.to = e.target.value}>
                ${r(this.to)}
              </select></label
            >
            <button type="submit" class="pill on">${this.t("range.show")}</button>
            <span class="hint">${this.t("range.own_hint", { days: String(this.keep) })}</span>
          </form>` : M}
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
    }
    .bar,
    .days {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .days {
      margin-top: 10px;
      gap: 8px 12px;
    }
    .pill {
      appearance: none;
      border: 0;
      font: inherit;
      font-size: 13px;
      font-weight: 600;
      min-height: 36px;
      padding: 0 14px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
      white-space: nowrap;
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .pill:focus-visible,
    select:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .note,
    .hint {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .note {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--success-color, #43a047);
    }
    label {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      color: var(--secondary-text-color);
    }
    select {
      font: inherit;
      font-size: 14px;
      min-height: 36px;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    .hint {
      flex: 1 1 100%;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-range") || customElements.define(fl, gl);
// src/burner-view.ts
var _l = "vtherm-smart-boiler-burner", vl = 86400, yl = 3e5, bl = [
	["starts_per_hour", 1],
	["median_burn", 0],
	["short_burn_share", 0],
	["burner_hours", 1],
	["condensing_share", 0]
], xl = /* @__PURE__ */ new Set(["starts_per_hour", "burner_hours"]), Sl = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			range: { attribute: !1 },
			answer: { state: !0 },
			days: { state: !0 },
			error: { state: !0 },
			hovered: { state: !0 }
		};
	}
	constructor() {
		super(), this.shownFor = null, this.fetchedFor = null, this.asking = 0, this.known = {
			key: "",
			several: !1
		}, this.retry = new B(this, () => this.hass?.connection), this.range = tt, this.answer = null, this.days = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => {
			ot(this.range, Date.now(), L(this.hass)).live && this.fetchBurns();
		}, yl);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	updated() {
		this.hass && !(this.fetchedFor && st(this.fetchedFor, this.range)) && (this.fetchedFor = this.range, this.fetchBurns());
	}
	async fetchBurns() {
		let e = this.hass;
		if (!e) return;
		let t = this.range, n = L(e), r = Date.now(), i = ot(t, r, n), a = ++this.asking;
		try {
			if (dt(t, i, n)) {
				let t = lt(i, n), o = Ke(r, n), s = t[t.length - 1], [c, l, u] = await Promise.all([
					e.callWS({
						type: "vtherm_smart_boiler/days",
						since: Ze(i.start, n) / 1e3 - 3600
					}),
					s?.date === o ? e.callWS({
						type: "vtherm_smart_boiler/burns",
						start: s.start / 1e3,
						end: s.end / 1e3
					}) : Promise.resolve(null),
					e.callWS({
						type: "vtherm_smart_boiler/burns",
						start: i.start / 1e3,
						end: i.end / 1e3
					}).catch((e) => {
						if (mt(e)) throw e;
						return null;
					})
				]);
				if (a !== this.asking) return;
				this.days = ya(t, gt(c, "days"), l, o, n), this.answer = u;
			} else {
				let n = ct(t, i), o = n === null ? {
					at: r / 1e3,
					start: i.start / 1e3,
					end: i.end / 1e3,
					burns: []
				} : await e.callWS({
					type: "vtherm_smart_boiler/burns",
					...n
				});
				if (a !== this.asking) return;
				gt(o, "burns"), this.answer = o, this.days = null;
			}
			this.shownFor = t, this.error = "", this.retry.done("burns");
		} catch (e) {
			if (a !== this.asking || this.retry.dropped(e, "burns", () => this.fetchBurns())) return;
			this.shownFor = t, this.error = this.t("burner.error", { message: R(e, this.hass?.language) });
		}
	}
	pickDay(e) {
		this.dispatchEvent(hl(ut(e)));
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	tileValues(e) {
		let t = this.hass, n = this.installation, r = !st(this.range, tt);
		return bl.flatMap(([i]) => {
			let a = t.states[n.entities[i] ?? ""];
			if (!r) {
				if (!a) return [];
				let e = i === "short_burn_share" ? ua(a) : null;
				return [{
					key: i,
					value: W(a.state),
					unit: a.attributes.unit_of_measurement,
					under: e
				}];
			}
			let o = e?.metrics?.[i];
			if (!o || !n.entities[i]) return [];
			let s = o.attributes?.under_3_min, c = i === "short_burn_share" && typeof s == "number" ? s : null;
			return [{
				key: i,
				value: o.value,
				unit: o.unit,
				under: c
			}];
		});
	}
	tiles(e) {
		let t = this.installation, n = this.language, r = K(Jc(t), n, 0), i = G(t.short_burn_min, n, 0), a = !st(this.range, tt), o = new Map(bl), s = e?.at == null ? null : ga(e, 0);
		return this.tileValues(e).map(({ key: e, value: t, unit: c, under: l }) => {
			let u = ha(e, s), d = t == null || u ? "—" : `${G(t, n, o.get(e) ?? 0)}${typeof c == "string" && c !== "/h" ? ` ${c}` : ""}`, f = a && xl.has(e) ? this.t("burner.heating_shown") : this.t(`burner.${e}_detail`, {
				value: i,
				return: r
			});
			return A`<div class="card tile" data-key=${e}>
        <div class="tile-label">${this.t(`burner.${e}`)}</div>
        <div class="tile-value">${d}</div>
        <div class="muted small">${f}</div>
        ${u ? A`<div class="muted small few">
              ${this.t("burner.too_few_burns", {
				count: String(s?.complete ?? 0),
				least: "5"
			})}
            </div>` : l == null ? M : A`<div class="muted small">${this.t("burner.under_3_min", { value: G(l, n, 0) })}</div>`}
      </div>`;
		});
	}
	counted(e, t, n = 0) {
		if (e?.at == null) return M;
		let r = ga(e, t?.length ?? 0), i = {
			starts: String(r.starts),
			complete: String(r.complete),
			shown: String(r.shown),
			before: String(t ? _a(t, n) : 0)
		};
		return A`<p class="muted small counted">
      ${this.t(t == null ? "burner.counted_days" : "burner.counted", i)}
    </p>`;
	}
	burnText(e, t) {
		return this.t("burner.burn", {
			from: q(e.start * 1e3, t, I(this.hass)),
			to: q(e.end * 1e3, t, I(this.hass)),
			minutes: String(va(e)),
			kind: this.t(`burner.${e.kind === "ch" ? "heat" : e.kind}`)
		});
	}
	render() {
		if (!this.hass || !this.installation) return M;
		let e = ml(this.range, this.language, (e, t) => this.t(e, t)), t = this.shownFor !== null && st(this.shownFor, this.range), n = this.severalDays();
		return A`
      <vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>
      ${n ? this.daysPart(e, t) : this.burnsPart(e, t)}
    `;
	}
	severalDays() {
		let e = L(this.hass), t = Date.now(), n = `${JSON.stringify(this.range)}|${e}|${Math.floor(t / 6e4)}`;
		return this.known.key !== n && (this.known = {
			key: n,
			several: dt(this.range, ot(this.range, t, e), e)
		}), this.known.several;
	}
	state(e) {
		return A`${this.retry.waiting ? A`<p class="muted small">${this.t("panel.reconnecting")}</p>` : M}
    ${this.error && e ? A`<p class="error" role="alert">${this.error}</p>` : e ? M : A`<p class="muted">${this.t("burner.loading")}</p>`}`;
	}
	burnsPart(e, t) {
		let n = this.installation, r = this.language, i = t && !this.error ? this.answer : null, a = i?.start != null && i.end != null, o = a ? i.end : Date.now() / 1e3, s = a ? i.start : o - vl, c = Math.max(1, o - s), l = i ? la(i.burns, o, o - s) : [], u = pa(l, n.short_burn_min), d = Math.max(4, ...u.map((e) => e.count)), f = u.filter((e) => e.short).reduce((e, t) => e + t.count, 0), p = fa(l, ...a ? [s, o] : [(i?.at ?? o) - vl, i?.at ?? o]), m = [...p.window ? [this.t("burner.cut_by_window", { count: String(p.window) })] : [], ...p.gap ? [this.t("burner.cut_by_gap", { count: String(p.gap) })] : []], h = (e) => (Math.min(Math.max(e, s), o) - s) / c * 100, g = (e) => `${h(e).toFixed(3)}%`, _ = (e) => String(l.filter((t) => t.kind === e).length), v = (e, t) => t === Infinity ? `${G(e, r, 0)}+` : `${G(e, r, 0)}–${G(t, r, 0)}`, y = kr(s * 1e3, o * 1e3, this.offsetWidth < 560, r, I(this.hass)), b = this.tiles(i);
		return A`
      ${b.length ? A`<section class="tiles">${b}</section>${this.counted(i, l, s)}` : M}
      <section class="card">
        <div class="head">
          <div>
            <h3>${this.t("burner.timeline")}</h3>
            <div class="muted small">${e}</div>
          </div>
          <div class="legend">
            <span><i class="box ch"></i>${this.t("burner.heat")}</span>
            <span><i class="box dhw"></i>${this.t("burner.dhw")}</span>
            <span><i class="box unknown"></i>${this.t("burner.unknown")}</span>
          </div>
        </div>
        ${this.state(t)}
        ${i ? i.at == null ? A`<p class="muted">${this.t("burner.no_analysis")}</p>` : A`
                <div
                  class="strip"
                  role="img"
                  aria-label=${this.t("burner.summary", {
			range: e,
			count: String(l.length),
			heat: _("ch"),
			dhw: _("dhw"),
			unknown: _("unknown")
		})}
                >
                  ${y.map((e) => A`<span class="hour" style="left: ${g(e.t / 1e3)}"></span>`)}
                  ${l.map((e) => A`<span
                      class="burn ${e.kind}"
                      style=${Mr(e.start, e.end, s, o, 2)}
                      @mouseenter=${() => this.hovered = this.burnText(e, r)}
                      @mouseleave=${() => this.hovered = ""}
                    ></span>`)}
                </div>
                <div class="xaxis" aria-hidden="true">
                  ${y.map((e) => A`<span style=${Ar(h(e.t / 1e3))}>${e.label}</span>`)}
                </div>
                <p class="muted small hover" aria-live="polite">
                  ${this.hovered || (l.length ? i.metrics ? this.t("burner.worked_out", { time: q(i.at * 1e3, r, I(this.hass)) }) : this.t("burner.as_of", { time: q(i.at * 1e3, r, I(this.hass)) }) : this.t("burner.none"))}
                </p>
              ` : M}
      </section>
      ${i?.at == null ? M : A`<section class="card">
            <div class="head">
              <h3>${this.t("burner.lengths")}</h3>
              ${f ? A`<span class="chip warn">${this.t("burner.short", {
			count: String(f),
			value: G(n.short_burn_min, r, 0)
		})}</span>` : M}
            </div>
            <p class="muted small">${this.t("burner.lengths_hint")}</p>
            ${m.length ? A`<p class="muted small" data-cut>${this.t("burner.cut_left_out", { parts: m.join("; ") })}</p>` : M}
            <div class="bars" role="img" aria-label=${u.map((e) => this.t("burner.count", {
			label: v(e.from, e.to),
			count: String(e.count)
		})).join("; ")}>
              ${u.map((e) => A`<div class="bar-cell">
                  <span class="bar-count">${e.count || ""}</span>
                  <span class="bar ${e.short ? "short" : ""}" style="height: ${(e.count / d * 100).toFixed(1)}%"></span>
                </div>`)}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${u.map((e) => A`<span>${v(e.from, e.to)}</span>`)}
            </div>
            <div class="muted small center">${this.t("burner.minutes")}</div>
          </section>`}
    `;
	}
	daysPart(e, t) {
		let n = t && !this.error ? this.days : null, r = t && !this.error ? this.answer : null, i = this.tiles(r);
		return A`${i.length ? A`<section class="tiles">${i}</section>${this.counted(r, null)}` : M}<section class="card">
      <div class="head">
        <div>
          <h3>${this.t("burner.by_day")}</h3>
          <div class="muted small">${e}</div>
        </div>
      </div>
      <p class="muted small">${this.t("burner.by_day_hint")}</p>
      ${this.state(t)} ${n ? this.dayCharts(n) : M}
    </section>`;
	}
	dayCharts(e) {
		let t = this.language, n = L(this.hass), r = G(this.installation.short_burn_min, t, 0), i = (e) => e == null ? "—" : G(e, t, 0), a = [
			[
				"starts",
				this.t("burner.day_starts"),
				(e) => e.starts
			],
			[
				"short",
				this.t("burner.day_short", { value: r }),
				(e) => e.short
			],
			[
				"mean",
				this.t("burner.day_mean"),
				(e) => e.meanMin
			]
		], o = (e, r) => {
			try {
				return new Intl.DateTimeFormat(t, {
					...r,
					timeZone: n
				}).format(e);
			} catch {
				return "";
			}
		};
		return A`
      ${a.map(([t, n, r]) => {
			let a = Math.max(1, ...e.map((e) => r(e) ?? 0));
			return A`<div class="day-chart ${t}">
          <div class="day-title">${n}</div>
          <div class="day-bars" aria-hidden="true">
            ${e.map((e) => {
				let t = r(e);
				return A`<div class="day-cell ${e.today ? "today" : ""}" @click=${() => this.pickDay(e.date)}>
                <span class="bar-count">${i(t)}</span>
                <span class="day-bar" style="height: calc((100% - 18px) * ${t == null ? 0 : (t / a).toFixed(3)})"></span>
              </div>`;
			})}
          </div>
        </div>`;
		})}
      <div class="day-picks">
        ${e.map((e) => {
			let n = pl(e.date, t), r = e.starts == null ? this.t("burner.day_none", { day: n }) : this.t("burner.day_button", {
				day: n,
				starts: i(e.starts),
				short: i(e.short),
				mean: i(e.meanMin)
			});
			return A`<button class="day ${e.today ? "today" : ""}" aria-label=${r} title=${r} @click=${() => this.pickDay(e.date)}>
            <span>${o(e.start, { weekday: "short" })}</span><span class="num">${o(e.start, { day: "numeric" })}</span>
          </button>`;
		})}
      </div>
      ${e.some((e) => e.starts == null && !e.today) ? A`<p class="muted small">${this.t("burner.day_missing")}</p>` : M}
    `;
	}
	static {
		this.styles = o`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      --sb-ch: #2a78d6;
      --sb-dhw: #eb6834;
      --sb-unknown: #9c9a93;
      --sb-warn: #fab219;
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
    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
    }
    .counted {
      margin: -8px 0 0; /* under the tiles it speaks of */
    }
    .tile {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .tile-label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .tile-value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px 16px;
      margin-bottom: 10px;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .center {
      text-align: center;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 6px 14px;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .box {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 3px;
    }
    .ch {
      background: var(--sb-ch);
    }
    .dhw {
      background: var(--sb-dhw);
    }
    .unknown {
      background: var(--sb-unknown);
    }
    .strip {
      position: relative;
      height: 56px;
      border-radius: 6px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .hour {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 1px;
      background: var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .burn {
      position: absolute;
      top: 6px;
      bottom: 6px;
      border-radius: 3px;
      min-width: ${2}px;
    }
    .burn:hover {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 1px;
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 6px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .hover {
      min-height: 16px;
      margin: 8px 0 0;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
    }
    .chip.warn {
      background: rgba(250, 178, 25, 0.18);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--sb-warn);
    }
    .bars {
      position: relative;
      height: 180px;
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 10px;
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      margin-top: 12px;
    }
    .bar-cell {
      position: relative;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      align-items: stretch;
    }
    .bar {
      display: block;
      border-radius: 4px 4px 0 0;
      background: var(--sb-ch);
      min-height: 0;
    }
    .bar.short {
      background: var(--sb-warn);
    }
    .bar-count {
      text-align: center;
      font-size: 12px;
      font-weight: 600;
      margin-bottom: 2px;
      font-variant-numeric: tabular-nums;
    }
    .bar-labels {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 10px;
      font-size: 11px;
      color: var(--secondary-text-color);
      text-align: center;
      margin-top: 6px;
    }
    .day-chart {
      margin-top: 12px;
    }
    .day-title {
      font-size: 12px;
      font-weight: 600;
      color: var(--secondary-text-color);
      margin-bottom: 4px;
    }
    .day-bars,
    .day-picks {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 6px;
    }
    .day-bars {
      height: 96px;
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
    }
    .day-cell {
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      align-items: stretch;
      min-width: 0;
      cursor: pointer;
    }
    .day-bar {
      display: block;
      border-radius: 4px 4px 0 0;
      background: var(--sb-ch);
    }
    .short .day-bar {
      background: var(--sb-warn);
    }
    /* Today, so far: the bars fainter. */
    .day-cell.today .day-bar {
      opacity: 0.55;
    }
    .day-cell .bar-count {
      font-size: 11px;
      height: 16px;
      line-height: 16px;
      margin-bottom: 2px;
      overflow: hidden;
    }
    .day-picks {
      margin-top: 8px;
    }
    button.day {
      appearance: none;
      border: 0;
      border-radius: 8px;
      min-width: 0;
      min-height: 40px;
      padding: 4px 0;
      font: inherit;
      font-size: 11px;
      line-height: 1.2;
      display: flex;
      flex-direction: column;
      align-items: center;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
    }
    button.day .num {
      font-size: 13px;
      font-weight: 600;
    }
    button.day.today {
      box-shadow: inset 0 0 0 1px var(--primary-color);
    }
    button.day:hover {
      background: color-mix(in srgb, var(--primary-color) 18%, transparent);
    }
    button.day:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-burner") || customElements.define(_l, Sl);
// src/circuit-groups.ts
var Cl = (e) => e === "own_curve" || e === "fixed";
function wl(e) {
	return e.control !== "unmixed_shared" && e.control !== "passive_fixed" ? !1 : e.water_choice == null || Wn(e, "water") === "main_curve";
}
function Tl(e) {
	return Cl(Wn(e, "water")) && Wn(e, "floor") === "main_curve";
}
function El(e) {
	return e.circuits.some((t) => {
		if (Hn(t)) return !0;
		if (!e.curve) return !1;
		let n = Wn(t, "water"), r = t.control === "separate" || t.control === "through_boiler";
		return Cl(n) || Cl(Wn(t, "floor")) || r && n != null;
	});
}
function Dl(e, t, n, r, i) {
	if (!El(t)) return {
		water: null,
		floor: null
	};
	if (Hn(e)) return {
		water: rr(Un(e), r, i),
		floor: null
	};
	let a = t.circuits.filter((e) => e.control === "unmixed_shared").length, o = e.control === "unmixed_shared" && e.water_choice == null && a > 1, s = Wn(e, "water") === "main_curve" || wl(e) && !o, c = (n) => t.curve ? rr(Gn(e, n), r, i) : null, l = Tl(e) ? n : c("floor");
	return {
		water: s ? n : c("water"),
		floor: l == null ? null : i("water_source.floor_setting", { setting: l })
	};
}
function Ol(e, t) {
	if (!t || t.basis === "nobody") return null;
	let { basis: n, groups: r } = t, i = r.includes(ka);
	return r.includes(Aa(e.id)) || i && wl(e) && e.zones.length > 0 ? {
		basis: n,
		of: "water"
	} : e.control === "unmixed_shared" && r.includes(ja(e.id)) || i && Tl(e) ? {
		basis: n,
		of: "floor"
	} : null;
}
function kl(e, t) {
	let n = `${e.basis}${e.of === "floor" ? "_floor" : ""}`;
	return {
		text: t(`water_source.set_${n}`),
		brief: t(`water_source.brief_${n}`)
	};
}
// src/schematic.ts
var Al = {
	x: 0,
	y: 70,
	width: 1e3,
	height: 500
}, jl = 440, Ml = 320, Nl = 540, Pl = 180, Fl = 20, Il = 150, Ll = 470, Rl = 345, zl = 416, Bl = 216, Vl = 396, Hl = 245, Ul = 252, Wl = 205, Gl = 255, Kl = 230, ql = 185, Jl = 292, Yl = 368, Xl = 414, Zl = 32, Ql = 180, $l = 11, eu = 4, tu = 2, nu = 68, ru = 6, iu = 478, au = 448, ou = 8;
function su(e) {
	switch (e.type) {
		case "single_tank": return "tank";
		case "combi":
		case "combi_tank": return "instant";
		case "single": return "none";
	}
	return e.dhw === "storage" ? "tank" : e.dhw === "combi" ? "instant" : "none";
}
function cu(e) {
	switch (e.control) {
		case "passive_fixed": return "fixed_valve";
		case "separate": return "other";
		case "through_boiler": return "boiler_mixed";
		case "mixing_valve": return "plugin_valve";
		default: return "direct";
	}
}
function lu(e, t, n) {
	if (!/^\d+$/.test(e)) return e;
	if (!t) return n("schematic.circuit_number", { number: e });
	let r = cu({ control: t });
	return n("settings.circuit_unnamed", {
		number: e,
		kind: r === "fixed_valve" ? n("schematic.fixed_valve", { value: "" }).trim() : n(`schematic.${r}`)
	});
}
function uu(e, t, n = !1) {
	return n ? !1 : e !== "direct" || t.length === 1 && t[0] === "floor";
}
function du(e) {
	let t = e.zones.some((e) => e.emitter === "underfloor"), n = e.zones.some((e) => e.emitter !== "underfloor");
	return t && n ? ["radiator", "floor"] : t ? ["floor"] : ["radiator"];
}
function fu(e) {
	switch (e) {
		case "heat": return "schematic.takes_heat";
		case "flows": return "schematic.circulates_not_heated";
		case "bypass": return "schematic.circulates_no_room";
		case "no_room": return "schematic.no_room_takes_heat";
		case "rooms_unknown": return "schematic.rooms_unknown";
		case "heat_unknown": return "schematic.heat_unknown";
		case "held_open": return "schematic.held_open";
		default: return "schematic.no_heat";
	}
}
var pu = {
	valves_too_closed: "schematic.held_valves",
	valves_not_known: "schematic.held_locked",
	small_rooms_wait: "schematic.held_small",
	valves_opening: "schematic.held_opening",
	least_pause: "schematic.held_pause",
	only_held_valves: "schematic.held_only"
};
function mu(e) {
	return {
		heating: e.noRoomCalls ? "schematic.burning_no_call" : "schematic.burning_heating",
		hot_water: "schematic.burning_hot_water",
		lit_unknown: "schematic.burning_unknown",
		hot_water_unlit: "schematic.hot_water_unlit",
		waiting: "schematic.called",
		idle: e.cutoff ? "schematic.held_cutoff" : e.valves ? pu[e.valves.reason] : e.pump === "on" ? "schematic.idle_pump" : "schematic.idle",
		unknown: e.call === "on" ? "schematic.called_burner_unknown" : "schematic.burner_unknown"
	}[e.burner];
}
function hu(e) {
	return {
		still: e.burner !== "unknown" && e.burner !== "lit_unknown" ? "schematic.legend_idle" : "schematic.legend_heat_unknown",
		moving: e.pump === "unknown" ? null : "schematic.legend_moving",
		note: e.pump === "none" ? e.pumpOffered ? "schematic.legend_no_pump" : "schematic.legend_no_pump_relay" : e.pump === "unknown" ? "schematic.legend_pump_unknown" : null
	};
}
function gu(e, t, n) {
	return `M${e - n} ${t}a${n} ${n} 0 1 0 ${2 * n} 0a${n} ${n} 0 1 0 ${-2 * n} 0`;
}
function _u(e, t, n) {
	let r = 8.25;
	switch (n) {
		case "left": return `M${e - 11} ${t - r}L${e} ${t}L${e - 11} ${t + r}Z`;
		case "right": return `M${e + 11} ${t - r}L${e} ${t}L${e + 11} ${t + r}Z`;
		case "top": return `M${e - r} ${t - 11}L${e} ${t}L${e + r} ${t - 11}Z`;
		case "bottom": return `M${e - r} ${t + 11}L${e} ${t}L${e + r} ${t + 11}Z`;
	}
}
function vu() {
	return {
		body: "",
		gray: "",
		blue: "",
		red: "",
		mix: "",
		tapHot: "",
		tapCold: "",
		coilOn: "",
		coilOff: "",
		floorOn: "",
		floorOff: "",
		radOn: "",
		radOff: "",
		flow: "",
		arrRed: "",
		arrBlue: "",
		valveOn: "",
		valveOff: "",
		pumps: "",
		pumpOn: "",
		pumpOff: "",
		branchRadOn: "",
		branchRadOff: "",
		branchFloorOn: "",
		branchFloorOff: ""
	};
}
var yu = {
	top: 296,
	bottom: 384,
	bar: 10,
	on: "radOn",
	off: "radOff"
};
function bu(e, t, n, r, i, a = yu) {
	let o = 2 * n, s = Math.max(3, Math.round((o - a.bar) / (a.bar + 4.6)) + 1), c = (o - a.bar) / (s - 1);
	for (let o = 0; o < s; o++) {
		let s = t - n + o * c;
		e[r ? a.on : a.off] += `M${s.toFixed(1)} ${a.top}h${a.bar}v${a.bottom - a.top}h${-a.bar}Z`, i && (e.flow += `M${(s + a.bar / 2).toFixed(1)} ${a.top + 4}V${a.bottom - 4}`);
	}
}
function xu(e, t, n, r, i, a, o) {
	let s = `M${r} 290V300H${t + n}V318H${t - n}V336H${t + n}V354H${t - n}V372H${i}V390`;
	e[a ? "floorOn" : "floorOff"] += s, o && (e.flow += s);
}
function Su(e, t, n, r, i) {
	let a = `M${n} ${Jl}`;
	[
		300,
		317,
		334,
		351
	].forEach((e, r) => {
		a += `V${e}H${r % 2 ? n : t}`;
	}), a += `V${Yl}`, e[r ? "branchFloorOn" : "branchFloorOff"] += a, i && (e.flow += a);
}
function Cu(e, t) {
	return e - Math.min(nu, t / 2 - tu - 3.5);
}
function wu(e, t, n, r) {
	let [i, a, o] = e === "radiator" ? [
		n + .5,
		41.5,
		.5
	] : [
		n,
		42,
		3
	], s = t === "direct" ? n - r / 2 + eu : Cu(n, r) + 3.5 + ru, c = n + r / 2 - eu;
	if (i - a - o >= s && i + a + o <= c) return {
		x: i,
		half: a
	};
	let l = Math.min(a, (c - s) / 2 - o);
	return {
		x: Math.min(Math.max(i, s + l + o), c - l - o),
		half: l
	};
}
function Tu(e, t, n) {
	let r = Math.max(t - n / 2 + eu, t - Ql / 2);
	e !== "direct" && (r = Math.max(r, Cu(t, n) + 3.5 + ru));
	let i = Math.min(t + n / 2 - eu, r + Ql), a = Math.min(44, Math.max(Zl, (i - r) / 4)), o = (i - r - a) / 2;
	return {
		radiator: [r, r + o],
		floor: [i - o, i]
	};
}
function Eu(e) {
	return e.branches ? Math.min(e.cx + 35, e.branches.floor[1] - 3.5) : e.cx + 35;
}
function Du(e, t, n, r, i, a) {
	let o = uu(e, t, i) ? n - 25 - 13.75 : n - 25 - 3.5;
	if (e !== "direct") return Cu(n, r) - 3.5;
	if (a) return Math.min(o, a.radiator[0]);
	let { x: s, half: c } = wu(t[0], e, n, r);
	return Math.min(o, t[0] === "radiator" ? s - c - .5 : s - c - 3);
}
function Ou(e) {
	let t = Math.max(1, e.circuits.length);
	return {
		from: su(e.boiler) === "tank" ? jl : Ml,
		share: Math.min(Pl, Nl / t),
		count: t
	};
}
function ku(e) {
	let { from: t, share: n, count: r } = Ou(e), i = su(e.boiler) === "instant" ? -60 : 0;
	return {
		x: i,
		y: Al.y,
		width: t + n * r + Fl - i,
		height: Al.height
	};
}
function Au(e, t, n = /* @__PURE__ */ new Set()) {
	let r = vu(), i = (e, t, n) => {
		r[t] += e, n && (r.flow += e);
	}, a = su(e.boiler), o = a === "tank", s = o && t.tankHeated, c = o && t.tankMoving, l = t.heatingHeated || s, u = t.heatingMoving || c, { from: d, share: f } = Ou(e), p = e.circuits.length === 1, m = e.circuits.map((e, n) => {
		let r = cu(e), i = du(e), a = d + f * (n + .5), o = i.length > 1 ? Tu(r, a, f) : void 0, s = t.circuits.find((t) => t.id === e.id)?.state ?? "none";
		return {
			id: e.id,
			name: e.name,
			kind: r,
			pump: uu(r, i, p),
			emitters: i,
			...o ? { branches: o } : {},
			state: s,
			active: s === "heat",
			cx: a,
			left: Du(r, i, a, f, p, o),
			setting: e.fixed_temperature,
			need: e.needed
		};
	}), h = m.length ? m[m.length - 1].cx - 25 : 300, g = m.length ? Eu(m[m.length - 1]) : 300, _ = m.filter((e) => t.circuits.some((t) => t.id === e.id && t.moving)).pop(), v = _ ? _.cx - 25 : h, y = _ ? Eu(_) : g;
	if (r.body += "M60 124a14 14 0 0 1 14-14h122a14 14 0 0 1 14 14v222a14 14 0 0 1-14 14h-122a14 14 0 0 1-14-14Z", i(`M210 ${Il}H300`, l ? "red" : "gray", u), r[t.heatingHeated ? "red" : "gray"] += `M300 ${Il}H${h}`, t.heatingMoving && (r.flow += `M300 ${Il}H${v}`), r[t.heatingHeated ? "blue" : "gray"] += `M${g} ${Ll}H300`, t.heatingMoving && (r.flow += `M${y} ${Ll}H300`), i(`M300 ${Ll}H135V360`, l ? "blue" : "gray", u), r.pumps += gu(Hl, Il, 13), r[t.pumpAtWork ? "pumpOn" : "pumpOff"] += `M239 143L253 ${Il}L239 157Z`, o) {
		r.body += "M255 205a45 10 0 0 1 90 0V410a45 10 0 0 1-90 0Z", i("M300 161V228", s ? "red" : "gray", c);
		let e = "M300 228H272V243H328V258H272V273H328V288H272V303H328V318H272V333H328V348H300V412";
		r[s ? "coilOn" : "coilOff"] += e, c && (r.flow += e), i(`M300 412V${Ll}`, s ? "blue" : "gray", c), r.tapHot += `M${Rl} ${Bl}H404`, r.arrRed += `M402 209L${zl} ${Bl}L402 223Z`, r.tapCold += `M${zl} ${Vl}H${Rl}`, r.arrBlue += `M408 389L394 ${Vl}L408 403Z`, r[u ? "valveOn" : "valveOff"] += _u(300, Il, "left"), r[t.heatingMoving ? "valveOn" : "valveOff"] += _u(300, Il, "right"), r[c ? "valveOn" : "valveOff"] += _u(300, Il, "bottom");
	} else if (a === "instant") {
		let e = t.hotWater === "on";
		i("M60 300H30", "red", e), r.arrRed += "M32 292L18 300L32 308Z", i("M16 330H50", "blue", e), r.arrBlue += "M48 322L62 330L48 338Z";
	}
	for (let e of m) {
		let a = e.cx - 25, o = Eu(e), s = Cu(e.cx, f), c = t.circuits.find((t) => t.id === e.id), l = e.active, u = c?.moving ?? !1, d = c?.branches.radiator === "open", p = c?.branches.floor === "open", m = e.kind !== "direct", h = e.branches ? Gl : 290, g = e.branches ? Kl : Ul, _ = e.branches ? ql : Wl;
		if (m) {
			i(`M${a} ${Il}V${_ - 11}`, l ? "red" : "gray", u), i(`M${a} ${_ + 11}V${h}`, l ? "mix" : "gray", u);
			let t = n.has(e.id);
			for (let e of [
				"top",
				"bottom",
				"left"
			]) t ? r.valveWarn = (r.valveWarn ?? "") + _u(a, _, e) : r[u ? "valveOn" : "valveOff"] += _u(a, _, e);
			i(`M${o} 432H${s}V${_}H${a - 11}`, l ? "blue" : "gray", u);
		} else i(`M${a} ${Il}V${h}`, l ? "red" : "gray", u);
		e.pump && (r.pumps += gu(a, g, 13), r[u ? "pumpOn" : "pumpOff"] += `M${a - 7} ${g - 6}L${a + 7} ${g - 6}L${a} ${g + 8}Z`);
		let v = l ? m ? "mix" : "red" : "gray", y = l ? "blue" : "gray";
		if (e.branches) {
			let [t, n] = e.branches.radiator, [s, f] = e.branches.floor, m = t + 3.5, h = f - 3.5, g = n - 3.5, _ = l && d && !c?.heldOpen?.radiator, b = l && p && !c?.heldOpen?.floor, x = u && d, S = u && p;
			r[v] += gu(a, Gl, 3), i(`M${a} ${Gl}H${m}V${Jl}H${g}`, _ ? v : "gray", x), i(`M${a} ${Gl}H${h}V${Jl}`, b ? v : "gray", S);
			let C = n - t;
			bu(r, (t + n) / 2, C / 2 - .5, _, x, {
				top: 298,
				bottom: 362,
				bar: Math.round(Math.min(10, C / 5) * 10) / 10,
				on: "branchRadOn",
				off: "branchRadOff"
			}), Su(r, s + 3, h, b, S), i(`M${g} ${Yl}H${m}V${Xl}H${o}`, _ ? y : "gray", x), i(`M${h} ${Yl}V${Xl}H${o}`, b ? y : "gray", S), o < h - 6 && (r[y] += gu(o, Xl, 3));
		} else if (e.emitters[0] === "radiator") {
			let { x: t, half: n } = wu("radiator", e.kind, e.cx, f);
			i(`M${a} 290H${t + n - 4}`, v, u), bu(r, t, n, l, u), i(`M${t - n + 3} 390H${o}`, y, u);
		} else {
			let { x: t, half: n } = wu("floor", e.kind, e.cx, f);
			xu(r, t, n, a, o, l, u);
		}
		i(`M${o} ${e.branches ? Xl : 390}V${Ll}`, y, u);
	}
	return {
		paths: r,
		circuits: m,
		hotWater: a
	};
}
function ju(e, t, n) {
	return e.kind === "plugin_valve" ? e.mixing ? [e.mixing.fed, ...e.mixing.parts].join(" · ") : n("schematic.plugin_valve") : e.kind === "boiler_mixed" && e.second ? e.second.fed : e.kind === "fixed_valve" && e.setting != null ? n("schematic.fixed_valve", { value: K(e.setting, t, 0) }) : e.kind === "other" && e.need != null ? n("schematic.other_need", { value: K(e.need, t, 0) }) : n(`schematic.${e.kind}`);
}
function Mu(e) {
	let { installation: t, states: n, language: r, t: i } = e, a = Sc(e, e.past !== !0), o = qn(n[t.entities.control_state ?? ""]), s = Mc(n[t.entities.control_state ?? ""]), c = e.past === !0 ? null : Na(n[t.entities.control_state ?? ""]), l = /* @__PURE__ */ new Map(), u = /* @__PURE__ */ new Set();
	for (let e of t.circuits) {
		if (!Hn(e)) continue;
		let t = Jn(o, e.id), n = $n(Un(e), t, r, i);
		l.set(e.id, {
			...n,
			mixed: t?.mixed ?? null,
			live: t != null
		}), (t != null && (t.state === "safety" || t.safety != null) || t?.notClosing) && u.add(e.id);
	}
	let d = Au(t, a, u), { paths: f, hotWater: p } = d, m = d.circuits.map((e) => {
		let a = {
			...e,
			name: Da(e.name, i)
		}, o = l.get(e.id), u = s && s.circuit === e.id && e.kind === "boiler_mixed" ? Fc(s, r, i) : null, d = t.circuits.find((t) => t.id === e.id), f = d ? Ol(d, c) : null, p = f ? {
			...a,
			waterNow: {
				basis: f.basis,
				...kl(f, i)
			}
		} : a, m = o ? {
			...p,
			mixing: o
		} : u ? {
			...p,
			second: u
		} : p, h = d && tr(d) ? [d.supply_sensor && !o?.live ? i("schematic.circuit_supply", { value: K(nr(n, d.supply_sensor), r) }) : null, d.return_sensor ? i("schematic.circuit_return", { value: K(nr(n, d.return_sensor), r) }) : null].filter((e) => e != null) : [];
		return h.length ? {
			...m,
			water: h.join(" · ")
		} : m;
	}), h = ku(t), { from: g, share: _, count: v } = Ou(t), y = (e) => n[t.signals[e] ?? ""], b = a.flame === "on", x = [{
		kind: "inside",
		x: 135,
		y: 132,
		text: i("schematic.boiler"),
		minor: !0
	}];
	x.push({
		kind: "inside",
		x: 135,
		y: 262,
		text: i(mu(a)),
		wrap: !0
	});
	let S = W(y("modulation")?.state);
	b && S != null && x.push({
		kind: "inside",
		x: 135,
		y: 298,
		minor: !0,
		text: i("tiles.flame_modulation", { value: G(S, r, 0) })
	});
	let C = y("flow");
	C && x.push({
		kind: "value",
		x: Hl,
		y: 132.25,
		above: !0,
		text: K(H(C), r)
	});
	let w = y("return");
	w && x.push({
		kind: "value",
		x: 220,
		y: 492,
		text: K(H(w), r)
	});
	let T = y("pressure");
	if (T) {
		let e = W(T.state);
		x.push({
			kind: "value",
			x: 88,
			y: 390,
			text: e == null ? "—" : `${G(e, r, 1)} bar`
		});
	}
	let ee = H(y("outdoor"));
	if (ee != null) {
		let e = h.x + h.width - 75;
		x.push({
			kind: "value",
			x: e,
			y: 108,
			text: K(ee, r),
			caption: i("tiles.outdoor")
		});
	}
	if (p === "tank") {
		x.push({
			kind: "text",
			x: 376,
			y: 444,
			text: i("schematic.tank")
		});
		let e = Math.min(g + _ * v, ...m.map((e) => e.left)), t = Math.max(60, e - 8 - 350);
		x.push({
			kind: "text",
			x: 350,
			y: 223,
			text: i("schematic.tank_hot_water"),
			pipe: "below",
			room: t
		}), x.push({
			kind: "text",
			x: 350,
			y: 389,
			text: i("schematic.tank_cold_water"),
			pipe: "above",
			room: t
		});
	} else p === "instant" && (x.push({
		kind: "text",
		x: 56,
		y: 282,
		text: i("schematic.hot_water"),
		end: !0,
		minor: !0
	}), x.push({
		kind: "text",
		x: 56,
		y: 348,
		text: i("schematic.cold_water"),
		end: !0,
		minor: !0
	}));
	let E = m.length >= 4;
	for (let e of m) {
		let a = e.mixing?.live && !E ? [e.mixing.fed, ...e.mixing.brief].join(" · ") : ju(e, r, i);
		if (x.push({
			kind: "text",
			x: e.cx,
			y: iu,
			text: e.name,
			detail: a,
			room: _ - ou,
			minor: !0,
			...E ? { small: !0 } : {},
			...e.mixing?.live && !E ? { full: [e.mixing.fed, ...e.mixing.parts].join(" · ") } : {},
			...e.waterNow ? { waterNow: e.waterNow } : {},
			...e.state === "held_open" ? { heldOpen: i(fu(e.state)) } : {}
		}), e.mixing?.live && !E) {
			let t = e.branches ? ql : Wl;
			x.push({
				kind: "value",
				x: e.cx - 25 + 17,
				y: t,
				start: !0,
				minor: !0,
				text: K(e.mixing.mixed, r)
			});
		}
		let o = t.circuits.find((t) => t.id === e.id);
		if (o && tr(o) && !E) {
			if (o.supply_sensor && !e.mixing?.live) {
				let t = e.branches ? ql : Wl;
				x.push({
					kind: "value",
					x: e.cx - 25 + 17,
					y: t,
					start: !0,
					minor: !0,
					text: K(nr(n, o.supply_sensor), r)
				});
			}
			o.return_sensor && x.push({
				kind: "value",
				x: Eu(e) - 6,
				y: au,
				end: !0,
				minor: !0,
				text: K(nr(n, o.return_sensor), r)
			});
		}
		if (e.branches) {
			let t = m.length > 2, n = {
				kind: "text",
				minor: !0,
				small: !0
			};
			x.push({
				...n,
				x: e.branches.radiator[0] + $l,
				y: t ? 382 : 391,
				start: !0,
				text: i("schematic.emitter_radiator")
			}), x.push({
				...n,
				x: e.branches.floor[1] - $l,
				y: t ? 400 : 391,
				end: !0,
				text: i("schematic.emitter_floor")
			});
		}
	}
	return {
		paths: f,
		circuits: m,
		hotWater: p,
		now: a,
		labels: x,
		flame: b,
		box: h,
		warnings: m.flatMap((e) => {
			let t = e.mixing?.warning ?? e.second?.warning;
			return t ? [{
				id: e.id,
				name: e.name,
				text: t
			}] : [];
		})
	};
}
// src/curve-card.ts
var Nu = "vtherm-smart-boiler-curve", Pu = 1e3, Fu = 280, Iu = 864e5, Lu = {
	slope: 2,
	shift: 1,
	ramp_k_per_min: 1,
	decision_interval_min: 0
};
function Ru(e) {
	return (Array.isArray(e?.points) ? e.points : []).filter((e) => Array.isArray(e) && e.length === 2 && e.every((e) => typeof e == "number" && Number.isFinite(e)));
}
var zu = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			viewOnly: {
				type: Boolean,
				attribute: "view-only"
			},
			saved: { state: !0 },
			draft: { state: !0 },
			draftAnswer: { state: !0 },
			past: { state: !0 },
			pastOwn: { state: !0 },
			error: { state: !0 },
			confirmSave: { state: !0 },
			saving: { state: !0 },
			saveNote: { state: !0 },
			settingsTexts: { state: !0 },
			mixingPoints: { state: !0 },
			circuitDrafts: { state: !0 },
			circuitAnswers: { state: !0 },
			circuitAsking: { state: !0 },
			chosen: { state: !0 }
		};
	}
	constructor() {
		super(), this.mixingKey = "", this.savedKey = void 0, this.historyAsked = !1, this.asking = !1, this.askAgain = !1, this.textsFor = "", this.retry = new B(this, () => this.hass?.connection), this.viewOnly = !1, this.saved = null, this.draft = null, this.draftAnswer = null, this.past = [], this.pastOwn = [], this.error = "", this.confirmSave = !1, this.saving = !1, this.saveNote = "", this.settingsTexts = null, this.mixingPoints = {}, this.circuitDrafts = {}, this.circuitAnswers = {}, this.circuitAsking = 0, this.chosen = "";
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	get settings() {
		return this.installation?.curve ?? null;
	}
	controlState() {
		let e = this.installation?.entities.control_state;
		return e ? this.hass?.states[e] : void 0;
	}
	willUpdate() {
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("options", Y).then((e) => this.settingsTexts = e, () => this.settingsTexts = null)), this.toggleAttribute("dark", e?.themes?.darkMode === !0);
		let t = this.settings;
		if (!e || !t) return;
		let n = `${t.slope}:${t.shift}:${t.hard_min}:${t.hard_max}`;
		n !== this.savedKey && (this.savedKey = n, this.askSaved());
		let r = this.mixing().flatMap((e) => {
			let t = To(e.settings);
			return t ? [{
				id: e.id,
				fields: t
			}] : [];
		}), i = JSON.stringify([La(t).outdoorFrom, r]);
		i !== this.mixingKey && (this.mixingKey = i, this.askMixing(r)), this.historyAsked || (this.historyAsked = !0, this.askHistory());
	}
	async curve(e) {
		let t = La(this.settings);
		return this.hass.callWS({
			type: "vtherm_smart_boiler/curve",
			outdoor_from: t.outdoorFrom,
			outdoor_to: t.outdoorTo,
			step: .5,
			...e
		});
	}
	async askSaved() {
		try {
			let e = Ru(await this.curve({}));
			if (!e.length) throw new z("points");
			this.saved = e, this.error = "", this.retry.done("saved");
		} catch (e) {
			if (this.retry.dropped(e, "saved", () => this.askSaved())) return;
			this.error = this.t("curve.loading_error", { message: R(e, this.hass?.language) });
		}
	}
	mixing() {
		if (!this.installation) return [];
		let e = xo(this.installation, this.controlState());
		return [...e, ...So(this.installation, e.length)];
	}
	async askMixing(e) {
		if (!e.length) {
			Object.keys(this.mixingPoints).length && (this.mixingPoints = {});
			return;
		}
		let t = this.mixingKey, n = {};
		try {
			for (let { id: t, fields: r } of e) {
				let e = Ru(await this.curve(r));
				e.length > 1 && (n[t] = e);
			}
			this.retry.done("mixing");
		} catch (t) {
			if (this.retry.dropped(t, "mixing", () => this.askMixing(e))) return;
		}
		t === this.mixingKey && (this.mixingPoints = n);
	}
	async askHistory() {
		let e = this.installation ? qa(this.installation) : {}, t = Ja(e);
		if (!e.control || !this.hass) return;
		let n = /* @__PURE__ */ new Date();
		try {
			let r = pr(await this.hass.callWS({
				type: "history/history_during_period",
				start_time: (/* @__PURE__ */ new Date(n.getTime() - 7 * Iu)).toISOString(),
				end_time: n.toISOString(),
				entity_ids: t,
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			}));
			this.past = Qa(r, e), this.pastOwn = eo(r, e), this.retry.done("past");
		} catch (e) {
			if (this.retry.dropped(e, "past", () => this.askHistory())) return;
			this.past = [], this.pastOwn = [];
		}
	}
	offNow() {
		let e = this.installation, t = this.hass?.states ?? {};
		if (!e) return null;
		let n = Ga(t[e.signals.ch_setpoint ?? ""], ((n) => t[e.entities[n] ?? ""])("control_setpoint"));
		return Ka(Wa(this.controlState()), this.saved, n);
	}
	offText(e) {
		let t = (e) => K(e, this.language).replace(/ (?=°)/g, "\xA0"), n = [...e.outdoor != null && e.water != null ? [this.t("curve.where_curve", {
			water: t(e.water),
			outdoor: t(e.outdoor)
		})] : [], ...e.boiler == null ? [] : [this.t("curve.where_boiler", { water: t(e.boiler) })]], r = this.hass?.states[this.installation?.entities.control ?? ""]?.state === "off";
		return this.t(r ? "curve.where_off" : "curve.where_not_setting", { text: n.join("; ") });
	}
	async askDraft() {
		if (this.asking) {
			this.askAgain = !0;
			return;
		}
		let e = this.draft;
		if (e) {
			this.asking = !0;
			try {
				let t = await this.curve({
					slope: e.slope,
					shift: e.shift
				}), n = Array.isArray(t?.problems) ? t.problems.map(String) : [];
				this.draftAnswer = {
					points: Ru(t),
					problems: n
				}, this.retry.done("draft");
			} catch (e) {
				this.retry.dropped(e, "draft", () => this.askDraft()) || (this.error = this.t("curve.loading_error", { message: R(e, this.hass?.language) }));
			} finally {
				this.asking = !1, this.askAgain && (this.askAgain = !1, this.askDraft());
			}
		}
	}
	setDraft(e) {
		this.draft && (this.draft = {
			...this.draft,
			...e
		}, io.some((t) => t in e) && this.askDraft());
	}
	togglePreview() {
		if (this.viewOnly) return;
		let e = this.settings;
		this.chosen = "", this.circuitAnswers = {}, this.draft || !e ? (this.draft = null, this.draftAnswer = null, this.circuitDrafts = {}) : (this.draft = ho(e), this.circuitDrafts = Io(No(e, this.mixing())), this.askDraft());
	}
	editable(e) {
		return this.draft ? No(e, this.mixing()) : [];
	}
	changedCircuits(e) {
		return this.editable(e).filter((e) => Object.keys(Lo(e, this.circuitDrafts[e.id])).length > 0);
	}
	setCircuitDraft(e, t) {
		let n = this.circuitDrafts[e];
		n && (this.circuitDrafts = {
			...this.circuitDrafts,
			[e]: {
				...n,
				...t
			}
		}, this.askCircuitDraft(e));
	}
	async askCircuitDraft(e) {
		let t = this.mixing().find((t) => t.id === e), n = this.circuitDrafts[e], r = t && n ? To({
			...t.settings,
			...n
		}) : null;
		if (r) {
			this.circuitAsking += 1;
			try {
				let t = await this.curve(r), i = this.circuitDrafts[e];
				if (i && i.slope === n.slope && i.shift === n.shift) {
					let n = Array.isArray(t?.problems) ? t.problems.map(String) : [];
					this.circuitAnswers = {
						...this.circuitAnswers,
						[e]: {
							points: Ru(t),
							problems: n
						}
					};
				}
				this.retry.done(`draft-${e}`);
			} catch (t) {
				this.retry.dropped(t, `draft-${e}`, () => this.askCircuitDraft(e)) || (this.error = this.t("curve.loading_error", { message: R(t, this.hass?.language) }));
			} finally {
				--this.circuitAsking;
			}
		}
	}
	onPointer(e, t) {
		let n = e.currentTarget;
		if (e.type === "pointerdown" && n.setPointerCapture(e.pointerId), !n.hasPointerCapture(e.pointerId)) return;
		if (e.type === "pointerup" || e.type === "pointercancel") {
			n.releasePointerCapture(e.pointerId);
			return;
		}
		let r = n.parentElement.getBoundingClientRect(), i = this.settings;
		i && this.draft && this.setDraft(yo(t, (e.clientY - r.top) / r.height, i, this.draft));
	}
	onKey(e) {
		let t = this.draft;
		if (!t) return;
		let n = {
			ArrowUp: to.step,
			ArrowDown: -to.step
		}[e.key];
		n && (e.preventDefault(), this.setDraft({ slope: _o(t.slope + n) }));
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	canSave(e) {
		let t = this.draft;
		if (!t || !this.isAdmin || this.saving || this.asking || this.circuitAsking > 0 || this.draftAnswer == null || this.draftAnswer.problems.length) return !1;
		let n = this.changedCircuits(e);
		return n.some((e) => (this.circuitAnswers[e.id]?.problems.length ?? 0) > 0) ? !1 : Object.keys(go(e, t)).length > 0 || n.length > 0;
	}
	problemText(e) {
		let t = this.settingsTexts?.(`component.${Y}.options.error.${e}`);
		if (t) return t;
		let n = this.t(`curve.problem.${e}`);
		return n === `curve.problem.${e}` ? this.t("curve.problem.other", { key: e }) : n;
	}
	reason(e) {
		return this.problemText(Object.values(e)[0] ?? "");
	}
	async save(e) {
		this.confirmSave = !1;
		let t = this.settings, n = this.draft;
		if (!e || this.viewOnly || !t || !n || !this.hass) return;
		this.saving = !0, this.saveNote = "";
		let r = Ro(t, this.editable(t), this.circuitDrafts);
		try {
			let e = await this.hass.callWS({
				type: "vtherm_smart_boiler/curve/save",
				...fo(t, n),
				...Object.keys(r).length ? { circuits: r } : {}
			});
			e.saved ? (this.saveNote = this.t("curve.saved"), this.draft = null, this.draftAnswer = null, this.circuitDrafts = {}, this.circuitAnswers = {}, this.chosen = "", this.dispatchEvent(new CustomEvent("installation-changed", {
				bubbles: !0,
				composed: !0
			}))) : this.saveNote = this.t("curve.refused", { reason: this.reason(e.errors) });
		} catch (e) {
			this.saveNote = this.t("curve.refused", { reason: R(e, this.hass?.language) });
		} finally {
			this.saving = !1;
		}
	}
	updated() {
		let e = this.renderRoot.querySelector("dialog");
		e && (this.confirmSave && !e.open && e.showModal(), !this.confirmSave && e.open && e.close());
	}
	valueText(e, t, n) {
		let r = so(e, t);
		return `${G(n == null ? null : lo(n, r), this.language, Lu[t])}${r.unit && n != null ? ` ${r.unit}` : ""}`;
	}
	control(e, t, n) {
		let r = so(e, n), i = t[n] ?? mo(e, n), a = i == null ? r.min : po(lo(i, r), r), o = `help-${n}`;
		return A`<div class="param">
      <label class="field">
        <span>${this.t(`curve.param.${n}`)} <b>${this.valueText(e, n, i == null ? null : uo(a, r))}</b></span>
        <input
          type="range"
          min=${r.min}
          max=${r.max}
          step=${r.step}
          .value=${String(a)}
          aria-describedby=${o}
          @input=${(e) => this.setDraft({ [n]: uo(po(Number(e.target.value), r), r) })}
        />
      </label>
      <p class="muted small" id=${o}>
        ${this.t(`curve.help.${n}`, { unit: V() })}
      </p>
    </div>`;
	}
	circuitValueText(e, t, n, r) {
		let i = Fo(e, t, n);
		return `${G(lo(r, i), this.language, Lu[n])}${i.unit ? ` ${i.unit}` : ""}`;
	}
	circuitControl(e, t, n) {
		let r = this.circuitDrafts[t.id];
		if (!r) return M;
		let i = Fo(e, t, n), a = po(lo(r[n], i), i), o = `help-${t.id}-${n}`;
		return A`<div class="param" data-circuit=${t.id}>
      <label class="field">
        <span>${this.t(`curve.param.${n}`)} <b>${this.circuitValueText(e, t, n, uo(a, i))}</b></span>
        <input
          type="range"
          min=${i.min}
          max=${i.max}
          step=${i.step}
          .value=${String(a)}
          aria-describedby=${o}
          @input=${(e) => this.setCircuitDraft(t.id, { [n]: uo(po(Number(e.target.value), i), i) })}
        />
      </label>
      <p class="muted small" id=${o}>${this.t(`curve.help_mixing.${n}`)}</p>
    </div>`;
	}
	mixingDrawn(e, t) {
		let n = (e, t) => this.t(e, t);
		return this.mixing().map((r) => {
			let i = Eo(e, r.settings) ?? this.mixingPoints[r.id] ?? null, a = lu(r.name, r.control, n);
			return {
				line: r,
				points: i,
				at: Do(t, r.target, i),
				name: r.own === "floor" ? this.t("water_source.floor", { name: a }) : a
			};
		});
	}
	mixingWhereText(e) {
		return this.t("curve.where_mixing", {
			name: e.name,
			water: K(e.at?.water ?? null, this.language)
		});
	}
	mixingLegend(e) {
		let { mode: t, fixed: n } = e.line.settings;
		return t === "fixed" && n != null ? this.t("curve.legend_mixing_fixed", {
			name: e.name,
			value: K(n, this.language, 0)
		}) : this.t("curve.legend_mixing", { name: e.name });
	}
	mixingSetting(e) {
		let t = this.language, { mode: n, fixed: r, slope: i, shift: a, maximum: o } = e.settings, s = n === "fixed" && r != null ? this.t("curve.mixing_fixed", { value: K(r, t, 0) }) : n === "curve" && i != null && a != null ? this.t("curve.mixing_curve", {
			slope: G(i, t, 2),
			shift: jn(a, t, 1)
		}) : "—";
		return o == null ? s : `${s} · ${this.t("curve.mixing_max", { value: K(o, t, 0) })}`;
	}
	render() {
		let e = this.settings;
		if (!this.hass || !this.installation) return M;
		if (!e) return this.frame(A`<p class="muted">${this.t("curve.no_curve")}</p>`);
		let t = this.draft, n = Ua(this.controlState()), r = n ? null : this.offNow(), i = n ?? (r?.outdoor != null && r.water != null ? {
			outdoor: r.outdoor,
			water: r.water
		} : null), a = this.hass.states[this.installation.entities.control ?? ""]?.state === "off", o = (a ? this.pastOwn : this.past).filter((e) => ko(e[0])), s = this.language, c = (e) => K(e, s), l = this.mixingDrawn(La(e), n?.outdoor ?? r?.outdoor ?? null), u = i && ko(i.outdoor) ? i : null, d = r?.outdoor != null && r.boiler != null && ko(r.outdoor) ? {
			outdoor: r.outdoor,
			water: r.boiler
		} : null, f = l.flatMap((e) => e.at && ko(e.at.outdoor) ? [{
			id: e.line.id,
			at: e.at
		}] : []), p = Ao(Oo(La(e), l.flatMap((e) => [...(e.points ?? []).map((e) => e[1]), ...e.at && ko(e.at.outdoor) ? [e.at.water] : []])), [
			...u ? [u.outdoor] : [],
			...d ? [d.outdoor] : [],
			...o.map((e) => e[0]),
			...f.map((e) => e.at.outdoor)
		]), m = t ? this.draftAnswer?.points ?? null : null, h = (e, t) => {
			let n = Ra(p, e, t);
			return {
				left: `${(n.x * 100).toFixed(2)}%`,
				top: `${(n.y * 100).toFixed(2)}%`
			};
		}, g = Va(p.waterFrom + 5, p.waterTo, 10), _ = g.map((e) => `M0 ${(Ra(p, 0, e.at).y * Fu).toFixed(1)}H${Pu}`).join(""), v = Ra(p, 0, p.waterFrom).x * Pu, y = Ia(e), b = [y.lowest, y.highest].filter((e) => e !== null).map((e) => `M0 ${(Ra(p, 0, e).y * Fu).toFixed(1)}H${Pu}`).join(""), x = Na(this.controlState()), S = wo(this.installation), C = (e) => x != null && (e === "main" ? S : [e]).some((e) => x.groups.includes(e)), w = (e, t) => C(e) ? this.t("water_source.in_use", { name: t }) : t, T = (e) => Co(e.line), ee = x != null && !C("main"), E = u ? h(u.outdoor, u.water) : null, te = d ? h(d.outdoor, d.water) : null, D = t ? h(e.design_outdoor, vo(e, t)) : null, ne = i?.outdoor ?? 0, re = [
			i ? `${this.t("curve.where")}: ${c(i.outdoor)} → ${c(i.water)}${r ? `. ${this.offText(r)}` : ""}` : this.t("curve.title"),
			...l.map((e) => this.mixingWhereText(e)),
			...C("main") ? [w(ka, this.t("water_source.main"))] : [],
			...l.filter((e) => C(T(e))).map((e) => w(T(e), e.name))
		].join(". "), ie = this.saved ? bo(this.saved, ne) : null, ae = m ? bo(m, ne) : null, oe = oo(e), se = oe.filter((e) => !io.includes(e)), ce = t ? go(e, t) : {}, le = this.editable(e), O = l.find((e) => e.line.id === this.chosen && le.some((t) => t.id === e.line.id)) ?? null, ue = new Set(this.changedCircuits(e).map((e) => e.id)), de = l.filter((e) => ue.has(e.line.id)), k = O?.points ? bo(O.points, ne) : null, fe = O && ue.has(O.line.id) ? this.circuitAnswers[O.line.id]?.points ?? null : null, pe = O ? fe ? bo(fe, ne) : ue.has(O.line.id) ? null : k : null;
		return this.frame(A`<div class="cols"><div class="col">
      <div class="where">
        <div class="muted small">${this.t("curve.where")}</div>
        ${i ? A`<div class="big">${c(i.outdoor)} → ${c(i.water)}</div>` : M}
        ${n ? A`<div class="muted small">${this.t("curve.where_detail")}</div>` : r ? A`<div class="off">${this.offText(r)}</div>` : A`<div class="muted">${this.t("curve.where_none")}</div>`}
        ${l.length ? A`<ul class="mixing-where">
              ${l.map((e) => A`<li data-circuit=${e.line.id}>
                  <i class="dot mix-dot c${e.line.colour}" aria-hidden="true"></i><span>${this.mixingWhereText(e)}</span>
                </li>`)}
            </ul>` : M}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${g.map((e) => A`<span style="top: ${h(0, e.at).top}">${e.label}</span>`)}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${re}>
            <svg viewBox="0 0 ${Pu} ${Fu}" preserveAspectRatio="none" aria-hidden="true">
              ${j`
                <path class="grid" d=${_ + `M${v.toFixed(1)} 0V${Fu}`}></path>
                <path class="limit" d=${b}></path>
                <path class=${t ? "saved" : ee ? "line idle" : "line"} d=${this.saved ? za(p, this.saved, Pu, Fu) : ""}></path>
                <path class="line" d=${m ? za(p, m, Pu, Fu) : ""}></path>
              `}
              ${l.map((e) => e.points ? j`<path class="mixing c${e.line.colour}${C(T(e)) ? " in-use" : ""}" data-circuit=${e.line.id} d=${za(p, e.points, Pu, Fu)}></path>` : M)}
              ${de.map((e) => {
			let t = this.circuitAnswers[e.line.id]?.points;
			return t && t.length > 1 ? j`<path class="mixing-draft c${e.line.colour}" data-circuit-draft=${e.line.id} d=${za(p, t, Pu, Fu)}></path>` : M;
		})}
            </svg>
            ${o.map((e) => {
			let t = h(e[0], e[1]);
			return A`<span class="past" style="left: ${t.left}; top: ${t.top}"></span>`;
		})}
            ${l.map((e) => {
			if (!e.at || !ko(e.at.outdoor)) return M;
			let t = h(e.at.outdoor, e.at.water);
			return A`<span
                class="mixing-now c${e.line.colour}"
                data-circuit=${e.line.id}
                style="left: ${t.left}; top: ${t.top}"
              ></span>`;
		})}
            <span class="limit-label" style="top: ${h(0, y.highest).top}"
              >${this.t("curve.highest", { value: c(y.highest) })}</span
            >
            <span class="limit-label low" style="top: ${h(0, y.lowest ?? p.waterFrom).top}"
              >${y.lowest === null ? this.t("curve.lowest_none") : this.t("curve.lowest", { value: c(y.lowest) })}</span
            >
            ${E ? A`<span class="now" style="left: ${E.left}; top: ${E.top}"></span>` : M}
            ${te ? A`<span class="boiler" style="left: ${te.left}; top: ${te.top}"></span>` : M}
            ${D && t && !O ? A`<button
                  class="handle"
                  style="left: ${D.left}; top: ${D.top}"
                  aria-label=${this.t("curve.handle", {
			outdoor: c(e.design_outdoor),
			water: c(vo(e, t))
		})}
                  @pointerdown=${(e) => this.onPointer(e, p)}
                  @pointermove=${(e) => this.onPointer(e, p)}
                  @pointerup=${(e) => this.onPointer(e, p)}
                  @pointercancel=${(e) => this.onPointer(e, p)}
                  @keydown=${(e) => this.onKey(e)}
                ></button>` : M}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${Va(p.outdoorFrom, p.outdoorTo, 10).map((e) => {
			let t = Ra(p, e.at, p.waterFrom).x;
			return A`<span class=${t < .04 ? "first" : t > .96 ? "last" : ""} style="left: ${h(e.at, p.waterFrom).left}">${G(e.label, s, 0)}</span>`;
		})}
          </div>
          <div class="muted small center">${this.t("curve.axis", { unit: V() })}</div>
        </div>
      </div>
      <div class="legend">
        <span><i class="dot now-dot"></i>${this.t("curve.legend_now")}</span>
        ${te ? A`<span><i class="diamond"></i>${this.t("curve.legend_boiler")}</span>` : M}
        ${a ? o.length ? A`<span><i class="dot past-dot"></i>${this.t("curve.legend_days_boiler")}</span>` : M : A`<span><i class="dot past-dot"></i>${this.t("curve.legend_days")}</span>`}
        ${t ? A`<span><i class="dash"></i>${this.t("curve.legend_saved")}</span>
              <span><i class="solid"></i>${this.t("curve.legend_draft")}</span>` : M}
        ${x ? A`<span data-circuit=${ka} ?data-in-use=${C(ka)}
              ><i class="${t ? "dash" : "solid"} ${ee ? "idle" : ""}"></i>${w(ka, this.t("water_source.main"))}</span
            >` : M}
        ${l.map((e) => A`<span data-circuit=${e.line.id} ?data-in-use=${C(T(e))}
            ><i class="mix-dash c${e.line.colour}"></i>${w(T(e), this.mixingLegend(e))}</span
          >`)}
        ${de.map((e) => A`<span data-circuit-draft=${e.line.id}
            ><i class="mix-solid c${e.line.colour}"></i>${this.t("curve.legend_mixing_draft", { name: e.name })}</span
          >`)}
      </div>
      </div><div class="col">
      ${t ? A`<div class="preview">
            <p class="muted small">${this.t("curve.preview_hint")}</p>
            ${le.length ? A`<div class="which" role="group" aria-labelledby="which-label">
                  <span class="muted small" id="which-label">${this.t("curve.which")}</span>
                  <button
                    class="outline"
                    data-curve="main"
                    aria-pressed=${O ? "false" : "true"}
                    @click=${() => this.chosen = ""}
                  >
                    ${this.t("curve.which_main")}
                  </button>
                  ${l.filter((e) => le.some((t) => t.id === e.line.id)).map((e) => A`<button
                        class="outline"
                        data-curve=${e.line.id}
                        aria-pressed=${O?.line.id === e.line.id ? "true" : "false"}
                        @click=${() => this.chosen = e.line.id}
                      >
                        <i class="dot mix-dot c${e.line.colour}" aria-hidden="true"></i>${e.name}
                      </button>`)}
                </div>` : M}
            ${O ? A`${jo.map((t) => this.circuitControl(e, O.line, t))}
                  ${k != null && pe != null ? A`<p>
                        ${this.t("curve.preview_effect_mixing", {
			name: O.name,
			outdoor: c(ne),
			saved: c(k),
			draft: c(pe)
		})}
                      </p>` : M}
                  ${(ue.has(O.line.id) ? this.circuitAnswers[O.line.id]?.problems ?? [] : []).map((e) => A`<p class="problem" role="alert">${this.problemText(e)}</p>`)}` : A`${oe.filter((e) => io.includes(e)).map((n) => this.control(e, t, n))}
                  ${ie != null && ae != null ? A`<p>${this.t("curve.preview_effect", {
			outdoor: c(ne),
			saved: c(ie),
			draft: c(ae)
		})}</p>` : M}
                  ${(this.draftAnswer?.problems ?? []).map((e) => A`<p class="problem" role="alert">${this.problemText(e)}</p>`)}`}
            ${se.length ? A`<h4>${this.t("curve.pace")}</h4>
                  ${se.map((n) => this.control(e, t, n))}` : M}
            <div class="actions">
              <button
                class="primary"
                ?disabled=${!this.canSave(e)}
                @click=${() => {
			this.saveNote = "", this.confirmSave = !0;
		}}
              >
                ${this.saving ? this.t("curve.saving") : this.t("curve.save")}
              </button>
              <button
                class="text"
                @click=${() => {
			this.setDraft(ho(e)), this.circuitDrafts = Io(le), this.circuitAnswers = {};
		}}
              >
                ${this.t("curve.reset")}
              </button>
            </div>
            ${this.isAdmin ? M : A`<p class="muted small">${this.t("curve.admin_only")}</p>`}
            <p class="muted small">${this.t("curve.preview_note")}</p>
            <dialog aria-labelledby="save-title" @cancel=${() => this.confirmSave = !1}>
              <h2 id="save-title">${this.t("curve.save_title")}</h2>
              <dl>
                ${oe.filter((e) => e in ce).map((t) => A`<dt>${this.t(`curve.param.${t}`)}</dt>
                      <dd>
                        ${this.valueText(e, t, mo(e, t))}
                        → ${this.valueText(e, t, ce[t] ?? null)}
                      </dd>`)}
                ${io.some((e) => e in ce) ? A`<dt>${this.t("curve.save_point")}</dt>
                      <dd>${c(e.design_flow)} → ${c(vo(e, t))}</dd>` : M}
                ${de.map((t) => {
			let n = Lo(t.line, this.circuitDrafts[t.line.id]);
			return jo.filter((e) => e in n).map((r) => A`<dt data-circuit=${t.line.id}>
                        ${this.t("curve.param_mixing", {
				name: t.name,
				param: this.t(`curve.param.${r}`)
			})}
                      </dt>
                      <dd>
                        ${this.circuitValueText(e, t.line, r, t.line.settings[r] ?? 0)}
                        → ${this.circuitValueText(e, t.line, r, n[r] ?? 0)}
                      </dd>`);
		})}
              </dl>
              <p class="muted">${this.t("curve.save_body")}</p>
              <div class="actions end">
                <button class="text" @click=${() => this.save(!1)}>${this.t("control.cancel")}</button>
                <button class="primary" @click=${() => this.save(!0)}>${this.t("curve.save")}</button>
              </div>
            </dialog>
          </div>` : A`<dl>
            <dt>${this.t("curve.param.slope")}</dt>
            <dd>${this.valueText(e, "slope", e.slope)}</dd>
            <dt>${this.t("curve.param.shift")}</dt>
            <dd>${this.valueText(e, "shift", e.shift)}</dd>
            <dt>${this.t("curve.design_point")}</dt>
            <dd>${c(e.design_outdoor)} → ${c(e.design_flow)}</dd>
            <dt>${this.t("curve.limits")}</dt>
            <dd>${y.lowest === null ? "—" : c(y.lowest)} / ${c(y.highest)}</dd>
            ${y.lowest === null ? A`<dd class="hint">${this.t("curve.lowest_missing")}</dd>` : M}
            ${se.map((t) => A`<dt>${this.t(`curve.param.${t}`)}</dt>
                <dd>${this.valueText(e, t, mo(e, t))}</dd>`)}
            ${l.map((e) => A`<dt data-circuit=${e.line.id}>${e.name}</dt>
                <dd>${this.mixingSetting(e.line)}</dd>`)}
          </dl>`}
      ${this.saveNote ? A`<p class="note" role="status">${this.saveNote}</p>` : M}
      ${this.retry.waiting ? A`<p class="muted small">${this.t("panel.reconnecting")}</p>` : M}
      ${this.error ? A`<p class="problem" role="alert">${this.error}</p>` : M}
      ${this.viewOnly ? M : A`<a class="settings" href="/config/integrations/integration/vtherm_smart_boiler">${this.t("curve.open_settings")}</a>`}
    </div></div>`);
	}
	frame(e) {
		let t = this.settings != null && !this.viewOnly, n = this.draft ? this.t("curve.preview_close") : this.t("curve.preview");
		return A`<section class="card">
      <div class="head">
        <h3>${this.t("curve.title")}</h3>
        ${t ? A`<button class="outline" aria-pressed=${this.draft ? "true" : "false"} @click=${() => this.togglePreview()}>
              ${n}
            </button>` : M}
      </div>
      ${e}
    </section>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      /* A row of its own on the Overview (the owner, 2026-12-06): wide, the chart and its
         figures side by side; narrow — a phone, a dashboard column — one under the other. */
      container-type: inline-size;
      --sb-curve: #2a78d6;
      --sb-now: #eb6834;
      --sb-past: #9c9a93;
      --sb-boiler: var(--primary-text-color, #212121);
      /* I28.5: the mixing circuits' lines, from the page's palette (the Overview's return,
         demand and hot-water lines), none of the colours above. */
      --sb-mixing-0: #1baf7a;
      --sb-mixing-1: #7f56d9;
      --sb-mixing-2: #c2449f;
    }
    :host([dark]) {
      --sb-mixing-1: #a68af0;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
    }
    /* W57: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"), and the title as the other widgets' titles. */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    :host([plain]) h3 {
      margin: 0 0 8px;
      font-size: 1rem;
      line-height: 1.3;
      overflow-wrap: anywhere;
    }
    :host([plain]) .where {
      margin-top: 0;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .center {
      text-align: center;
      margin-top: 4px;
    }
    .where {
      margin: 10px 0 12px;
      padding: 10px 12px;
      border-radius: 10px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }
    .big {
      font-size: 22px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }
    /* I15.2: with control not setting the water, one plain line on the curve and the boiler. */
    .off {
      font-size: 13px;
      margin-top: 2px;
    }
    .chart {
      display: flex;
      gap: 6px;
    }
    @container (min-width: 820px) {
      .cols {
        display: grid;
        grid-template-columns: minmax(0, 3fr) minmax(280px, 2fr);
        gap: 24px;
        align-items: start;
      }
      .yaxis,
      .plot {
        height: 340px;
      }
    }
    .yaxis {
      position: relative;
      width: 26px;
      flex: none;
      height: 280px;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
    }
    .plot-wrap {
      flex: 1;
      min-width: 0;
    }
    .plot {
      position: relative;
      height: 280px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      overflow: visible;
    }
    .grid,
    .limit,
    .line,
    .saved {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .limit {
      stroke: var(--secondary-text-color);
      stroke-width: 1px;
      stroke-dasharray: 6 5;
    }
    .line {
      stroke: var(--sb-curve);
      stroke-width: 2.5px;
    }
    /* W32 (R8): the main curve while another circuit's water is given, or nobody's: paler. */
    .line.idle,
    .solid.idle {
      opacity: 0.4;
    }
    .saved {
      stroke: var(--secondary-text-color);
      stroke-width: 2px;
      stroke-dasharray: 6 5;
    }
    /* I28.5: a mixing circuit's own water, dashed in its own colour; its "where we are" a smaller
       dot of that colour, under the main one. */
    .mixing {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
      stroke-width: 2.5px;
      stroke-dasharray: 9 6;
    }
    /* W32 (R8): the circuit whose water the boiler gives now. */
    .mixing.in-use {
      stroke-width: 4px;
    }
    /* I28.9: a mixing circuit's draft, solid in its colour over its saved dashed line. */
    .mixing-draft {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
      stroke-linecap: round;
      stroke-width: 3px;
    }
    .mix-solid {
      display: inline-block;
      width: 16px;
      border-top: 3px solid;
    }
    .mixing-draft.c0,
    .mix-solid.c0 {
      stroke: var(--sb-mixing-0);
      border-top-color: var(--sb-mixing-0);
    }
    .mixing-draft.c1,
    .mix-solid.c1 {
      stroke: var(--sb-mixing-1);
      border-top-color: var(--sb-mixing-1);
    }
    .mixing-draft.c2,
    .mix-solid.c2 {
      stroke: var(--sb-mixing-2);
      border-top-color: var(--sb-mixing-2);
    }
    .which {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin: 4px 0 12px;
    }
    .which button {
      min-height: 44px;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .mixing.c0,
    .mix-dash.c0 {
      stroke: var(--sb-mixing-0);
      border-top-color: var(--sb-mixing-0);
    }
    .mixing.c1,
    .mix-dash.c1 {
      stroke: var(--sb-mixing-1);
      border-top-color: var(--sb-mixing-1);
    }
    .mixing.c2,
    .mix-dash.c2 {
      stroke: var(--sb-mixing-2);
      border-top-color: var(--sb-mixing-2);
    }
    .mixing-now {
      position: absolute;
      width: 12px;
      height: 12px;
      margin: -6px 0 0 -6px;
      border-radius: 50%;
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .mixing-now.c0,
    .mix-dot.c0 {
      background: var(--sb-mixing-0);
    }
    .mixing-now.c1,
    .mix-dot.c1 {
      background: var(--sb-mixing-1);
    }
    .mixing-now.c2,
    .mix-dot.c2 {
      background: var(--sb-mixing-2);
    }
    .mix-dash {
      display: inline-block;
      width: 16px;
      border-top: 2.5px dashed;
    }
    .mixing-where {
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 2px;
      font-size: 13px;
    }
    .mixing-where li {
      display: flex;
      align-items: baseline;
      gap: 6px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .mixing-where .dot {
      flex: none;
    }
    .past {
      position: absolute;
      width: 7px;
      height: 7px;
      margin: -3.5px 0 0 -3.5px;
      border-radius: 50%;
      background: var(--sb-past);
      opacity: 0.7;
      pointer-events: none;
    }
    .now {
      position: absolute;
      width: 16px;
      height: 16px;
      margin: -8px 0 0 -8px;
      border-radius: 50%;
      background: var(--sb-now);
      box-shadow: 0 0 0 3px var(--card-background-color, #fff), 0 0 0 4px var(--sb-now);
      pointer-events: none;
    }
    /* I15.2: the boiler's own water now, with control not setting it: a diamond, apart from
       "where we are" on the curve. */
    .boiler {
      position: absolute;
      width: 11px;
      height: 11px;
      margin: -5.5px 0 0 -5.5px;
      transform: rotate(45deg);
      background: var(--sb-boiler);
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .handle {
      position: absolute;
      width: 28px;
      height: 28px;
      margin: -14px 0 0 -14px;
      border-radius: 50%;
      border: 0;
      padding: 0;
      background: var(--sb-curve);
      box-shadow: 0 0 0 4px var(--card-background-color, #fff), 0 0 0 5px var(--sb-curve), 0 4px 12px rgba(0, 0, 0, 0.25);
      cursor: grab;
      touch-action: none;
      z-index: 2;
    }
    .handle:focus-visible {
      outline: 3px solid var(--primary-text-color);
      outline-offset: 6px;
    }
    .limit-label {
      position: absolute;
      right: 2px;
      transform: translateY(-115%);
      font-size: 11px;
      color: var(--secondary-text-color);
      pointer-events: none;
    }
    /* W30, D2 (a): each label stands at the end of the chart where the curve is far from its
       line — "highest" at the right, the warm end where the curve is low, "lowest" at the left,
       the cold end where the curve is high — so neither sits on the curve's ends. */
    .limit-label.low {
      left: 2px;
      right: auto;
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 4px;
    }
    .xaxis span {
      position: absolute;
      transform: translateX(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
    }
    .xaxis span.first {
      transform: none;
    }
    .xaxis span.last {
      transform: translateX(-100%);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 14px;
      font-size: 12px;
      color: var(--secondary-text-color);
      margin: 8px 0 12px 32px;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
    }
    .now-dot {
      background: var(--sb-now);
    }
    .past-dot {
      background: var(--sb-past);
    }
    .diamond {
      display: inline-block;
      width: 7px;
      height: 7px;
      margin: 0 1px;
      transform: rotate(45deg);
      background: var(--sb-boiler);
    }
    .dash,
    .solid {
      display: inline-block;
      width: 16px;
      border-top: 2px solid var(--sb-curve);
    }
    .dash {
      border-top: 2px dashed var(--secondary-text-color);
    }
    dl {
      display: grid;
      /* W32: a long value (a circuit's own curve) breaks into lines before it takes its name's
         room; a short one keeps its line, as the name has all it leaves. */
      grid-template-columns: minmax(110px, 1fr) minmax(0, auto);
      gap: 6px 16px;
      margin: 0;
    }
    dt {
      min-width: 0;
      overflow-wrap: anywhere;
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    dd {
      margin: 0;
      font-weight: 600;
      font-size: 13px;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    dd.hint {
      grid-column: 1 / -1;
      font-weight: 400;
      text-align: left;
      color: var(--secondary-text-color);
    }
    .preview {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .preview p {
      margin: 0;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 2px;
      font-size: 13px;
    }
    .field input {
      width: 100%;
      accent-color: var(--primary-color);
    }
    .param {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .preview h4 {
      margin: 8px 0 0;
      font-size: 14px;
      font-weight: 600;
    }
    .problem {
      color: var(--error-color, #db4437);
      font-size: 13px;
    }
    button.outline,
    button.text {
      appearance: none;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
    }
    button.outline {
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
    }
    button.outline[aria-pressed="true"] {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }
    button.text {
      border: 0;
      align-self: flex-start;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .actions.end {
      justify-content: flex-end;
      margin-top: 16px;
    }
    button.primary {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 40px;
      padding: 0 16px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    button.primary:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .note {
      font-size: 13px;
      margin: 10px 0 0;
    }
    .settings {
      display: inline-block;
      margin-top: 12px;
      font-size: 13px;
      color: var(--primary-color);
    }
    dialog {
      border: 0;
      border-radius: var(--ha-dialog-border-radius, 16px);
      padding: 24px;
      box-sizing: border-box; /* within a phone's width, padding included */
      max-width: 440px;
      width: calc(100% - 32px);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font-size: 14px;
    }
    dialog::backdrop {
      background: rgba(0, 0, 0, 0.45);
    }
    dialog h2 {
      margin: 0 0 12px;
      font-size: 20px;
    }
    .preview dialog p {
      margin: 12px 0 0;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-curve") || customElements.define(Nu, zu);
function Bu(e) {
	if (e.boiler.dhw === "none") return !1;
	let t = e.signals, n = e.hot_water_controls ?? {};
	return !!(t.dhw_active || t.dhw_temperature || t.dhw_setpoint || t.dhw_enabled || n.dhw_setpoint_control);
}
function Vu(e) {
	let t = typeof e == "number" ? e : typeof e == "string" ? W(e) : null;
	return t != null && Number.isFinite(t) ? t : null;
}
var Hu = 1, Uu = /* @__PURE__ */ new Set(["water_heater", "climate"]);
function Wu(e) {
	return Uu.has(e.split(".", 1)[0]);
}
function Gu(e) {
	if (!e || e.state === "unavailable") return null;
	let t = e.entity_id.split(".", 1)[0], n = e.attributes, r = typeof n.unit_of_measurement == "string" ? n.unit_of_measurement : V(), i = null;
	if (t === "number" || t === "input_number") {
		let t = Vu(n.min), r = Vu(n.max);
		if (t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Vu(n.step) ?? 1,
			value: W(e.state)
		};
	} else if (Wu(e.entity_id)) {
		let e = Vu(n.supported_features) ?? 0, t = Vu(n.min_temp), r = Vu(n.max_temp);
		if (!(e & Hu) || t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Vu(n.target_temp_step) ?? .5,
			value: Vu(n.temperature)
		};
	}
	return i ? {
		entityId: e.entity_id,
		domain: t,
		unit: r,
		...i
	} : null;
}
function Ku(e, t) {
	let n = Math.min(e.max, Math.max(e.min, t));
	return e.domain === "water_heater" || e.domain === "climate" ? {
		domain: e.domain,
		service: "set_temperature",
		data: {
			entity_id: e.entityId,
			temperature: n
		}
	} : {
		domain: e.domain,
		service: "set_value",
		data: {
			entity_id: e.entityId,
			value: n
		}
	};
}
function qu(e, t) {
	let n = e.signals.dhw_setpoint, r = e.hot_water_controls?.dhw_setpoint_control;
	if (n) return {
		value: H(t[n]),
		confirmed: n !== r
	};
	if (!r) return {
		value: null,
		confirmed: !1
	};
	let i = t[r];
	return i ? {
		value: Wu(r) ? U(i.attributes.temperature) : H(i),
		confirmed: !1
	} : {
		value: null,
		confirmed: !1
	};
}
function Ju(e) {
	let t = W(e?.state);
	if (t == null) return null;
	let n = e?.attributes.unit_of_measurement ?? V();
	return n === "°F" || n === "F" ? t / 1.8 : t;
}
function Yu(e, t, n, r) {
	return n != null && Math.abs(n - e) <= .5 ? null : r - t > 12e4 ? "not_confirmed" : "waiting";
}
var Xu = /* @__PURE__ */ new Set([
	"on",
	"1",
	"true",
	"yes",
	"enabled",
	"enable"
]), Zu = /* @__PURE__ */ new Set([
	"off",
	"0",
	"false",
	"no",
	"disabled",
	"disable"
]);
function Qu(e) {
	if (!e) return null;
	let t = e.state.trim().toLowerCase();
	return Xu.has(t) ? !0 : !Zu.has(t) && null;
}
function $u(e) {
	return e?.state === "on" || e?.state !== "off" && null;
}
function ed(e, t, n) {
	let r = Qu(e), i = $u(t);
	if (r == null || i == null || r === i || !e || !t) return !1;
	let a = Math.max(Date.parse(e.last_changed), Date.parse(t.last_changed));
	return Number.isFinite(a) && n - a > 6e4;
}
function td(e, t) {
	let n = e.split(".", 1)[0];
	return n === "select" ? t.option == null ? null : {
		domain: n,
		service: "select_option",
		data: {
			entity_id: e,
			option: t.option
		}
	} : (n === "switch" || n === "input_boolean") && t.on != null ? {
		domain: n,
		service: t.on ? "turn_on" : "turn_off",
		data: { entity_id: e }
	} : null;
}
function nd(e, t) {
	let n = e.hot_water_controls?.dhw_setpoint_control;
	if (!n) return "no_entity";
	let r = t[n];
	return !r || r.state === "unavailable" ? "unavailable" : Gu(r) ? null : "no_range";
}
var rd = [
	"charge_started",
	"no_charge",
	"unknown",
	"cut_by_stop"
];
function id(e) {
	return typeof e == "object" && e && !Array.isArray(e) ? e : null;
}
function ad(e) {
	return typeof e == "number" && Number.isFinite(e) && e > 0 ? e : null;
}
function od(e) {
	return typeof e == "string" && e.trim() !== "" ? e : null;
}
function sd(e) {
	let t = id(e);
	if (!t) return null;
	let n = id(t.view) ?? t, r = n.limit_s, i = id(n.last), a = i ? ad(i.asked_at) : null, o = i?.outcome;
	return {
		available: n.available === !0,
		on: n.on === !0,
		asked_at: ad(n.asked_at),
		until: ad(n.until),
		limit_s: typeof r == "number" && Number.isFinite(r) && r > 0 ? r : 300,
		refusal: od(n.refusal),
		last: i && a != null ? {
			asked_at: a,
			ended_at: ad(i.ended_at),
			outcome: rd.includes(o) ? o : "unknown",
			charge_at: ad(i.charge_at)
		} : null
	};
}
function cd(e) {
	return od(id(e)?.refused);
}
function ld(e, t, n) {
	if (!e) return null;
	let r = Math.max(1, Math.round(e.limit_s / 60));
	if (e.on) return {
		key: "asked",
		asked: e.asked_at,
		charge: null,
		minutes: r
	};
	let i = e.last;
	if (!i || n - (i.ended_at ?? i.asked_at) > 86400) return null;
	if (i.outcome !== "charge_started") return {
		key: i.outcome,
		asked: i.asked_at,
		charge: null,
		minutes: r
	};
	let a = i.charge_at ?? i.ended_at;
	return {
		key: t != null && a != null && Math.abs(t - a) <= 180 ? "charging" : "charge_started",
		asked: i.asked_at,
		charge: a,
		minutes: r
	};
}
function ud(e, t) {
	return e != null && e.available && !e.on && !t && e.refusal == null;
}
function dd(e, t) {
	return e == null || t == null ? null : [e - Math.abs(t), e];
}
function fd(e) {
	return e.boiler.dhw === "storage" && e.boiler.dhw_priority !== !1;
}
function pd(e, t) {
	return Ze(e, t);
}
function md(e) {
	let t = Math.max(0, Math.round(e / 60));
	return {
		hours: Math.floor(t / 60),
		minutes: t % 60
	};
}
// src/hot-water-card.ts
var hd = "vtherm-smart-boiler-hot-water", gd = 3e5, _d = 5e3, vd = 6e4, yd = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			states: { attribute: !1 },
			installation: { attribute: !1 },
			replay: { attribute: !1 },
			charges: { state: !0 },
			asked: { state: !0 },
			draft: { state: !0 },
			error: { state: !0 },
			tick: { state: !0 },
			request: { state: !0 },
			asking: { state: !0 }
		};
	}
	constructor() {
		super(), this.activeSeen = "", this.requestSeen = "", this.retry = new B(this, () => this.hass?.connection), this.replay = !1, this.charges = null, this.asked = null, this.draft = "", this.error = "", this.tick = 0, this.request = null, this.asking = !1;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => {
			this.tick += 1, this.tick * _d % gd === 0 && this.askCharges(), (this.request?.on || this.tick * _d % vd === 0) && this.askRequest();
		}, _d);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.timer !== void 0 && window.clearInterval(this.timer), this.timer = void 0;
	}
	willUpdate() {
		let e = this.installation?.signals.dhw_active, t = e ? this.hass?.states[e] : void 0, n = t ? `${t.state}@${t.last_changed}` : "none";
		this.hass && this.installation && n !== this.activeSeen && (this.activeSeen = n, this.askCharges());
		let r = this.requestSignature();
		this.hass && this.installation && r !== this.requestSeen && (this.requestSeen = r, this.askRequest()), this.asked && this.installation && this.hass && this.wait() == null && (this.asked = null);
	}
	wait() {
		if (!this.asked || !this.installation || !this.hass) return null;
		let e = qu(this.installation, this.hass.states).value, t = Dn(this.asked.value, this.asked.unit);
		return t == null ? null : Yu(t, this.asked.at, e, Date.now());
	}
	async askCharges() {
		let e = this.hass;
		if (e && this.installation?.signals.dhw_active) try {
			this.charges = await e.callWS({
				type: `${Y}/hot_water`,
				since: pd(Date.now(), I(e)) / 1e3
			}), this.retry.done("charges");
		} catch (e) {
			if (this.retry.dropped(e, "charges", () => this.askCharges())) return;
			this.charges = null;
		}
	}
	requestSignature() {
		let e = this.installation;
		return !e || !this.hass ? "" : [
			e.entities.hot_water_request,
			e.signals.dhw_active,
			e.signals.dhw_enabled
		].map((e) => {
			let t = e ? this.hass?.states[e] : void 0;
			return t ? `${t.state}@${t.last_changed}` : "-";
		}).join("|");
	}
	async askRequest() {
		let e = this.hass;
		if (e && this.installation) try {
			this.request = sd(await e.callWS({ type: `${Y}/hot_water_request` })), this.retry.done("hot_water_request");
		} catch (e) {
			if (this.retry.dropped(e, "hot_water_request", () => this.askRequest())) return;
			this.request = null;
		}
	}
	async askHotWater() {
		let e = this.hass;
		if (e && !this.asking) {
			this.asking = !0, this.error = "";
			try {
				let t = await e.callWS({ type: `${Y}/hot_water_request/start` }), n = sd(t);
				n && (this.request = n);
				let r = cd(t);
				r && (this.error = this.refusalText(r));
			} catch (e) {
				this.error = this.t("failed", { message: R(e, this.hass?.language) });
			} finally {
				this.asking = !1;
			}
		}
	}
	refusalText(e) {
		let t = `request_refusal.${e}`, n = this.t(t);
		return n === `hot_water.${t}` ? this.t("request_refusal.other", { code: e }) : n;
	}
	t(e, t) {
		return P(this.hass?.language, `hot_water.${e}`, t);
	}
	get language() {
		return F(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	duration(e) {
		let { hours: t, minutes: n } = md(e);
		return t ? this.t("hours", {
			hours: String(t),
			minutes: String(n).padStart(2, "0")
		}) : this.t("minutes", { minutes: String(n) });
	}
	time(e) {
		return q(e * 1e3, this.language, I(this.hass));
	}
	moment(e) {
		if (e == null) return "—";
		let t = I(this.hass), n = e * 1e3;
		return Ke(n, t) === Ke(Date.now(), t) ? this.time(e) : `${Dr(n, this.language, t)} ${this.time(e)}`;
	}
	name(e) {
		let t = (this.hass?.states[e])?.attributes.friendly_name;
		return typeof t == "string" && t ? t : e;
	}
	async call(e) {
		if (!e || !this.hass) return !1;
		this.error = "";
		try {
			return await this.hass.callService(e.domain, e.service, e.data), !0;
		} catch (e) {
			return this.error = this.t("failed", { message: R(e, this.hass?.language) }), !1;
		}
	}
	render() {
		let e = this.installation, t = this.states ?? this.hass?.states;
		if (!e || !t || !this.hass || !Bu(e)) return M;
		let n = this.language, r = e.signals, i = e.hot_water_controls ?? {}, a = e.boiler.dhw === "storage", o = $u(r.dhw_active ? t[r.dhw_active] : void 0), s = r.dhw_temperature ? H(t[r.dhw_temperature]) : null, c = qu(e, t), l = this.replay ? null : this.wait(), u = r.dhw_hysteresis ? Ju(t[r.dhw_hysteresis]) : null, d = dd(c.value, u), f = $u(r.dhw_enabled ? t[r.dhw_enabled] : void 0), p = i.dhw_enable_control ? this.hass.states[i.dhw_enable_control] : void 0, m = !this.replay && ed(p, r.dhw_enabled ? this.hass.states[r.dhw_enabled] : void 0, Date.now());
		return A`<section class="card" aria-label=${this.t("title")}>
      <div class="head">
        <h3>${this.t("title")}</h3>
        ${o == null ? M : A`<span class="chip ${o ? "on" : ""}" role="status">${this.t(o ? "heating" : "idle")}</span>`}
      </div>
      <div class="facts">
        ${this.fact(this.t("now"), K(s, n), this.t(a ? "now_tank" : "now_combi"))}
        ${r.dhw_setpoint || i.dhw_setpoint_control ? this.fact(this.t("setpoint"), K(c.value, n), l ? this.t(l) : this.t(c.confirmed ? "confirmed" : "from_entity"), l === "not_confirmed") : M}
        ${this.bandFact(d, a, r.dhw_hysteresis)}
        ${r.dhw_active ? this.lastFact(a) : M}
        ${r.dhw_active ? this.todayFact(e, a) : M}
      </div>
      ${f === !1 ? A`<p class="warning" role="alert">${this.t("disabled")}</p>` : M}
      ${m && p ? A`<p class="warning" role="alert">
            ${this.t("not_taken", { state: this.hass.formatEntityState?.(p) ?? p.state })}
          </p>` : M}
      ${this.actions(e, i)}
      ${this.replay ? M : this.requestLine()}
      ${this.error ? A`<p class="warning" role="alert">${this.error}</p>` : M}
    </section>`;
	}
	fact(e, t, n, r = !1) {
		return A`<div class="fact">
      <div class="label">${e}</div>
      <div class="value">${t}</div>
      <div class="detail ${r ? "alert" : ""}">${n}</div>
    </div>`;
	}
	bandFact(e, t, n) {
		let r = this.language;
		if (n) return this.fact(this.t("band"), e ? this.t("band_value", {
			low: K(e[0], r),
			high: K(e[1], r)
		}) : "—", e ? this.t("band_detail", { low: K(e[0], r) }) : "");
		if (!t || !this.installation?.signals.dhw_active || !this.installation.signals.dhw_temperature) return M;
		let i = this.charges?.start_difference;
		return this.fact(this.t("seen"), i ? this.t("seen_value", { value: jn(Math.round(i.kelvin * 2) / 2, r, 1) }) : "—", i ? this.t("seen_detail", { count: String(i.charges) }) : this.t("seen_none", { count: String(this.charges?.min_charges ?? 3) }));
	}
	lastFact(e) {
		let t = this.language, n = this.charges?.ongoing ?? null, r = this.charges?.last ?? null;
		if (n) {
			let r = this.t(e ? "ongoing_tank" : "ongoing_combi", {
				time: this.time(n.start),
				from: K(n.temperature_start, t)
			}), i = this.t(e ? "ongoing_tank_label" : "ongoing_combi_label");
			return this.fact(i, this.duration(Date.now() / 1e3 - n.start), r);
		}
		let i = this.t(e ? "last_tank" : "last_combi");
		if (!r || r.end == null) return this.fact(i, "—", "");
		let a = r.temperature_start == null && r.temperature_end == null ? "" : this.t("temperatures", {
			from: K(r.temperature_start, t),
			to: K(r.temperature_end, t)
		}), o = r.start_seen && r.end_seen ? this.duration(r.seconds) : "";
		return this.fact(i, this.time(r.start), [o, a].filter(Boolean).join(" · "));
	}
	todayFact(e, t) {
		let n = this.charges;
		if (!n) return this.fact(this.t("today"), "—", "");
		if (!n.count) return this.fact(this.t("today"), this.t("none"), "");
		let r = this.t(t ? "today_tank" : "today_combi", { count: String(n.count) });
		return this.fact(this.t("today"), this.duration(n.seconds), fd(e) ? `${r} — ${this.t("today_rooms")}` : r);
	}
	actions(e, t) {
		if (this.replay) return M;
		let n = this.hass, r = t.dhw_setpoint_control, i = r ? Gu(n.states[r]) : null, a = t.dhw_enable_control, o = this.request?.available === !0 ? this.request : null, s = i ? null : nd(e, n.states), c = s ? A`<p class="muted small why">
          ${this.t(`setpoint_why.${s}`, { name: r ? this.name(r) : "" })}
        </p>` : M;
		return !i && !a && !o ? c : this.isAdmin ? A`<div class="actions">
        ${i ? this.setpointForm(i) : M} ${a ? this.enableControl(a) : M}
        ${o ? this.requestButton(o) : M}
      </div>
      ${c}` : A`${c}<p class="muted small">${this.t("admin_only")}</p>`;
	}
	requestButton(e) {
		let t = String(Math.max(1, Math.round(e.limit_s / 60))), n = !e.on && e.refusal ? this.refusalText(e.refusal) : "";
		return A`<div class="action">
      <button class="filled" ?disabled=${!ud(e, this.asking)} @click=${() => this.askHotWater()}>
        ${this.t("heat_now")}
      </button>
      <span class="muted small">${n || this.t("request_hint", { minutes: t })}</span>
    </div>`;
	}
	requestLine() {
		let e = this.charges?.ongoing, t = ld(this.request, e ? e.start : null, Date.now() / 1e3);
		if (!t) return M;
		let n = this.t(`request_state.${t.key}`, {
			asked: this.moment(t.asked),
			charge: this.moment(t.charge),
			minutes: String(t.minutes)
		});
		return A`<p class="${t.key === "no_charge" || t.key === "cut_by_stop" ? "warning" : "muted small"}" role="status">${n}</p>`;
	}
	setpointForm(e) {
		let t = this.language, n = (n) => `${G(n, t, +(e.step < 1))} ${e.unit}`;
		return A`<form class="action" @submit=${async (t) => {
			t.preventDefault();
			let n = Number(this.draft.replace(",", "."));
			if (!Number.isFinite(n)) return;
			let r = Ku(e, n), i = Number(r.data.value ?? r.data.temperature);
			await this.call(r) && (this.asked = {
				value: i,
				at: Date.now(),
				unit: e.unit
			}, this.draft = "");
		}}>
      <label>
        <span class="label">${this.t("change")}</span>
        <span class="field">
          <input
            type="number"
            inputmode="decimal"
            min=${e.min}
            max=${e.max}
            step=${e.step}
            .value=${this.draft}
            placeholder=${e.value == null ? "" : String(e.value)}
            @input=${(e) => this.draft = e.target.value}
          />
          <span class="unit">${e.unit}</span>
          <button class="filled" type="submit" ?disabled=${this.draft === ""}>
            ${this.t("set")}
          </button>
        </span>
      </label>
      <span class="muted small">
        ${this.t("change_hint", {
			name: this.name(e.entityId),
			min: n(e.min),
			max: n(e.max)
		})}
      </span>
    </form>`;
	}
	enableControl(e) {
		let t = this.hass.states[e], n = e.split(".", 1)[0], r = A`<span class="label">${this.t("enable")}</span>`;
		if (n === "select") {
			let n = Array.isArray(t?.attributes.options) ? t.attributes.options.map(String) : [];
			return A`<label class="action">
        ${r}
        <select
          .value=${t?.state ?? ""}
          ?disabled=${!n.length}
          @change=${(t) => this.call(td(e, { option: t.target.value }))}
        >
          ${n.map((e) => A`<option value=${e} ?selected=${e === t?.state}>${e}</option>`)}
        </select>
      </label>`;
		}
		let i = t?.state === "on", a = t?.state === "off";
		return A`<div class="action">
      ${r}
      <span class="pills" role="group" aria-label=${this.t("enable")}>
        <button class="pill ${i ? "on" : ""}" aria-pressed=${i ? "true" : "false"} @click=${() => this.call(td(e, { on: !0 }))}>
          ${this.t("on")}
        </button>
        <button class="pill ${a ? "on" : ""}" aria-pressed=${a ? "true" : "false"} @click=${() => this.call(td(e, { on: !1 }))}>
          ${this.t("off")}
        </button>
      </span>
    </div>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px 12px;
      flex-wrap: wrap;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color);
    }
    .chip.on {
      background: color-mix(in srgb, var(--sb-dhw, #c2449f) 18%, transparent);
      color: var(--primary-text-color);
    }
    .facts {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 12px 16px;
    }
    .fact {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .value {
      font-size: 20px;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
    }
    .detail,
    .small {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .detail.alert,
    .warning {
      color: var(--error-color, #db4437);
    }
    .warning {
      margin: 0;
      font-weight: 500;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    p.small {
      margin: 0;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 24px;
      padding-top: 12px;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .action {
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-width: 0;
      margin: 0;
    }
    label {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .field {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    input,
    select {
      font: inherit;
      min-height: 36px;
      padding: 0 10px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      box-sizing: border-box;
    }
    input {
      width: 90px;
    }
    .unit {
      color: var(--secondary-text-color);
    }
    button {
      appearance: none;
      border: 0;
      font: inherit;
      font-weight: 600;
      min-height: 36px;
      padding: 0 14px;
      border-radius: 10px;
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    button:focus-visible,
    input:focus-visible,
    select:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .filled {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
      align-self: flex-start;
    }
    .pills {
      display: flex;
      gap: 6px;
    }
    .pill {
      border-radius: 999px;
      font-size: 13px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-hot-water") || customElements.define(hd, yd);
// src/modulation.ts
var bd = [
	0,
	20,
	40,
	60,
	80,
	100
];
function xd(e, t) {
	let n = e.signals.modulation;
	if (!An(n)) return { kind: "not_mapped" };
	let r = e.signals.flame;
	if (r && t[r]?.state === "off") return { kind: "off" };
	let i = W(t[n]?.state);
	return i == null ? { kind: "unknown" } : {
		kind: "value",
		value: i
	};
}
function Sd(e, t, n, r) {
	let i = _r(t[e.signals.modulation ?? ""]), a = t[e.signals.flame ?? ""], o = !!a?.length, s = o ? Cd(i, a.map((e) => [e.t, e.state])) : i;
	return {
		series: s,
		byFlame: o,
		off: o ? Cr(a, n, r, (e) => e === "off") : [],
		highest: Td(s, n, r),
		mean: o ? Ed(s, n, r) : null
	};
}
function Cd(e, t) {
	let n = [.../* @__PURE__ */ new Set([...e.map(([e]) => e), ...t.map(([e]) => e)])].sort((e, t) => e - t), r = [], i = -1, a = -1;
	for (let o of n) {
		for (; i + 1 < e.length && e[i + 1][0] <= o;) i++;
		for (; a + 1 < t.length && t[a + 1][0] <= o;) a++;
		let n = a >= 0 && t[a][1] === "on";
		r.push([o, n && i >= 0 ? e[i][1] : null]);
	}
	return r;
}
function wd(e, t, n) {
	let r = [];
	for (let i = 0; i < e.length; i++) {
		let [a, o] = e[i], s = Math.min(n, i + 1 < e.length ? e[i + 1][0] : n), c = Math.max(t, a);
		o != null && s > c && r.push({
			start: c,
			end: s,
			value: o
		});
	}
	return r;
}
function Td(e, t, n) {
	let r = null;
	for (let i of wd(e, t, n)) (!r || i.value > r.value) && (r = {
		t: i.start,
		value: i.value
	});
	return r;
}
function Ed(e, t, n) {
	let r = 0, i = 0;
	for (let a of wd(e, t, n)) r += a.value * (a.end - a.start), i += a.end - a.start;
	return i > 0 ? r / i : null;
}
function Dd(e, t) {
	let n = null;
	for (let [r, i] of e.series) {
		if (r > t) break;
		n = i;
	}
	return {
		value: n,
		off: e.off.some(([e, n]) => e <= t && t < n)
	};
}
function Od(e, t, n, r, i, a) {
	return [(Math.min(r, Math.max(n, e)) - n) / (r - n) * i, (100 - Math.min(100, Math.max(0, t))) / 100 * a];
}
function kd(e, t, n, r, i) {
	let a = "", o = "", s = [], c = () => {
		if (s.length) {
			let e = s.map(([e, t]) => `${e.toFixed(1)} ${t.toFixed(1)}`);
			a += `M${e.join("L")}`, o += `M${s[0][0].toFixed(1)} ${i}L${e.join("L")}L${s[s.length - 1][0].toFixed(1)} ${i}Z`;
		}
		s = [];
	}, l = null;
	for (let a of wd(e, t, n)) {
		l !== a.start && c();
		let [e, o] = Od(a.start, a.value, t, n, r, i), [u] = Od(a.end, a.value, t, n, r, i);
		s.push([e, o], [u, o]), l = a.end;
	}
	return c(), {
		line: a,
		area: o
	};
}
function Ad(e, t, n) {
	return (Math.min(n, Math.max(t, e)) - t) / (n - t) * 100;
}
// src/modulation-card.ts
var jd = "vtherm-smart-boiler-modulation", Md = 1e3, Nd = 140, Pd = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			history: { attribute: !1 },
			from: { type: Number },
			to: { type: Number },
			at: { attribute: !1 },
			status: { attribute: !1 },
			heading: { attribute: !1 },
			live: { attribute: !1 }
		};
	}
	constructor() {
		super(), this.history = null, this.from = 0, this.to = 0, this.at = null, this.status = "loading", this.heading = "", this.live = !0;
	}
	get range() {
		return this.heading || this.t("range.heading.last_24h");
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	percent(e) {
		return e == null ? "—" : `${G(e, this.language, 0)} %`;
	}
	render() {
		let e = this.hass, t = this.installation;
		if (!e || !t) return M;
		let n = xd(t, e.states);
		if (n.kind === "not_mapped") return A`<section class="card">
        <h3>${this.t("modulation.title")}</h3>
        <p class="muted">${this.t("modulation.not_mapped")}</p>
      </section>`;
		let r = this.status === "ready" && this.to > this.from ? Sd(t, this.history ?? {}, this.from, this.to) : null, i = !this.live, a = i ? A`<span class="label">${this.t("modulation.mean")}</span>
          <span class="big">${this.percent(r?.mean ?? null)}</span>` : n.kind === "off" ? A`<span class="big off">${this.t("modulation.off")}</span>` : A`<span class="big">${this.percent(n.kind === "value" ? n.value : null)}</span>`;
		return A`<section class="card">
      <h3>${this.t("modulation.title")}</h3>
      <div class="muted small">
        ${this.t(r && !r.byFlame ? "modulation.hint_no_flame" : "modulation.hint", { range: this.range })}
      </div>
      <div class="figures">
        <div class="now ${i ? "past" : ""}">${a}</div>
        <dl>
          <div>
            <dt>${this.t("modulation.highest")}</dt>
            <dd>${this.percent(r?.highest?.value ?? null)}</dd>
          </div>
          ${i ? M : A`<div>
                <dt>${this.t("modulation.mean")}</dt>
                <dd>${this.percent(r?.mean ?? null)}</dd>
              </div>`}
        </dl>
      </div>
      ${this.status === "loading" ? A`<p class="muted">${this.t("modulation.loading")}</p>` : this.status === "reconnecting" ? A`<p class="muted">${this.t("panel.reconnecting")}</p>` : this.status === "ready" ? r && this.history?.[t.signals.modulation]?.length ? this.chart(r) : A`<p class="muted">${this.t("modulation.no_history")}</p>` : A`<p class="error" role="alert">${this.t("modulation.error", { message: this.status })}</p>`}
    </section>`;
	}
	chart(e) {
		let { from: t, to: n } = this, r = this.language, i = I(this.hass), { line: a, area: o } = kd(e.series, t, n, Md, Nd), s = bd.map((e) => `M0 ${((100 - e) / 100 * Nd).toFixed(1)}H${Md}`).join(""), c = (e) => `${Ad(e, t, n).toFixed(3)}%`, l = (e) => `${(100 - Math.min(100, Math.max(0, e))).toFixed(2)}%`, u = (e) => {
			let r = Ad(e, t, n);
			return r < 8 ? "start" : r > 92 ? "end" : "";
		}, d = e.highest, f = this.at == null ? null : Dd(e, this.at);
		return A`
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${bd.map((e) => A`<span style="top: ${100 - e}%">${e} %</span>`)}
        </div>
        <div class="plot-wrap">
          <div
            class="plot"
            role="img"
            aria-label=${this.t("modulation.aria", {
			range: this.range,
			highest: this.percent(d?.value ?? null),
			mean: this.percent(e.mean)
		})}
          >
            <svg viewBox="0 0 ${Md} ${Nd}" preserveAspectRatio="none" aria-hidden="true">
              ${j`
                <path class="grid" d=${s}></path>
                <path class="area" d=${o}></path>
                <path class="line" d=${a}></path>
              `}
            </svg>
            ${d ? A`<span class="dot" style="left: ${c(d.t)}; top: ${l(d.value)}"></span>
                  <span
                    class="mark ${d.value > 80 ? Ad(d.t, t, n) > 85 ? "left" : "right" : u(d.t)}"
                    style="left: ${c(d.t)}; top: ${l(d.value)}"
                    >${this.percent(d.value)}</span
                  >` : M}
            ${this.at != null && f ? A`<span class="cursor" style="left: ${c(this.at)}"></span>
                  ${f.value == null ? M : A`<span class="dot now" style="left: ${c(this.at)}; top: ${l(f.value)}"></span>`}
                  <span class="moment ${u(this.at)}" style="left: ${c(this.at)}"
                    >${Nr(this.at, {
			from: t,
			to: n,
			live: this.live
		}, r, i)} ·
                    ${f.value == null ? f.off ? this.t("modulation.off") : "—" : this.percent(f.value)}</span
                  >` : M}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${kr(t, n, this.offsetWidth < 560, r, i).map((e) => A`<span style=${Ar(Ad(e.t, t, n))}>${e.label}</span>`)}
          </div>
        </div>
      </div>
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      --sb-modulation: var(--state-climate-heat-color, #ff8100);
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
    /* VD3, W38: inside a widget of the VTherm Dashboard, which draws the card itself — no box of
       its own (the attribute "plain"), as the timeline's and the schematic's. */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .figures {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 8px 24px;
      margin: 10px 0 0;
    }
    /* A range in the past: its mean, named above the big number. */
    .now.past {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .label {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .big {
      font-size: 34px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .big.off {
      font-size: 22px;
      color: var(--secondary-text-color);
    }
    dl {
      display: flex;
      gap: 20px;
      margin: 0;
    }
    dt {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    dd {
      margin: 2px 0 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .chart {
      display: flex;
      gap: 8px;
      padding-top: 18px; /* room for the moment's chip above the chart */
    }
    .yaxis {
      position: relative;
      width: 38px;
      flex: none;
      height: 140px;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .plot-wrap {
      flex: 1;
      min-width: 0;
    }
    .plot {
      position: relative;
      height: 140px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .grid,
    .line {
      fill: none;
      vector-effect: non-scaling-stroke;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
      stroke-dasharray: 4 4;
    }
    .line {
      stroke: var(--sb-modulation);
      stroke-width: 2px;
      stroke-linejoin: round;
    }
    .area {
      fill: color-mix(in srgb, var(--sb-modulation) 16%, transparent);
      stroke: none;
    }
    .dot {
      position: absolute;
      width: 9px;
      height: 9px;
      border-radius: 50%;
      transform: translate(-50%, -50%);
      background: var(--sb-modulation);
      box-shadow: 0 0 0 2px var(--card-background-color, #fff);
      pointer-events: none;
    }
    .dot.now {
      background: var(--primary-text-color);
    }
    .mark,
    .moment {
      position: absolute;
      font-size: 11px;
      font-weight: 600;
      white-space: nowrap;
      pointer-events: none;
      font-variant-numeric: tabular-nums;
    }
    /* The highest value just above its point — nothing of the line is higher —, or beside it near
       the top, always inside the chart. */
    .mark {
      transform: translate(-50%, calc(-100% - 6px));
      color: var(--primary-text-color);
      background: var(--card-background-color, #fff);
      padding: 0 3px;
      border-radius: 4px;
    }
    .mark.start {
      transform: translate(-4px, calc(-100% - 6px));
    }
    .mark.end {
      transform: translate(calc(-100% + 4px), calc(-100% - 6px));
    }
    .mark.right {
      transform: translate(7px, -50%);
    }
    .mark.left {
      transform: translate(calc(-100% - 7px), -50%);
    }
    /* The moment the 24 h card picks: its line, and its time and value in a chip at the top. */
    .cursor {
      position: absolute;
      top: -4px;
      bottom: -4px;
      width: 2px;
      margin-left: -1px;
      background: var(--primary-text-color);
      border-radius: 1px;
      pointer-events: none;
    }
    .moment {
      top: -2px;
      transform: translate(-50%, -100%);
      padding: 1px 6px;
      border-radius: 6px;
      background: var(--primary-text-color);
      color: var(--card-background-color, #fff);
    }
    .moment.start {
      transform: translate(0, -100%);
    }
    .moment.end {
      transform: translate(-100%, -100%);
    }
    .xaxis {
      position: relative;
      height: 16px;
      margin-top: 4px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-modulation") || customElements.define(jd, Pd);
// src/schematic-card.ts
var Fd = "vtherm-smart-boiler-schematic";
function Id(e, t = 1) {
	return {
		width: e.width * t,
		height: e.height * t
	};
}
var Ld = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";
function Rd(e, t, n) {
	return `${((e - t) / n * 100).toFixed(2)}%`;
}
var zd = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			scale: { type: Number },
			bare: {
				type: Boolean,
				reflect: !0
			},
			past: { type: Boolean }
		};
	}
	constructor() {
		super(), this.scale = 1, this.bare = !1, this.past = !1;
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	inputs() {
		let e = this.hass;
		return !e || !this.installation ? null : {
			installation: this.installation,
			states: e.states,
			language: F(e),
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state,
			past: this.past === !0
		};
	}
	render() {
		let e = this.inputs();
		if (!e) return M;
		let t = Mu(e), { paths: n } = t, r = hu(t.now), i = r.note !== null, a = t.circuits.filter((e) => e.active).map((e) => e.name), o = t.labels[1]?.text ?? "", { box: s } = t, c = `${s.x} ${s.y} ${s.width} ${s.height}`, l = Id(s, this.scale);
		return A`
      <section class="card">
        ${this.bare ? M : A`<h3>${this.t("schematic.title")}</h3>`}
        <div
          class="drawing"
          style=${`--sb-vbw: ${s.width}; --sb-vbh: ${s.height}; max-width: ${l.width}px`}
          role="img"
          aria-label=${[
			this.t("schematic.aria", {
				status: o,
				circuits: a.length ? a.join(", ") : this.t("schematic.nobody")
			}),
			...t.circuits.flatMap((e) => e.waterNow ? [`${e.name}: ${e.waterNow.text}.`] : []),
			...t.circuits.flatMap((e) => e.state === "held_open" ? [`${e.name}: ${this.t(fu(e.state))}.`] : [])
		].join(" ")}
        >
          <svg viewBox=${c} aria-hidden="true">
            <defs>
              <linearGradient id="sb-body" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#fbfbfa"></stop>
                <stop offset="1" stop-color="#b9b8b2"></stop>
              </linearGradient>
              <linearGradient id="sb-hot" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#e34948"></stop>
                <stop offset="1" stop-color="#2a78d6"></stop>
              </linearGradient>
              <linearGradient id="sb-still" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#c9c8c2"></stop>
                <stop offset="1" stop-color="#8f8e88"></stop>
              </linearGradient>
            </defs>
            ${j`
              <path class="body" d=${n.body}></path>
              <path class="pipe gray" d=${n.gray}></path>
              <path class="pipe blue" d=${n.blue}></path>
              <path class="pipe red" d=${n.red}></path>
              <path class="pipe mix" d=${n.mix}></path>
              <path class="tap hot" d=${n.tapHot}></path>
              <path class="tap cold" d=${n.tapCold}></path>
              <path class="coil off" d=${n.coilOff}></path>
              <path class="coil on" d=${n.coilOn}></path>
              <path class="floor off" d=${n.floorOff}></path>
              <path class="floor on" d=${n.floorOn}></path>
              <path class="rad off" d=${n.radOff}></path>
              <path class="rad on" d=${n.radOn}></path>
              <path class="floor off" d=${n.branchFloorOff}></path>
              <path class="floor on" d=${n.branchFloorOn}></path>
              <path class="rad off" d=${n.branchRadOff}></path>
              <path class="rad on" d=${n.branchRadOn}></path>
              <path class="flow" d=${n.flow}></path>
              <path class="arrow red" d=${n.arrRed}></path>
              <path class="arrow blue" d=${n.arrBlue}></path>
              <path class="valve off" d=${n.valveOff}></path>
              <path class="valve on" d=${n.valveOn}></path>
              ${n.valveWarn ? j`<path class="valve warn" d=${n.valveWarn}></path>` : M}
              <path class="pump" d=${n.pumps}></path>
              <path class="pump-mark off" d=${n.pumpOff}></path>
              <path class="pump-mark on" d=${n.pumpOn}></path>
            `}
          </svg>
          <svg
            class="flame ${t.flame ? "lit" : ""}"
            viewBox="0 0 24 24"
            aria-hidden="true"
            style="left: ${Rd(135, s.x, s.width)}; top: ${Rd(185, s.y, s.height)}; width: ${Rd(40, 0, s.width)}"
          >
            <path d=${Ld}></path>
          </svg>
          ${t.labels.map((e) => {
			let t = e.room == null ? "" : `; max-width: ${Rd(e.room, 0, s.width)}`, n = `left: ${Rd(e.x, s.x, s.width)}; top: ${Rd(e.y, s.y, s.height)}${t}`;
			if (e.detail != null) {
				let t = e.detail.replace(/ (?=°)/g, "\xA0"), { waterNow: r, heldOpen: i } = e, a = [...i ? [i] : [], ...r ? [r.text] : []];
				return A`<span
                class="text named${e.minor ? " minor" : ""}${e.small ? " small" : ""}${a.length ? " marked" : ""}"
                style=${n}
                title=${[
					e.text,
					e.full ?? e.detail,
					...a
				].join("\n")}
                ><span class="name">${e.text}</span><span class="fed">${t}</span>${i ? A`<span class="water-now" data-held-open>${i}</span>` : r ? A`<span class="water-now" data-water-now=${r.basis}>${r.brief}</span>` : M}</span
              >`;
			}
			return e.caption ? A`<span class="captioned" style=${n}
                  ><span class="text">${e.caption}</span><span class="${e.kind}">${e.text}</span></span
                >` : A`<span
                  class="${e.kind}${e.minor ? " minor" : ""}${e.end ? " end" : ""}${e.start ? " start" : ""}${e.above ? " above" : ""}${e.small ? " small" : ""}${e.wrap ? " wrap" : ""}${e.pipe ? ` pipe ${e.pipe}` : ""}"
                  style=${n}
                  >${e.text}</span
                >`;
		})}
        </div>
        ${t.circuits.length && !this.bare ? A`<ul class="circuits">
              ${t.circuits.map((e) => A`<li
                  class="${e.active ? "on" : ""}${e.mixing ? " mixing" : ""}${e.waterNow ? " marked" : ""}"
                >
                  <span class="strong">${e.name}</span>
                  <span class=${e.active ? "takes" : "muted"}>${this.t(fu(e.state))}</span>
                  ${e.mixing || e.water ? A`<span class="detail muted"
                        >${[...e.mixing ? [e.mixing.fed, ...e.mixing.parts] : [], ...e.water ? [e.water] : []].join(" · ")}</span
                      >` : M}
                  ${e.waterNow ? A`<span class="detail water-now" data-water-now=${e.waterNow.basis}
                        >${e.waterNow.text}</span
                      >` : M}
                </li>`)}
            </ul>` : M}
        ${t.warnings.length && !this.bare ? A`<ul class="warnings" role="status">
              ${t.warnings.map((e) => A`<li data-circuit=${e.id}>
                  <span class="mark" aria-hidden="true">!</span
                  ><span>${this.t("schematic.mixing_warning", {
			name: e.name,
			text: e.text
		})}</span>
                </li>`)}
            </ul>` : M}
        <div class=${i ? "legend noted" : "legend"}>
          <span><i class="hot"></i>${this.t("schematic.legend_hot")}</span>
          <span><i class="mixed"></i>${this.t("schematic.legend_mixed")}</span>
          <span><i class="cold"></i>${this.t("schematic.legend_return")}</span>
          <span><i class="still"></i>${this.t(r.still)}</span>
          ${r.moving === null ? M : A`<span>${this.t(r.moving)}</span>`}
          ${r.note === null ? M : A`<span class="note">${this.t(r.note)}</span>`}
        </div>
      </section>
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      container: sb-card / inline-size;
      --sb-hot: #e34948;
      --sb-cold: #2a78d6;
      --sb-mix: #eb6834;
      --sb-still: #a9a8a2;
      --sb-line: #6b6964;
      --sb-pump: #1f9d3a;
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
    /* VD3: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"). */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    h3 {
      margin: 0 0 6px;
      font-size: 16px;
      font-weight: 600;
    }
    /* Its box's proportions, at most its size (the inline max-width), centred. Its words are
       sized in its own units (--sb-u, a unit of the box in px), as at 1000 px for a box 1000 wide,
       so they keep their place on the drawing at any size. */
    .drawing {
      position: relative;
      width: 100%;
      margin: 0 auto;
      aspect-ratio: var(--sb-vbw, 1000) / var(--sb-vbh, 500);
      container: sb-drawing / inline-size;
      --sb-u: calc(100cqw / var(--sb-vbw, 1000));
    }
    .drawing > svg:first-child {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .body {
      fill: url(#sb-body);
      stroke: var(--sb-line);
      stroke-width: 1.5;
    }
    .pipe {
      fill: none;
      stroke-width: 7;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    .pipe.red {
      stroke: var(--sb-hot);
    }
    .pipe.blue {
      stroke: var(--sb-cold);
    }
    .pipe.mix {
      stroke: var(--sb-mix);
    }
    .pipe.gray {
      stroke: var(--sb-still);
    }
    /* The house's own hot and cold water at the tank: thinner than the heating's pipes, and still. */
    .tap {
      fill: none;
      stroke-width: 4;
      stroke-linecap: round;
    }
    .tap.hot {
      stroke: var(--sb-hot);
    }
    .tap.cold {
      stroke: var(--sb-cold);
    }
    .flow {
      fill: none;
      stroke: rgba(255, 255, 255, 0.9);
      stroke-width: 2.5;
      stroke-linecap: round;
      stroke-linejoin: round;
      stroke-dasharray: 3 13;
      animation: flow 0.8s linear infinite;
    }
    @keyframes flow {
      to {
        stroke-dashoffset: -32;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .flow {
        animation: none;
      }
    }
    .coil,
    .floor {
      fill: none;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .coil {
      stroke-width: 4;
    }
    .floor {
      stroke-width: 6;
    }
    /* Water cooling along its way, as in a floor's loop: red where it comes in, blue where it leaves. */
    .coil.on,
    .floor.on {
      stroke: url(#sb-hot);
    }
    .coil.off,
    .floor.off {
      stroke: var(--sb-still);
    }
    .rad {
      stroke: var(--sb-line);
      stroke-width: 1;
    }
    .rad.on {
      fill: url(#sb-hot);
    }
    .rad.off {
      fill: url(#sb-still);
    }
    .arrow.red {
      fill: var(--sb-hot);
    }
    .arrow.blue {
      fill: var(--sb-cold);
    }
    .valve {
      stroke: var(--sb-line);
      stroke-width: 1;
    }
    .valve.on {
      fill: var(--sb-pump);
    }
    .valve.off {
      fill: #d6d5cf;
    }
    /* I28.5: a mixing valve closed for safety, or one that does not close. */
    .valve.warn {
      fill: var(--sb-hot);
    }
    .pump {
      fill: #f4f4f2;
      stroke: var(--sb-line);
      stroke-width: 1.5;
    }
    .pump-mark.on {
      fill: var(--sb-pump);
    }
    .pump-mark.off {
      fill: var(--sb-still);
    }
    .flame {
      position: absolute;
      height: auto;
      aspect-ratio: 1;
      transform: translate(-50%, -50%);
      fill: none;
      stroke: var(--sb-still);
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
      pointer-events: none;
    }
    .flame.lit {
      stroke: var(--state-climate-heat-color, #ff8100);
    }
    .text,
    .value,
    .captioned {
      position: absolute;
      transform: translate(-50%, -50%);
      white-space: nowrap;
      pointer-events: none;
    }
    .text,
    .inside {
      position: absolute;
      transform: translate(-50%, -50%);
      white-space: nowrap;
      pointer-events: none;
      font-size: clamp(8px, calc(15.5 * var(--sb-u)), 12px);
    }
    .text.end {
      transform: translate(-100%, -50%);
    }
    .text.start {
      transform: translate(0, -50%);
    }
    /* A value standing on its point: the flow's badge over the boiler's pump (I15). */
    .value.above {
      transform: translate(-50%, -100%);
    }
    /* I28.5: a value starting at its point: the mixed water right of its valve. */
    .value.start {
      transform: translate(0, -50%);
    }
    /* An emitter's name under it, in a circuit feeding both. */
    .text.small {
      font-size: clamp(7px, calc(13 * var(--sb-u)), 10.5px);
    }
    /* The boiler's state wraps inside its body (150 of the drawing's 1000 wide) at any width. */
    .inside.wrap {
      font-size: clamp(7.5px, calc(15.5 * var(--sb-u)), 12px); /* a long word still fits the boiler's body */
      white-space: normal;
      width: 13%;
      text-align: center;
      line-height: 1.15;
    }
    /* A pipe's name right of the tank: hangs below its pipe or stands on it, wrapping to the room
       between the tank and the circuits (its max-width). */
    .text.pipe {
      transform: none;
      white-space: normal;
      line-height: 1.15;
    }
    .text.pipe.above {
      transform: translateY(-100%);
    }
    /* A circuit's name and how it is fed: one block hanging under the return pipe, centred on the
       circuit and wrapping to its share of the width (its max-width). A name past two lines, how it
       is fed past three (four in the smaller words of four or five circuits), or a word wider than
       the share, is cut with an ellipsis; the whole text is the block's tooltip. Five lines, six
       smaller, fit between the return pipe and the drawing's bottom. */
    .text.named {
      transform: translate(-50%, 0);
      width: max-content;
      white-space: normal;
      text-align: center;
      line-height: 1.1;
      pointer-events: auto;
    }
    .named > span {
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 2;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .named > .fed {
      -webkit-line-clamp: 3;
    }
    .named.small > .fed {
      -webkit-line-clamp: 4;
    }
    /* W32: whose water the boiler gives now, one line under how the circuit is fed; the name then
       keeps to one, so the block still ends above the drawing's bottom. */
    .named.marked > .name,
    .named > .water-now {
      -webkit-line-clamp: 1;
    }
    .water-now {
      color: var(--primary-text-color);
      font-weight: 600;
    }
    /* A value with its name above it, as one block. */
    .captioned {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
    }
    .captioned > span {
      position: static;
      transform: none;
    }
    .text {
      color: var(--secondary-text-color);
    }
    .inside {
      color: #3d3c38; /* the boiler's body is light in every theme */
    }
    .value {
      background: #1d1d1c;
      color: #fff;
      font-weight: 600;
      /* Its least size the card's to raise (--sb-value-min): the dashboard's, on a phone. */
      font-size: clamp(var(--sb-value-min, 9px), calc(17 * var(--sb-u)), 13px);
      padding: 0.22em 0.6em;
      border-radius: 6px;
      box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.18);
      font-variant-numeric: tabular-nums;
    }
    /* The circuits by name, in a narrow card only: there the drawing leaves its labels out, so
       they would overlap. */
    .circuits {
      display: none;
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .circuits li {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 8px;
      padding: 4px 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .circuits li.on {
      border-color: var(--sb-mix);
    }
    /* I28.5: a mixing valve the plugin runs: what its drive does, on a line of its own. */
    .circuits li.mixing,
    .circuits li.marked {
      flex-wrap: wrap;
    }
    .circuits .detail {
      flex-basis: 100%;
      min-width: 0;
      overflow-wrap: anywhere;
      font-size: 12px;
    }
    /* I28.5: a safety close and a valve that does not close, plainly, at any width. */
    .warnings {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .warnings li {
      display: flex;
      align-items: baseline;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 8px;
      color: var(--primary-text-color);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      border: 1px solid var(--error-color, #db4437);
      overflow-wrap: anywhere;
    }
    .warnings .mark {
      flex: none;
      font-weight: 700;
      color: var(--error-color, #db4437);
    }
    @container sb-card (max-width: 480px) {
      .minor {
        display: none;
      }
      .circuits {
        display: flex;
      }
    }
    .takes {
      color: var(--sb-mix);
    }
    .strong {
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
      font-weight: 500;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      justify-content: center; /* under the drawing, which is centred */
      text-align: center;
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
      padding: 12px 2px 0;
    }
    /* A narrow card's legend compact: its four colours on one line. */
    @container sb-card (max-width: 480px) {
      .legend {
        gap: 2px 10px;
        font-size: 11px;
        padding-top: 8px;
      }
    }
    .legend.noted {
      gap: 2px 16px;
      padding-top: 8px;
    }
    .legend .note {
      flex: 0 0 100%;
      justify-content: center;
      font-size: 11px;
      line-height: 1.25;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .legend i {
      display: inline-block;
      width: 16px;
      height: 5px;
      border-radius: 3px;
    }
    .legend .hot {
      background: var(--sb-hot);
    }
    .legend .mixed {
      background: var(--sb-mix);
    }
    .legend .cold {
      background: var(--sb-cold);
    }
    .legend .still {
      background: var(--sb-still);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-schematic") || customElements.define(Fd, zd);
// src/thresholds.ts
var Bd = ["devices", "power"];
function Vd(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function Hd(e, t) {
	let n = e.vt_thresholds;
	return n ? Bd.flatMap((e) => {
		let r = n[e];
		if (!r) return [];
		let i = t[r], a = i?.attributes ?? {};
		return [{
			key: e,
			entityId: r,
			found: i != null,
			value: W(i?.state),
			unit: typeof a.unit_of_measurement == "string" ? a.unit_of_measurement : "",
			min: Vd(a.min),
			max: Vd(a.max),
			step: Vd(a.step)
		}];
	}) : [];
}
function Ud(e) {
	return e && e.known_s > 0 ? e.waiting_s : null;
}
function Wd(e) {
	switch (e.answer) {
		case "never":
		case "from":
		case "above": return e.marked === !0 ? "marked" : e.answer;
		case "yes": return e.marked === !0 ? "marked" : null;
		default: return null;
	}
}
function Gd(e) {
	let t = e.zones_call?.zones ?? [], n = [];
	for (let e of t) {
		let t = Wd(e);
		t != null && n.push({
			entityId: e.entity_id,
			name: e.name,
			answer: t,
			fromPercent: t === "never" || t === "marked" ? null : e.from_percent,
			daySeconds: Ud(e.day),
			weekSeconds: Ud(e.week)
		});
	}
	let r = (e) => e.answer === "never" ? 102 : e.answer === "marked" ? 101 : (e.fromPercent ?? 100) + (e.answer === "above" ? .5 : 0);
	return n.sort((e, t) => r(t) - r(e) || e.name.localeCompare(t.name));
}
function Kd(e) {
	let t = e.filter((e) => (e.weekSeconds ?? 0) > 0 || (e.daySeconds ?? 0) > 0);
	return t.sort((e, t) => (t.weekSeconds ?? 0) - (e.weekSeconds ?? 0) || e.name.localeCompare(t.name)), {
		waited: t,
		rest: e.filter((e) => !t.includes(e))
	};
}
function qd(e) {
	let t = e.zones_call?.activation_delay_s;
	return typeof t == "number" && Number.isFinite(t) && t > 0 ? t : null;
}
function Jd(e) {
	return e.found && e.value === 0;
}
function Yd(e) {
	return e.some((e) => e.key === "devices" && e.value === 1);
}
function Xd(e) {
	let t = e.zones_call;
	return !t || !t.zones.some((e) => e.partial) ? null : t.devices == null && t.power_w != null ? "devices" : t.power_w == null && t.devices != null ? "power" : null;
}
function Zd(e, t) {
	let n = t.trim().replace(",", "."), r = Number(n);
	return n === "" || !Number.isFinite(r) || e.min != null && r < e.min || e.max != null && r > e.max ? null : r;
}
// src/thresholds-tile.ts
var Qd = "vtherm-smart-boiler-vt-thresholds", $d = "/config/integrations/integration/vtherm_smart_boiler", ef = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			past: { type: Boolean },
			typed: { state: !0 },
			busy: { state: !0 },
			note: { state: !0 },
			showAll: { state: !0 },
			demandTexts: { state: !0 }
		};
	}
	constructor() {
		super(), this.demandTextsFor = "", this.past = !1, this.typed = {}, this.busy = !1, this.note = "", this.showAll = !1, this.demandTexts = null;
	}
	willUpdate() {
		let e = this.hass, t = this.demand();
		if (!e?.loadBackendTranslation || !t) return;
		let n = `${e.language} ${t.domain}`;
		if (this.demandTextsFor === n) return;
		this.demandTextsFor = n, this.demandTexts = null;
		let r = (e) => {
			this.demandTextsFor === n && (this.demandTexts = e);
		};
		e.loadBackendTranslation("entity", t.domain).then(r, () => r(null));
	}
	demand() {
		return this.installation ? Wc(this.installation, this.hass?.states) : null;
	}
	demandWords(e, t, n) {
		if (n == null) return "";
		let r = `component.${e.domain}.entity.binary_sensor.heat_call.state_attributes.${t}.state.${n}`, i = this.demandTexts?.(r);
		return typeof i == "string" ? i.trim() : "";
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	shownValue(e) {
		if (!e.found) return this.t("vt_thresholds.missing");
		if (Jd(e)) return this.t("vt_thresholds.off");
		let t = +(e.step != null && e.step < 1);
		return `${G(e.value, this.language, t)}${e.unit ? ` ${e.unit}` : ""}`;
	}
	async set(e) {
		let t = Zd(e, this.typed[e.key] ?? "");
		if (t != null && this.hass) {
			this.busy = !0, this.note = "";
			try {
				await this.hass.callService("number", "set_value", {
					entity_id: e.entityId,
					value: t
				}), this.typed = {
					...this.typed,
					[e.key]: void 0
				}, this.dispatchEvent(new CustomEvent("installation-changed", {
					bubbles: !0,
					composed: !0
				}));
			} catch (e) {
				this.note = this.t("vt_thresholds.failed", { message: R(e, this.hass?.language) });
			} finally {
				this.busy = !1;
			}
		}
	}
	open(e) {
		e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || (e.preventDefault(), window.history.pushState(null, "", $d), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } })));
	}
	render() {
		let e = this.installation;
		if (!this.hass || !e || e.vt_thresholds == null) return M;
		let t = Hd(e, this.hass.states), n = this.demand();
		if (n?.kind === "decides") return this.demandTile(n, t);
		let r = n != null && this.neitherDecides(n);
		return A`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("vt_thresholds.title")}</div>
      ${n ? A`<p class="small demand-note">${this.demandNote(n)}</p>` : M}
      ${t.length ? A`<div class="rows">${t.map((e) => this.row(e))}</div>
            ${r ? M : A`<p class="muted small">
                  ${this.t("vt_thresholds.hint")}${Yd(t) ? ` ${this.t("vt_thresholds.hint_one")}` : ""}
                </p>`}` : A`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? A`<p class="problem small" role="alert">${this.note}</p>` : M}
      ${this.alone(e)}
      ${t.length ? M : this.settingsLink()}
    </section>`;
	}
	settingsLink() {
		return this.isAdmin ? A`<a class="small" href=${$d} @click=${(e) => this.open(e)}
          >${this.t("vt_thresholds.settings")}</a
        >` : M;
	}
	neitherDecides(e) {
		return e.control === "taken" || e.control === "not_configured";
	}
	demandNote(e) {
		if (e.kind === "unseen") return this.t("zone_boiler_demand.unseen");
		let t = e.control === "active" ? this.demandWords(e, "reason", e.reason) : this.demandWords(e, "control", e.control), n = this.t(this.neitherDecides(e) ? "zone_boiler_demand.aside_plain" : "zone_boiler_demand.aside");
		return t ? `${n} ${t.replace(/\.$/, "")}.` : n;
	}
	watts(e) {
		return `${G(e, this.language, 0)} W`;
	}
	demandTile(e, t) {
		let n = t.find((e) => e.key === "power"), r = t.find((e) => e.key === "devices");
		return A`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("zone_boiler_demand.title")}</div>
      ${this.past ? A`<p class="muted small" data-past>${this.t("zone_boiler_demand.past")}</p>` : this.demandAnswer(e)}
      ${n ? A`<div class="rows">${this.row(n, this.t("zone_boiler_demand.power"))}</div>` : M}
      ${r ? A`<p class="muted small">${this.t("zone_boiler_demand.device", { value: this.shownValue(r) })}</p>` : M}
      ${this.note ? A`<p class="problem small" role="alert">${this.note}</p>` : M}
      ${t.length ? M : A`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${t.length ? M : this.settingsLink()}
    </section>`;
	}
	demandAnswer(e) {
		let t = this.demandWords(e, "reason", e.reason), n = Gc(e);
		return A`<div>
        <div class="answer" data-heat=${e.heat ? "yes" : "no"}>
          ${this.t(e.heat ? "zone_boiler_demand.heat" : "zone_boiler_demand.no_heat")}
        </div>
        ${t ? A`<p class="small" data-reason>${t}</p>` : M}
      </div>
      ${e.askedW == null ? M : A`<div class="asked">
            <p class="small">${this.askedText(e, e.askedW)}</p>
            ${n == null ? M : A`<div class="bar" aria-hidden="true"><div style=${`width: ${Math.round(n * 100)}%`}></div></div>`}
          </div>`}
      ${e.zones.length ? A`<div>
            <div class="muted small">${this.t("zone_boiler_demand.zones")}</div>
            <ul class="zones">
              ${e.zones.map((e) => A`<li><span class="name">${e.name}</span><span>${this.zoneFigure(e)}</span></li>`)}
            </ul>
          </div>` : M}`;
	}
	askedText(e, t) {
		let n = this.watts(t);
		return e.endW == null ? e.startW == null ? this.t("zone_boiler_demand.asked", { asked: n }) : this.t("zone_boiler_demand.asked_start", {
			asked: n,
			start: this.watts(e.startW)
		}) : this.t("zone_boiler_demand.asked_end", {
			asked: n,
			end: this.watts(e.endW)
		});
	}
	zoneFigure(e) {
		if (e.watts != null) return this.watts(e.watts);
		if (e.short == null) return "";
		let t = Number.isInteger(Math.round(e.short * 100) / 10) ? 1 : 2, n = `${G(e.short, this.language, t)} ${e.unit}`;
		return this.t("zone_boiler_demand.zone_short", { value: n });
	}
	duration(e) {
		if (e == null) return "—";
		let { hours: t, minutes: n } = md(e);
		return (t ? this.t("vt_thresholds.hours", {
			hours: String(t),
			minutes: String(n).padStart(2, "0")
		}) : this.t("vt_thresholds.minutes", { minutes: String(n) })).replace(/ /g, "\xA0");
	}
	alone(e) {
		let t = Gd(e);
		if (!t.length) return M;
		let n = Xd(e), { waited: r, rest: i } = Kd(t), a = this.showAll ? [...r, ...i] : r, o = String(i.length), s = qd(e);
		return A`<div class="alone">
      <div class="label">${this.t("vt_thresholds.alone_title")}</div>
      ${a.length ? A`<ul>
            ${a.map((e) => this.aloneRow(e))}
          </ul>` : M}
      ${i.length ? A`<p class="muted small">
            ${this.t(r.length ? "vt_thresholds.alone_rest" : "vt_thresholds.alone_none_waited", { count: o })}
            <button class="more" aria-expanded=${this.showAll ? "true" : "false"} @click=${() => this.showAll = !this.showAll}>
              ${this.t(this.showAll ? "vt_thresholds.alone_show_fewer" : "vt_thresholds.alone_show_all")}
            </button>
          </p>` : M}
      <p class="muted small">${this.t("vt_thresholds.alone_hint")}</p>
      ${s == null ? M : A`<p class="muted small">${this.t("vt_thresholds.alone_delay", { delay: this.duration(s) })}</p>`}
      ${n ? A`<p class="muted small">${this.t(`vt_thresholds.alone_partial_${n}`)}</p>` : M}
    </div>`;
	}
	aloneRow(e) {
		let t = e.answer === "never" || e.answer === "marked" ? this.t(`vt_thresholds.alone_${e.answer}`) : this.t(`vt_thresholds.alone_${e.answer}`, { percent: String(e.fromPercent ?? "—") }), n = e.daySeconds == null && e.weekSeconds == null ? this.t("vt_thresholds.alone_wait_unknown") : this.t("vt_thresholds.alone_wait", {
			day: this.duration(e.daySeconds),
			week: this.duration(e.weekSeconds)
		});
		return A`<li>
      <span class="name">${e.name}</span>
      <span>${t}</span>
      <span class="muted small wait">${n}</span>
    </li>`;
	}
	row(e, t = this.t(`vt_thresholds.${e.key}`)) {
		let n = this.typed[e.key], r = n ?? (e.value == null ? "" : String(e.value)), i = n != null && Zd(e, n) != null && Zd(e, n) !== e.value;
		return A`<div class="row">
      <div class="muted small">${t}</div>
      <div class="line">
        <div class="value">${this.shownValue(e)}</div>
        ${this.isAdmin && e.found ? A`<input
              type="number"
              inputmode="decimal"
              aria-label=${this.t("vt_thresholds.new_value", { name: t })}
              min=${e.min ?? M}
              max=${e.max ?? M}
              step=${e.step ?? "any"}
              .value=${r}
              @input=${(t) => this.typed = {
			...this.typed,
			[e.key]: t.target.value
		}}
              @keydown=${(t) => {
			t.key === "Enter" && i && this.set(e);
		}}
            />
            <button class="set" ?disabled=${!i || this.busy} @click=${() => this.set(e)}>
              ${this.t("vt_thresholds.set")}
            </button>` : M}
      </div>
    </div>`;
	}
	static {
		this.styles = o`
    :host {
      display: block; /* a row of its own below the tiles: room for both values and their boxes */
      --sb-field: 40px; /* a value and its box: one height */
      --sb-field-font: 24px; /* and one font size */
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .rows {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 32px;
    }
    .row {
      display: flex;
      flex-direction: column;
      gap: 4px;
      min-width: 0;
    }
    .line {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px 10px;
    }
    .value {
      height: var(--sb-field);
      line-height: var(--sb-field);
      font-size: var(--sb-field-font);
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    input {
      width: calc(6ch + 32px); /* six digits, the padding and the browser's arrows */
      height: var(--sb-field);
      font-size: var(--sb-field-font);
      box-sizing: border-box;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font-family: inherit;
      font-variant-numeric: tabular-nums;
    }
    input:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 1px;
    }
    button.set {
      appearance: none;
      border: 0;
      border-radius: 10px;
      height: var(--sb-field);
      padding: 0 12px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
    }
    button.set:disabled {
      color: var(--disabled-text-color, #9e9e9e);
      cursor: default;
    }
    button.set:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    button.more {
      appearance: none;
      border: 0;
      background: none;
      padding: 0 2px;
      font: inherit;
      color: var(--primary-color);
      cursor: pointer;
    }
    button.more:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .answer {
      font-size: var(--sb-field-font);
      font-weight: 600;
    }
    .asked {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .bar {
      height: 8px;
      max-width: 480px;
      border-radius: 4px;
      overflow: hidden;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.08));
    }
    .bar > div {
      height: 100%;
      background: var(--state-climate-heat-color, #ff8100);
    }
    ul.zones {
      flex-flow: row wrap;
      gap: 4px 24px;
      margin-top: 2px;
    }
    .alone {
      display: flex;
      flex-direction: column;
      gap: 6px;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding-top: 10px;
      min-width: 0;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    li {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 2px 10px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .name {
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    p {
      margin: 0;
    }
    .problem {
      color: var(--error-color, #db4437);
    }
    a {
      color: var(--primary-color);
      font-weight: 600;
      text-decoration: none;
      align-self: flex-start;
    }
    a:hover {
      text-decoration: underline;
    }
    a:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
      border-radius: 4px;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-vt-thresholds") || customElements.define(Qd, ef);
// src/chart-slices.ts
var tf = 36e5, nf = 9e5, rf = 2e3, af = 100, of = 500, sf = [
	1,
	2,
	3,
	4,
	6,
	12,
	24,
	48,
	72,
	168,
	336
], cf = 96, lf = 1e-6;
function uf(e) {
	return typeof e == "number" && Number.isFinite(e);
}
function df(e) {
	let t = e.filter(([e]) => Number.isFinite(e));
	for (let e = 1; e < t.length; e++) if (t[e][0] < t[e - 1][0]) return t.sort((e, t) => e[0] - t[0]);
	return t;
}
function ff(e, t, n, r) {
	let i = Math.floor(r);
	if (!(i >= 1) || !Number.isFinite(t) || !Number.isFinite(n) || t >= n) return [];
	let a = n - t, o = (e) => e >= i ? n : t + a * e / i, s = new Float64Array(i).fill(Infinity), c = new Float64Array(i).fill(-Infinity), l = new Float64Array(i), u = new Float64Array(i), d = (e) => {
		let n = Math.min(i - 1, Math.max(0, Math.floor((e - t) / a * i)));
		for (; n > 0 && e < o(n);) n--;
		for (; n < i - 1 && e >= o(n + 1);) n++;
		return n;
	}, f = df(e);
	for (let e = 0; e < f.length; e++) {
		let r = f[e][1], a = Math.max(f[e][0], t), p = Math.min(e + 1 < f.length ? f[e + 1][0] : n, n);
		if (!(p <= a || !uf(r))) for (let e = d(a); e < i && o(e) < p; e++) {
			let t = Math.min(p, o(e + 1)) - Math.max(a, o(e));
			t <= 0 || (r < s[e] && (s[e] = r), r > c[e] && (c[e] = r), l[e] += r * t, u[e] += t);
		}
	}
	let p = [];
	for (let e = 0; e < i; e++) {
		let t = {
			from: o(e),
			to: o(e + 1)
		};
		if (u[e] > 0) {
			let n = Math.min(c[e], Math.max(s[e], l[e] / u[e]));
			p.push({
				...t,
				low: s[e],
				high: c[e],
				mean: n
			});
		} else p.push({
			...t,
			low: null,
			high: null,
			mean: null
		});
	}
	return p;
}
function pf(e) {
	return Number.isNaN(e) ? 1 : Math.min(rf, Math.max(1, Math.floor(e / 2)));
}
function mf(e) {
	return Number(e.toPrecision(12)) + 0;
}
function hf(e, t, n) {
	if (!(n > 0) || !Number.isFinite(n) || !Number.isFinite(t - e) || t < e) return [];
	let r = n;
	for (; (t - e) / r > af;) r *= 10;
	let i = [], a = Math.floor(t / r + 1e-9);
	for (let t = Math.ceil(e / r - 1e-9); t <= a; t++) i.push(mf(t * r));
	return i;
}
function gf(e, t) {
	let n = Infinity, r = -Infinity;
	for (let t of e) uf(t) && (t < n && (n = t), t > r && (r = t));
	if (n > r) {
		let [e, n] = t.fallback;
		return {
			low: e,
			high: n,
			ticks: hf(e, n, t.tickStep)
		};
	}
	let i = t.round > 0 && Number.isFinite(t.round) ? t.round : 0, a = (e) => i ? Math.floor(e / i) * i : e, o = (e) => i ? Math.ceil(e / i) * i : e, s = (e) => i ? Math.round(e / i) * i : e, c = t.minSpan > 0 && Number.isFinite(t.minSpan) ? t.minSpan : 0, l = a(n), u = o(r);
	if (u - l < c) {
		let e = i ? Math.ceil(c / i - 1e-9) * i : c;
		l = Math.min(s((n + r) / 2 - e / 2), a(n)), u = Math.max(l + e, o(r));
	}
	return l = mf(l), u = mf(u), {
		low: l,
		high: u,
		ticks: hf(l, u, t.tickStep)
	};
}
var _f = /* @__PURE__ */ new Map();
function vf(e) {
	let t = e ?? "", n = _f.get(t);
	if (!n) {
		let r = {
			hourCycle: "h23",
			year: "numeric",
			month: "numeric",
			day: "numeric",
			hour: "numeric",
			minute: "numeric",
			second: "numeric"
		};
		try {
			n = new Intl.DateTimeFormat("en-US", {
				...r,
				timeZone: e
			});
		} catch {
			n = new Intl.DateTimeFormat("en-US", r);
		}
		_f.set(t, n);
	}
	return n;
}
function yf(e, t) {
	let n = {};
	for (let r of vf(t).formatToParts(e)) n[r.type] = Number(r.value);
	return Date.UTC(n.year, n.month - 1, n.day, n.hour, n.minute, n.second) - Math.floor(e / 1e3) * 1e3;
}
function bf(e, t) {
	let n = yf(e, t);
	for (let r = 0; r < 3; r++) {
		let r = Math.ceil((e + n) / tf) * tf - n, i = yf(r, t);
		if (i === n) return r;
		n = i;
	}
	for (let n = Math.ceil(e / nf) * nf; n < e + 48 * tf; n += nf) if ((n + yf(n, t)) % tf === 0) return n;
	return Infinity;
}
function xf(e, t, n, r, i) {
	if (!Number.isFinite(e) || !Number.isFinite(t) || e >= t || !(n > 0) || !Number.isFinite(n)) return [];
	let a = r > 0 && Number.isFinite(r) ? r : 0, o = t - e, s = n / o, c = (e) => e * tf * s >= a - lf && o / (e * tf) <= of, l = sf.find(c) ?? sf[sf.length - 1];
	for (; !c(l) && Number.isFinite(l);) l *= 2;
	if (!Number.isFinite(l)) return [];
	let u = [], d = bf(e, i);
	for (let e = 0; d <= t && e < 2100; e++) {
		let e = ((Math.round((d + yf(d, i)) / tf) - cf) % l + l) % l;
		e === 0 && u.push(d);
		let t = e === 0 ? l : l - e;
		d = bf(d + Math.max(0, t - 2) * tf + 1, i);
	}
	let f = [];
	for (let e of u) (t - e) * s < a / 2 || f.length && (e - f[f.length - 1]) * s < a - lf || f.push(e);
	return f;
}
function Sf(e, t) {
	let n = e[e.length - 1];
	if (n && n[0] === t[0] && n[1] === t[1]) return;
	let r = e[e.length - 2];
	n && r && r[1] === n[1] && n[1] === t[1] ? e[e.length - 1] = t : e.push(t);
}
function Cf(e) {
	return e.map(([e, t], n) => `${n ? "L" : "M"}${e} ${t}`).join("");
}
function wf(e, t, n) {
	let r = (e) => e.toFixed(1), i = "", a = "", o = [], s = () => {
		if (!o.length) return;
		let e = [];
		for (let t of o) Sf(e, [r(t.x0), r(t.high)]), Sf(e, [r(t.x1), r(t.high)]);
		let t = [];
		for (let e = o.length - 1; e >= 0; e--) Sf(t, [r(o[e].x1), r(o[e].low)]), Sf(t, [r(o[e].x0), r(o[e].low)]);
		let n = e[e.length - 1];
		n[0] === t[0][0] && n[1] === t[0][1] && t.shift(), i += `${Cf([...e, ...t])}Z`;
		let s = [[r(o[0].x0), r(o[0].mean)]];
		for (let e of o) Sf(s, [r(e.middle), r(e.mean)]);
		let c = o[o.length - 1];
		Sf(s, [r(c.x1), r(c.mean)]), a += Cf(s), o = [];
	};
	for (let r of e) {
		let { low: e, high: i, mean: a } = r;
		if (!uf(e) || !uf(i) || !uf(a)) {
			s();
			continue;
		}
		let c = {
			x0: t(r.from),
			x1: t(r.to),
			middle: t((r.from + r.to) / 2),
			low: n(e),
			high: n(i),
			mean: n(a)
		};
		Object.values(c).every(uf) ? o.push(c) : s();
	}
	return s(), {
		band: i,
		mean: a
	};
}
// src/timeline-card.ts
var Tf = "vtherm-smart-boiler-timeline", Ef = 720, Df = 100;
function Of(e, t, n) {
	if (!Ve(t)) return q(e, t, n);
	try {
		return new Intl.DateTimeFormat(t, {
			hour: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return q(e, t, n);
	}
}
var kf = 600, Af = {
	flow: "timeline.legend_flow",
	return: "timeline.legend_return",
	setpoint: "timeline.legend_setpoint",
	tank: "timeline.legend_dhw",
	"tank-setpoint": "timeline.legend_dhw_setpoint",
	mixed: "timeline.legend_mixed",
	"mixed-setpoint": "timeline.legend_setpoint",
	supply: "timeline.legend_flow",
	"circuit-return": "timeline.legend_return"
}, jf = /* @__PURE__ */ new Set([
	"setpoint",
	"tank-setpoint",
	"mixed-setpoint"
]);
function Mf(e, t) {
	return e === "circuit" ? t === "°F" ? {
		round: 10,
		minSpan: 20,
		tickStep: 10,
		fallback: [70, 110]
	} : {
		round: 5,
		minSpan: 10,
		tickStep: 5,
		fallback: [20, 40]
	} : t === "°F" ? e === "water" ? {
		round: 10,
		minSpan: 40,
		tickStep: 20,
		fallback: [60, 140]
	} : {
		round: 10,
		minSpan: 20,
		tickStep: 10,
		fallback: [80, 140]
	} : e === "water" ? {
		round: 5,
		minSpan: 20,
		tickStep: 10,
		fallback: [20, 60]
	} : {
		round: 5,
		minSpan: 10,
		tickStep: 5,
		fallback: [30, 60]
	};
}
var Nf = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			history: { attribute: !1 },
			from: { type: Number },
			to: { type: Number },
			at: { attribute: !1 },
			status: { attribute: !1 },
			alone: { attribute: !1 },
			heading: { attribute: !1 },
			live: { attribute: !1 },
			playing: { state: !0 },
			speed: { state: !0 },
			hiddenLines: { state: !0 },
			plotWidth: { state: !0 }
		};
	}
	constructor() {
		super(), this.history = null, this.from = 0, this.to = 0, this.at = null, this.status = "loading", this.alone = !1, this.heading = "", this.live = !0, this.playing = !1, this.speed = 1, this.hiddenLines = /* @__PURE__ */ new Set(), this.plotWidth = 0;
	}
	connectedCallback() {
		super.connectedCallback(), this.hasUpdated && this.requestUpdate();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.stop(), this.resize?.disconnect(), this.measured = void 0;
	}
	willUpdate() {
		this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0);
	}
	updated() {
		let e = this.renderRoot.querySelector(".xaxis") ?? void 0;
		e !== this.measured && typeof ResizeObserver < "u" && (this.resize ??= new ResizeObserver((e) => {
			let t = Math.round(e[e.length - 1].contentRect.width);
			t > 0 && Math.abs(t - this.plotWidth) >= 1 && (this.plotWidth = t);
		}), this.measured && this.resize.unobserve(this.measured), this.measured = e, e && this.resize.observe(e));
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	emit(e) {
		this.dispatchEvent(new CustomEvent("at-change", {
			detail: e,
			bubbles: !0,
			composed: !0
		}));
	}
	stepOf(e) {
		return e == null || this.to <= this.from ? Ef : Math.round((e - this.from) / (this.to - this.from) * Ef);
	}
	timeOf(e) {
		return e >= Ef ? this.live ? null : this.to : this.from + (this.to - this.from) * e / Ef;
	}
	moment(e, t) {
		return Nr(e, {
			from: this.from,
			to: this.to,
			live: this.live
		}, t, I(this.hass));
	}
	stop() {
		this.timer !== void 0 && window.clearInterval(this.timer), this.timer = void 0, this.playing = !1;
	}
	togglePlay() {
		if (this.playing) {
			this.stop();
			return;
		}
		let e = this.at == null ? 0 : this.stepOf(this.at);
		this.playing = !0, this.emit(this.timeOf(e)), this.timer = window.setInterval(() => {
			e += this.speed, e >= Ef ? (this.stop(), this.emit(this.timeOf(Ef))) : this.emit(this.timeOf(e));
		}, Df);
	}
	toggle(e) {
		let t = new Set(this.hiddenLines);
		t.has(e) ? t.delete(e) : t.add(e), this.hiddenLines = t;
	}
	render() {
		if (!this.installation || !this.hass) return M;
		let e = this.language, t = this.status === "loading" ? A`<p class="muted">${this.t("timeline.loading")}</p>` : this.status === "reconnecting" ? A`<p class="muted">${this.t("panel.reconnecting")}</p>` : this.status === "ready" ? this.chart(e) : A`<p class="error" role="alert">${this.t("timeline.error", { message: this.status })}</p>`;
		return A`<section class="card">
      <div class="head">
        <div>
          <h3>${this.heading || this.t("range.heading.last_24h")}</h3>
          <div class="muted small">${this.t(this.alone ? "timeline.hint_alone" : "timeline.hint")}</div>
        </div>
        <div class="controls">
          <button
            class="play"
            aria-label=${this.playing ? this.t("timeline.pause") : this.t("timeline.play")}
            ?disabled=${this.status !== "ready"}
            @click=${() => this.togglePlay()}
          >
            ${this.playing ? A`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"></rect><rect x="14" y="5" width="4" height="14" rx="1"></rect></svg>` : A`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"></path></svg>`}
          </button>
          ${[1, 4].map((e) => A`<button
              class="pill ${this.speed === e ? "on" : ""}"
              aria-pressed=${this.speed === e ? "true" : "false"}
              @click=${() => this.speed = e}
            >
              ×${e}
            </button>`)}
          <button
            class="pill"
            @click=${() => {
			this.stop(), this.emit(null);
		}}
          >
            ${this.t("timeline.now")}
          </button>
        </div>
      </div>
      ${t}
    </section>`;
	}
	drawing(e, t, n) {
		let r = [
			t,
			e,
			this.from,
			this.to,
			n,
			V()
		];
		if (this.drawn && this.drawn.key.every((e, t) => e === r[t])) return this.drawn.drawing;
		let { from: i, to: a } = this, o = pf(n), s = e.signals, c = (n) => t[e.entities[n] ?? ""], l = (e) => s[e] ? vr(t[s[e]]) : [], u = (e, t, n) => {
			let r = br(t);
			return {
				key: n ? `${e}:${n.id}` : e,
				kind: e,
				colour: n?.colour,
				celsius: t,
				shown: r,
				slices: ff(r, i, a, o)
			};
		}, d = c("control_setpoint") ? yr(c("control_setpoint")) : vr(c("control_state"), "target"), { temperature: f, setpoint: p } = sr(e, t), m = [];
		s.flow && m.push(u("flow", l("flow"))), s.return && m.push(u("return", l("return"))), xr(d) && m.push(u("setpoint", d));
		let h = [];
		s.dhw_temperature && h.push(u("tank", f)), (s.dhw_setpoint || p.length) && h.push(u("tank-setpoint", p));
		let g = {
			water: m,
			hotWater: h,
			mixing: dr(e, t, i, a, a).map((e) => {
				let t = [];
				return e.supplyNamed && t.push(u(e.mixing ? "mixed" : "supply", e.supply, e)), e.returnNamed && t.push(u("circuit-return", e.ret, e)), e.mixing?.recorded && t.push(u("mixed-setpoint", e.mixing.setpoint, e)), {
					id: e.id,
					name: e.name,
					colour: e.colour,
					lines: t
				};
			})
		};
		return this.drawn = {
			key: r,
			drawing: g
		}, g;
	}
	chart(e) {
		let t = this.installation, n = this.history ?? {}, { from: r, to: i } = this, a = this.plotWidth > 0 ? this.plotWidth : kf, { water: o, hotWater: s, mixing: c } = this.drawing(t, n, a), l = this.at ?? i, u = ur(t, n, r, i, l), d = [...cr(t, n, r, i, l), ...u.filter((e) => e.recorded).map(fr)];
		if (!([
			...o,
			...s,
			...c.flatMap((e) => e.lines)
		].some((e) => xr(e.celsius)) || d.some((e) => e.stretches.length || e.on != null)) || !(i > r)) return A`<p class="muted">${this.t("timeline.no_history")}</p>`;
		let f = Math.max(1, i - r), p = (e) => Math.min(100, Math.max(0, (e - r) / f * 100)), m = I(this.hass), h = xf(r, i, a, 40, m), g = i - r > 36 * ar, _ = (t) => g && qe(t, m) === 0 ? Dr(t, e, m) : Of(t, e, m), v = {
			from: r,
			to: i,
			width: a,
			moment: l,
			lang: e,
			marks: h,
			cursor: this.at != null || this.live ? `${p(l).toFixed(3)}%` : null
		}, y = A`<div class="rowgrid moment-row">
      <span></span>
      <div class="moment-at">
        <span class="time" data-moment-label style=${Ar(p(l))}>${this.at == null ? "" : this.moment(this.at, e)}</span>
      </div>
    </div>`, b = d.find((e) => e.key === "dhw")?.stretches ?? [], x = [];
		o.length && x.push(() => this.plotBlock("water", o, 150, v, null, b));
		for (let e of c) {
			if (!e.lines.length) continue;
			let t = u.find((t) => t.id === e.id)?.safety ?? [];
			x.push(() => this.plotBlock("circuit", e.lines, 80, v, null, t, e));
		}
		return s.length && x.push(() => this.plotBlock("hot-water", s, 80, v, null, [])), d.length && x.push(() => this.workBlock(d, v, null)), A`
      <div class="charts">
        ${x.length ? y : M}
        ${x.map((e) => e())}
        <div class="rowgrid">
          <span></span>
          <div class="axis-col">
            <input
              class="scrub"
              type="range"
              min="0"
              max=${Ef}
              step="1"
              .value=${String(this.stepOf(this.at))}
              aria-label=${this.t("timeline.slider")}
              aria-valuetext=${this.at == null ? this.t("timeline.now") : this.moment(this.at, e)}
              @input=${(e) => {
			this.stop(), this.emit(this.timeOf(Number(e.target.value)));
		}}
            />
            <div class="xaxis" aria-hidden="true">
              ${h.map((e) => A`<span data-hour-mark style=${Ar(p(e))}>${_(e)}</span>`)}
            </div>
            ${this.live ? A`<div class="xaxis-now" aria-hidden="true">
                  <span class="now" data-now>${this.t("timeline.axis_now")}</span>
                </div>` : M}
          </div>
        </div>
      </div>
    `;
	}
	plotBlock(e, t, n, r, i, a, o) {
		let { from: s, to: c, width: l, moment: u, lang: d, marks: f } = r, p = t.filter((e) => !this.hiddenLines.has(e.key)), { low: m, high: h, ticks: g } = gf(p.flatMap((e) => e.slices.flatMap((e) => [e.low, e.high]).filter((e) => e != null)), Mf(e, V())), _ = Math.max(1, c - s), v = (e) => (Math.min(c, Math.max(s, e)) - s) / _ * l, y = (e) => (h - e) / (h - m) * n, b = g.map((e) => `M0 ${y(e).toFixed(1)}H${l}`).join("") + f.map((e) => `M${v(e).toFixed(1)} 0V${n}`).join(""), x = o ? this.t("timeline.chart_circuit", { name: Da(o.name, (e, t) => this.t(e, t)) }) : this.t(e === "water" ? "timeline.chart_water" : "timeline.chart_hot_water"), S = (e) => K(Sr(e.celsius, u), d), C = (e) => this.t(Af[e.kind]), w = (e) => e.colour == null ? "" : ` c${e.colour}`, T = o ? "safety" : "charge", ee = [...p.filter((e) => !jf.has(e.kind)), ...p.filter((e) => jf.has(e.kind))];
		return A`<div class="block" data-chart=${e} data-circuit=${o?.id ?? M}>
      <div class="legend" role="group" aria-label=${x}>
        ${o ? A`<span class="key title">${Da(o.name, (e, t) => this.t(e, t))}</span>` : M}
        ${t.map((e) => {
			let t = !this.hiddenLines.has(e.key);
			return A`<button
            class="entry"
            data-series=${e.key}
            aria-pressed=${t ? "true" : "false"}
            @click=${() => this.toggle(e.key)}
          >
            <i class="swatch ${e.kind}${w(e)}" aria-hidden="true"></i>
            <span class="text">
              <span class="name">${C(e)}</span>
              <span class="value">${S(e)}</span>
            </span>
          </button>`;
		})}
        ${a.length ? A`<span class="key"><i class="swatch ${T}" aria-hidden="true"></i>${this.t(o ? "timeline.legend_safety" : "timeline.legend_dhw_charge")}</span>` : M}
      </div>
      ${i ?? M}
      <div class="rowgrid">
        <div class="yaxis" aria-hidden="true">
          ${g.map((e) => A`<span style="top: ${((h - e) / (h - m) * 100).toFixed(2)}%">${e}</span>`)}
        </div>
        <div
          class="plot"
          style="height: ${n}px"
          role="img"
          aria-label=${`${x}: ${t.map((e) => `${C(e)} ${S(e)}`).join(", ")}`}
        >
          <svg viewBox="0 0 ${l} ${n}" preserveAspectRatio="none" aria-hidden="true">
            ${a.map(([e, t]) => {
			let r = Math.max(1, v(t) - v(e));
			return j`<rect class=${T} x=${Math.min(v(e), l - r).toFixed(1)} y="0" width=${r.toFixed(1)} height=${n}></rect>`;
		})}
            ${j`<path class="grid" d=${b}></path>`}
            ${ee.map((e) => {
			if (jf.has(e.kind)) return j`<path class="line dashed${w(e)}" data-line=${e.key} d=${Tr(e.shown, s, c, m, h, l, n)}></path>`;
			let t = wf(e.slices, v, y);
			return e.kind === "flow" ? j`<path class="band" data-line="flow-band" d=${t.band}></path><path class="line flow" data-line="flow" d=${t.mean}></path>` : j`<path class="line ${e.kind}${w(e)}" data-line=${e.key} d=${t.mean}></path>`;
		})}
          </svg>
          ${r.cursor ? A`<span class="cursor" data-moment style="left: ${r.cursor}"></span>` : M}
        </div>
      </div>
    </div>`;
	}
	workBlock(e, t, n) {
		let { from: r, to: i } = t;
		return A`<div class="block" data-chart="work">
      ${n ?? M}
      <div class="rowgrid">
        <span></span>
        <div class="lanes" role="group" aria-label=${this.t("timeline.chart_work")}>
          ${e.map((e) => {
			let t = e.circuit, n = t ? this.t("timeline.lane_mixing", { name: Da(t.name, (e, t) => this.t(e, t)) }) : this.t(`timeline.lane_${e.key}`), a = t ? t.state == null ? "—" : this.t(`mixing.short_${t.state}`) : e.on == null ? "—" : this.t(e.on ? "timeline.lane_on" : "timeline.lane_off");
			return A`<div
              class="lane ${e.key}${t ? ` c${t.colour}` : ""}"
              data-lane=${t ? `mixing:${t.id}` : e.key}
            >
              <div class="lane-name" aria-hidden="true">
                <span>${n}</span
                ><span class="lane-now ${e.on ? "on" : ""} ${t?.state === "safety" ? "alert" : ""}">${a}</span>
              </div>
              <div class="strip" role="img" aria-label=${`${n}: ${a}`}>
                ${e.stretches.map(([e, t]) => A`<span class="burn" style=${Mr(e, t, r, i, 2)}></span>`)}
                ${(t?.safety ?? []).map(([e, t]) => A`<span class="burn safety" style=${Mr(e, t, r, i, 2)}></span>`)}
              </div>
            </div>`;
		})}
          ${t.cursor ? A`<span class="cursor" data-moment style="left: ${t.cursor}"></span>` : M}
        </div>
      </div>
    </div>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      /* I27.7: flow orange, return blue, the setpoints neutral and dashed, the tank magenta, hot
         water's charges the tank's colour, light; checked for colour-blind readers on the dark and
         the light theme. The lanes keep their colours. */
      --sb-flow: #d9722a;
      --sb-return: #3b8fdb;
      --sb-setpoint: var(--secondary-text-color, #727272);
      --sb-tank: #d0569b;
      --sb-demand: #7f56d9;
      --sb-flame: #e34948;
      --sb-ch: #2a78d6;
      --sb-dhw: #c2449f; /* I14.20: hot water's lane */
      /* I29.3: the mixing circuits' colours, as on the curve card (I28.5); a safety close red. */
      --sb-mixing-0: #1baf7a;
      --sb-mixing-1: #7f56d9;
      --sb-mixing-2: #c2449f;
      --sb-safety: #e34948;
    }
    :host([dark]) {
      --sb-mixing-1: #a68af0;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
    }
    /* VD3: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"). */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 16px;
      margin-bottom: 6px;
    }
    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .controls {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .play {
      appearance: none;
      border: 0;
      width: 44px;
      height: 44px;
      border-radius: 50%;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
    }
    .play:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    .play svg {
      width: 20px;
      height: 20px;
      fill: currentColor;
    }
    .pill {
      appearance: none;
      border: 0;
      font: inherit;
      font-size: 13px;
      font-weight: 600;
      min-height: 36px;
      padding: 0 12px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--primary-text-color);
      cursor: pointer;
    }
    .pill.on {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .block + .block {
      margin-top: 8px;
    }
    /* One column for the temperatures' axis, one for the plots: every plot, lane, the scrubber
       and the time axis share their left and right ends, so the moment's line is one. */
    .rowgrid {
      display: grid;
      grid-template-columns: 28px minmax(0, 1fr);
      column-gap: 6px;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0 2px;
    }
    .entry,
    .key {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 0 8px;
      font-size: 11px;
      line-height: 1.25;
      color: var(--secondary-text-color);
    }
    /* I27.5: a real button, at least 44 px to touch; its name over its value, so three fit in a
       row on a phone. */
    .entry {
      appearance: none;
      border: 0;
      border-radius: 8px;
      background: none;
      font-family: inherit;
      text-align: left;
      min-height: 44px;
      min-width: 44px;
      cursor: pointer;
    }
    /* Hot water's charges: a key, not a button — no taller than its text where it wraps alone. */
    .key {
      min-height: 28px;
    }
    .entry .text {
      display: flex;
      flex-direction: column;
    }
    .entry:hover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .entry:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: -2px;
    }
    .entry .value {
      color: var(--primary-text-color);
      font-size: 13px;
      font-weight: 600;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .entry[aria-pressed="false"] {
      opacity: 0.55;
    }
    .entry[aria-pressed="false"] .name {
      text-decoration: line-through;
    }
    .swatch {
      position: relative;
      display: inline-block;
      flex: none;
      width: 16px;
      height: 0;
      border-top: 2px solid;
    }
    .swatch.flow {
      height: 8px;
      border: 0;
    }
    .swatch.flow::before,
    .swatch.charge::before {
      content: "";
      position: absolute;
      inset: 0;
      border-radius: 2px;
      background: var(--sb-flow);
      opacity: 0.3;
    }
    .swatch.flow::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      top: 3px;
      height: 2px;
      background: var(--sb-flow);
    }
    .swatch.return {
      border-color: var(--sb-return);
    }
    .swatch.tank {
      border-color: var(--sb-tank);
    }
    .swatch.setpoint,
    .swatch.tank-setpoint {
      border-top-style: dashed;
      border-color: var(--sb-setpoint);
    }
    .swatch.charge {
      width: 12px;
      height: 12px;
      border: 0;
    }
    .swatch.charge::before {
      background: var(--sb-tank);
      opacity: 0.25;
    }
    /* I29.3: a mixing circuit's chart — its name first, its lines in its colour, the setpoint
       dashed, a safety close shaded red. */
    .key.title {
      color: var(--primary-text-color);
      font-size: 13px;
      font-weight: 600;
    }
    .c0 {
      --sb-mixing: var(--sb-mixing-0);
    }
    .c1 {
      --sb-mixing: var(--sb-mixing-1);
    }
    .c2 {
      --sb-mixing: var(--sb-mixing-2);
    }
    .swatch.mixed,
    .swatch.supply {
      border-color: var(--sb-mixing);
    }
    /* I30: a circuit's return in the return's colour, as on the boiler's water. */
    .swatch.circuit-return {
      border-color: var(--sb-return);
    }
    .swatch.mixed-setpoint {
      border-top-style: dashed;
      border-color: var(--sb-mixing);
    }
    .swatch.safety {
      width: 12px;
      height: 12px;
      border: 0;
      border-radius: 2px;
      background: var(--sb-safety);
      opacity: 0.3;
    }
    .moment-at {
      position: relative;
      height: 18px;
    }
    .time {
      position: absolute;
      bottom: 2px;
      font-size: 12px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    .yaxis {
      position: relative;
    }
    .yaxis span {
      position: absolute;
      right: 0;
      transform: translateY(-50%);
      font-size: 11px;
      line-height: 1;
      font-variant-numeric: tabular-nums;
      color: var(--secondary-text-color);
    }
    .plot {
      position: relative;
      min-width: 0;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .grid,
    .line {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .line {
      stroke-width: 2px;
    }
    .line.flow {
      stroke: var(--sb-flow);
    }
    .band {
      fill: var(--sb-flow);
      fill-opacity: 0.3;
      stroke: none;
    }
    .line.return {
      stroke: var(--sb-return);
    }
    .line.tank {
      stroke: var(--sb-tank);
    }
    .line.dashed {
      stroke: var(--sb-setpoint);
      stroke-dasharray: 6 4;
    }
    .line.circuit-return {
      stroke: var(--sb-return);
    }
    .line.mixed,
    .line.supply,
    .line.dashed.c0,
    .line.dashed.c1,
    .line.dashed.c2 {
      stroke: var(--sb-mixing);
    }
    .safety {
      fill: var(--sb-safety);
      fill-opacity: 0.25;
    }
    .charge {
      fill: var(--sb-tank);
      fill-opacity: 0.25;
    }
    .lanes {
      position: relative;
      min-width: 0;
    }
    .lane + .lane {
      margin-top: 6px;
    }
    .lane.demand {
      --sb-lane: var(--sb-demand);
    }
    .lane.flame {
      --sb-lane: var(--sb-flame);
    }
    .lane.ch {
      --sb-lane: var(--sb-ch);
    }
    .lane.dhw {
      --sb-lane: var(--sb-dhw);
    }
    .lane.mixing {
      --sb-lane: var(--sb-mixing);
    }
    .burn.safety {
      background: var(--sb-safety);
    }
    .lane-now.alert {
      color: var(--sb-safety);
      font-weight: 600;
    }
    /* Its state at its right end, clear of the moment's line when that stands at now. */
    .lane-name {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      padding-right: 6px;
      font-size: 11px;
      line-height: 14px;
      color: var(--secondary-text-color);
    }
    .lane-now.on {
      color: var(--primary-text-color);
      font-weight: 600;
    }
    .strip {
      position: relative;
      height: 14px;
      border-radius: 4px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .burn {
      position: absolute;
      top: 2px;
      bottom: 2px;
      border-radius: 2px;
      min-width: ${2}px;
      background: var(--sb-lane);
    }
    .cursor {
      position: absolute;
      top: 0;
      bottom: 0;
      width: 2px;
      margin-left: -1px;
      background: var(--primary-text-color);
      border-radius: 1px;
      pointer-events: none;
    }
    .axis-col {
      min-width: 0;
    }
    .scrub {
      display: block;
      width: 100%;
      margin: 4px 0 0;
      height: 28px;
      accent-color: var(--primary-color);
      cursor: pointer;
    }
    .xaxis {
      position: relative;
      height: 16px;
    }
    .xaxis span {
      position: absolute;
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    /* "Now" on its own row under the hour marks: a mark near the end never meets it, whatever the
       language or the clock's format. */
    .xaxis-now {
      height: 14px;
      text-align: right;
    }
    .xaxis-now .now {
      font-size: 11px;
      line-height: 14px;
      color: var(--primary-text-color);
      font-weight: 600;
      white-space: nowrap;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-timeline") || customElements.define(Tf, Nf);
// src/overview.ts
var Pf = "vtherm-smart-boiler-overview", Ff = "/config/integrations/integration/vtherm_smart_boiler", If = [
	"status",
	"schematic",
	"curve",
	"timeline",
	"modulation"
], Lf = ["timeline", "modulation"], Rf = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";
function zf(e) {
	let t = e <= 3 ? Math.max(1, e) : Math.ceil(e / 2), n = (t) => e % t ? t - e % t + 1 : 1;
	return {
		tiles: Math.max(1, e),
		half: t,
		lastHalf: n(t),
		lastTwo: n(2)
	};
}
var Bf = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			parts: { attribute: !1 },
			range: { attribute: !1 },
			picker: { attribute: !1 },
			plain: { type: Boolean },
			modulationBelow: {
				type: Boolean,
				attribute: "modulation-below"
			},
			history: { state: !0 },
			historyStatus: { state: !0 },
			at: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.window = [0, 0], this.live = !0, this.startUntil = 0, this.askedFor = null, this.asking = 0, this.retry = new B(this, () => this.hass?.connection), this.parts = If, this.history = null, this.historyStatus = "loading", this.at = null, this.texts = null, this.range = tt, this.picker = !1, this.plain = !1, this.modulationBelow = !1;
	}
	willUpdate(e) {
		let t = this.hass;
		t?.loadBackendTranslation && this.textsFor !== t.language && (this.textsFor = t.language, t.loadBackendTranslation("entity", Y).then((e) => this.texts = e, () => this.texts = null));
		let n = Lf.some((e) => this.parts.includes(e));
		this.hass && this.installation && n && !(this.askedFor && st(this.askedFor, this.range)) ? (this.askedFor && (this.history = null, this.historyStatus = "loading", this.at = null), this.askedFor = this.range, this.askHistory()) : e.has("hass") && this.hass && this.installation && this.history && this.live && (this.window = this.windowNow(Date.now()), this.history = mr(this.history, this.hass.states, or(this.installation), this.window[0]));
	}
	windowNow(e) {
		if (st(this.range, tt)) return [e - Qe, e];
		if (e < this.startUntil) return [this.window[0], e];
		let t = L(this.hass);
		return this.startUntil = Xe(e, t), [ot(this.range, e, t).start, e];
	}
	async askHistory() {
		let e = this.hass, t = ++this.asking, n = Date.now(), { start: r, end: i, live: a } = ot(this.range, n, L(e));
		this.window = [r, i], this.live = a, this.startUntil = Xe(n, L(e));
		try {
			let n = await e.callWS({
				type: "history/history_during_period",
				start_time: new Date(r).toISOString(),
				end_time: new Date(i).toISOString(),
				entity_ids: or(this.installation),
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			});
			if (t !== this.asking) return;
			this.history = pr(n), this.historyStatus = "ready", this.retry.done("history");
		} catch (e) {
			if (t !== this.asking) return;
			if (this.retry.dropped(e, "history", () => this.askHistory())) {
				this.history || (this.historyStatus = "reconnecting");
				return;
			}
			this.historyStatus = R(e, this.hass?.language);
		}
	}
	shown() {
		let e = this.hass;
		return !e || this.at == null || !this.history ? e : {
			...e,
			states: gr(this.history, this.at, e.states)
		};
	}
	isPast() {
		return this.at != null && this.history != null;
	}
	moveTo(e) {
		this.at = e, e == null && this.live && Date.now() - this.window[1] > 3e5 && this.askHistory();
	}
	showMoment(e) {
		let { start: t, end: n } = ot(this.range, Date.now(), L(this.hass));
		return !this.parts.includes("timeline") || !(e >= t && e <= n) ? !1 : (this.moveTo(e), this.updateComplete.then(() => this.renderRoot?.querySelector("vtherm-smart-boiler-timeline")?.scrollIntoView?.({ block: "center" })), !0);
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	view() {
		let e = this.shown();
		return !e || !this.installation ? null : dl({
			installation: this.installation,
			states: e.states,
			language: F(e),
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state,
			past: this.isPast(),
			reasonText: (e) => X(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, ""),
			blockerText: (e) => X(this.texts, "sensor", "control_state", `state_attributes.blockers.state.${e}`, ""),
			callReasonText: (e) => X(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${e}`, "")
		});
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	open(e) {
		window.history.pushState(null, "", e), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
	}
	link(e) {
		return A`<a
      class="small"
      href=${e.path}
      @click=${(t) => {
			t.button !== 0 || t.ctrlKey || t.metaKey || t.shiftKey || t.altKey || (t.preventDefault(), this.open(e.path));
		}}
      >${e.text}</a
    >`;
	}
	render() {
		let e = this.view();
		if (!e) return M;
		let { status: t, control: n, tiles: r } = e, i = this.at != null, a = n !== null && this.isAdmin && !i, o = this.shown(), s = n ? i ? this.t("control.replay_hint") : n.available ? this.isAdmin ? this.t("control.hint_settings") : this.t("control.admin_only") : this.t("control.unavailable") : "", c = (e) => this.parts.includes(e), l = c("schematic"), u = c("curve"), d = ml(this.range, this.language, (e, t) => this.t(e, t)), f = c("modulation") ? A`<vtherm-smart-boiler-modulation
          ?plain=${this.plain}
          .hass=${o}
          .installation=${this.installation}
          .history=${this.history}
          .from=${this.window[0]}
          .to=${this.window[1]}
          .at=${this.at}
          .status=${this.historyStatus}
          .heading=${d}
          .live=${this.live}
        ></vtherm-smart-boiler-modulation>` : M, p = c("timeline") ? A`<vtherm-smart-boiler-timeline
          ?plain=${this.plain}
          .hass=${this.hass}
          .installation=${this.installation}
          .history=${this.history}
          .from=${this.window[0]}
          .to=${this.window[1]}
          .at=${this.at}
          .status=${this.historyStatus}
          .alone=${this.parts.every((e) => Lf.includes(e))}
          .heading=${d}
          .live=${this.live}
          @at-change=${(e) => this.moveTo(e.detail)}
        ></vtherm-smart-boiler-timeline>` : M;
		return A`
      ${c("status") ? this.statusPart(t, n, r, i, a, s) : M}
      ${l ? A`<div class="row single">
            <vtherm-smart-boiler-schematic
              ?plain=${this.plain}
              .hass=${o}
              .installation=${this.installation}
              .past=${this.isPast()}
            ></vtherm-smart-boiler-schematic>
          </div>` : M}
      ${c("status") ? this.hotWaterPart(i) : M}
      ${u ? A`<div class="row single">
            <vtherm-smart-boiler-curve .hass=${o} .installation=${this.installation}></vtherm-smart-boiler-curve>
          </div>` : M}
      ${this.picker && Lf.some(c) ? A`<vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>` : M}
      ${this.modulationBelow ? [p, f] : [f, p]}
    `;
	}
	statusPart(e, t, n, r, i, a) {
		return A`
      <section class="card hero">
        <div class="status">
          <div
            class="flame ${e.heat}"
            role="img"
            aria-label=${al(e, (e) => this.t(e))}
            title=${al(e, (e) => this.t(e))}
          >
            <svg viewBox="0 0 24 24"><path d=${Rf}></path></svg>
          </div>
          <div class="words">
            <div class="title-row">
              <h2>${e.title}</h2>
              ${r ? A`<span class="chip"
                    >${this.t("control.replay", { time: Nr(this.at, {
			from: this.window[0],
			to: this.window[1],
			live: this.live
		}, this.language, I(this.hass)) })}</span
                  >` : M}
            </div>
            ${e.detail ? A`<p>${e.detail}</p>` : M}
            ${e.water ? A`<p data-water-source>${e.water}</p>` : M}
          </div>
        </div>
        ${t ? A`<div class="control">
              <div class="label">
                <div>${this.t("control.label")}</div>
                <div class="muted small">${a}</div>
              </div>
              <span class="pill ${t.on ? "on" : ""}" role="status">
                ${t.on ? this.t("control.on") : this.t("control.off")}
              </span>
              ${i ? A`<button class="text" @click=${() => this.open(Ff)}>
                    ${this.t("control.settings")}
                  </button>` : M}
            </div>` : M}
      </section>

      ${n.length ? A`<section class="tiles" aria-label=${this.t("panel.title")}>
            <div class="tile-grid" style=${this.tileStyle(n.length)}>
              ${n.map((e) => A`<div class="card tile">
                  <div class="tile-label">${e.label}</div>
                  <div class="tile-value">${e.value}</div>
                  <div class="muted small">${e.detail}</div>
                  ${e.link && this.isAdmin ? this.link(e.link) : M}
                </div>`)}
            </div>
            <vtherm-smart-boiler-vt-thresholds
              .hass=${this.hass}
              .installation=${this.installation}
              .past=${this.isPast()}
            ></vtherm-smart-boiler-vt-thresholds>
          </section>` : M}
    `;
	}
	tileStyle(e) {
		let { tiles: t, half: n, lastHalf: r, lastTwo: i } = zf(e);
		return `--tiles: ${t}; --half: ${n}; --last-half: ${r}; --last-two: ${i}`;
	}
	hotWaterPart(e) {
		return this.installation && Bu(this.installation) ? A`<vtherm-smart-boiler-hot-water
          .hass=${this.hass}
          .states=${this.shown()?.states}
          .installation=${this.installation}
          .replay=${e}
        ></vtherm-smart-boiler-hot-water>` : M;
	}
	static {
		this.styles = o`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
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
    .hero {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 16px 24px;
    }
    .status {
      display: flex;
      align-items: center;
      gap: 16px;
      flex: 999 1 420px;
      min-width: 0;
    }
    .flame {
      width: 54px;
      height: 54px;
      border-radius: 50%;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
      display: flex;
      align-items: center;
      justify-content: center;
      flex: none;
      color: var(--disabled-text-color, #9e9e9e);
    }
    /* Called for heat while the burner is not lit, or called with the burner not seen: the flame in
       the heating colour, outlined; lit: filled, on a warm ground. A burner not seen, with no call,
       is grey as off. */
    .flame.called,
    .flame.called_unknown,
    .flame.burning {
      color: var(--state-climate-heat-color, #ff8100);
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 14%, transparent);
    }
    .flame.burning {
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 24%, transparent);
    }
    .flame.burning svg {
      fill: currentColor;
    }
    .flame svg {
      width: 30px;
      height: 30px;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 600;
    }
    .title-row {
      display: flex;
      align-items: baseline;
      gap: 10px;
      flex-wrap: wrap;
    }
    .chip {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    .words p {
      margin: 4px 0 0;
      color: var(--secondary-text-color);
    }
    .control {
      display: flex;
      flex-wrap: wrap; /* on a phone the button goes below, not past the screen's edge */
      align-items: center;
      gap: 8px 14px;
      flex: 1 1 340px;
      justify-content: flex-end;
      text-align: right;
    }
    .label > div:first-child {
      white-space: nowrap;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .pill {
      flex: none;
      border-radius: 14px;
      padding: 4px 12px;
      font-weight: 600;
      background: var(--disabled-color, #bdbdbd);
      color: var(--text-primary-color, #fff);
    }
    .pill.on {
      background: var(--primary-color);
    }
    button.text {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 12px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      background: transparent;
      color: var(--primary-color);
      flex: none;
    }
    button.text:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: flex-start;
    }
    .row.single > * {
      flex: 1 1 100%;
      min-width: 0;
    }
    /* The tiles fill every row at any width (tileColumns); VT's thresholds below them, a row of
       their own. */
    .tiles {
      display: flex;
      flex-direction: column;
      gap: 12px;
      container: sb-tiles / inline-size;
    }
    .tile-grid {
      display: grid;
      grid-template-columns: repeat(var(--tiles, 6), minmax(0, 1fr));
      gap: 12px;
    }
    @container sb-tiles (max-width: 959px) {
      .tile-grid {
        grid-template-columns: repeat(var(--half, 3), minmax(0, 1fr));
      }
      .tile:last-child {
        grid-column: span var(--last-half, 1);
      }
    }
    @container sb-tiles (max-width: 479px) {
      .tile-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .tile:last-child {
        grid-column: span var(--last-two, 1);
      }
    }
    .tile {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .tile-label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .tile-value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .tile a {
      color: var(--primary-color);
      font-weight: 600;
      text-decoration: none;
      align-self: flex-start;
    }
    .tile a:hover {
      text-decoration: underline;
    }
    .tile a:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
      border-radius: 4px;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-overview") || customElements.define(Pf, Bf);
// src/cards.ts
var Vf = [
	{
		part: "status",
		tag: "vtherm-smart-boiler-status-card",
		size: 4,
		columns: 12
	},
	{
		part: "schematic",
		tag: "vtherm-smart-boiler-schematic-card",
		size: 8,
		columns: 12
	},
	{
		part: "curve",
		tag: "vtherm-smart-boiler-curve-card",
		size: 8,
		columns: 6
	},
	{
		part: "timeline",
		tag: "vtherm-smart-boiler-day-card",
		size: 13,
		columns: 12
	},
	{
		part: "modulation",
		tag: "vtherm-smart-boiler-modulation-card",
		size: 6,
		columns: 6
	}
], Hf = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			load: { state: !0 }
		};
	}
	constructor() {
		super(), this.kind = Vf[0], this.requested = !1, this.retry = new B(this, () => this.hass?.connection), this.load = { kind: "loading" };
	}
	setConfig(e) {}
	getCardSize() {
		return this.kind.size;
	}
	getGridOptions() {
		return {
			columns: this.kind.columns,
			rows: "auto",
			min_columns: 6
		};
	}
	willUpdate() {
		xn(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
	}
	async fetchInstallation() {
		if (this.hass) try {
			let e = _t(await this.hass.callWS({ type: "vtherm_smart_boiler/installation" }));
			this.retry.done("installation"), this.load = {
				kind: "ready",
				installation: e
			};
		} catch (e) {
			if (this.retry.dropped(e, "installation", () => this.fetchInstallation())) return;
			this.load = pt(e).code === "not_running" ? { kind: "not_running" } : {
				kind: "error",
				message: R(e, this.hass?.language)
			};
		}
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	render() {
		let e = this.retry.waiting ? this.t("panel.reconnecting") : "";
		switch (this.load.kind) {
			case "loading": return A`<div class="card note">
          ${this.t("panel.loading")} ${e ? A`<div class="small">${e}</div>` : M}
        </div>`;
			case "not_running": return A`<div class="card note">${this.t("panel.not_running")}</div>`;
			case "error": return A`<div class="card note error" role="alert">${this.t("panel.error", { message: this.load.message })}</div>`;
			case "ready": return A`${e ? A`<div class="note small">${e}</div>` : M}<vtherm-smart-boiler-overview
          .parts=${[this.kind.part]}
          .hass=${this.hass}
          .installation=${this.load.installation}
          @installation-changed=${() => window.setTimeout(() => void this.fetchInstallation(), 3e3)}
        ></vtherm-smart-boiler-overview>`;
		}
		return M;
	}
	static {
		this.styles = o`
    :host {
      display: block;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
    }
    .note {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .small {
      font-size: 14px;
    }
  `;
	}
};
function Uf(e) {
	for (let e of Vf) customElements.get(e.tag) || customElements.define(e.tag, class extends Hf {
		constructor(...t) {
			super(...t), this.kind = e;
		}
		static getStubConfig() {
			return {};
		}
	});
	let t = window;
	t.customCards = t.customCards ?? [];
	for (let n of Vf) {
		if (t.customCards.some((e) => e.type === n.tag)) continue;
		let r = {
			type: n.tag,
			preview: !0
		};
		Object.defineProperties(r, {
			name: {
				enumerable: !0,
				get: () => P(e(), `cards.${n.part}`)
			},
			description: {
				enumerable: !0,
				get: () => P(e(), `cards.${n.part}_detail`)
			}
		}), t.customCards.push(r);
	}
}
Uf(() => document.documentElement.lang || navigator.language);
var Wf = "vtherm-smart-boiler-dashboard-overview", Gf = "vtherm-smart-boiler-dashboard-room", Kf = "vtherm-smart-boiler-dashboard-alarms", qf = "vtherm-smart-boiler-dashboard-boiler-now", Jf = "vtherm-smart-boiler-dashboard-curve", Yf = "vtherm-smart-boiler-dashboard-day", Xf = "vtherm-smart-boiler-dashboard-burner", Zf = "vtherm-smart-boiler-dashboard-use", Qf = "vtherm-smart-boiler-dashboard-analyses", $f = "vtherm-smart-boiler-dashboard-analyses-energy", ep = "vtherm-smart-boiler-dashboard-analyses-diagnostics", tp = "vtherm-smart-boiler-dashboard-journal", np = "vtherm-smart-boiler-dashboard-status", rp = "vtherm-smart-boiler-dashboard-settings", ip = [
	"room",
	"outside",
	"parent",
	"unknown"
], ap = [
	"main_curve",
	"own_curve",
	"fixed"
];
function op(e) {
	let t = e.room_waters;
	if (!Array.isArray(t) || t.length === 0) return null;
	let n = [], r = /* @__PURE__ */ new Set();
	for (let i of t) {
		if (typeof i != "object" || !i) return null;
		let { group: t, choice: a, own_setpoint: o } = i, s = ap.find((e) => e === a);
		if (typeof t != "string" || !s || typeof o != "boolean" || n.some((e) => e.group === t)) return null;
		if (t === "main") {
			if (s !== "main_curve" || o) return null;
			n.push({
				group: t,
				choice: s,
				ownSetpoint: o,
				floor: !1,
				circuits: []
			});
			continue;
		}
		let c = e.circuits.find(({ id: e }) => t === Aa(e) || t === ja(e));
		if (!c) return null;
		let l = t === ja(c.id);
		if (l && s === "main_curve") return null;
		r.add(c), n.push({
			group: t,
			choice: s,
			ownSetpoint: o,
			floor: l,
			circuits: [c]
		});
	}
	return n.map((t) => t.group === "main" ? {
		...t,
		circuits: e.circuits.filter((e) => !r.has(e))
	} : t);
}
function sp(e, t) {
	let n = e.water_source, r = typeof n == "object" && n && !Array.isArray(n) ? Na({ attributes: n }) : null;
	if (!r) return {
		boiler: null,
		noData: !1
	};
	let i = e.calling === null && e.entity_id !== null && r.unknownRooms.includes(e.entity_id);
	if (!t) return {
		boiler: null,
		noData: i
	};
	let a = (e) => r.groups.includes(e.group);
	return t.some((e) => e.ownSetpoint && a(e)) ? {
		boiler: null,
		noData: i
	} : {
		boiler: t.every((e) => e.ownSetpoint) ? "apart" : r.basis === "nobody" ? "nobody" : t.some(a) ? r.basis : "other",
		noData: i
	};
}
var cp = 3e4, lp = 3e5, up = 6e4, dp = /* @__PURE__ */ new Map();
function fp(e, t) {
	dp.set(e, { hiddenUntil: Date.now() + t });
}
function pp(e, t) {
	t.role === "unknown" ? fp(e, lp) : dp.set(e, { zone: t });
}
function mp(e, t = Date.now()) {
	let n = dp.get(e);
	return !(n !== void 0 && "hiddenUntil" in n && t < n.hiddenUntil);
}
function hp(e) {
	if (!(typeof e == "object" && e && ip.includes(e.role) && Array.isArray(e.circuits) && Array.isArray(e.children))) throw new z("zone");
	return e;
}
function gp(e) {
	if (!mp(e)) return { kind: "hidden" };
	let t = dp.get(e);
	return t !== void 0 && "zone" in t ? {
		kind: "zone",
		zone: t.zone
	} : { kind: "loading" };
}
function _p(e) {
	return e ? F(e) : void 0;
}
var vp = class extends N {
	static {
		this.properties = {
			thermostatId: { attribute: !1 },
			narrow: { attribute: !1 },
			shown: { state: !0 }
		};
	}
	static shownFor(e, t = Date.now()) {
		return mp(e, t);
	}
	constructor() {
		super(), this.asking = 0, this.retry = new B(this, () => this.current?.connection), this.thermostatId = "", this.narrow = !1, this.shown = { kind: "loading" };
	}
	get hass() {
		return this.current;
	}
	set hass(e) {
		let t = this.current;
		this.current = e, xn(e), (t === void 0 || _p(t) !== _p(e)) && this.requestUpdate();
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.ask(), cp);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.timer !== void 0 && window.clearInterval(this.timer), this.timer = void 0;
	}
	willUpdate(e) {
		e.has("thermostatId") && (this.shown = gp(this.thermostatId)), this.current && this.thermostatId && this.askedFor !== this.thermostatId && (this.askedFor = this.thermostatId, this.ask());
	}
	async ask() {
		let e = this.current, t = this.thermostatId;
		if (!e || !t) return;
		this.asking += 1;
		let n = this.asking, r = () => n === this.asking && t === this.thermostatId;
		try {
			let n = hp(await e.callWS({
				type: `${Y}/zone`,
				vt_entry_id: t
			}));
			this.retry.done("zone"), pp(t, n), r() && (this.shown = gp(t));
		} catch (n) {
			if (this.retry.dropped(n, "zone", () => this.ask())) return;
			pt(n).code === "not_running" ? (fp(t, up), r() && (this.shown = { kind: "hidden" })) : r() && (this.shown = {
				kind: "error",
				message: R(n, _p(e))
			});
		}
	}
	t(e, t) {
		return P(_p(this.current), `dashboard.widget.room.${e}`, t);
	}
	missing() {
		return A`<span aria-label=${this.t("unavailable")}>—</span>`;
	}
	yesNo(e) {
		return e === null ? this.missing() : this.t(e ? "yes" : "no");
	}
	line(e, t) {
		return A`<div><dt>${e}</dt><dd>${t}</dd></div>`;
	}
	water(e, t) {
		let n = op(e), { boiler: r, noData: i } = sp(e, n), a = (e) => {
			let r = this.t(`${e.floor ? "floor" : "water"}_${e.choice}`), i = (n ?? []).length > 1 ? e.circuits.map(t).join(", ") : "";
			return i ? `${i}: ${r}` : r;
		}, o = (e, t) => A`<div data-line=${e}><dt>${this.t(e)}</dt><dd>${t}</dd></div>`;
		return A`${n ? o("water", A`${n.map((e) => A`<div class="part">${a(e)}</div>`)}`) : M}
    ${r ? o("boiler_water", this.t(`boiler_water_${r}`)) : M}
    ${i ? o("vt_data", this.t("vt_data_none")) : M}`;
	}
	room(e) {
		let t = _p(this.current) ?? "en", n = e.deficit, r = n !== null && n < 0, i = (e, n) => P(t, e, n), a = (e) => lu(e.name, e.control, i), o = e.circuits.map(a).join(", ");
		return A`<dl>
      ${this.line(this.t("calling"), e.held_open === !0 && e.calling !== !0 ? this.t(e.calling === !1 ? "held_open" : "held_open_only") : this.yesNo(e.calling))}
      ${this.line(this.t("counted"), this.t("yes"))}
      ${this.line(this.t("circuit"), o || this.missing())}
      ${this.water(e, a)}
      ${this.line(this.t("critical"), this.yesNo(e.critical))}
      ${this.line(this.t(r ? "above" : "below"), n === null ? this.missing() : jn(Math.abs(n), t))}
      ${this.line(this.t("window"), e.window === null ? this.missing() : this.t(`window_${e.window}`))}
    </dl>`;
	}
	content(e) {
		switch (e.role) {
			case "room": return this.room(e);
			case "outside": return A`<p class="note">${this.t(e.on_purpose ? "outside_on_purpose" : "outside")}</p>`;
			case "parent": return A`<p class="note">${this.t("parent", { names: e.children.join(", ") || "—" })}</p>`;
		}
		return M;
	}
	render() {
		let e = this.shown;
		if (e.kind === "hidden") return M;
		let t = A`<h3>${this.t("title")}</h3>`, n = _p(this.current);
		switch (e.kind) {
			case "loading": return A`${t}<p class="note">${P(n, "panel.loading")}</p>`;
			case "error": return A`${t}
          <p class="note error" role="alert">${P(n, "panel.error", { message: e.message })}</p>`;
			case "zone": return e.zone.role === "unknown" ? M : A`${t}${this.content(e.zone)}`;
		}
		return M;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      padding: 16px;
    }
    h3 {
      margin: 0 0 12px;
      font-size: 1rem;
      font-weight: 600;
    }
    dl {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin: 0;
    }
    /* A label and its value on one line: the label wraps, the value keeps its words whole — a
       short one ("Yes") never breaks inside a word beside a long label (T2). */
    dl > div {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
    }
    dt {
      flex: 1 1 auto;
      min-width: 0;
      color: var(--secondary-text-color);
      overflow-wrap: break-word;
    }
    dd {
      flex: 0 1 auto;
      max-width: 60%;
      margin: 0;
      text-align: end;
      overflow-wrap: break-word;
    }
    .note {
      margin: 0;
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-dashboard-room") || customElements.define(Gf, vp);
// src/journal-view.ts
var yp = "vtherm-smart-boiler-journal", bp = 6e4, xp = 100, Sp = 12, Cp = 1e3, wp = 64, Tp = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			texts: { attribute: !1 },
			chart: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 },
			range: { state: !0 },
			zoom: { state: !0 },
			groups: { state: !0 },
			hovered: { state: !0 },
			selection: { state: !0 },
			limit: { state: !0 },
			unfolded: { state: !0 },
			optionTexts: { state: !0 }
		};
	}
	constructor() {
		super(), this.optionTextsFor = "", this.retry = new B(this, () => this.hass?.connection), this.now = Date.now(), this.texts = null, this.chart = !0, this.answer = null, this.error = "", this.range = tt, this.zoom = null, this.groups = new Set(oi), this.hovered = "", this.selection = null, this.limit = xp, this.unfolded = /* @__PURE__ */ new Set(), this.optionTexts = null;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchJournal(), bp);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	firstUpdated() {
		this.fetchJournal();
	}
	willUpdate() {
		this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0);
		let e = this.hass;
		e?.loadBackendTranslation && this.optionTextsFor !== e.language && (this.optionTextsFor = e.language, e.loadBackendTranslation("options", Y).then((e) => this.optionTexts = e, () => this.optionTexts = null));
	}
	async fetchJournal() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/journal" });
			gt(e, "entries"), this.answer = e, this.now = Date.now(), this.error = "", this.retry.done("journal");
		} catch (e) {
			if (this.retry.dropped(e, "journal", () => this.fetchJournal())) return;
			this.error = this.t("journal.error", { message: R(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	known(e, t) {
		let n = this.t(e, t);
		return n === e ? null : n;
	}
	get language() {
		return F(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	shownWindow() {
		if (this.zoom) return this.zoom;
		let { start: e, end: t } = ot(this.range, this.now, L(this.hass), 14);
		return [e, t];
	}
	pickRange(e) {
		(!st(e, this.range) || this.zoom) && (this.range = e, this.zoom = null, this.limit = xp, this.now = Date.now());
	}
	toggle(e) {
		let t = new Set(this.groups);
		t.has(e) ? t.delete(e) : t.add(e), this.groups = t, this.limit = xp;
	}
	reasons(e) {
		return (e ?? []).map((e) => X(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, e)).join(", ");
	}
	alarmName(e) {
		let t = e ?? "", n = this.hass?.states[this.installation?.entities[t] ?? ""]?.attributes.friendly_name;
		return X(this.texts, "binary_sensor", t, "name", typeof n == "string" ? n : t);
	}
	finding(e, t) {
		return typeof t != "string" || !t ? null : fs(this.texts, e ?? "", t) ?? this.known(`why.finding_${t}`) ?? (X(this.texts, "binary_sensor", e ?? "", `state_attributes.status.state.${t}`, "") || t);
	}
	about(e) {
		return e ? this.known(`journal.about_${e}`) : null;
	}
	water(e) {
		return K(e, this.language);
	}
	circuitName(e) {
		let t = this.installation?.circuits, n = Array.isArray(t) ? t.find((t) => t?.id === e) : void 0;
		return n && typeof n.name == "string" && n.name.trim() ? lu(n.name, n.control, (e, t) => this.t(e, t)) : typeof e == "string" && e.trim() ? e : this.t("journal.mixing_circuit_unknown");
	}
	ofCircuit(e, t) {
		return this.t("journal.mixing_circuit", {
			circuit: this.circuitName(e),
			text: t
		});
	}
	ofRoom(e, t) {
		let n = typeof e == "string" ? e.trim() : "";
		if (!n) return t;
		let r = this.hass?.states[n]?.attributes?.friendly_name, i = [this.installation?.room_names?.[n], r].find((e) => typeof e == "string" && e.trim() !== "") ?? n;
		return this.t("journal.valve_hold_room", {
			room: i,
			text: t
		});
	}
	temperature(e) {
		return typeof e == "number" && Number.isFinite(e) ? e : null;
	}
	seconds(e) {
		return typeof e == "number" && Number.isFinite(e) && e >= 0 ? e : null;
	}
	optionLabel(e) {
		let t = this.optionTexts;
		if (!t) return "";
		for (let n of hi) {
			let r = t(`component.${Y}.options.step.${n}.data.${e}`);
			if (r) return r;
		}
		let n = /^(water|mixing|floor)_(slope|shift)$/.exec(e);
		if (!n) return this.known(`curve.param.${e}`) ?? "";
		let r = this.optionLabel(n[1] === "floor" ? "floor_choice" : "water_choice");
		return r ? this.t("curve.param_mixing", {
			name: r,
			param: this.t(`curve.param.${n[2]}`)
		}) : "";
	}
	changeText(e) {
		let t = gi(e.field, (e) => this.known(`journal.section_${e}`), (e) => this.optionLabel(e));
		if (e.redacted) return this.t("journal.change_redacted", { field: t });
		let n = {
			t: (e) => this.t(e),
			language: this.language
		};
		return this.t("journal.change", {
			field: t,
			before: mi(e.field, e.before, e.unit, n),
			after: mi(e.field, e.after, e.unit, n)
		});
	}
	entryText(e) {
		switch (e.kind) {
			case "call_off": {
				let t = e.reasons?.[0], n = t ? X(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${t}`, t) : "";
				return {
					title: this.t("journal.call_off"),
					detail: n
				};
			}
			case "water": return {
				title: e.previous == null ? this.t("journal.water_first", { value: this.water(e.value) }) : this.t("journal.water", {
					value: this.water(e.value),
					previous: this.water(e.previous)
				}),
				detail: this.reasons(e.reasons)
			};
			case "circuit_need": return {
				title: this.t("journal.circuit_need", { value: this.water(e.value) }),
				detail: this.reasons(e.reasons)
			};
			case "alarm_on": {
				let t = e.since == null ? null : Ai(e.since * 1e3, this.language, I(this.hass)), n = e.cause === "still_on" ? t ? this.t("journal.still_on_since", { since: t }) : this.t("journal.still_on") : this.t(e.level === "warning" ? "journal.raised_warning" : "journal.raised_alarm"), r = this.finding(e.subject, e.reasons?.[0]) ?? this.about(e.subject);
				return {
					title: this.alarmName(e.subject),
					detail: [n, r].filter(Boolean).join(" · ")
				};
			}
			case "alarm_changed": {
				let t = (e) => this.known(`journal.level_${e ?? "alarm"}`) ?? e ?? "", n = [];
				e.was_level !== e.level && n.push(this.t("journal.changed", {
					from: t(e.was_level),
					to: t(e.level)
				}));
				let r = (e) => typeof e == "string" ? e : null, i = r(e.was_reason), a = r(e.reasons?.[0]);
				if (i !== a) {
					let t = (t) => this.finding(e.subject, t) ?? this.t("journal.no_finding");
					n.push(this.t("journal.changed", {
						from: t(i),
						to: t(a)
					}));
				}
				return {
					title: this.alarmName(e.subject),
					detail: n.join(" · ") || this.t("journal.changed_plain")
				};
			}
			case "alarm_off": {
				let t = e.cause ? this.known(`journal.ended_${e.cause}`) : null, n = typeof e.duration == "number" ? this.t("journal.lasted", { duration: ki(e.duration, this.words) }) : "", r = this.finding(e.subject, e.reasons?.[0]);
				return {
					title: this.alarmName(e.subject),
					detail: [
						t ?? this.t("journal.cleared"),
						n,
						r ? this.t("journal.last_found", { finding: r }) : ""
					].filter(Boolean).join(" · ")
				};
			}
			case "started":
			case "stopped": {
				let t = e.cause ? this.known(`journal.${e.kind}_${e.cause}`) ?? "" : "";
				return {
					title: this.t(`journal.${e.kind}`),
					detail: t
				};
			}
			case "settings": {
				let t = this.t(e.subject === "page" ? "journal.settings_page" : "journal.settings"), n = ui(e), r = (e.reasons ?? []).map((e) => this.known(`journal.section_${e}`) ?? e);
				if (n?.length) {
					let e = n.slice(0, Sp).map((e) => this.changeText(e));
					return n.length > Sp && e.push(this.t("journal.changes_more", { count: String(n.length - Sp) })), {
						title: t,
						detail: e.join(" · ")
					};
				}
				return r.length ? {
					title: t,
					detail: r.join(", ")
				} : {
					title: t,
					detail: n ? this.t("journal.settings_unchanged") : ""
				};
			}
			case "hot_water_request": return {
				title: this.t("journal.hot_water_request"),
				detail: ""
			};
			case "hot_water_request_end": {
				let t = typeof e.since == "number" && Number.isFinite(e.since) ? e.since : null, n = this.seconds(e.duration), r = t == null ? null : this.seconds(e.at - t), i = e.cause ?? "", a = this.known(`journal.request_end_${i}`, { waited: r == null ? "—" : ki(r, this.words) }) ?? i, o = i === "charge_started" && n != null ? this.t("journal.lasted", { duration: ki(n, this.words) }) : "", s = t == null ? "" : this.t("journal.asked_at", { time: Ai(t * 1e3, this.language, I(this.hass)) });
				return {
					title: this.t("journal.hot_water_request_end"),
					detail: [o ? `${a} ${o}` : a, s].filter(Boolean).join(" · ")
				};
			}
			case "interface_restart": {
				let t = this.seconds(e.duration);
				return {
					title: this.t("journal.interface_restart"),
					detail: t == null ? this.t("journal.commands_not_sent") : this.t("journal.commands_again", { duration: ki(t, this.words) })
				};
			}
			case "vt_off_hold": {
				let t = this.seconds(e.value), n = this.seconds(e.previous), r = (e) => this.t("why.duration_s", { s: String(Math.round(e)) }), i = e.reasons?.[0], a = i ? this.known(`journal.vt_off_hold_${i}`) : null, o = n == null ? "" : this.t("journal.vt_off_hold_was", { previous: r(n) });
				return {
					title: t == null ? this.t("journal.vt_off_hold_plain") : t === 0 ? this.t("journal.vt_off_hold_at_once") : this.t("journal.vt_off_hold", { value: r(t) }),
					detail: [o, a ?? ""].filter(Boolean).join(" · ")
				};
			}
			case "mixing_target": {
				let t = this.temperature(e.value), n = this.temperature(e.previous), r = t == null ? this.t("journal.mixing_target_plain") : n == null ? this.t("journal.mixing_target_first", { value: this.water(t) }) : this.t("journal.mixing_target", {
					value: this.water(t),
					previous: this.water(n)
				});
				return {
					title: this.ofCircuit(e.subject, r),
					detail: this.t("journal.mixing_target_detail")
				};
			}
			case "mixing_closed": {
				let t = e.cause ? this.known(`journal.mixing_closed_${e.cause}`) : null;
				return {
					title: this.ofCircuit(e.subject, this.t("journal.mixing_closed")),
					detail: t ?? ""
				};
			}
			case "cutoff_start":
			case "cutoff_end": {
				let t = (e) => {
					let t = this.temperature(e);
					return ko(t) ? t : null;
				}, n = t(e.value), r = t(e.threshold), i = n == null ? "" : r == null ? this.t("journal.cutoff_outdoors", { value: this.water(n) }) : this.t("journal.cutoff_figures", {
					value: this.water(n),
					threshold: this.water(r)
				}), a = e.kind === "cutoff_end" && e.cause ? this.known(`journal.cutoff_end_${e.cause}`) : null, o = e.reasons?.[0], s = o ? X(this.texts, "sensor", "control_state", `state_attributes.outdoor_source.state.${o}`, "") : "";
				return {
					title: this.t(`journal.${e.kind}`),
					detail: [
						a ?? "",
						i,
						s
					].filter(Boolean).join(" · ")
				};
			}
			case "valves_held":
			case "valves_held_end": {
				let t = (e) => typeof e == "number" && Number.isFinite(e) && e >= 0 ? e : null, n = t(e.value), r = t(e.threshold), i = n == null || e.cause === "small_rooms" ? "" : r == null ? this.t("journal.valves_held_sum", { value: G(n, this.language, 0) }) : this.t("journal.valves_held_figures", {
					value: G(n, this.language, 0),
					threshold: G(r, this.language, 0)
				}), a = e.cause === "too_closed" || e.cause === "small_rooms" || e.cause === "not_known" ? this.known(`journal.valves_held_${e.cause}`) : null, o = e.kind === "valves_held_end" ? this.seconds(e.duration) : null, s = o == null ? "" : this.t("journal.valves_held_for", { duration: ki(o, this.words) });
				return {
					title: this.t(`journal.${e.kind}`),
					detail: [
						a ?? "",
						i,
						s
					].filter(Boolean).join(" · ")
				};
			}
			case "valve_hold":
			case "valve_hold_end": {
				let t = e.kind === "valve_hold_end" && e.cause ? this.known(`journal.valve_hold_end_${e.cause}`) : null;
				return {
					title: this.ofRoom(e.subject, this.t(`journal.${e.kind}`)),
					detail: t ?? ""
				};
			}
			case "lowest_water_found":
			case "probe_not_followed": {
				let t = this.temperature(e.value), n = this.temperature(e.previous), r = t == null ? "" : n == null ? this.t("journal.boiler_shows", { value: this.water(t) }) : this.t("journal.boiler_shows_asked", {
					value: this.water(t),
					asked: this.water(n)
				});
				return {
					title: this.t(`journal.${e.kind}`),
					detail: r
				};
			}
			case "building_reset":
			case "building_restored": {
				let t = e.subject === "loss_coefficient" || e.subject === "heating_threshold" ? e.subject : "", n = t ? this.t(`journal.building_of.${t}`) : this.t("journal.building_unknown"), r = {
					t: (e) => this.t(e),
					language: this.language
				}, i = e.kind === "building_reset" ? typeof e.value == "number" && Number.isFinite(e.value) ? this.t("journal.building_was", { value: pi(e.value, t === "heating_threshold" ? "°C" : "kW/K", r) }) : this.t("journal.building_was_none") : "", a = typeof e.user_name == "string" ? e.user_name.trim() : "", o = this.isAdmin ? a ? this.t("journal.building_by", { user: a }) : typeof e.user_name == "string" ? this.t("journal.building_by_removed") : this.t("journal.building_by_automation") : "";
				return {
					title: this.t(`journal.${e.kind}`, { value: n }),
					detail: [i, o].filter(Boolean).join(" · ")
				};
			}
			default: return {
				title: this.t(`journal.${e.kind}`),
				detail: this.reasons(e.reasons)
			};
		}
	}
	get words() {
		return {
			language: this.language,
			timeZone: I(this.hass),
			t: (e, t) => this.t(e, t)
		};
	}
	toggleWhy(e) {
		let t = Vi(e), n = new Set(this.unfolded);
		n.has(t) ? n.delete(t) : n.add(t), this.unfolded = n;
	}
	showOnChart(e) {
		this.dispatchEvent(new CustomEvent("show-moment", {
			detail: e.at * 1e3,
			bubbles: !0,
			composed: !0
		}));
	}
	whyPart(e, t, n) {
		let r = this.words, { told: i, rule: a } = Ni(t), o = Pi(t), s = t.starts ?? [], c = Fi(t), l = (e) => e.map((e) => A`<tr>
          <th scope="row">${Oi(e, r)}</th>
          <td>${Mi(e, r, t.rows)}</td>
        </tr>`);
		return A`<div class="why" id=${n}>
      <table class="facts">
        <tbody>
          ${l(i)}
        </tbody>
      </table>
      ${t.rows.length ? A`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.rooms")}>
            <table class="rooms">
              <caption>
                ${this.t("why.rooms")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.room")}</th>
                  ${o.map((e) => A`<th scope="col">${this.t(`why.${e}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${t.rows.map((e) => A`<tr class=${zi(e) ? "out" : ""}>
                    <th scope="row">${e.label || e.key}</th>
                    ${o.map((n) => {
			let i = Li(e, n);
			return A`<td class=${n}>${i ? Mi(i, r, t.rows) : "—"}</td>`;
		})}
                  </tr>`)}
              </tbody>
            </table>
          </div>` : M}
      ${t.cut ? A`<p class="muted small">${this.t("why.cut", { count: String(t.cut) })}</p>` : M}
      ${s.length ? A`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.starts")}>
            <table class="rooms starts">
              <caption>
                ${this.t("why.starts")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.at")}</th>
                  ${c.map((e) => A`<th scope="col">${this.t(`why.${e}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${s.map((e) => A`<tr>
                    <th scope="row">${Ii(e, r)}</th>
                    ${c.map((t) => {
			let n = Li(e, t);
			return A`<td class=${t}>${n ? Mi(n, r) : "—"}</td>`;
		})}
                  </tr>`)}
              </tbody>
            </table>
          </div>` : M}
      ${t.starts_cut ? A`<p class="muted small">${this.t("why.starts_cut", { count: String(t.starts_cut) })}</p>` : M}
      ${a.length ? A`<table class="facts rule">
            <caption>
              ${this.t("why.rule")}
            </caption>
            <tbody>
              ${l(a)}
            </tbody>
          </table>` : M}
      ${this.chart && Bi(e, Date.now()) ? A`<button class="link to-chart" @click=${() => this.showOnChart(e)}>${this.t("why.show_on_chart")}</button>` : M}
    </div>`;
	}
	when(e) {
		let t = e.at * 1e3, n = I(this.hass);
		return `${Dr(t, this.language, n)} ${q(t, this.language, n)}`;
	}
	share(e, [t, n]) {
		return (e - t) / (n - t) * 100;
	}
	spanStyle(e, t) {
		return Mr(e.start, e.end, t[0], t[1]);
	}
	marker(e, t, n) {
		let { title: r, detail: i } = this.entryText(e);
		return A`<span
      class="marker ${n}"
      style="left: ${this.share(e.at * 1e3, t).toFixed(3)}%"
      title=${`${this.when(e)} — ${r}${i ? ` (${i})` : ""}`}
    ></span>`;
	}
	fraction(e) {
		let t = e.currentTarget.getBoundingClientRect();
		return Math.min(1, Math.max(0, (e.clientX - t.left) / t.width));
	}
	down(e) {
		if (e.button !== 0) return;
		e.currentTarget.setPointerCapture?.(e.pointerId);
		let t = this.fraction(e);
		this.selection = [t, t];
	}
	move(e, t, n) {
		let r = this.fraction(e);
		this.selection &&= [this.selection[0], r];
		let i = n[0] + r * (n[1] - n[0]), a = (n[1] - n[0]) * .015, o = null;
		for (let e of t) {
			let t = Math.abs(e.at * 1e3 - i);
			t <= a && (!o || t < Math.abs(o.at * 1e3 - i)) && (o = e);
		}
		if (o) {
			let { title: e, detail: t } = this.entryText(o);
			this.hovered = `${this.when(o)} — ${e}${t ? ` (${t})` : ""}`;
		} else this.hovered = "";
	}
	up(e) {
		let t = this.selection;
		if (this.selection = null, !t) return;
		let [n, r] = [Math.min(...t), Math.max(...t)], i = e[0] + n * (e[1] - e[0]), a = e[0] + r * (e[1] - e[0]);
		r - n >= .02 && a - i >= 6e5 && (this.zoom = [i, a], this.limit = xp);
	}
	lanes(e, t) {
		let [n, r] = t, i = e.filter((e) => e.at * 1e3 >= n && e.at * 1e3 <= r), a = bi(e, n, r), o = yi(e, n, r), s = Si(e, n, r), c = [...new Set(s.map((e) => e.subject))].sort(), l = Math.max(1, Math.min(4, c.length)), u = Ci(e, n, r), [d, f] = Ei(u), p = (e) => (e - n) / (r - n) * Cp, m = (e) => 60 - (e - d) / (f - d) * 56, h = "", g = null;
		for (let [e, t] of u) t == null ? g = null : (h += g == null ? `M${p(e).toFixed(1)},${m(t).toFixed(1)}` : `H${p(e).toFixed(1)}V${m(t).toFixed(1)}`, g = t);
		let _ = this.offsetWidth > 0 && this.offsetWidth < 600, v = Ti(n, r, this.language, _, I(this.hass)), y = this.selection, b = i.filter((e) => this.groups.has(ci(e)));
		return A`<div class="chart">
      <div class="labels" aria-hidden="true">
        <div class="label lane-control">${this.t("journal.lane_control")}</div>
        <div class="label lane-call">${this.t("journal.lane_call")}</div>
        <div class="label lane-water">
          ${this.t("journal.lane_water")}
          <span class="muted small"
            >${G(Cn(d), this.language, 0)}–${K(f, this.language, 0)}</span
          >
        </div>
        <div class="label lane-alarm" style="height: ${l * 12 + 12}px">${this.t("journal.lane_alarm")}</div>
        <div class="label lane-settings">${this.t("journal.lane_settings")}</div>
      </div>
      <div
        class="tracks"
        role="img"
        aria-label=${this.t("journal.summary", {
			count: String(i.length),
			calls: String(o.length),
			alarms: String(s.length)
		})}
        @pointerdown=${(e) => this.down(e)}
        @pointermove=${(e) => this.move(e, b, t)}
        @pointerup=${() => this.up(t)}
        @pointercancel=${() => this.selection = null}
        @pointerleave=${() => this.hovered = ""}
      >
        ${v.map((e) => A`<span class="grid" style="left: ${this.share(e.t, t).toFixed(3)}%"></span>`)}
        <div class="track lane-control">
          ${a.map((e) => A`<span class="span control ${e.open ? "open" : ""}" style=${this.spanStyle(e, t)}></span>`)}
          ${this.groups.has("control") ? i.filter((e) => ci(e) === "control").map((e) => this.marker(e, t, e.kind)) : M}
        </div>
        <div class="track lane-call">
          ${o.map((e) => A`<span class="span call" style=${this.spanStyle(e, t)}></span>`)}
          ${this.groups.has("call") ? i.filter((e) => e.kind === "hot_water_request" || e.kind === "hot_water_request_end").map((e) => this.marker(e, t, e.kind === "hot_water_request" ? "request" : "request end")) : M}
        </div>
        <div class="track lane-water">
          <svg viewBox="0 0 ${Cp} ${wp}" preserveAspectRatio="none" aria-hidden="true">
            ${h ? j`<path class="water" d=${h}></path>` : M}
          </svg>
          ${this.groups.has("water") ? i.filter((e) => e.kind === "circuit_need").map((e) => this.marker(e, t, "need")) : M}
          ${this.groups.has("water") ? i.filter((e) => e.kind === "mixing_target").map((e) => this.marker(e, t, "mixing")) : M}
        </div>
        <div class="track lane-alarm" style="height: ${l * 12 + 12}px">
          ${s.map(({ subject: e, level: n, span: r }) => {
			let i = Math.min(l - 1, c.indexOf(e));
			return A`<span
              class="span alarm ${n}"
              style="${this.spanStyle(r, t)}; top: ${6 + i * 12}px"
              title=${this.alarmName(e)}
            ></span>`;
		})}
        </div>
        <div class="track lane-settings">
          ${this.groups.has("settings") ? i.filter((e) => e.kind === "settings").map((e) => this.marker(e, t, "settings")) : M}
        </div>
        ${y ? A`<span
              class="selection"
              style="left: ${(Math.min(...y) * 100).toFixed(3)}%; width: ${(Math.abs(y[1] - y[0]) * 100).toFixed(3)}%"
            ></span>` : M}
      </div>
      <div></div>
      <div class="xaxis" aria-hidden="true">
        ${v.map((e) => A`<span class="tick" style=${Ar(this.share(e.t, t))}>${e.label}</span>`)}
      </div>
    </div>`;
	}
	render() {
		if (!this.hass || !this.installation) return M;
		let e = this.answer, t = e?.entries ?? [], n = this.shownWindow(), r = wi(t, n[0], n[1], this.groups), i = new Map(oi.map((e) => [e, 0]));
		for (let e of t) {
			let t = e.at * 1e3;
			t >= n[0] && t <= n[1] && i.set(ci(e), (i.get(ci(e)) ?? 0) + 1);
		}
		let a = this.language, o = this.zoom ? this.t("journal.zoomed", {
			from: `${Dr(n[0], a, I(this.hass))} ${q(n[0], a, I(this.hass))}`,
			to: `${Dr(n[1], a, I(this.hass))} ${q(n[1], a, I(this.hass))}`
		}) : "";
		return A`
      <vtherm-smart-boiler-range
        .hass=${this.hass}
        .range=${this.range}
        .presets=${et}
        .keep=${14}
        @range-changed=${(e) => {
			e.stopPropagation(), this.pickRange(e.detail);
		}}
      ></vtherm-smart-boiler-range>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.title")}</h3>
        </div>
        <p class="muted small">
          ${this.zoom ? A`${o} <button class="link" @click=${() => this.zoom = null}>${this.t("journal.unzoom")}</button>` : this.t("journal.hint", {
			days: String(e?.days ?? 14),
			max: G(e?.max ?? 2e3, a, 0)
		})}
        </p>
        ${this.retry.waiting ? A`<p class="muted small">${this.t("panel.reconnecting")}</p>` : M}
        ${this.error ? A`<p class="error" role="alert">${this.error}</p>` : e ? A`${this.lanes(t, n)}
                <p class="hover small" aria-live="polite">${this.hovered || "\xA0"}</p>` : M}
      </section>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.list")}</h3>
          <div class="filters" role="group" aria-label=${this.t("journal.filter")}>
            ${oi.map((e) => A`<button
                class="chip ${e} ${this.groups.has(e) ? "on" : ""}"
                aria-pressed=${this.groups.has(e) ? "true" : "false"}
                @click=${() => this.toggle(e)}
              >
                <i class="dot ${e}"></i>${this.t(`journal.group_${e}`)}
                <span class="count">${i.get(e) ?? 0}</span>
              </button>`)}
          </div>
        </div>
        ${e ? r.length === 0 ? A`<p class="muted">${this.t("journal.empty")}</p>` : A`<ol class="list">
                ${r.slice(0, this.limit).map((e, t) => {
			let { title: n, detail: r } = this.entryText(e), i = ci(e), a = e.kind === "alarm_on" || e.kind === "alarm_changed" ? e.level === "warning" ? "warning" : "alarm" : "", o = e.why, s = o != null && this.unfolded.has(Vi(e)), c = `why-${t}`, l = A`<span>${n}</span>
                    ${r ? A`<span class="muted small">${r}</span>` : M}`;
			return A`<li class="item">
                    <time class="muted small" datetime=${(/* @__PURE__ */ new Date(e.at * 1e3)).toISOString()}>${this.when(e)}</time>
                    <i class="dot ${i} ${a} ${e.kind === "alarm_off" ? "cleared" : ""}" aria-hidden="true"></i>
                    <span class="what">
                      ${o ? A`<button
                            class="unfold"
                            aria-expanded=${s ? "true" : "false"}
                            aria-controls=${c}
                            @click=${() => this.toggleWhy(e)}
                          >
                            ${l}
                            <span class="hint"
                              >${this.t(s ? "why.hide" : "why.show")}<i
                                class="chevron ${s ? "open" : ""}"
                                aria-hidden="true"
                              ></i
                            ></span>
                          </button>` : l}
                      ${o && s ? this.whyPart(e, o, c) : M}
                    </span>
                  </li>`;
		})}
              </ol>
              ${r.length > this.limit ? A`<button class="more" @click=${() => this.limit += xp}>
                    ${this.t("journal.more", { count: String(r.length - this.limit) })}
                  </button>` : M}` : M}
      </section>
    `;
	}
	static {
		this.styles = o`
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
      height: ${wp}px;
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
};
customElements.get("vtherm-smart-boiler-journal") || customElements.define(yp, Tp);
// node_modules/@vtherm/dashboard-sdk/dist/ha-controls.js
var Ep = [
	"ha-selector",
	"ha-switch",
	"ha-button",
	"ha-icon",
	"ha-alert",
	"ha-card",
	"ha-dialog",
	"ha-expansion-panel",
	"ha-service-picker",
	"ha-data-table",
	"ha-list-base",
	"ha-list-item-button",
	"ha-progress-button"
], Dp = /* @__PURE__ */ new Set([
	"ha-progress-button",
	"ha-list-base",
	"ha-list-item-button"
]), Op = () => Ep.filter((e) => !Dp.has(e)), kp = ["ha-spinner", "ha-circular-progress"], Ap = [
	"home-assistant",
	"home-assistant-main",
	"partial-panel-resolver"
], jp;
function Mp(e = customElements) {
	let t = [...Ep, ...kp], n = Object.fromEntries(t.map((t) => [t, e.get(t) !== void 0]));
	return {
		loaded: n["ha-selector"],
		defined: n,
		spinner: kp.find((e) => n[e])
	};
}
var Np = (e) => Op().every((t) => e.defined[t]) && e.spinner !== void 0, Pp = (e) => new Promise((t) => setTimeout(t, e));
async function Fp(e) {
	try {
		let t = document.createElement("partial-panel-resolver");
		if (typeof t.getRoutes != "function") return;
		await t.getRoutes([{
			component_name: "config",
			url_path: "a"
		}]).routes?.a?.load?.(), await e.whenDefined("ha-panel-config"), await document.createElement("ha-panel-config").routerOptions?.routes?.automation?.load?.();
	} catch {}
}
async function Ip(e, t) {
	let n = Mp(e);
	if (Np(n) || !Ap.some((t) => e.get(t) !== void 0)) return n;
	let r = Op().filter((e) => !n.defined[e]), i = Promise.all(r.map((t) => e.whenDefined(t)));
	return await Promise.race([i, Pp(t)]), Mp(e).loaded || (await Fp(e), await Promise.race([e.whenDefined("ha-selector"), Pp(t / 2)])), Mp(e);
}
function Lp(e = {}) {
	return jp ??= Ip(e.registry ?? customElements, e.timeout ?? 1e4), jp;
}
// src/dashboard/settings-status.ts
var Rp = Symbol.for("vtherm_smart_boiler.settings.status");
function zp(e) {
	globalThis[Rp] = e;
}
// src/settings.ts
var Bp = "vtherm_smart_boiler/settings", Vp = "vtherm_smart_boiler/settings/save", Hp = "level", Up = "level", Wp = "advanced", Gp = "simple", Kp = "add_circuit", qp = [
	{
		id: "boiler",
		items: [
			Hp,
			"connection",
			"interface",
			"wired_thermostat"
		]
	},
	{
		id: "heating",
		items: [
			"heating",
			/^circuit_\d+$/,
			Kp
		]
	},
	{
		id: "hot_water",
		items: ["hot_water"]
	},
	{
		id: "safety",
		items: ["faults", "gas_power"]
	},
	{
		id: "control",
		items: [
			"mode",
			"room_limits",
			"control",
			"control_curve",
			"control_behaviour",
			"control_alarms"
		]
	},
	{
		id: "other",
		items: []
	}
];
function Jp(e) {
	return qp.find((t) => t.items.some((t) => typeof t == "string" ? t === e : t.test(e)))?.id ?? "other";
}
function Yp(e) {
	return qp.map((t) => {
		let n = e.filter((e) => Jp(e.item) === t.id), r = n.filter((e) => e.item !== Kp), i = "ok";
		return r.some((e) => e.state === "missing") ? i = "missing" : (r.length === 0 || r[0].state === "off") && (i = "off"), {
			id: t.id,
			items: n,
			state: i
		};
	}).filter((e) => e.id !== "other" || e.items.length > 0);
}
function Xp(e) {
	return e.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
}
function Zp(e, t, n) {
	let r = Xp(n);
	return !r || Xp(e.label).includes(r) ? t.fields : t.fields.filter((e) => Xp(`${e.label} ${e.helper}`).includes(r));
}
function Qp(e, t) {
	return e.forms.some((n) => Zp(e, n, t).length > 0) || Xp(e.label).includes(Xp(t));
}
function $p(e) {
	let t = {};
	for (let n of e) {
		t[n.item] = {};
		for (let e of n.forms) t[n.item][e.step_id] = { ...e.values };
	}
	return t;
}
function em(e, t) {
	let n = (e) => e == null || e === "";
	return n(e) && n(t) ? !0 : JSON.stringify(e) === JSON.stringify(t);
}
function tm(e, t, n) {
	return t ? e.fields.some((e) => !em(t[e.name], (n ?? {})[e.name])) : !1;
}
function nm(e, t, n) {
	return e.filter((e) => e.forms.some((r) => tm(r, t[e.item]?.[r.step_id], n[e.item]?.[r.step_id]))).map((e) => e.item);
}
function rm(e, t) {
	let n = {};
	for (let r of e.forms) {
		let i = t[e.item]?.[r.step_id] ?? {};
		n[r.step_id] = Object.fromEntries(r.fields.map((e) => [e.name, i[e.name] ?? null]));
	}
	return n;
}
function im(e) {
	return Object.fromEntries(e.map((e) => [e.item, Object.fromEntries(e.forms.map((e) => [e.step_id, e.fields.map((e) => e.name)]))]));
}
function am(e, t, n) {
	let r = e[t]?.[n.step_id] ?? [], i = [...r, ...n.fields.map((e) => e.name).filter((e) => !r.includes(e))];
	return {
		...e,
		[t]: {
			...e[t] ?? {},
			[n.step_id]: i
		}
	};
}
function om(e) {
	let t = e.selector?.select;
	return !t || t.multiple !== !0 || !Array.isArray(t.options) ? null : t.options.map((e) => typeof e == "object" && e && "value" in e ? String(e.value) : String(e));
}
function sm(e, t) {
	let n = e.selector?.select;
	if (!n || !Array.isArray(n.options)) return null;
	for (let e of n.options) {
		if (typeof e != "object" || !e) continue;
		let n = e;
		if (String(n.value) === String(t) && typeof n.label == "string" && n.label !== "") return n.label;
	}
	return null;
}
function cm(e, t) {
	let n = {};
	for (let r of e) if (t.includes(r.item)) for (let e of r.forms) for (let t of e.fields) {
		let i = om(t);
		i !== null && (n[r.item] ??= {}, n[r.item][e.step_id] ??= {}, n[r.item][e.step_id][t.name] = i);
	}
	return n;
}
function lm(e) {
	if (e.selector) return e.selector;
	switch (e.type) {
		case "string": return { text: {} };
		case "boolean": return { boolean: {} };
		case "integer":
		case "float": return { number: {
			mode: "box",
			step: e.type === "integer" ? 1 : "any",
			...e.valueMin === void 0 ? {} : { min: e.valueMin },
			...e.valueMax === void 0 ? {} : { max: e.valueMax }
		} };
		case "select": return { select: { options: (Array.isArray(e.options) ? e.options : []).map((e) => Array.isArray(e) ? {
			value: e[0],
			label: String(e[1])
		} : {
			value: e,
			label: String(e)
		}) } };
		default: return;
	}
}
function um(e, t) {
	let n = e.forms.findIndex((e) => e.step_id === t.step_id), r = n < 0 ? [...e.forms, t] : e.forms.map((e, r) => r === n ? t : e);
	return {
		...e,
		forms: r
	};
}
function dm(e, t) {
	let n = e.form?.step_id;
	return n && t.some((e) => e.item === n) ? n : e.item;
}
function fm(e) {
	let t = e.filter((e) => e.item !== "add_circuit" && e.state === "missing");
	return t.length === 0 ? { kind: "complete" } : {
		kind: "incomplete",
		missing: t.reduce((e, t) => e + Math.max(1, t.missing), 0)
	};
}
// src/settings-view.ts
var pm = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { attribute: !1 },
			values: { attribute: !1 },
			errors: { attribute: !1 },
			proposeChanges: { attribute: !1 },
			draft: { attribute: !1 },
			load: { state: !0 },
			controls: { state: !0 },
			items: { state: !0 },
			drafts: { state: !0 },
			query: { state: !0 },
			opened: { state: !0 },
			saving: { state: !0 },
			note: { state: !0 },
			pending: { state: !0 }
		};
	}
	constructor() {
		super(), this.refetchMs = 2e3, this.read = {}, this.shownByStop = /* @__PURE__ */ new Set(), this.seen = {}, this.confirmations = {}, this.requested = !1, this.localizeValue = (e) => this.view?.selectors[e] ?? "", this.narrow = !1, this.load = { kind: "loading" }, this.controls = "waiting", this.items = [], this.drafts = {}, this.query = "", this.opened = /* @__PURE__ */ new Set(), this.saving = !1;
	}
	willUpdate() {
		this.hass && !this.requested && (this.requested = !0, Lp().then((e) => {
			this.controls = e.loaded ? "loaded" : "missing";
		}), this.fetch());
	}
	t(e, t) {
		return P(this.hass?.language, `settings.${e}`, t);
	}
	async fetch(e, t = !1) {
		let n = this.hass;
		if (n) try {
			let r = await n.callWS({
				type: Bp,
				language: n.language,
				...e ? { level: e } : {}
			});
			this.apply(r, t), this.load = { kind: "ready" };
		} catch (e) {
			this.load = pt(e).code === "not_configured" ? { kind: "not_configured" } : {
				kind: "error",
				message: R(e, n.language)
			};
		}
	}
	apply(e, t) {
		this.view = e;
		let n = $p(e.items);
		if (this.seen = im(e.items), !t) this.read = n, this.drafts = $p(e.items), zp(fm(e.items));
		else {
			let t = {};
			for (let n of e.items) {
				t[n.item] = {}, this.read[n.item] ??= {};
				for (let e of n.forms) {
					let r = this.drafts[n.item]?.[e.step_id] ?? {}, i = new Set(e.fields.map((e) => e.name)), a = Object.fromEntries(Object.entries(r).filter(([e]) => i.has(e)));
					t[n.item][e.step_id] = {
						...e.values,
						...a
					}, this.read[n.item][e.step_id] = {
						...e.values,
						...this.read[n.item][e.step_id] ?? {}
					};
				}
			}
			this.drafts = t;
		}
		this.items = e.items;
	}
	changed() {
		let e = new Set(nm(this.items, this.drafts, this.read));
		for (let t of this.shownByStop) e.add(t);
		return this.items.map((e) => e.item).filter((t) => e.has(t));
	}
	setValue(e, t, n, r) {
		let i = this.drafts[e] ?? {};
		this.drafts = {
			...this.drafts,
			[e]: {
				...i,
				[t]: {
					...i[t] ?? {},
					[n]: r
				}
			}
		};
	}
	levelShown() {
		let e = this.drafts[Hp]?.[Hp]?.[Up];
		return typeof e == "string" ? e : this.view?.level ?? "simple";
	}
	async setAdvanced(e) {
		let t = e ? Wp : Gp;
		this.setValue(Hp, Hp, Up, t), await this.fetch(t === this.view?.stored_level ? void 0 : t, !0);
	}
	discard() {
		this.view && (this.shownByStop.clear(), this.confirmations = {}, this.pending = void 0, this.note = void 0, this.view.level === this.view.stored_level ? (this.items = this.view.items, this.drafts = $p(this.view.items), this.seen = im(this.view.items)) : this.fetch());
	}
	discardItem(e) {
		let t = this.view?.items.find((t) => t.item === e);
		this.shownByStop.delete(e), this.items = this.items.map((n) => n.item === e && t ? t : n), t && (this.seen = {
			...this.seen,
			...im([t])
		}), this.drafts = {
			...this.drafts,
			[e]: { ...this.read[e] ?? {} }
		}, this.note = void 0;
	}
	toggle(e) {
		let t = new Set(this.opened);
		t.has(e) ? t.delete(e) : t.add(e), this.opened = t;
	}
	async save() {
		let e = this.hass, t = this.changed();
		if (!e || this.saving || t.length === 0) return;
		this.saving = !0, this.note = void 0;
		let n = Object.fromEntries(this.items.filter((e) => t.includes(e.item)).map((e) => [e.item, rm(e, this.drafts)]));
		try {
			let t = Object.fromEntries(Object.keys(n).map((e) => [e, this.seen[e] ?? {}])), r = cm(this.items, Object.keys(n)), i = await e.callWS({
				type: Vp,
				language: e.language,
				sections: n,
				seen: t,
				...Object.keys(r).length > 0 ? { offered: r } : {},
				confirm: this.confirmations
			});
			i.saved ? this.saved() : this.stopped(i.stop);
		} catch (t) {
			this.note = {
				kind: "error",
				text: R(t, e.language)
			};
		} finally {
			this.saving = !1;
		}
	}
	saved() {
		this.shownByStop.clear(), this.confirmations = {}, this.pending = void 0, this.read = JSON.parse(JSON.stringify(this.drafts)), this.note = {
			kind: "success",
			text: this.t("saved")
		}, window.setTimeout(() => void this.fetch(), this.refetchMs);
	}
	label(e) {
		let t = this.items.find((t) => t.item === e);
		return t ? this.itemLabel(t) : e ?? "";
	}
	itemLabel(e) {
		let t = /^circuit_(\d+)$/.exec(e.item)?.[1];
		if (!t) return e.label;
		for (let n of e.forms) {
			let r = this.drafts[e.item]?.[n.step_id] ?? n.values, i = typeof r.name == "string" ? r.name.trim() : "";
			if (i) return this.t("circuit_named", { name: i });
			let a = n.fields.find((e) => e.name === "control");
			if (a && r.control) return this.t("circuit_unnamed", {
				number: t,
				kind: this.valueText(a, r.control)
			});
		}
		return this.t("circuit_number", { number: t });
	}
	stopped(e) {
		let t = dm(e, this.items), n = {
			item: this.label(t),
			text: e.text ?? ""
		};
		if (e.form && (e.kind === "errors" || e.kind === "warning" || e.kind === "more") && t) {
			let r = [e, ...e.kind === "warning" ? e.also ?? [] : []].flatMap((e) => {
				let t = dm(e, this.items);
				return e.form && t ? [{
					item: t,
					form: e.form
				}] : [];
			});
			for (let e of r) this.place(e.item, e.form);
			e.kind === "warning" && (n.item = [...new Set(r.map((e) => this.label(e.item)))].join(", ")), this.note = {
				kind: e.kind === "more" ? "info" : "error",
				text: this.t(`stop.${e.kind}`, n),
				item: t,
				...e.kind === "warning" ? {
					action: "keep",
					tokens: r.map((e) => e.form.token)
				} : {}
			};
			return;
		}
		if (e.kind === "confirm" && e.form) {
			let n = t && this.items.some((e) => e.item === t) ? t : null;
			this.pending = {
				form: e.form,
				item: n,
				values: { ...e.form.values }
			}, n && (this.opened = /* @__PURE__ */ new Set([...this.opened, n])), this.note = {
				kind: "info",
				text: this.t("stop.confirm"),
				item: n
			};
			return;
		}
		if (e.kind === "refused" && e.form) {
			let n = [e.form.title, e.form.description].filter(Boolean).join(": ");
			this.note = {
				kind: "error",
				text: `${this.t("stop.refused")} ${n}`,
				item: t
			}, t && (this.opened = /* @__PURE__ */ new Set([...this.opened, t]));
			return;
		}
		let r = {
			not_offered: "discard_item",
			aborted: "reload"
		}, i = e.kind === "not_offered" || e.kind === "aborted" ? e.kind : "not_saved", a = r[i];
		this.note = {
			kind: "error",
			text: this.t(`stop.${i}`, n),
			item: t,
			...a ? { action: a } : {}
		};
	}
	place(e, t) {
		this.items = this.items.map((n) => n.item === e ? um(n, t) : n), this.seen = am(this.seen, e, t);
		let n = this.drafts[e] ?? {};
		this.drafts = {
			...this.drafts,
			[e]: {
				...n,
				[t.step_id]: { ...t.values }
			}
		}, this.read[e] ??= {}, this.shownByStop.add(e), this.opened = /* @__PURE__ */ new Set([...this.opened, e]);
	}
	run(e) {
		e.action === "keep" && e.tokens ? (this.confirmations = {
			...this.confirmations,
			...Object.fromEntries(e.tokens.map((e) => [e, {}]))
		}, this.save()) : e.action === "discard_item" && e.item ? this.discardItem(e.item) : e.action === "reload" && (this.discard(), this.fetch());
	}
	confirm() {
		let e = this.pending;
		e && (this.confirmations = {
			...this.confirmations,
			[e.form.token]: { ...e.values }
		}, this.pending = void 0, this.save());
	}
	cancel() {
		this.pending = void 0, this.note = {
			kind: "info",
			text: this.t("stop.not_saved")
		};
	}
	valueText(e, t) {
		if (t == null || t === "") return "—";
		if (Array.isArray(t)) return t.length ? t.map((t) => this.valueText(e, t)).join(", ") : "—";
		if (typeof t == "boolean") return this.t(t ? "on" : "off");
		let n = e.selector?.select;
		if (n?.translation_key) return this.view?.selectors[`${n.translation_key}.options.${String(t)}`] ?? String(t);
		let r = sm(e, t);
		if (r !== null) return r;
		if (e.selector?.entity && typeof t == "string") {
			let e = this.hass?.states[t]?.attributes.friendly_name;
			return typeof e == "string" ? e : t;
		}
		let i = e.selector?.number?.unit_of_measurement;
		return i ? `${String(t)} ${i}` : String(t);
	}
	summary(e) {
		let t = [];
		for (let n of e.forms) {
			let r = this.drafts[e.item]?.[n.step_id] ?? {};
			for (let e of n.fields) {
				let n = r[e.name];
				if (!(n == null || n === "" || Array.isArray(n) && !n.length) && (t.push(`${e.label}: ${this.valueText(e, n)}`), t.length === 3)) return t.join(" · ");
			}
		}
		return t.length ? t.join(" · ") : e.forms.length ? this.t("nothing_set") : this.t("asks_nothing");
	}
	text(e, t) {
		let n = e.split(/\n\s*\n/).filter((e) => e.trim());
		return !t && !n.length ? M : A`<div class="texts">
      ${t ? A`<h4>${t}</h4>` : M}
      ${n.map((e) => {
			let t = [], n = e;
			for (let e = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(n); e; e = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(n)) {
				t.push(n.slice(0, e.index));
				let r = /^https?:\/\//.test(e[2]);
				t.push(r ? A`<a href=${e[2]} target="_blank" rel="noreferrer">${e[1]}</a>` : e[1]), n = n.slice(e.index + e[0].length);
			}
			return t.push(n), A`<p class="description">${t}</p>`;
		})}
    </div>`;
	}
	field(e, t, n, r) {
		let i = e.errors[t.name], a = i ? e.error_texts[t.name] ?? i : void 0, o = lm(t), s = this.controls === "loaded" && o !== void 0;
		return A`<div class="field" data-field=${t.name}>
      ${s ? A`<ha-selector
            .hass=${this.hass}
            .name=${t.name}
            .selector=${o}
            .value=${n[t.name]}
            .label=${t.label}
            .helper=${t.helper}
            .required=${t.required === !0}
            .disabled=${this.saving}
            .localizeValue=${this.localizeValue}
            @value-changed=${(e) => r(t.name, e.detail?.value)}
          ></ha-selector>` : A`<div class="readonly">
            <span class="label">${t.label}</span>
            <span class="value">${this.valueText(t, n[t.name])}</span>
            ${t.helper ? A`<span class="helper">${t.helper}</span>` : M}
          </div>`}
      ${a ? A`<p class="error" role="alert">${a}</p>` : M}
    </div>`;
	}
	form(e, t) {
		let n = this.drafts[e.item]?.[t.step_id] ?? {}, r = Zp(e, t, this.query), i = new Set(t.fields.map((e) => e.name)), a = Object.entries(t.errors).filter(([e]) => !i.has(e)), o = t.title && t.title !== e.label && !/^circuit_\d+$/.test(e.item);
		return A`<div class="form" data-step=${t.step_id}>
      ${this.text(this.query ? "" : t.description, o ? t.title : void 0)}
      ${a.map(([e, n]) => A`<p class="error" role="alert">${t.error_texts[e] ?? n}</p>`)}
      ${r.map((r) => this.field(t, r, n, (n, r) => this.setValue(e.item, t.step_id, n, r)))}
    </div>`;
	}
	noteView(e) {
		return A`<div class="note ${e.kind}" role=${e.kind === "error" ? "alert" : "status"}>
      <span>${e.text}</span>
      ${e.action && this.controls === "loaded" ? A`<ha-button data-action=${e.action} @click=${() => this.run(e)}>${this.t(e.action)}</ha-button>` : M}
    </div>`;
	}
	confirmation(e) {
		let t = e.values;
		return A`<div class="confirm" data-confirm role="alertdialog" aria-label=${e.form.title}>
      ${this.text(e.form.description, e.form.title)}
      ${e.form.fields.map((n) => this.field(e.form, n, t, (n, r) => {
			this.pending = {
				...e,
				values: {
					...t,
					[n]: r
				}
			};
		}))}
      <div class="actions">
        <ha-button data-action="cancel" @click=${() => this.cancel()}>${this.t("cancel")}</ha-button>
        <ha-button data-action="confirm" appearance="filled" @click=${() => this.confirm()}>${this.t("confirm")}</ha-button>
      </div>
    </div>`;
	}
	item(e, t) {
		let n = this.opened.has(e.item) || this.query.trim() !== "", r = e.item === "add_circuit" || e.state === "ok" ? M : A`<span class="badge ${e.state}"
            >${e.state === "missing" && e.missing ? this.t("missing_count", { count: String(e.missing) }) : this.t(`state.${e.state}`)}</span
          >`, i = this.note?.item === e.item ? this.note : void 0, a = this.pending?.item === e.item ? this.pending : void 0;
		return A`<div class="item" data-item=${e.item}>
      <button class="head" aria-expanded=${n ? "true" : "false"} @click=${() => this.toggle(e.item)}>
        <span class="title">${this.itemLabel(e)}</span>
        ${t.has(e.item) ? A`<span class="badge changed">${this.t("changed")}</span>` : M} ${r}
        <span class="summary">${this.summary(e)}</span>
      </button>
      ${i ? this.noteView(i) : M}
      ${n ? A`<div class="body">
            ${e.forms.length ? e.forms.map((t) => this.form(e, t)) : A`<p class="description">${this.t("asks_nothing")}</p>`}
            ${a ? this.confirmation(a) : M}
          </div>` : M}
    </div>`;
	}
	toolbar() {
		let e = this.levelShown() === Wp, t = this.items.some((e) => e.item === Hp);
		return A`<div class="toolbar card">
      <input
        type="search"
        .value=${this.query}
        placeholder=${this.t("search")}
        aria-label=${this.t("search")}
        @input=${(e) => {
			this.query = e.target.value;
		}}
      />
      ${this.controls === "loaded" && t ? A`<label class="switch">
            <ha-switch
              data-action="advanced"
              .checked=${e}
              .disabled=${this.saving}
              @change=${(e) => void this.setAdvanced(e.target.checked)}
            ></ha-switch>
            <span>
              <span class="label">${this.t("advanced")}</span>
              <span class="helper">${this.t("advanced_help")}</span>
            </span>
          </label>` : M}
    </div>`;
	}
	saveBar(e) {
		let t = this.note && !this.items.some((e) => e.item === this.note?.item) ? this.note : void 0, n = this.pending && this.pending.item === null ? this.pending : void 0, r = e.map((e) => this.label(e)).join(", ");
		return !n && !t && !e.length && this.controls !== "loaded" ? M : A`<div class="save-bar card">
      ${n ? this.confirmation(n) : M} ${t ? this.noteView(t) : M}
      ${e.length ? A`<p class="changes">${this.t("changed_sections", {
			count: String(e.length),
			names: r
		})}</p>` : M}
      ${this.controls === "loaded" ? A`<div class="actions">
            <ha-button data-action="discard" .disabled=${this.saving || !e.length} @click=${() => this.discard()}
              >${this.t("discard")}</ha-button
            >
            <ha-button
              data-action="save"
              appearance="filled"
              .disabled=${this.saving || !e.length || this.pending !== void 0}
              @click=${() => void this.save()}
              >${this.t("save")}</ha-button
            >
          </div>` : M}
    </div>`;
	}
	render() {
		switch (this.load.kind) {
			case "loading": return A`<p class="card banner note">${this.t("loading")}</p>`;
			case "not_configured": return A`<p class="card banner note">${this.t("not_configured")}</p>`;
			case "error": return A`<p class="card banner note error" role="alert">${this.t("error", { message: this.load.message })}</p>`;
		}
		let e = this.changed(), t = new Set(e), n = this.query.trim(), r = Yp(this.items.map((e) => ({
			...e,
			label: this.itemLabel(e)
		}))).map((e) => ({
			...e,
			shown: n ? e.items.filter((e) => Qp(e, n)) : e.items
		})).filter((e) => !n || e.shown.length > 0);
		return A`
      ${this.toolbar()}
      ${this.controls === "missing" ? A`<p class="card banner note warning">${this.t("no_controls")}</p>` : M}
      ${this.view?.hidden_advanced && this.levelShown() !== "advanced" ? A`<p class="card banner note">${this.t("hidden_advanced")}</p>` : M}
      ${n && r.length === 0 ? A`<p class="card banner note">${this.t("no_match", { query: n })}</p>` : M}
      ${r.map((e) => A`<section class="group card" data-group=${e.id} data-state=${e.state}>
          <h3>
            <span>${this.t(`groups.${e.id}`)}</span>
            <span class="badge ${e.state}">${this.t(`state.${e.state}`)}</span>
          </h3>
          ${e.shown.map((e) => this.item(e, t))}
        </section>`)}
      ${this.saveBar(e)}
    `;
	}
	static {
		this.styles = o`
    /* The dashboard gives a plugin's section and page the bare content area, while its own
       sections and pages sit 16 px from its menu and the screen's edges: the same gutter here,
       and 16 px between the cards, as on the Boiler page (overview.ts) — nothing against an edge
       (the owner, 2026-12-07: "the settings still lack margins in places"). */
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding: 16px;
      box-sizing: border-box;
      color: var(--primary-text-color);
    }
    /* U4 (the owner, 2026-12-07: "no frame"): the toolbar, each group, the save bar and each
       notice are cards, as the Boiler page's, padded 16 px on all four sides. */
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      min-width: 0;
    }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 12px 24px;
      align-items: center;
    }
    input[type="search"] {
      flex: 1 1 220px;
      min-width: 0;
      padding: 8px 12px;
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, transparent);
      border: 1px solid var(--divider-color);
      border-radius: 8px;
    }
    .switch {
      display: flex;
      gap: 12px;
      align-items: center;
      flex: 1 1 260px;
    }
    .switch .label {
      display: block;
    }
    .helper,
    .summary,
    .description {
      color: var(--secondary-text-color);
      font-size: 0.9em;
    }
    .switch .helper {
      display: block;
    }
    .group h3 {
      display: flex;
      gap: 8px;
      align-items: baseline;
      flex-wrap: wrap;
      margin: 0 0 8px;
      font-size: 1.05em;
    }
    /* The sections of a group, one under the other with a line between, as the Boiler page's
       lists: a section's head 12 px from its line, its fields ending 16 px above the next. */
    .item {
      border-top: 1px solid var(--divider-color);
      min-width: 0;
    }
    .head {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 8px;
      align-items: baseline;
      width: 100%;
      padding: 12px 0;
      text-align: start;
      font: inherit;
      color: inherit;
      background: none;
      border: none;
      cursor: pointer;
    }
    .head .title {
      font-weight: 500;
    }
    /* Wrapped as the Boiler page's lists are: whole words, a word longer than the line alone
       broken. */
    .head .summary {
      flex-basis: 100%;
      min-width: 0;
      overflow-wrap: break-word;
    }
    .item > .note {
      margin: 0 0 12px;
    }
    .body {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding-bottom: 16px;
    }
    /* The group's last section ends at the card's own 16 px, as its other sides. */
    .item:last-child > :last-child {
      padding-bottom: 0;
      margin-bottom: 0;
    }
    /* A form: its title, its texts together, then its fields — 16 px between one and the next,
       each field's label, value and description together, 2 px apart, as a row of the Boiler
       page's lists (status-view.ts). */
    .form,
    .confirm {
      display: flex;
      flex-direction: column;
      gap: 16px;
      min-width: 0;
    }
    .form h4,
    .confirm h4 {
      margin: 0;
    }
    .texts {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .description {
      margin: 0;
      white-space: pre-line;
    }
    .readonly {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .readonly .label {
      font-weight: 500;
    }
    .badge {
      font-size: 0.8em;
      padding: 1px 8px;
      border-radius: 10px;
      border: 1px solid var(--divider-color);
      color: var(--secondary-text-color);
    }
    .badge.ok {
      color: var(--success-color, var(--secondary-text-color));
    }
    .badge.missing {
      color: var(--warning-color, var(--primary-text-color));
    }
    .badge.changed {
      color: var(--primary-color);
    }
    .note {
      margin: 0;
      color: var(--secondary-text-color);
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .note.error,
    .error {
      color: var(--error-color, #db4437);
    }
    .note.success {
      color: var(--success-color, var(--primary-text-color));
    }
    .note.warning {
      color: var(--warning-color, var(--primary-text-color));
    }
    /* A notice card that warns, or tells an error: its text in the page's colour — Home
       Assistant's warning orange is hard to read as a whole card's text on white —, the colour
       a bar at its start, as Home Assistant's alerts mark theirs. */
    .banner.warning {
      color: var(--primary-text-color);
      border-inline-start: 4px solid var(--warning-color, #ffa600);
    }
    .banner.error {
      color: var(--primary-text-color);
      border-inline-start: 4px solid var(--error-color, #db4437);
    }
    .error {
      margin: 4px 0 0;
    }
    .form > .error {
      margin: 0;
    }
    .confirm {
      padding: 16px;
      border: 1px solid var(--warning-color, var(--divider-color));
      border-radius: 8px;
    }
    .save-bar {
      position: sticky;
      bottom: 0;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .changes {
      margin: 0;
    }
    .actions {
      display: flex;
      justify-content: space-between;
      gap: 12px;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-dashboard-settings") || customElements.define(rp, pm);
// src/status-view.ts
var mm = "vtherm-smart-boiler-status", hm = [[
	"loss_coefficient",
	"reset_loss_coefficient",
	"restore_loss_coefficient",
	3
], [
	"heating_threshold",
	"reset_heating_threshold",
	"restore_heating_threshold",
	1
]], gm = {
	reset_loss_coefficient: "checks.reset_confirm_loss",
	reset_heating_threshold: "checks.reset_confirm_threshold"
}, _m = {
	alarm: "!",
	warning: "!",
	unknown: "?",
	not_applicable: "–",
	clear: "✓",
	ok: "✓",
	stale: "!",
	unavailable: "!",
	not_mapped: "–",
	problem: "!",
	info: "i",
	missing: "?",
	data: "…",
	fine: "✓"
}, vm = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			texts: { attribute: !1 },
			confirming: { state: !0 },
			error: { state: !0 }
		};
	}
	constructor() {
		super(), this.texts = null, this.confirming = "", this.error = "";
	}
	willUpdate() {
		this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0);
	}
	updated() {
		let e = this.renderRoot.querySelector("dialog");
		e && (this.confirming && !e.open && e.showModal(), !this.confirming && e.open && e.close());
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	entity(e) {
		let t = this.installation?.entities[e];
		return t ? this.hass?.states[t] : void 0;
	}
	nameOf(e, t) {
		let n = this.entity(t)?.attributes.friendly_name;
		return X(this.texts, e, t, "name", typeof n == "string" ? n : t);
	}
	roomName(e) {
		let t = this.hass?.states[e]?.attributes?.friendly_name;
		return [this.installation?.room_names?.[e], t].find((e) => typeof e == "string" && e.trim() !== "") ?? e;
	}
	moreInfo(e) {
		e && this.dispatchEvent(new CustomEvent("hass-more-info", {
			detail: { entityId: e },
			bubbles: !0,
			composed: !0
		}));
	}
	number(e, t) {
		return G(e, this.language, t);
	}
	get format() {
		return {
			t: (e, t) => this.t(e, t),
			number: (e, t) => this.number(e, t),
			temperature: (e) => K(U(e), this.language, 0)
		};
	}
	diagnosisCard() {
		let e = this.entity("verdict");
		if (!e) return M;
		let t = e.state, n = [
			"fine",
			"worth_a_look",
			"not_enough_data"
		].includes(t), r = n ? X(this.texts, "sensor", "verdict", `state.${t}`, this.hass?.formatEntityState?.(e) ?? t) : this.t("checks.not_known"), i = Wo(e), a = n ? Jo(e) : null, o = es(e), s = this.format, c = W(this.entity("starts_per_hour")?.state);
		return A`<section class="card">
      <div class="head">
        <h3>${this.t("checks.diagnosis_title")}</h3>
        <button class="link" @click=${() => this.moreInfo(e.entity_id)}>${this.t("checks.history")}</button>
      </div>
      <div class="verdict ${n ? t : "none"}">${r}</div>
      ${a?.provisional && t !== "not_enough_data" ? A`<p class="muted small">
            ${this.t(a.provisionalCause ? `checks.provisional_${a.provisionalCause}` : "checks.provisional")}
          </p>` : M}
      ${this.seasonLine(a)} ${this.sinceLine(e)}
      <p class="muted small">
        ${this.t("checks.diagnosis_hint")}${a?.splitGuessed ? A` ${this.t("checks.split_guessed")}` : M}
      </p>
      ${i.length ? A`<ul class="rows">
            ${i.map((e) => {
			let t = e.detail ? X(this.texts, "sensor", "verdict", `state_attributes.detail.state.${e.detail}`, "") : "", n = {
				window: Xo(e, i),
				method: a?.startsMethod ?? null,
				day: c
			}, r = this.waitText(ws(e.detail, (e) => Ds(this.entity(e)))), l = t ? [r, `${t}.`].filter(Boolean).join(" ") : ns(e, o, s, n), u = rs(e, s, n).join(" · "), d = is(e, s);
			return A`<li class="row">
                <span class="mark ${e.kind}" aria-hidden="true">${_m[e.kind]}</span>
                <span class="what">
                  <span>${X(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${e.code}`, e.code)}</span>
                  <span class="muted small">${l}</span>
                  ${u ? A`<span class="muted small value">${u}</span>` : M}
                  ${d ? A`<span class="small cause">${d}</span>` : M}
                </span>
                <span class="sr">${this.t(`checks.kind_${e.kind}`)}</span>
              </li>`;
		})}
          </ul>` : M}
      ${this.breaksTable(e)} ${this.sizingLine(o)}
    </section>`;
	}
	breaksTable(e) {
		let t = ss(e);
		if (!t) return M;
		let n = this.format, r = (e) => this.number(e, 0), i = t.days == null ? "—" : this.number(t.days, 0), a = t.rows.some((e) => e.crossover) && t.crossover != null, o = (e) => e.replace(/ /g, "\xA0"), s = (e) => {
			if (e.low == null || e.high == null) return ls(e, n);
			let t = o(n.temperature(e.low));
			return o(this.t("checks.breaks_range", {
				low: t,
				high: o(n.temperature(e.high))
			})).replace(`${t}\u00a0`, `${t} `);
		}, c = [
			"burning",
			"rest",
			"cycling_rooms_short",
			"cycling_at_setpoint",
			"short_gap",
			"hot_water"
		].map((e) => this.t(`checks.breaks_${e}`)), l = (e, t) => A`<td role="cell" data-label=${c[e]}>${t}</td>`;
		return A`<div class="breaks">
      <h4>${this.t("checks.breaks_title")}</h4>
      <p class="muted small">${this.t("checks.breaks_hint", { days: i })}</p>
      <div class="scroll">
        <table class="small value" role="table">
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">${this.t("checks.breaks_band")}</th>
              ${c.map((e) => A`<th scope="col" role="columnheader">${e}</th>`)}
            </tr>
          </thead>
          <tbody role="rowgroup">
            ${t.rows.map((e) => A`<tr role="row" class=${e.crossover ? "crossover" : ""}>
                <th scope="row" role="rowheader">${s(e)}${e.crossover ? "\xA0◆" : ""}</th>
                ${l(0, this.t("checks.breaks_hours", { value: this.number(e.burnHours, 1) }))}
                ${l(1, r(e.rest))} ${l(2, r(e.cyclingRoomsShort))}
                ${l(3, r(e.cyclingAtSetpoint))} ${l(4, r(e.shortGap))} ${l(5, r(e.hotWater))}
              </tr>`)}
          </tbody>
        </table>
      </div>
      ${a ? A`<p class="muted small">
            ${this.t("checks.breaks_crossover", { crossover: n.temperature(t.crossover) })}
          </p>` : M}
      ${t.unknown || t.restart || t.interfaceRestart ? A`<p class="muted small">${cs(t, n)}</p>` : M}
    </div>`;
	}
	sinceLine(e) {
		let t = e.attributes.monitoring_since, n = typeof t == "string" ? new Date(t) : null;
		if (!n || Number.isNaN(n.getTime())) return M;
		let r = n.toLocaleDateString(this.language, {
			day: "numeric",
			month: "long",
			year: "numeric",
			timeZone: I(this.hass)
		}), i = Yo(e);
		return A`<p class="muted small">
      ${i == null ? this.t("checks.since", { date: r }) : this.t("checks.since_read_back", {
			date: r,
			count: String(i)
		})}
    </p>`;
	}
	seasonLine(e) {
		if (!e) return M;
		let t = [];
		return e.heatingDays != null && t.push(this.t("checks.heating_days", { count: String(e.heatingDays) })), e.underControl && t.push(this.t("checks.under_control", { count: String(e.underControl) })), e.unseen != null && t.push(this.t("checks.season_unseen", {
			value: `${this.number(e.unseen * 100, 0)} %`,
			reference: this.t(`checks.reference_${e.reference ?? "average_climate"}`)
		})), t.length ? A`<p class="muted small">${t.join(" · ")}</p>` : M;
	}
	sizingLine(e) {
		if (!e) return M;
		let t = [];
		e.minPower != null && t.push(this.t("checks.sizing_min", { value: this.number(e.minPower, 1) })), e.maxPower != null && t.push(this.t("checks.sizing_max", { value: this.number(e.maxPower, 1) }));
		let n = e.designOutdoor == null ? "—" : this.format.temperature(e.designOutdoor);
		e.designLoad != null && t.push(this.t("checks.sizing_load", {
			value: this.number(e.designLoad, 1),
			outdoor: n
		}));
		let r = (e) => e == null ? "—" : `${this.number(e * 100, 0)} %`, i = e.tooLarge == null ? "" : this.t(e.tooLarge ? "checks.sizing_too_large" : "checks.sizing_fits", {
			ratio: r(e.minToDesign),
			outdoor: n,
			large: r(e.largeFrom)
		});
		return A`<p class="muted small"><b>${this.t("checks.sizing")}:</b> ${t.join(" · ")}</p>
      ${i ? A`<p class="muted small">${i}</p>` : M}`;
	}
	alarmReason(e) {
		if (!e.reason) return "";
		let t = ds.has(e.key) ? `state_attributes.status.state.${e.reason}` : `state_attributes.reason.state.${e.reason}`;
		return X(this.texts, "binary_sensor", e.key, t, "");
	}
	alarmRow(e) {
		let t = e.severity === "clear" ? "" : this.alarmReason(e), n = X(this.texts, "binary_sensor", e.key, "state_attributes.limit.name", ""), r = e.severity !== "clear" && e.severity !== "not_applicable", i = e.limit != null && r && n ? `${n}: ${this.number(e.limit, e.limit % 1 == 0 ? 0 : 1)}` : "", a = e.cause && e.severity !== "clear" ? this.t(`why.finding_${e.cause}`) : "", o = e.shortfall && e.severity !== "clear" ? wa((e, t) => this.t(e, t), e.key, e.shortfall) : "", s = (t, n) => `${X(this.texts, "binary_sensor", e.key, `state_attributes.${t}.name`, t)}: ${n}`, c = e.circuits && e.severity !== "clear" && e.key !== "alarm_valves_not_known" ? s("circuits", e.circuits.join(", ")) : "", l = e.waterOf && e.severity !== "clear" ? s("water_of", X(this.texts, "binary_sensor", e.key, `state_attributes.water_of.state.${e.waterOf}`, e.waterOf)) : "", u = ms((e, t) => this.t(e, t), this.hass?.states ?? {}, e.key, e.entityId), d = Zs((e, t) => this.t(e, t), this.hass?.states ?? {}, e.key, e.entityId), f = [
			c,
			l,
			...u,
			...d,
			t,
			o,
			i,
			a
		].filter(Boolean).join(" · ");
		return A`<li>
      <button class="row action" @click=${() => this.moreInfo(e.entityId)}>
        <span class="mark ${e.severity}" aria-hidden="true">${_m[e.severity]}</span>
        <span class="what">
          <span>${this.nameOf("binary_sensor", e.key)}</span>
          ${f ? A`<span class="muted small">${f}</span>` : M}
        </span>
        <span class="chip ${e.severity}">${this.t(`checks.severity_${e.severity}`)}</span>
      </button>
    </li>`;
	}
	alarmsCard() {
		let e = vs(this.installation?.entities ?? {}, this.hass?.states ?? {}, this.installation?.features_of), t = e.filter((e) => e.severity !== "clear" && e.severity !== "not_applicable"), n = e.filter((e) => e.severity === "not_applicable"), r = e.filter((e) => e.severity === "clear"), i = t.filter((e) => e.severity === "alarm" || e.severity === "warning").length;
		return A`<section class="card">
      <div class="head">
        <h3>${this.t("checks.alarms")}</h3>
        <span class="muted small">${this.t("checks.alarms_count", {
			active: String(i),
			all: String(e.length)
		})}</span>
      </div>
      ${i === 0 ? A`<p class="calm"><span class="mark clear" aria-hidden="true">✓</span>${this.t("checks.no_alarm")}</p>` : M}
      ${t.length ? A`<ul class="rows">${t.map((e) => this.alarmRow(e))}</ul>` : M}
      ${n.length ? A`<details class="not-applicable">
            <summary>${this.t("checks.not_applicable", { count: String(n.length) })}</summary>
            <ul class="rows">${n.map((e) => this.alarmRow(e))}</ul>
          </details>` : M}
      ${r.length ? A`<details>
            <summary>${this.t("checks.clear", { count: String(r.length) })}</summary>
            <ul class="rows">${r.map((e) => this.alarmRow(e))}</ul>
          </details>` : M}
      <p class="muted small">${this.t("checks.alarms_hint")}</p>
    </section>`;
	}
	signalsCard() {
		let e = this.entity("signal_problems");
		if (!e) return M;
		let t = bs(e), n = t.filter((e) => e.status !== "not_mapped"), r = t.filter((e) => e.status === "not_mapped"), i = (e) => X(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${e}`, e), a = this.entity("connection"), o = this.installation ? ir(this.installation.circuits, this.entity("control_state"), this.hass?.states ?? {}) : [];
		return A`<section class="card">
      <div class="head">
        <h3>${this.t("checks.signals")}</h3>
        ${a ? A`<span class="chip ${a.state === "on" ? "ok" : a.state === "off" ? "unavailable" : "unknown"}">
              ${this.t(a.state === "on" ? "checks.link_on" : a.state === "off" ? "checks.link_off" : "checks.not_known")}
            </span>` : M}
      </div>
      ${n.length || o.length ? A`<ul class="rows">
            ${n.map((e) => A`<li>
                <button class="row action" @click=${() => this.moreInfo(this.installation?.signals[e.signal])}>
                  <span class="mark ${e.status}" aria-hidden="true">${_m[e.status]}</span>
                  <span class="what"><span>${i(e.signal)}</span></span>
                  <span class="chip ${e.status}">${this.t(`checks.signal_${e.status}`)}</span>
                </button>
              </li>`)}
            ${o.map((e) => A`<li data-mixing-signal=${e.id}>
      <button class="row action" @click=${() => this.moreInfo(e.entity ?? void 0)}>
        <span class="mark ${e.status}" aria-hidden="true">${_m[e.status]}</span>
        <span class="what"
          ><span>${this.t("checks.mixing_signal", { name: Da(e.name, (e, t) => this.t(e, t)) })}</span></span
        >
        <span class="chip ${e.status}">${this.t(e.status === "ok" ? "checks.signal_ok" : e.status === "unavailable" ? "checks.mixing_lost" : "checks.not_known")}</span>
      </button>
    </li>`)}
          </ul>` : A`<p class="muted">${this.t("checks.no_signal")}</p>`}
      ${r.length ? A`<p class="muted small">${this.t("checks.not_mapped", { names: r.map((e) => i(e.signal)).join(", ") })}</p>` : M}
    </section>`;
	}
	cutoffCard() {
		let e = Rs(this.entity("control_state"));
		if (!e || e.status === "off") return M;
		let t = e.status === "holding" && !e.controlling ? "would_hold" : e.status, n = e.source ? X(this.texts, "sensor", "control_state", `state_attributes.outdoor_source.state.${e.source}`, "") : "", r = [
			e.threshold == null ? "" : this.t("checks.cutoff_threshold", { value: K(e.threshold, this.language) }),
			e.band == null ? "" : this.t("checks.cutoff_band", { value: jn(e.band, this.language) }),
			e.outdoor == null ? "" : this.t("checks.cutoff_outdoors", { value: K(e.outdoor, this.language) }),
			n ? this.t("checks.cutoff_source", { source: n }) : "",
			e.since == null ? "" : this.t("checks.cutoff_since", { time: Ai(e.since, this.language, I(this.hass)) })
		].filter(Boolean);
		return A`<section class="card" data-card="cutoff">
      <div class="head"><h3>${this.t("checks.cutoff_title")}</h3></div>
      <p>${this.t(`checks.cutoff_${t}`)}</p>
      ${r.length ? A`<p class="muted small">${r.join(" · ")}</p>` : M}
      <p class="muted small">${this.t("checks.cutoff_hint")}</p>
    </section>`;
	}
	valvesCard() {
		let e = Ks(this.entity("heating_held"));
		if (!e) return qs(this.installation, this.hass?.states ?? {}) ? A`<section class="card" data-card="valves">
        <div class="head"><h3>${this.t("checks.valves_title")}</h3></div>
        <p>${this.t("checks.valves_unknown")}</p>
        <p class="muted small">${this.t("checks.valves_hint")}</p>
      </section>` : M;
		let t = Qs((e, t) => this.t(e, t), e.liftedBy.map((e) => this.roomName(e))), n = e.liftedBy.length === 0 ? null : e.sum == null ? this.t("checks.valves_lifted_plain", { rooms: t }) : this.t("checks.valves_lifted", {
			sum: this.number(e.sum, 0),
			rooms: t
		}), r = e.held === !0 && [
			"outdoor_cutoff",
			"least_pause",
			"only_held_valves"
		].includes(e.reason ?? ""), i = Bs(Vs(this.entity("boiler_called"), this.entity("control_state"))), a = i != null && i !== "least_pause" && i !== "only_held_valves", o = e.held === !0 && e.reason === "valves_not_known" && e.notKnown === 0, s = e.held === !1 ? "open" : e.held === !0 ? e.reason === "valves_too_closed" ? a ? "holding" : "held" : e.reason === "small_rooms_wait" ? a ? "small" : "small_held" : e.reason === "valves_not_known" ? o ? "locked_unread" : "locked" : e.reason === "outdoor_cutoff" ? "cutoff" : e.reason === "least_pause" ? "pause" : e.reason === "only_held_valves" ? "only_held" : "unknown" : "unknown", c = (e) => this.number(e, 0), l = e.reason !== "small_rooms_wait" && n == null, u = n != null && !r && e.mayStart === !1, d = [
			l && e.sum != null ? this.t("checks.valves_sum", { value: c(e.sum) }) : "",
			l ? this.t("checks.valves_start", { value: c(e.start) }) : "",
			l && e.stop != null ? this.t("checks.valves_stop", { value: c(e.stop) }) : "",
			e.notKnown == null || o ? "" : this.t("checks.valves_not_read", { count: c(e.notKnown) }),
			e.mayStart == null || u ? "" : this.t(e.mayStart ? "checks.valves_would_start" : "checks.valves_would_not_start")
		].filter(Boolean);
		return A`<section class="card" data-card="valves">
      <div class="head"><h3>${this.t("checks.valves_title")}</h3></div>
      ${n == null || r ? A`<p>${this.t(`checks.valves_${s}`)}</p>` : M}
      ${n == null ? M : A`<p>${n}</p>`}
      ${d.length ? A`<p class="muted small">${d.join(" · ")}</p>` : M}
      <p class="muted small">${this.t("checks.valves_hint")}</p>
    </section>`;
	}
	waterSourceCard() {
		let e = this.entity("control_state"), t = Na(e);
		if (!t || !this.installation) return M;
		let n = (e, t) => this.t(e, t), r = Pa(this.installation, n), i = Nc(e, r), a = i == null ? null : Pc(n, i, this.language);
		return A`<section class="card" data-card="water-source">
      <div class="head"><h3>${this.t("water_source.title")}</h3></div>
      <p>${Fa(n, t, r, a)}</p>
    </section>`;
	}
	boilerSetpointCard() {
		let e = Dc(this.entity("control_state"));
		return e ? A`<section class="card" data-card="boiler-setpoint">
      <div class="head"><h3>${this.t("boiler_setpoint.title")}</h3></div>
      <p>${Oc((e, t) => this.t(e, t), e, this.language)}</p>
    </section>` : M;
	}
	dateText(e) {
		try {
			return new Intl.DateTimeFormat(this.language, {
				day: "numeric",
				month: "short",
				year: "numeric",
				timeZone: I(this.hass)
			}).format(e);
		} catch {
			return new Date(e).toISOString().slice(0, 10);
		}
	}
	spreadNumber(e) {
		let t = Math.floor(e * 10 + 1e-9) / 10;
		try {
			return new Intl.NumberFormat(this.language, { maximumFractionDigits: 1 }).format(t);
		} catch {
			return String(t);
		}
	}
	daysText({ days: e, daysNeeded: t }) {
		return e == null || t == null ? "" : this.t("checks.progress_days", {
			days: this.number(e, 0),
			needed: this.number(t, 0)
		});
	}
	spreadText({ spread: e, spreadNeeded: t }) {
		return e == null || t == null ? "" : this.t("checks.progress_spread", {
			spread: this.spreadNumber(e),
			needed: this.spreadNumber(t),
			unit: V()
		});
	}
	waitText(e) {
		let t = e?.progress;
		if (!t || t.days == null) return "";
		let n = (e, t) => e != null && t != null && e < t, r = [n(t.days, t.daysNeeded) ? this.daysText(t) : "", t.waitsFor === "spread" || n(t.spread, t.spreadNeeded) ? this.spreadText(t) : ""].filter(Boolean), i = "";
		return r.length ? i = this.t("checks.load_waits", { progress: r.join(", ") }) : t.waitsFor === "accuracy" && (i = this.t("checks.load_waits_accuracy", { days: this.number(t.days, 0) })), !i || !e?.reset ? i : `${i} ${this.t("checks.load_waits_reset", { date: this.dateText(e.reset.at) })}`;
	}
	progressText(e, t, n) {
		let r = t.progress;
		if (!r) return {
			early: "",
			lines: []
		};
		let i = e === "loss_coefficient", a = [], o = "", s = r.days, c = r.daysNeeded, l = this.daysText(r), u = this.number(3, 0), d = this.spreadText(r);
		if (i) {
			if (t.early && t.value != null) {
				let e = r.likelyRange, t = r.accuracy == null ? null : this.number(r.accuracy, 0);
				e && t != null ? a.push(this.t("checks.early_range_accuracy", {
					from: this.number(e[0], n),
					to: this.number(e[1], n),
					accuracy: t
				})) : e ? a.push(this.t("checks.early_range", {
					from: this.number(e[0], n),
					to: this.number(e[1], n)
				})) : t != null && a.push(this.t("checks.early_accuracy", { accuracy: t })), l && a.push(l), d && a.push(d), a.push(this.t("checks.early_shown_only"));
			} else if (t.value == null && s != null) {
				let e = c == null ? "" : this.number(c, 0);
				a.push(s < 3 ? this.t(e ? "checks.progress_first_value" : "checks.progress_first_value_plain", {
					days: this.number(s, 0),
					first: u,
					needed: e
				}) : this.t("checks.progress_too_mild", { days: this.number(s, 0) }));
			} else l && a.push(l), d && a.push(d);
		} else {
			let e = V();
			if (r.early != null) {
				let t = `${this.number(r.early, n)} ${e}`;
				o = r.accuracy == null ? this.t("checks.early_threshold_plain", { value: t }) : this.t("checks.early_threshold", {
					value: t,
					accuracy: `${this.number(r.accuracy, n)} ${e}`
				});
				let i = r.likelyRange;
				i && En(i[1] - i[0]) >= 8 && (o = `${o} ${this.t("checks.early_threshold_usual")}`);
			}
			s != null && s < 3 ? a.push(this.t("checks.progress_first_threshold", {
				days: this.number(s, 0),
				first: u
			})) : l && a.push(l), d && a.push(d), r.early != null && a.push(this.t("checks.early_shown_only"));
		}
		return r.waitsFor === "spread" && a.push(this.t("checks.progress_waits_spread")), r.waitsFor === "accuracy" && a.push(this.t("checks.progress_waits_accuracy")), {
			early: o,
			lines: a
		};
	}
	buildingRow([e, t, n, r]) {
		let i = this.entity(e), a = Ds(i);
		if (!i || !a) return M;
		let o = a.unit ? ` ${a.unit}` : "", s = a.source ? X(this.texts, "sensor", e, `state_attributes.source.state.${a.source}`, a.source) : "", c = [];
		if (a.entered != null && c.push(this.t("checks.entered", { value: `${this.number(a.entered, r)}${o}` })), a.measured != null) {
			let e = a.measuredConfidence == null ? "" : this.number(a.measuredConfidence * 100, 0);
			c.push(a.measuredRange ? this.t("checks.measured_range", {
				value: `${this.number(a.measured, r)}${o}`,
				from: this.number(a.measuredRange[0], r),
				to: this.number(a.measuredRange[1], r),
				confidence: e
			}) : this.t("checks.measured", {
				value: `${this.number(a.measured, r)}${o}`,
				confidence: e
			}));
		} else a.progress || c.push(this.t("checks.not_measured"));
		let { early: l, lines: u } = this.progressText(e, a, r);
		a.early && !a.progress && u.push(this.t("checks.early_shown_only")), c.push(...u);
		let d = this.installation?.entities[t], f = this.isAdmin && d != null && Os(a), p = this.installation?.entities[n], m = this.entity(n)?.state, h = p != null && m != null && m !== "unavailable";
		return A`<div class="building">
      <div class="head">
        <span class="label">${this.nameOf("sensor", e)}</span>
        ${s ? A`<span class="chip source">${s}</span>` : M}
      </div>
      <div class="big">${a.value == null ? "—" : `${this.number(a.value, r)}${o}`}</div>
      ${l ? A`<p class="small">${l}</p>` : M}
      ${c.length ? A`<p class="muted small">${c.join(" · ")}</p>` : M}
      ${a.reset ? A`<p class="muted small">${this.t("checks.reset_on", { date: this.dateText(a.reset.at) })}</p>` : M}
      ${a.mismatch ? A`<p class="small warn-text">
            <span class="mark warning" aria-hidden="true">!</span>${X(this.texts, "sensor", e, "state_attributes.mismatch.name", this.t("checks.mismatch"))}
          </p>` : M}
      ${d ? A`<button class="outline" ?disabled=${!f} @click=${() => this.ask(t)}>
            ${this.nameOf("button", t)}
          </button>` : M}
      ${h ? A`<button class="outline" ?disabled=${!this.isAdmin} @click=${() => this.ask(n)}>
            ${this.t("checks.restore")}
          </button>` : M}
    </div>`;
	}
	confirmText(e) {
		let t = gm[e];
		if (t) return this.t(t);
		let n = hm.find(([, , t]) => t === e), r = n ? Ds(this.entity(n[0]))?.reset : null;
		return !r || r.daysBefore == null || r.daysSince == null ? this.t("checks.restore_confirm_plain") : this.t("checks.restore_confirm", {
			before: this.number(r.daysBefore, 0),
			since: this.number(r.daysSince, 0),
			date: this.dateText(r.at)
		});
	}
	buildingCard() {
		return A`<section class="card">
      <div class="head"><h3>${this.t("checks.building")}</h3></div>
      <p class="muted small">${this.t("checks.building_hint")}</p>
      <div class="buildings">${hm.map((e) => this.buildingRow(e))}</div>
      ${this.isAdmin ? M : A`<p class="muted small">${this.t("checks.admin_only")}</p>`}
      ${this.error ? A`<p class="error" role="alert">${this.error}</p>` : M}
    </section>`;
	}
	ask(e) {
		this.error = "", this.confirming = e;
	}
	async decide(e) {
		let t = this.confirming;
		this.confirming = "";
		let n = this.installation?.entities[t];
		if (e && n && this.hass && this.isAdmin) try {
			await this.hass.callService("button", "press", { entity_id: n });
		} catch (e) {
			this.error = this.t(t in gm ? "checks.reset_failed" : "checks.restore_failed", { message: R(e, this.hass?.language) });
		}
	}
	lowestWaterCard() {
		let e = "lowest_water_suggestion", t = this.entity(e);
		if (!t) return M;
		let n = t.attributes, r = H(t), i = (e, t) => typeof e == "number" ? K(U(e), this.language, t) : null, a = (t, n) => typeof n == "string" ? X(this.texts, "sensor", e, `state_attributes.${t}.state.${n}`, n) : "", o = (t) => X(this.texts, "sensor", e, `state_attributes.${t}.name`, t), s = [], c = (e, t) => t && s.push(`${o(e)}: ${t}`);
		typeof n.water_of == "string" && c("water_of", a("water_of", n.water_of)), c("counted_burns", typeof n.counted_burns == "number" ? this.number(n.counted_burns, 0) : null), c("short_share", typeof n.short_share == "number" ? `${this.number(n.short_share, 0)} %` : null);
		let l = Ns(t);
		c("undecided_burns", l.undecided != null && l.undecided > 0 ? this.number(l.undecided, 0) : null);
		let u = l.band ? `${this.number(l.band[0], 0)}–${this.number(l.band[1], 0)} ${V()}` : null;
		c("reference", u ?? i(n.reference, 1)), c("window_days", typeof n.window_days == "number" ? this.number(n.window_days, 0) : null), typeof n.source == "string" && c("source", a("source", n.source));
		let d = i(n.estimate_from_power, 0), f = Array.isArray(n.missing) ? n.missing.filter((e) => typeof e == "string") : [], p = As(t), m = r == null ? Ms(t) : null, h = typeof n.state == "string" ? n.state : null, g = u == null ? null : h === "good_enough" ? this.t("checks.lowest_water_good_band", { band: u }) : h === "undecided" && l.undecided != null && l.counted != null ? this.t("checks.lowest_water_undecided_band", {
			undecided: this.number(l.undecided, 0),
			counted: this.number(l.counted, 0),
			band: u
		}) : h === "no_data" && l.counted != null && l.needed != null ? this.t("checks.lowest_water_counting_band", {
			counted: this.number(l.counted, 0),
			needed: this.number(l.needed, 0),
			band: u
		}) : null, _ = l.outdoor == null ? null : `${this.number(l.outdoor, 0)} ${V()}`;
		return A`<section class="card">
      <div class="head"><h3>${this.nameOf("sensor", e)}</h3></div>
      <div class="big">${m ? this.t(m) : K(r, this.language, 0)}</div>
      ${g ? A`<p>${g}</p>` : p ? A`<p>${this.t(p)}</p>` : typeof n.state == "string" ? A`<p>${a("state", n.state)}</p>` : M}
      ${s.length ? A`<p class="muted small">${s.join(" · ")}</p>` : M}
      ${d ? A`<p class="muted small">
            ${o("estimate_from_power")}: ${d}
            ${this.t(_ ? "checks.lowest_water_estimate_at" : "checks.lowest_water_estimate_if", { outdoor: _ ?? "" })}
          </p>` : typeof n.estimate_gap == "string" ? A`<p class="muted small">${o("estimate_gap")} ${a("estimate_gap", n.estimate_gap)}</p>` : M}
      ${f.length ? A`<p class="muted small">${o("missing")}: ${f.map((e) => a("missing", e)).join(", ")}</p>` : M}
      <p class="muted small">${this.t("checks.lowest_water_hint")}</p>
    </section>`;
	}
	render() {
		if (!this.hass || !this.installation) return M;
		let e = this.confirming;
		return A`
      <div class="grid">
        ${this.diagnosisCard()} ${this.alarmsCard()} ${this.signalsCard()}
        ${this.waterSourceCard()} ${this.boilerSetpointCard()}
        ${this.cutoffCard()} ${this.valvesCard()}
        ${this.buildingCard()} ${this.lowestWaterCard()}
      </div>
      ${e ? A`<dialog aria-labelledby="reset-title" @cancel=${() => this.confirming = ""}>
            <h2 id="reset-title">
              ${e in gm ? this.nameOf("button", e) : this.t("checks.restore")}
            </h2>
            <p>${this.confirmText(e)}</p>
            <div class="actions">
              <button class="text" @click=${() => void this.decide(!1)}>${this.t("checks.cancel")}</button>
              <button class="primary" @click=${() => void this.decide(!0)}>
                ${this.t(e in gm ? "checks.reset" : "checks.restore")}
              </button>
            </div>
          </dialog>` : M}
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      --sb-good: #2e7d32;
      --sb-warn: #a35f00;
      --sb-bad: #c62828;
      --sb-on-mark: #fff;
    }
    :host([dark]) {
      --sb-good: #66bb6a;
      --sb-warn: #f0a030;
      --sb-bad: #ef6a5e;
      --sb-on-mark: #111;
    }
    /* U4 (the owner, 2026-12-07: cards of very different heights side by side left big gaps):
       the cards flow in columns, each under the one before 16 px apart, as in a masonry — their
       heights follow their data, so rows could never align them —; at least 440 px wide, three at
       most, one on a phone, the diagnosis first. */
    .grid {
      columns: 440px 3;
      column-gap: 16px;
    }
    .grid > .card {
      break-inside: avoid;
      margin: 0 0 16px;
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
      gap: 6px 12px;
      margin-bottom: 8px;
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
    .verdict {
      font-size: 22px;
      font-weight: 600;
      margin: 4px 0;
    }
    .verdict.worth_a_look {
      color: var(--sb-warn);
    }
    .big {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
    }
    .breaks {
      container: sb-breaks / inline-size;
    }
    .breaks h4 {
      margin: 12px 0 0;
      font-size: 14px;
      font-weight: 600;
    }
    .breaks .scroll {
      overflow-x: auto;
    }
    .breaks table {
      width: 100%;
      border-collapse: collapse;
    }
    .breaks th,
    .breaks td {
      padding: 4px 6px;
      text-align: end;
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .breaks thead th {
      font-weight: 500;
      color: var(--secondary-text-color);
      border-top: 0;
      vertical-align: bottom;
    }
    .breaks th:first-child {
      text-align: start;
    }
    .breaks tr.crossover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.04));
    }
    /* A card too narrow for the table's words (540 px holds the Polish ones): each band a line —
       its name, then each value after its column's header. */
    @container sb-breaks (max-width: 539px) {
      .breaks thead {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .breaks table,
      .breaks tbody {
        display: block;
      }
      .breaks tr {
        display: flex;
        flex-wrap: wrap;
        gap: 2px 12px;
        padding: 6px 4px;
        border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      }
      .breaks th,
      .breaks td {
        display: inline;
        padding: 0;
        border: 0;
        text-align: start;
      }
      .breaks th[scope="row"] {
        flex-basis: 100%;
      }
      .breaks td::before {
        content: attr(data-label) ": ";
        color: var(--secondary-text-color);
      }
    }
    .rows {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
    }
    .rows li {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .row {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 8px 0;
      width: 100%;
      box-sizing: border-box;
    }
    .rows li.row {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    button.action {
      appearance: none;
      border: 0;
      background: transparent;
      color: inherit;
      font: inherit;
      text-align: start;
      cursor: pointer;
      border-radius: 6px;
      padding: 8px 4px;
    }
    button.action:hover {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    button.action:focus-visible,
    button.link:focus-visible,
    button.outline:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .what {
      display: flex;
      flex-direction: column;
      gap: 2px;
      flex: 1;
      min-width: 0;
    }
    .value {
      font-variant-numeric: tabular-nums;
    }
    .mark {
      flex: none;
      display: inline-grid;
      place-items: center;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      font-size: 12px;
      font-weight: 700;
      color: var(--sb-on-mark);
      background: var(--disabled-color, #9c9a93);
      margin-top: 1px;
    }
    .mark.alarm,
    .mark.unavailable {
      background: var(--sb-bad);
    }
    .mark.warning,
    .mark.stale,
    .mark.problem {
      background: var(--sb-warn);
    }
    .mark.clear,
    .mark.ok,
    .mark.fine {
      background: var(--sb-good);
    }
    .mark.info {
      background: var(--info-color, var(--primary-color));
    }
    .chip {
      flex: none;
      font-size: 12px;
      font-weight: 500;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid currentColor;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .chip.alarm,
    .chip.unavailable {
      color: var(--sb-bad);
    }
    .chip.warning,
    .chip.stale {
      color: var(--sb-warn);
    }
    .chip.ok,
    .chip.clear {
      color: var(--sb-good);
    }
    .chip.source {
      color: var(--primary-color);
    }
    .calm {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .warn-text {
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--sb-warn);
    }
    details {
      margin-top: 8px;
    }
    summary {
      cursor: pointer;
      color: var(--secondary-text-color);
      font-size: 13px;
      padding: 4px 0;
    }
    .buildings {
      display: grid;
      gap: 16px;
      margin-top: 8px;
    }
    .building + .building {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding-top: 12px;
    }
    .label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    button.link {
      appearance: none;
      border: 0;
      background: transparent;
      color: var(--primary-color);
      font: inherit;
      font-size: 13px;
      cursor: pointer;
      padding: 4px;
    }
    button.outline {
      appearance: none;
      border: 1px solid var(--primary-color);
      background: transparent;
      color: var(--primary-color);
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      margin-top: 4px;
    }
    button.outline:disabled {
      border-color: var(--disabled-color, #bdbdbd);
      color: var(--disabled-color, #bdbdbd);
      cursor: default;
    }
    .sr {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
    }
    dialog {
      border: 0;
      border-radius: var(--ha-dialog-border-radius, 16px);
      padding: 24px;
      max-width: 440px;
      width: calc(100% - 32px);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    dialog::backdrop {
      background: rgba(0, 0, 0, 0.45);
    }
    dialog h2 {
      font-size: 20px;
      margin: 0 0 8px;
    }
    dialog p {
      margin: 0;
      color: var(--secondary-text-color);
    }
    .actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
      margin-top: 20px;
    }
    .actions button {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 40px;
      padding: 0 16px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
    }
    .actions .text {
      background: transparent;
      color: var(--primary-color);
    }
    .actions .primary {
      background: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-status") || customElements.define(mm, vm);
// src/use.ts
function ym(e) {
	let t = (e) => e == null ? e : e * En(1);
	return {
		...e,
		degree_days: e.degree_days == null ? null : Tn(e.degree_days),
		per_degree_day: t(e.per_degree_day) ?? null,
		low: t(e.low),
		high: t(e.high)
	};
}
function bm(e) {
	return e.per_degree_day != null && e.low != null && e.high != null ? [e.low, e.high] : null;
}
var xm = 7;
function Sm(e, t) {
	return (t - 1 - e) % 2 == 0;
}
function Cm(e) {
	return e ? e.per_degree_day == null ? e.days < xm ? "days" : e.gas == null ? "gas" : e.degree_days == null ? "degree_days" : "mild" : null : "no_week";
}
function wm(e, t, n) {
	let r = W(e);
	if (r == null) return null;
	let i = G(r, n, 1);
	return typeof t == "string" && t ? `${i} ${t}` : i;
}
function Tm(e) {
	return e ? e.degree_days == null ? e.days < xm ? "days" : "degree_days" : null : "no_week";
}
var Em = [
	"weather",
	"dhw",
	"settings",
	"other"
];
function Dm(e) {
	let t = e.contributions ?? {}, n = Array.isArray(e.not_judged) ? e.not_judged : [], r = Em.map((e) => {
		let n = t[e];
		return typeof n == "number" && Number.isFinite(n) ? n : null;
	}), i = Math.max(0, ...r.map((e) => Math.abs(e ?? 0)));
	return Em.map((t, a) => {
		let o = r[a];
		return {
			cause: t,
			amount: o,
			width: o == null || i === 0 ? 0 : Math.abs(o) / i * 100,
			more: (o ?? 0) > 0,
			normal: t === "other" && e.other_within_normal === !0,
			judged: !n.includes(t)
		};
	});
}
function Om(e) {
	let t = Math.max(0, ...e.map((e) => bm(e)?.[1] ?? e.per_degree_day ?? 0));
	if (t <= 0) return 1;
	let n = t > 5 ? 2 : t > 1 ? 1 : .2;
	return Math.ceil(t * 1.1 / n) * n;
}
// src/use-view.ts
var km = "vtherm-smart-boiler-use";
function Am(e) {
	return Math.abs(e) < 1 ? 2 : 1;
}
var jm = 18e5, Mm = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			weeks: { state: !0 },
			error: { state: !0 },
			hovered: { state: !0 }
		};
	}
	constructor() {
		super(), this.retry = new B(this, () => this.hass?.connection), this.weeks = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchWeeks(), jm);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	firstUpdated() {
		this.fetchWeeks();
	}
	async fetchWeeks() {
		if (this.hass) try {
			let e = await this.hass.callWS({
				type: "vtherm_smart_boiler/days",
				since: Date.now() / 1e3
			});
			this.weeks = gt(e, "weeks").map(ym), this.error = "", this.retry.done("weeks");
		} catch (e) {
			if (this.retry.dropped(e, "weeks", () => this.fetchWeeks())) return;
			this.error = this.t("use.error", { message: R(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	get language() {
		return F(this.hass);
	}
	entity(e) {
		return this.hass?.states[this.installation?.entities[e] ?? ""];
	}
	date(e) {
		try {
			return new Intl.DateTimeFormat(this.language, {
				day: "numeric",
				month: "short",
				timeZone: L(this.hass)
			}).format(e * 1e3);
		} catch {
			return (/* @__PURE__ */ new Date(e * 1e3)).toISOString().slice(0, 10);
		}
	}
	degreeDaysDetail() {
		let e = this.entity("heating_threshold"), t = wm(e?.state, e?.attributes.unit_of_measurement, this.language);
		return t ? this.t("use.degree_days_detail_threshold", { threshold: t }) : this.t("use.degree_days_detail");
	}
	render() {
		if (!this.hass || !this.installation) return M;
		let e = this.language, t = this.weeks?.[this.weeks.length - 1], n = (t, n, r) => {
			let i = this.entity(t);
			if (!i) return M;
			let a = W(i.state), o = a == null && this.weeks && !this.error ? this.t(`use.why.${r ?? "other"}`) : "", s = i.attributes.unit_of_measurement;
			return A`<div class="card tile">
        <div class="tile-label">${this.t(`use.${t}`)}</div>
        <div class="tile-value">${a == null ? "—" : G(a, e, n)}${a != null && typeof s == "string" ? A` <span class="unit">${s}</span>` : M}</div>
        <div class="muted small">${o || (t === "degree_days" ? this.degreeDaysDetail() : this.t(`use.${t}_detail`))}</div>
      </div>`;
		}, r = this.entity("gas_per_degree_day"), i = typeof r?.attributes.unit_of_measurement == "string" ? r.attributes.unit_of_measurement : "", a = this.weeks ?? [], o = Om(a), s = this.entity("change_report"), c = s?.attributes ?? {}, l = Dm(c), u = typeof c.previous == "number" ? c.previous : null, d = typeof c.current == "number" ? c.current : null, f = typeof c.unit == "string" ? c.unit : "", p = W(s?.state), m = this.error ? null : a.length ? a.some((e) => e.per_degree_day != null) ? null : this.t(`use.why.${Cm(t) ?? "other"}`) : this.t("use.weeks_none"), h = (e, t) => A`<p class="empty"><b>${this.t(e)}</b> <span class="muted">${t.charAt(0).toUpperCase()}${t.slice(1)}</span></p>`, g = () => A`<section class="card wide">
      <h3>${this.t("use.weeks")}</h3>
      <p class="muted small">${this.t("use.weeks_hint")}</p>
      ${this.retry.waiting ? A`<p class="muted small">${this.t("panel.reconnecting")}</p>` : M}
      ${this.error ? A`<p class="error" role="alert">${this.error}</p>` : A`
            <div class="bars" role="img" aria-label=${a.map((e) => this.weekText(e, i)).join("; ")}>
              ${a.map((t, n) => {
			let r = t.per_degree_day, s = r == null ? 0 : r / o * 100, c = bm(t);
			return A`<div
                  class="bar-cell"
                  @mouseenter=${() => this.hovered = this.weekText(t, i)}
                  @mouseleave=${() => this.hovered = ""}
                >
                  ${n === a.length - 1 && r != null ? A`<span class="bar-count">${G(r, e, 2)}</span>` : M}
                  <span class="bar ${n === a.length - 1 ? "now" : ""} ${r == null ? "none" : ""}" style="height: ${r == null ? 100 : s.toFixed(1)}%"></span>
                  ${c ? A`<span
                        class="band"
                        aria-hidden="true"
                        style="bottom: ${(c[0] / o * 100).toFixed(1)}%; height: ${((c[1] - c[0]) / o * 100).toFixed(1)}%"
                      ></span>` : M}
                </div>`;
		})}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${a.map((e, t) => A`<span>${Sm(t, a.length) ? this.date(e.start) : ""}</span>`)}
            </div>
            <p class="muted small hover" aria-live="polite">${this.hovered || i}</p>
          `}
    </section>`, _ = (t, n) => A`<section class="card side">
      <h3>${this.t("use.change")}</h3>
      <p class="big">
        ${this.t("use.total", {
			sign: n - t > 0 ? "+" : n - t < 0 ? "−" : "±",
			value: G(Math.abs(n - t), e, Am(n - t)),
			unit: f,
			percent: p == null ? "—" : `${p > 0 ? "+" : ""}${G(p, e, 0)} %`
		})}
      </p>
      <p class="muted small">${this.t("use.change_hint")}</p>
      <div class="sides muted small"><span>← ${this.t("use.less")}</span><span>${this.t("use.more")} →</span></div>
      ${l.map((t) => A`<div class="cause">
          <div class="cause-head">
            <span>${this.t(`use.${t.cause}`)}
              ${t.normal ? A`<span class="muted small"> · ${this.t("use.normal")}</span>` : M}
              ${t.judged ? M : A`<span class="muted small"> · ${this.t("use.not_judged")}</span>`}</span>
            <b>${t.amount == null ? "—" : `${t.amount > 0 ? "+" : t.amount < 0 ? "−" : "±"}${G(Math.abs(t.amount), e, Am(t.amount))} ${f}`}</b>
          </div>
          <div class="track">
            <span class="zero"></span>
            <span class="fill ${t.more ? "more" : "less"}" style="width: ${(t.width / 2).toFixed(1)}%"></span>
          </div>
        </div>`)}
      <div class="legend">
        <span><i class="more"></i>${this.t("use.more")}</span>
        <span><i class="less"></i>${this.t("use.less")}</span>
      </div>
    </section>`, v = s !== void 0 && u != null && d != null;
		return A`
      <section class="tiles">${n("gas_per_degree_day", 2, Cm(t))}${n("degree_days", 0, Tm(t))}</section>
      ${m == null || v ? A`<div class="row">
            ${m == null ? g() : M}
            ${v ? _(u, d) : M}
          </div>` : M}
      ${m != null && this.retry.waiting ? A`<p class="muted small">${this.t("panel.reconnecting")}</p>` : M}
      ${m == null ? M : h("use.weeks", m)}
      ${v ? M : h("use.change", this.t("use.no_report"))}
    `;
	}
	weekText(e, t) {
		let n = this.date(e.start);
		if (e.per_degree_day == null) return this.t("use.week_none", {
			date: n,
			why: this.t(`use.why.${Cm(e) ?? "other"}`)
		});
		let r = `${G(e.per_degree_day, this.language, 2)} ${t}`.trim(), i = bm(e);
		return i ? this.t("use.week_band", {
			date: n,
			value: r,
			low: G(i[0], this.language, 2),
			high: G(i[1], this.language, 2)
		}) : this.t("use.week", {
			date: n,
			value: r
		});
	}
	static {
		this.styles = o`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      --sb-bar: #2a78d6;
      --sb-more: #e34948;
      --sb-less: #2a78d6;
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
    .empty {
      margin: 0;
      font-size: 14px;
    }
    .empty + .empty {
      margin-top: -10px; /* the parts with nothing yet, one under the other */
    }
    .why::first-letter {
      text-transform: uppercase;
    }
    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 12px;
    }
    .tile {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .tile-label {
      font-size: 13px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .tile-value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .unit {
      font-size: 15px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    /* The weeks and the change against yesterday side by side, equally tall (U4); one under the
       other where the page is narrow. */
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: stretch;
    }
    .wide {
      flex: 999 1 560px;
    }
    .side {
      flex: 1 1 340px;
    }
    h3 {
      margin: 0 0 4px;
      font-size: 16px;
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .small {
      font-size: 12px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .bars {
      height: 200px;
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 6px;
      border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.2));
      margin-top: 14px;
    }
    .bar-cell {
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      position: relative;
    }
    .band {
      position: absolute;
      left: calc(50% - 1px);
      width: 2px;
      background: var(--primary-text-color);
      opacity: 0.5;
    }
    .bar {
      display: block;
      border-radius: 4px 4px 0 0;
      background: var(--sb-bar);
      opacity: 0.55;
    }
    .bar.now {
      opacity: 1;
    }
    .bar.none {
      opacity: 1;
      background: repeating-linear-gradient(
        135deg,
        transparent 0 4px,
        var(--divider-color, rgba(0, 0, 0, 0.12)) 4px 6px
      );
    }
    .bar-cell:hover .bar {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 1px;
    }
    /* The newest week's value over its bar, ending at its right side: on a phone, where it is
       wider than the bar, it reaches left, never past the card's inner spacing. */
    .bar-count {
      align-self: flex-end;
      white-space: nowrap;
      font-size: 12px;
      font-weight: 600;
      margin-bottom: 2px;
    }
    .bar-labels {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 6px;
      font-size: 11px;
      color: var(--secondary-text-color);
      text-align: center;
      margin-top: 6px;
      white-space: nowrap;
    }
    .bar-labels span:last-child {
      justify-self: end; /* as the newest week's value over its bar */
    }
    .hover {
      min-height: 16px;
      margin: 8px 0 0;
    }
    .big {
      font-size: 20px;
      font-weight: 700;
      margin: 6px 0 2px;
      font-variant-numeric: tabular-nums;
    }
    .sides {
      display: flex;
      justify-content: space-between;
      margin: 10px 0 6px;
    }
    .cause {
      margin-bottom: 12px;
    }
    .cause-head {
      display: flex;
      justify-content: space-between;
      gap: 8px;
      font-size: 13px;
      margin-bottom: 4px;
    }
    .cause-head b {
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    .track {
      position: relative;
      height: 18px;
      border-radius: 4px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .zero {
      position: absolute;
      top: 0;
      bottom: 0;
      left: 50%;
      width: 1px;
      background: var(--divider-color, rgba(0, 0, 0, 0.3));
    }
    .fill {
      position: absolute;
      top: 4px;
      bottom: 4px;
    }
    .fill.more {
      left: 50%;
      border-radius: 0 4px 4px 0;
      background: var(--sb-more);
    }
    .fill.less {
      right: 50%;
      border-radius: 4px 0 0 4px;
      background: var(--sb-less);
    }
    .legend {
      display: flex;
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .legend i {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 3px;
    }
    .legend .more {
      background: var(--sb-more);
    }
    .legend .less {
      background: var(--sb-less);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-use") || customElements.define(km, Mm);
// src/version.ts
function Nm(e) {
	try {
		return new URL(e).searchParams.get("v") || null;
	} catch {
		return null;
	}
}
function Pm(e, t) {
	return e != null && typeof t == "string" && t !== "" && t !== e;
}
// src/dashboard-views.ts
var Fm = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { attribute: !1 },
			load: { state: !0 }
		};
	}
	constructor() {
		super(), this.requested = !1, this.retry = new B(this, () => this.hass?.connection), this.narrow = !1, this.load = { kind: "loading" };
	}
	willUpdate() {
		xn(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
	}
	async ask() {
		let e = this.hass;
		return _t(await e.callWS({ type: "vtherm_smart_boiler/installation" }));
	}
	async fetchInstallation() {
		if (this.hass) try {
			let e = await this.ask();
			this.retry.done("installation"), this.load = {
				kind: "ready",
				installation: e
			};
		} catch (e) {
			if (this.retry.dropped(e, "installation", () => this.fetchInstallation())) return;
			this.load = pt(e).code === "not_running" ? { kind: "not_running" } : {
				kind: "error",
				message: R(e, this.hass?.language)
			};
		}
	}
	async refetchSoon() {
		if (!this.hass) return;
		let e = await xt(() => this.ask(), {
			everyMs: 2e3,
			withinMs: 3e4,
			wait: (e) => new Promise((t) => window.setTimeout(t, e))
		});
		e.kind === "ready" ? (this.retry.done("installation"), this.load = {
			kind: "ready",
			installation: e.value
		}) : e.kind === "not_running" ? (this.retry.done("installation"), this.load = { kind: "not_running" }) : this.retry.dropped(e.error, "installation", () => this.refetchSoon()) || (this.load = {
			kind: "error",
			message: R(e.error, this.hass?.language)
		});
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	content(e) {
		return M;
	}
	render() {
		let e = this.retry.waiting ? this.t("panel.reconnecting") : "";
		switch (this.load.kind) {
			case "loading": return A`<p class="note">${this.t("panel.loading")}</p>
          ${e ? A`<p class="note">${e}</p>` : M}`;
			case "not_running": return A`<p class="note">${this.t("panel.not_running")}</p>`;
			case "error": return A`<p class="note error" role="alert">${this.t("panel.error", { message: this.load.message })}</p>`;
			case "ready": return A`${e ? A`<p class="note">${e}</p>` : M}${this.content(this.load.installation)}`;
		}
		return M;
	}
	static {
		this.styles = o`
    :host {
      display: block;
    }
    .note {
      margin: 0;
      padding: 8px 0;
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
  `;
	}
}, Im = Nm(import.meta.url), Lm = new class extends EventTarget {
	constructor(...e) {
		super(...e), this.range = tt;
	}
	pick(e) {
		st(e, this.range) || (this.range = e, this.dispatchEvent(new Event("change")));
	}
}(), Rm = class extends Fm {
	constructor(...e) {
		super(...e), this.ownVersion = Im, this.reload = () => window.location.reload();
	}
	updated(e) {
		super.updated(e);
		let t = this.hass?.connection;
		if (!t || typeof t.addEventListener != "function" || this.listening?.connection === t) return;
		this.stopListening();
		let n = () => {
			this.retry.waiting || this.fetchInstallation();
		};
		t.addEventListener("ready", n), this.listening = {
			connection: t,
			listener: n
		};
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.stopListening();
	}
	stopListening() {
		this.listening?.connection.removeEventListener?.("ready", this.listening.listener), this.listening = void 0;
	}
	render() {
		return A`${this.load.kind === "ready" && Pm(this.ownVersion, this.load.installation.page_version) ? A`<p class="stale" role="status">
          ${this.t("panel.stale")}
          <button class="reload" @click=${() => this.reload()}>${this.t("panel.reload")}</button>
        </p>` : M}${super.render()}`;
	}
	static {
		this.styles = o`
    ${Fm.styles}
    /* The dashboard gives a plugin's page the bare content area, while its own pages pad
       themselves 16 px from its menu and the screen's edges (its Configuration pages): the same
       gutter on every page of the tab, as on its last, the settings (settings-view.ts), so the
       content does not shift from one page to the next (the owner, 2026-12-07). A widget, which
       the dashboard draws in a box of its own, has none (DashboardView). */
    :host {
      padding: 16px;
      box-sizing: border-box;
    }
    .stale {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px 12px;
      margin: 0 0 12px;
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--warning-color, #ffa600);
      font-size: 14px;
    }
    button.reload {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      color: var(--text-primary-color, #fff);
      background: var(--primary-color, #03a9f4);
    }
    button.reload:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
  `;
	}
}, zm = class extends Rm {
	static {
		this.properties = {
			...Rm.properties,
			range: { state: !0 }
		};
	}
	constructor() {
		super(), this.follow = () => {
			this.range = Lm.range;
		}, this.range = Lm.range;
	}
	connectedCallback() {
		super.connectedCallback(), Lm.addEventListener("change", this.follow), this.follow();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), Lm.removeEventListener("change", this.follow);
	}
	pick(e) {
		Lm.pick(e);
	}
}, Bm = class extends zm {
	content(e) {
		return A`<vtherm-smart-boiler-burner
      .hass=${this.hass}
      .installation=${e}
      .range=${this.range}
      @range-changed=${(e) => this.pick(e.detail)}
    ></vtherm-smart-boiler-burner>`;
	}
}, Vm = class extends Rm {
	content(e) {
		return A`<vtherm-smart-boiler-use .hass=${this.hass} .installation=${e}></vtherm-smart-boiler-use>`;
	}
}, Hm = class extends Rm {
	get only() {
		return "burner";
	}
	content(e) {
		return A`<vtherm-smart-boiler-analyses
      .hass=${this.hass}
      .installation=${e}
      .only=${this.only}
    ></vtherm-smart-boiler-analyses>`;
	}
}, Um = class extends Hm {
	get only() {
		return "energy";
	}
}, Wm = class extends Hm {
	get only() {
		return "diagnostics";
	}
}, Gm = class extends Rm {
	static {
		this.properties = {
			...Rm.properties,
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.texts = null;
	}
	willUpdate() {
		super.willUpdate();
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Y).then((e) => this.texts = e, () => this.texts = null));
	}
}, Km = class extends Gm {
	content(e) {
		return A`<vtherm-smart-boiler-journal
      .hass=${this.hass}
      .installation=${e}
      .texts=${this.texts}
      .chart=${!1}
    ></vtherm-smart-boiler-journal>`;
	}
}, qm = class extends Gm {
	content(e) {
		return A`<vtherm-smart-boiler-status
      .hass=${this.hass}
      .installation=${e}
      .texts=${this.texts}
    ></vtherm-smart-boiler-status>`;
	}
};
for (let [e, t] of [
	[Xf, Bm],
	[Zf, Vm],
	[Qf, Hm],
	[$f, Um],
	[ep, Wm],
	[tp, Km],
	[np, qm]
]) customElements.get(e) || customElements.define(e, t);
var Jm = class extends zm {
	content(e) {
		return A`<vtherm-smart-boiler-overview
      .parts=${If}
      .hass=${this.hass}
      .installation=${e}
      .range=${this.range}
      .picker=${!0}
      @installation-changed=${() => void this.refetchSoon()}
      @range-changed=${(e) => this.pick(e.detail)}
    ></vtherm-smart-boiler-overview>`;
	}
};
customElements.get("vtherm-smart-boiler-dashboard-overview") || customElements.define(Wf, Jm);
// src/sent-setpoint.ts
var Ym = [
	"heating",
	"idle",
	"fallback",
	"boiler_fault"
], Xm = .5, Zm = [
	"limit_circuit_need",
	"mixing_only",
	"comfort_correction",
	"limit_circuit_max"
];
function Qm(e, t, n) {
	return e === "limit_circuit_need" ? t > n : e !== "limit_circuit_max" || t < n;
}
function $m(e) {
	let t = Mc(e)?.phase;
	return e.attributes.heating_on === !1 && (t === "waiting" || t === "heating");
}
var eh = (e, t) => Math.abs(e - t) >= Xm;
function th(e, t, n) {
	if (!e || e.state === "unavailable" || !t || !Ym.includes(t.state)) return null;
	let r = t.attributes;
	if (r.writes_stopped === !0 || $m(t)) return null;
	let i = r.setpoint_probe === "raised", a = i ? r.setpoint_probe_value : e.attributes.requested, o = typeof a == "number" ? U(a) : null;
	if (o == null) return null;
	let s = [];
	if (i || n == null || !eh(o, n)) return {
		value: o,
		why: s
	};
	if (r.heating_on === !1) return {
		value: o,
		why: [{ kind: "off" }]
	};
	let c = typeof r.target == "number" ? U(r.target) : null, l = Array.isArray(r.reasons) ? r.reasons : [];
	if (c != null && l.includes("ramp") && s.push({
		kind: "ramp",
		target: c
	}), c != null && eh(c, n)) for (let e of Zm) l.includes(e) && Qm(e, c, n) && s.push({
		kind: "reason",
		code: e
	});
	return {
		value: o,
		why: s
	};
}
function nh(e, t, n, r, i) {
	let a = n?.ramp_k_per_min;
	return t.why.map((o) => {
		if (o.kind === "off") return e("sent_setpoint.off");
		if (o.kind === "reason") {
			let e = i(o.code);
			return e && `${e}.`;
		}
		let s = K(o.target, r), c = n?.fall_k_per_min;
		return !(typeof c == "number" && Number.isFinite(c) && c > 0 && t.value > o.target) && typeof a == "number" && Number.isFinite(a) && a > 0 ? e("sent_setpoint.ramp", {
			target: s,
			rate: jn(a, r)
		}) : e("sent_setpoint.ramp_plain", { target: s });
	}).filter(Boolean).join(" ");
}
// src/dashboard-widgets.ts
var rh = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z", ih = 500, ah = 820, oh = 6e4;
function sh(e) {
	let t = e.entities ?? {}, n = "";
	for (let [r, i] of Object.entries(t)) i?.platform === "vtherm_smart_boiler" && r.startsWith("binary_sensor.") && (n += `${r}=${e.states[r]?.state ?? ""};`);
	return n;
}
var ch = class {
	constructor(e) {
		this.host = e, this.state = { kind: "loading" }, this.asking = !1, this.askedAt = 0, this.seen = "", e.addController(this), this.retry = new B(e, () => e.hass?.connection);
	}
	hostUpdate() {
		let e = this.host.hass;
		if (!e || this.asking) return;
		let t = sh(e);
		this.askedAt && t === this.seen && Date.now() - this.askedAt < oh || (this.seen = t, this.ask());
	}
	async ask() {
		let e = this.host.hass;
		if (e) {
			this.asking = !0, this.askedAt = Date.now();
			try {
				let t = Ca(await e.callWS({ type: "vtherm_smart_boiler/alarms" }));
				this.retry.done("alarms"), this.state = {
					kind: "ready",
					view: t
				};
			} catch (t) {
				this.retry.dropped(t, "alarms", () => this.ask()) || (this.state = pt(t).code === "not_running" ? { kind: "not_running" } : {
					kind: "error",
					message: R(t, e.language)
				});
			} finally {
				this.asking = !1, this.host.requestUpdate();
			}
		}
	}
}, lh = A`<ha-spinner size="small" aria-hidden="true"></ha-spinner>`, uh = o`
  :host {
    display: block;
    box-sizing: border-box;
    min-width: 0;
    padding: 16px;
    color: var(--primary-text-color);
  }
  h3 {
    margin: 0 0 8px;
    font-size: 1rem;
    font-weight: 600;
    line-height: 1.3;
    color: var(--primary-text-color);
    overflow-wrap: anywhere;
  }
  .waiting {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 40px;
    color: var(--secondary-text-color);
  }
  .muted {
    color: var(--secondary-text-color);
  }
  .small {
    font-size: 13px;
  }
  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  .mark {
    flex: none;
    display: inline-grid;
    place-items: center;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    font-size: 12px;
    font-weight: 700;
    color: var(--text-primary-color, #fff);
    background: var(--disabled-color, var(--secondary-text-color, #727272));
  }
  .mark.alarm {
    background: var(--error-color, #db4437);
  }
  .mark.warning,
  .mark.problem {
    background: var(--warning-color, #ffa600);
  }
  .mark.ok,
  .mark.well {
    background: var(--success-color, #43a047);
  }
  .error {
    color: var(--error-color, #db4437);
  }
`, dh = {
	ok: "✓",
	problem: "!",
	unknown: "?",
	off: "–",
	not_set_up: "–"
}, fh = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { attribute: !1 },
			open: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.feed = new ch(this), this.narrow = !1, this.open = /* @__PURE__ */ new Set(), this.texts = null;
	}
	willUpdate() {
		xn(this.hass);
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Y).then((e) => this.texts = e, () => this.texts = null));
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	known(e, t) {
		let n = this.t(e, t);
		return n === e ? null : n;
	}
	get userLanguage() {
		return F(this.hass);
	}
	alarmName(e, t) {
		let n = t ? this.hass?.states[t]?.attributes.friendly_name : void 0;
		return X(this.texts, "binary_sensor", e, "name", typeof n == "string" ? n : e);
	}
	signalName(e) {
		return X(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${e}`, e);
	}
	toggle(e) {
		let t = new Set(this.open);
		t.has(e) ? t.delete(e) : t.add(e), this.open = t;
	}
	render() {
		let e = A`<h3>${this.t("dashboard.widget.alarms.title")}</h3>`, t = this.feed.state;
		switch (t.kind) {
			case "loading": return A`${e}<div class="waiting" role="status">${lh}<span>${this.t("panel.loading")}</span></div>`;
			case "not_running": return A`${e}<p class="muted">${this.t("panel.not_running")}</p>`;
			case "error": return A`${e}<p class="error" role="alert">${this.t("panel.error", { message: t.message })}</p>`;
			case "ready": return A`${e}${this.content(t.view)}`;
		}
		return M;
	}
	content(e) {
		let t = e.unknown.map((t) => {
			let n = e.shortfalls[t], r = this.alarmName(t);
			return n ? `${r} (${wa((e, t) => this.t(e, t), t, n)})` : r;
		}).join(", ");
		return A`
      ${this.summary(e)}
      ${e.alarms.length ? A`<ul class="alarms">${e.alarms.map((e) => this.alarmRow(e))}</ul>` : M}
      ${t ? A`<p class="muted small">${this.t("dashboard.widget.alarms.unknown_alarms", { names: t })}</p>` : M}
      <h4 class="muted small">${this.t("dashboard.widget.alarms.checks")}</h4>
      <ul class="checks">
        ${e.checks.map((e) => this.checkRow(e))}
      </ul>
    `;
	}
	summary(e) {
		let t = Ea(e), { alarms: n, warnings: r } = Ta(e), i = t === "alarm" || t === "warning" ? this.t("dashboard.widget.alarms.summary_counts", {
			alarms: String(n),
			warnings: String(r)
		}) : this.summaryText(t, e);
		return A`<p class="summary ${t}" role="status">
      <span class="mark ${t === "attention" ? "problem" : t}" aria-hidden="true">${t === "well" ? "✓" : t === "unknown" ? "?" : "!"}</span><span>${i}</span>
    </p>`;
	}
	summaryText(e, t) {
		let n = (e) => this.t(`dashboard.widget.alarms.check_${e.key}`);
		if (e === "attention") {
			let e = t.checks.filter((e) => e.state === "problem").map((e) => `${n(e)} (${this.checkDetail(e)})`).join("; ");
			return this.t("dashboard.widget.alarms.summary_attention", { names: e });
		}
		if (e === "unknown") {
			let e = t.checks.filter((e) => e.state === "unknown").map(n).join(", ");
			if (e) return this.t("dashboard.widget.alarms.summary_unknown_checks", { names: e });
		}
		return this.t(`dashboard.widget.alarms.summary_${e}`);
	}
	alarmRow(e) {
		let t = this.open.has(e.key), n = `why-${e.key}`, r = ms((e, t) => this.t(e, t), this.hass?.states ?? {}, e.key, e.entity_id), i = Zs((e, t) => this.t(e, t), this.hass?.states ?? {}, e.key, e.entity_id);
		return A`<li class="alarm ${e.level}" data-key=${e.key}>
      <div class="line">
        <span class="mark ${e.level}" aria-hidden="true">!</span>
        <span class="name">${this.alarmName(e.key, e.entity_id)}</span>
        <span class="chip ${e.level}">${this.t(`checks.severity_${e.level}`)}</span>
        <button class="why" aria-expanded=${t ? "true" : "false"} aria-controls=${n} @click=${() => this.toggle(e.key)}>
          ${this.t("dashboard.widget.alarms.why")}
        </button>
      </div>
      ${r.map((e) => A`<p class="found muted small">${e}</p>`)}
      ${i.map((e) => A`<p class="found muted small">${e}</p>`)}
      ${t ? this.whyPart(e, n) : M}
    </li>`;
	}
	whyPart(e, t) {
		let n = e.key, r = [
			this.known(`journal.about_${n}`),
			e.reason ? X(this.texts, "binary_sensor", n, `state_attributes.reason.state.${e.reason}`, "") : "",
			e.finding ? fs(this.texts, n, e.finding) ?? this.known(`why.finding_${e.finding}`) ?? X(this.texts, "binary_sensor", n, `state_attributes.status.state.${e.finding}`, e.finding) : "",
			this.limitLine(e),
			e.since == null ? "" : this.t("dashboard.widget.alarms.since", { time: Ai(e.since * 1e3, this.userLanguage, I(this.hass)) })
		].filter((e) => !!e), i = {
			language: this.userLanguage,
			timeZone: I(this.hass),
			t: (e, t) => this.t(e, t)
		}, a = e.why ? Ni(e.why).told : [];
		return A`<div class="why-part" id=${t}>
      ${r.map((e) => A`<p>${e}</p>`)}
      ${a.length ? A`<dl class="facts">
            ${a.map((t) => A`<div>
                <dt>${Oi(t, i)}</dt>
                <dd>${Mi(t, i, e.why?.rows ?? [])}</dd>
              </div>`)}
          </dl>` : M}
      ${!r.length && !a.length ? A`<p class="muted">${this.t("dashboard.widget.alarms.why_none")}</p>` : M}
    </div>`;
	}
	limitLine(e) {
		if (e.limit == null) return "";
		let t = X(this.texts, "binary_sensor", e.key, "state_attributes.limit.name", "");
		return t ? `${t}: ${G(e.limit, this.userLanguage, e.limit % 1 == 0 ? 0 : 1)}` : "";
	}
	checkRow(e) {
		return A`<li class="check" data-key=${e.key}>
      <span class="mark ${e.state}" aria-hidden="true">${dh[e.state] ?? "?"}</span>
      <span class="what">
        <span class="label">${this.t(`dashboard.widget.alarms.check_${e.key}`)}</span>
        <span class="muted small">${this.checkDetail(e)}</span>
      </span>
      <span class="sr">${this.t(`dashboard.widget.alarms.state_${e.state}`)}</span>
    </li>`;
	}
	checkDetail(e) {
		let t = (e) => e.map((e) => this.signalName(e)).join(", "), { key: n, state: r, codes: i } = e;
		if (n === "pressure" && r !== "not_set_up") {
			let t = e.value == null ? "—" : `${G(e.value, this.userLanguage, 1)} bar`, n = i.map((e) => this.alarmName(e)).join(", ");
			return n ? `${t} · ${n}` : t;
		}
		if (n === "control" && i.length) return Qc(i[0], X(this.texts, "sensor", "control_state", `state.${i[0]}`, i[0]), (e, t) => this.t(e, t));
		if (n === "verdict" && i.length) {
			let e = X(this.texts, "sensor", "verdict", `state.${i[0]}`, i[0]), t = i.slice(1).map((e) => X(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${e}`, e));
			return t.length ? `${e}: ${t.join(", ")}` : e;
		}
		return r === "not_set_up" ? n === "control" ? this.t("status.monitoring") : this.t("dashboard.widget.alarms.not_set_up") : r === "unknown" ? this.t("checks.not_known") : n === "link" ? r === "ok" ? this.t("dashboard.widget.alarms.link_ok") : [this.t("dashboard.widget.alarms.link_lost"), t(i)].filter(Boolean).join(": ") : r === "problem" && i.length ? t(i) : n === "signals" && r === "ok" ? this.t("dashboard.widget.alarms.signals_ok") : n === "boiler_fault" && r === "ok" ? this.t("dashboard.widget.alarms.boiler_fault_ok") : this.t(`dashboard.widget.alarms.state_${r}`);
	}
	static {
		this.styles = [uh, o`
      .summary {
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 0 0 8px;
        font-weight: 600;
      }
      .summary.alarm {
        color: var(--error-color, #db4437);
      }
      .summary.warning,
      .summary.attention {
        color: var(--warning-color, #ffa600);
      }
      .summary.well {
        color: var(--success-color, #43a047);
      }
      ul {
        list-style: none;
        margin: 0;
        padding: 0;
      }
      .alarms > li {
        border-top: 1px solid var(--divider-color);
        padding: 6px 0;
      }
      .line {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 10px;
      }
      .name {
        flex: 1 1 140px;
        min-width: 0;
        overflow-wrap: anywhere;
      }
      .chip {
        flex: none;
        font-size: 12px;
        font-weight: 500;
        padding: 2px 8px;
        border-radius: 999px;
        border: 1px solid currentColor;
        white-space: nowrap;
      }
      .chip.alarm {
        color: var(--error-color, #db4437);
      }
      .chip.warning {
        color: var(--warning-color, #ffa600);
      }
      button.why {
        appearance: none;
        border: 0;
        background: transparent;
        color: var(--primary-color);
        font: inherit;
        font-weight: 600;
        min-height: 32px;
        padding: 0 6px;
        border-radius: 6px;
        cursor: pointer;
      }
      button.why:focus-visible {
        outline: 2px solid var(--primary-color);
        outline-offset: 2px;
      }
      .found {
        margin: 2px 0 2px 30px;
        overflow-wrap: anywhere;
      }
      .why-part {
        margin: 4px 0 4px 30px;
        font-size: 13px;
        color: var(--secondary-text-color);
      }
      .why-part p {
        margin: 2px 0;
      }
      .facts {
        display: grid;
        gap: 2px;
        margin: 4px 0 0;
      }
      .facts div {
        display: flex;
        flex-wrap: wrap;
        gap: 0 8px;
      }
      .facts dt::after {
        content: ":";
      }
      .facts dd {
        margin: 0;
        color: var(--primary-text-color);
        font-variant-numeric: tabular-nums;
      }
      h4 {
        margin: 10px 0 4px;
        font-weight: 500;
      }
      .checks {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 8px 16px;
      }
      .check {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        min-width: 0;
      }
      .check .mark {
        margin-top: 1px;
      }
      .what {
        display: flex;
        flex-direction: column;
        min-width: 0;
        overflow-wrap: anywhere;
      }
    `];
	}
}, ph = class extends Fm {
	waitingHeading() {
		return "";
	}
	render() {
		if (this.load.kind !== "loading") return super.render();
		let e = this.waitingHeading();
		return A`${e ? A`<h3>${e}</h3>` : M}
      <div class="waiting" role="status">${lh}<span>${this.t("panel.loading")}</span></div>`;
	}
	static {
		this.styles = o`
    ${Fm.styles}
    ${uh}
  `;
	}
};
function mh(e) {
	let { installation: t, states: n, language: r, t: i } = e, a = n[t.entities.demand_count ?? ""]?.attributes.calling_zones, o = Array.isArray(a) ? new Set(a.filter((e) => typeof e == "string")) : null, s = t.room_names ?? {}, c = e.past === !0 ? /* @__PURE__ */ new Set() : Xs(t, n), l = qn(n[t.entities.control_state ?? ""]), u = hh(e);
	return Mu(e).circuits.map((e) => {
		let a = t.circuits.find((t) => t.id === e.id), d = a?.zones ?? [], f = /* @__PURE__ */ new Map(), p = /* @__PURE__ */ new Set();
		for (let e of d) {
			let t = s[e.entity_id] ?? e.entity_id;
			c.has(e.entity_id) && p.add(t);
			let n = o ? o.has(e.entity_id) : null, r = f.get(t);
			f.set(t, r === !0 || n === !0 ? !0 : n ?? r ?? null);
		}
		let m = e.mixing?.warning ?? e.second?.warning, h = ju(e, r, i), g, _ = a ? Dl(a, t, u, r, i) : {
			water: null,
			floor: null
		}, v = a?.return_sensor ? K(nr(n, a.return_sensor), r) : null;
		if (a && Hn(a)) {
			let e = er(a, n, Jn(l, a.id));
			h = [i("mixing.kind"), e.state ? i(`mixing.short_${e.state}`) : null].filter(Boolean).join(" · "), g = [
				{
					key: "mixed",
					value: K(e.mixed, r)
				},
				...v == null ? [] : [{
					key: "return",
					value: v
				}],
				{
					key: "setpoint",
					value: K(e.setpoint, r)
				}
			];
		} else if (a && (a.supply_sensor || a.return_sensor) && tr(a)) {
			let e = a.supply_sensor ? K(nr(n, a.supply_sensor), r) : null;
			g = [...e == null ? [] : [{
				key: "supply",
				value: e
			}], ...v == null ? [] : [{
				key: "return",
				value: v
			}]];
		}
		return {
			id: e.id,
			name: e.name,
			fed: h,
			state: e.state,
			active: e.active,
			rooms: [...f].map(([e, t]) => ({
				name: e,
				calls: t,
				...p.has(e) && t !== !0 ? { heldOpen: !0 } : {}
			})),
			...m ? { warning: m } : {},
			...g ? { figures: g } : {},
			..._.water ? { setting: _.water } : {},
			..._.floor ? { floorSetting: _.floor } : {},
			...e.waterNow ? { waterNow: e.waterNow } : {}
		};
	});
}
function hh(e) {
	let t = e.installation.curve, n = (e) => typeof e == "number" && Number.isFinite(e);
	return !t || !n(t.slope) || !n(t.shift) ? null : e.t("mixing.main_curve", {
		slope: G(t.slope, e.language, 2),
		shift: jn(t.shift, e.language, 1)
	});
}
var gh = class extends ph {
	static {
		this.properties = {
			...ph.properties,
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.feed = new ch(this), this.texts = null;
	}
	willUpdate() {
		super.willUpdate();
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Y).then((e) => this.texts = e, () => this.texts = null));
	}
	waitingHeading() {
		return this.t("dashboard.widget.boiler_now.title");
	}
	get userLanguage() {
		return F(this.hass);
	}
	entity(e) {
		return e ? this.hass?.states[e] : void 0;
	}
	values(e, t, n) {
		let r = (e, t) => this.t(e, t), i = this.userLanguage, a = (e) => t.find((t) => t.key === e)?.value, o = e.signals, s = [];
		if (An(o.modulation)) {
			let e = W(this.entity(o.modulation)?.state);
			s.push([
				"modulation",
				r("dashboard.widget.boiler_now.modulation"),
				e == null ? "—" : `${G(e, i, 0)} %`
			]);
		}
		let c = e.entities.curve_water_now;
		if (c && s.push([
			"curve",
			r("dashboard.widget.boiler_now.curve"),
			K(H(this.entity(c)), i)
		]), n && s.push([
			"sent",
			r("dashboard.widget.boiler_now.sent"),
			K(n.value, i)
		]), s.push([
			"flow",
			r("tiles.flow"),
			a("flow")
		], [
			"return",
			r("tiles.return"),
			a("return")
		]), o.pressure && s.push([
			"pressure",
			r("dashboard.widget.boiler_now.pressure"),
			this.pressure(o.pressure)
		]), o.dhw_active && Bu(e)) {
			let e = this.entity(o.dhw_active)?.state, t = e === "on" ? r("dashboard.widget.boiler_now.hot_water_on") : e === "off" ? r("dashboard.widget.boiler_now.hot_water_off") : "—";
			s.push([
				"hot_water",
				r("dashboard.widget.boiler_now.hot_water"),
				t
			]);
		}
		s.push([
			"outdoor",
			r("tiles.outdoor"),
			a("outdoor")
		]);
		let l = a("rooms");
		if (l !== void 0) {
			let t = new Set(e.circuits.flatMap((t) => t.zones.map((t) => e.room_names?.[t.entity_id] ?? t.entity_id))).size, n = l === "—" || !t ? l : r("dashboard.widget.boiler_now.rooms_of", {
				calling: l,
				total: G(t, i, 0)
			});
			s.push([
				"rooms",
				r("dashboard.widget.boiler_now.rooms_calling"),
				n
			]);
		}
		let u = /* @__PURE__ */ new Map();
		for (let [e, t, n] of s) n !== void 0 && u.set(e, [t, n]);
		return u;
	}
	pressure(e) {
		let t = this.entity(e), n = W(t?.state);
		if (!t || n == null) return "—";
		let r = t.attributes.unit_of_measurement;
		return this.hass?.formatEntityState?.(t) ?? `${G(n, this.userLanguage, 1)}${typeof r == "string" ? ` ${r}` : ""}`;
	}
	alarmsLine() {
		let e = this.feed.state;
		if (e.kind !== "ready") return M;
		let t = Ea(e.view), { alarms: n, warnings: r } = Ta(e.view), i = n + r > 0, a = i ? this.t("dashboard.widget.alarms.summary_counts", {
			alarms: String(n),
			warnings: String(r)
		}) : this.t("dashboard.widget.boiler_now.no_alarm"), o = i ? t : "well", s = a.split(" · ");
		return A`<p class="alarms-line ${o}">
      <span class="mark ${o}" aria-hidden="true">${i ? "!" : "✓"}</span
      ><span
        >${s.map((e, t) => A`<span class="nobreak">${e}${t < s.length - 1 ? " ·" : ""}</span>${t < s.length - 1 ? " " : ""}`)}</span
      >
    </p>`;
	}
	pairs(e, t) {
		let n = t.filter((t) => e.has(t));
		return n.length ? A`<dl class="pairs">
      ${n.map((t) => {
			let [n, r] = e.get(t);
			return A`<div class="pair" data-key=${t}>
          <dt class="muted small">${n}</dt>
          <dd>${r}</dd>
        </div>`;
		})}
    </dl>` : M;
	}
	circuitsGroup(e) {
		return e.length ? A`<section class="group circuits" data-group="circuits">
      <h4>${this.t("dashboard.widget.boiler_now.group_circuits")}</h4>
      <ul class="circuit-list">
        ${e.map((e) => A`<li class="circuit ${e.active ? "on" : ""}" data-circuit=${e.id}>
            <div class="circuit-head">
              <strong>${e.name}</strong>
              <span class="pill ${e.active ? "on" : ""}"
                >${this.t(fu(e.state))}</span
              >
            </div>
            <div class="muted small">${e.fed}</div>
            ${e.figures?.length ? A`<dl class="figures">
                  ${e.figures.map((e) => A`<div data-figure=${e.key}>
                      <dt>${this.t(`mixing.${e.key}_label`)}</dt>
                      <dd>${e.value}</dd>
                    </div>`)}
                </dl>` : M}
            ${e.setting ? A`<div class="muted small setting">${e.setting}</div>` : M}
            ${e.floorSetting ? A`<div class="muted small setting" data-floor-setting>${e.floorSetting}</div>` : M}
            ${e.waterNow ? A`<div class="small water-now" data-water-now=${e.waterNow.basis}>${e.waterNow.text}</div>` : M}
            ${e.warning ? A`<p class="mixing-warning small" role="status">
                  <span class="mark" aria-hidden="true">!</span><span>${e.warning}</span>
                </p>` : M}
            <ul class="rooms">
              ${e.rooms.length ? e.rooms.map((e) => A`<li class=${e.calls ? "calls" : ""}>
                      ${e.calls ? A`<span class="dot" aria-hidden="true"></span>` : M}${e.name}${e.calls ? A`<span class="calls-word"> · ${this.t("dashboard.widget.boiler_now.room_calls")}</span>` : e.heldOpen ? A`<span class="held-open"> · ${this.t("schematic.held_open")}</span>` : M}
                    </li>`) : A`<li class="muted">${this.t("dashboard.widget.boiler_now.no_rooms")}</li>`}
            </ul>
          </li>`)}
      </ul>
    </section>` : M;
	}
	content(e) {
		let t = this.hass, n = {
			installation: e,
			states: t.states,
			language: this.userLanguage,
			t: (e, t) => this.t(e, t),
			stateText: (e) => t.formatEntityState?.(e) ?? e.state,
			callReasonText: (e) => X(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${e}`, "")
		}, { status: r, tiles: i } = dl(n), a = e.entities, o = th(this.entity(a.control_setpoint), this.entity(a.control_state), H(this.entity(a.curve_water_now))), s = o ? nh(n.t, o, e.curve, this.userLanguage, (e) => X(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, "")) : "", c = this.values(e, i, o), l = Math.ceil(Id(ku(e), 1).width), u = Math.min(ah, Math.max(ih, l));
		return A`
      <h3>${this.t("dashboard.widget.boiler_now.title")}</h3>
      <div class="now" style=${`--sb-drawing: ${u}px`}>
        <div class="drawing">
          <vtherm-smart-boiler-schematic
            plain
            bare
            style="--sb-value-min: 10px"
            .scale=${1}
            .hass=${t}
            .installation=${e}
          ></vtherm-smart-boiler-schematic>
        </div>
        <div class="facts">
          <div class="groups">
          <section class="group" data-group="boiler">
            <h4>${this.t("dashboard.widget.boiler_now.group_boiler")}</h4>
            <div class="status">
              <span class="flame ${r.heat}" aria-hidden="true">
                <svg viewBox="0 0 24 24"><path d=${rh}></path></svg>
              </span>
              <span class="words">
                <strong>${al(r, (e) => this.t(e))}</strong>
                <span class="muted small">${this.t("dashboard.widget.boiler_now.control")}: ${r.title}</span>
                ${r.water ? A`<span class="muted small" data-water-source>${r.water}</span>` : M}
              </span>
            </div>
            ${this.pairs(c, o ? ["curve", "sent"] : ["modulation", "curve"])}
            ${s ? A`<p class="muted small sent-why" data-sent-why>${s}</p>` : M}
            ${o ? this.pairs(c, ["modulation"]) : M} ${this.alarmsLine()}
          </section>
          <section class="group" data-group="water">
            <h4>${this.t("dashboard.widget.boiler_now.group_water")}</h4>
            ${this.pairs(c, [
			"flow",
			"return",
			"pressure",
			"hot_water"
		])}
          </section>
          <section class="group" data-group="outside">
            <h4>${this.t(c.has("rooms") ? "dashboard.widget.boiler_now.group_outside_rooms" : "dashboard.widget.boiler_now.group_outside")}</h4>
            ${this.pairs(c, ["outdoor", "rooms"])}
          </section>
          </div>
          ${this.circuitsGroup(mh(n))}
        </div>
      </div>
    `;
	}
	static {
		this.styles = o`
    ${ph.styles}
    :host {
      container: sb-now / inline-size;
    }
    /* The drawing above the groups; side by side where both fit — a wide screen: the drawing up to
       820 px and the groups beside it (2026-12-13; at 1080 px the groups were left too little). */
    .now {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 20px 32px;
      align-items: start;
    }
    @container sb-now (min-width: 1300px) {
      .now {
        grid-template-columns: minmax(0, var(--sb-drawing, 500px)) minmax(0, 1fr);
      }
    }
    .drawing {
      min-width: 0;
    }
    /* The three groups share the width (as many a row as fit, none left empty), the circuits
       under them. */
    .facts {
      display: flex;
      flex-direction: column;
      gap: 20px;
      min-width: 0;
    }
    .groups {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
      gap: 20px 32px;
    }
    .group {
      min-width: 0;
    }
    h4 {
      margin: 0 0 10px;
      font-size: 12px;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--secondary-text-color);
    }
    .status {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 10px;
    }
    .words {
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .flame {
      flex: none;
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      color: var(--disabled-color, var(--secondary-text-color, #727272));
    }
    .flame.called,
    .flame.called_unknown,
    .flame.burning {
      color: var(--state-climate-heat-color, #ff8100);
    }
    .flame svg {
      width: 26px;
      height: 26px;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linejoin: round;
    }
    .flame.burning svg {
      fill: currentColor;
    }
    /* Two pairs a row; a value keeps its unit on its line. */
    .pairs {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px 16px;
      margin: 0;
    }
    .pair {
      min-width: 0;
    }
    .pairs + .pairs,
    .sent-why + .pairs {
      margin-top: 10px;
    }
    .sent-why {
      margin: 4px 0 0;
    }
    dd {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    /* Under the flame and the words: its mark centred under the flame, its words in line with
       the state's. */
    .alarms-line {
      display: flex;
      align-items: center;
      gap: 22px;
      margin: 10px 0 0;
      padding-inline-start: 10px;
    }
    .alarms-line.alarm {
      color: var(--error-color, #db4437);
    }
    .alarms-line.warning {
      color: var(--warning-color, #ffa600);
    }
    .nobreak {
      white-space: nowrap;
    }
    .circuit-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
      gap: 10px;
    }
    .circuit {
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      border-radius: 10px;
      padding: 10px 12px;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    /* I29.4: a mixing circuit's mixed water and setpoint, as the water group's figures. */
    .figures {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 24px;
      margin: 6px 0 2px;
    }
    .figures dt {
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .figures dd {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .setting {
      margin-bottom: 2px;
    }
    /* W32: whose water the boiler gives now: a bar beside the words, broken where it is only held. */
    .water-now {
      margin: 4px 0 2px;
      padding-inline-start: 8px;
      border-inline-start: 3px solid var(--primary-color, #03a9f4);
      color: var(--primary-text-color);
      font-weight: 600;
    }
    .water-now[data-water-now="held"] {
      border-inline-start-style: dashed;
    }
    .circuit-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 4px 8px;
    }
    .pill {
      font-size: 12px;
      padding: 1px 8px;
      border-radius: 10px;
      background: color-mix(in srgb, var(--secondary-text-color, #727272) 16%, transparent);
      color: var(--secondary-text-color);
    }
    .pill.on {
      background: color-mix(in srgb, var(--state-climate-heat-color, #ff8100) 18%, transparent);
      color: var(--state-climate-heat-color, #ff8100);
    }
    .rooms {
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 2px 14px;
      font-size: 14px;
    }
    .rooms li.calls {
      color: var(--state-climate-heat-color, #ff8100);
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: currentColor;
      margin-inline-end: 6px;
      vertical-align: 1px;
    }
    /* I28.5: a mixing valve closed for safety, not closing, or a write that failed — plainly. */
    .mixing-warning {
      display: flex;
      align-items: baseline;
      gap: 6px;
      margin: 6px 0 0;
      color: var(--error-color, #db4437);
      font-weight: 600;
    }
    .mixing-warning .mark {
      flex: none;
    }
  `;
	}
}, _h = [
	[Kf, fh],
	[qf, gh],
	[Jf, class extends ph {
		waitingHeading() {
			return this.t("curve.title");
		}
		content(e) {
			return A`<vtherm-smart-boiler-curve
      plain
      view-only
      .hass=${this.hass}
      .installation=${e}
    ></vtherm-smart-boiler-curve>`;
		}
	}],
	[Yf, class extends ph {
		waitingHeading() {
			return this.t("range.heading.last_24h");
		}
		content(e) {
			return A`<vtherm-smart-boiler-overview
      plain
      modulation-below
      .parts=${An(e.signals.modulation) ? ["timeline", "modulation"] : ["timeline"]}
      .hass=${this.hass}
      .installation=${e}
    ></vtherm-smart-boiler-overview>`;
		}
	}]
];
for (let [e, t] of _h) customElements.get(e) || customElements.define(e, t);
// src/panel.ts
var vh = Nm(import.meta.url), yh = "vtherm-smart-boiler-panel", bh = [
	"overview",
	"burner",
	"use",
	"analyses",
	"journal",
	"status"
];
function xh(e) {
	let t = e.replace(/^#/, "");
	return bh.includes(t) ? t : "overview";
}
var Sh = class extends N {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { type: Boolean },
			panel: { attribute: !1 },
			load: { state: !0 },
			tab: { state: !0 },
			texts: { state: !0 },
			range: { state: !0 }
		};
	}
	constructor() {
		super(), this.requested = !1, this.textsFor = "", this.retry = new B(this, () => this.hass?.connection), this.ownVersion = vh, this.narrow = !1, this.load = { kind: "loading" }, this.tab = xh(location.hash), this.texts = null, this.range = tt;
	}
	pickRange(e) {
		this.range = e;
	}
	choose(e) {
		this.tab = e, history.replaceState(history.state, "", e === "overview" ? location.pathname : `#${e}`);
	}
	async showMoment(e) {
		this.choose("overview");
		let { start: t, end: n } = ot(this.range, Date.now(), L(this.hass));
		e >= t && e <= n || (this.range = tt), await this.updateComplete, this.renderRoot.querySelector(Pf)?.showMoment(e);
	}
	t(e, t) {
		return P(this.hass?.language, e, t);
	}
	willUpdate() {
		xn(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Y).then((e) => this.texts = e, () => this.texts = null));
	}
	updated() {
		let e = this.hass?.connection;
		if (!e || typeof e.addEventListener != "function" || this.listening?.connection === e) return;
		this.stopListening();
		let t = () => {
			this.retry.waiting || this.fetchInstallation(!1);
		};
		e.addEventListener("ready", t), this.listening = {
			connection: e,
			listener: t
		};
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.stopListening();
	}
	stopListening() {
		this.listening?.connection.removeEventListener?.("ready", this.listening.listener), this.listening = void 0;
	}
	async fetchInstallation(e = !0) {
		if (this.hass) {
			e && (this.load = { kind: "loading" });
			try {
				let e = _t(await this.hass.callWS({ type: "vtherm_smart_boiler/installation" }));
				this.retry.done("installation"), this.load = {
					kind: "ready",
					installation: e
				};
			} catch (e) {
				if (this.retry.dropped(e, "installation", () => this.fetchInstallation(!1))) return;
				this.load = pt(e).code === "not_running" ? { kind: "not_running" } : {
					kind: "error",
					message: R(e, this.hass?.language)
				};
			}
		}
	}
	async refetchSoon() {
		let e = this.hass;
		e && await xt(async () => _t(await e.callWS({ type: "vtherm_smart_boiler/installation" })), {
			everyMs: 2e3,
			withinMs: 3e4,
			wait: (e) => new Promise((t) => window.setTimeout(t, e))
		}).then((e) => {
			e.kind === "ready" ? (this.retry.done("installation"), this.load = {
				kind: "ready",
				installation: e.value
			}) : e.kind === "not_running" ? (this.retry.done("installation"), this.load = { kind: "not_running" }) : this.retry.dropped(e.error, "installation", () => this.refetchSoon()) || (this.load = {
				kind: "error",
				message: R(e.error, this.hass?.language)
			});
		});
	}
	body() {
		switch (this.load.kind) {
			case "loading": return A`<p class="note">${this.t("panel.loading")}</p>`;
			case "not_running": return A`<p class="note">${this.t("panel.not_running")}</p>`;
			case "error": return A`<p class="note error" role="alert">
          ${this.t("panel.error", { message: this.load.message })}
        </p>`;
			case "ready": return A`<vtherm-smart-boiler-overview
            ?hidden=${this.tab !== "overview"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .range=${this.range}
            .picker=${!0}
            @installation-changed=${() => void this.refetchSoon()}
            @range-changed=${(e) => this.pickRange(e.detail)}
          ></vtherm-smart-boiler-overview>
          <vtherm-smart-boiler-burner
            ?hidden=${this.tab !== "burner"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .range=${this.range}
            @range-changed=${(e) => this.pickRange(e.detail)}
          ></vtherm-smart-boiler-burner>
          <vtherm-smart-boiler-use
            ?hidden=${this.tab !== "use"}
            .hass=${this.hass}
            .installation=${this.load.installation}
          ></vtherm-smart-boiler-use>
          <vtherm-smart-boiler-analyses
            ?hidden=${this.tab !== "analyses"}
            .hass=${this.hass}
            .installation=${this.load.installation}
          ></vtherm-smart-boiler-analyses>
          <vtherm-smart-boiler-journal
            ?hidden=${this.tab !== "journal"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .texts=${this.texts}
            @show-moment=${(e) => void this.showMoment(e.detail)}
          ></vtherm-smart-boiler-journal>
          <vtherm-smart-boiler-status
            ?hidden=${this.tab !== "status"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .texts=${this.texts}
          ></vtherm-smart-boiler-status>`;
		}
	}
	render() {
		return A`
      <header class="toolbar">
        ${this.narrow ? A`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : M}
        <h1>${this.t("panel.title")}</h1>
      </header>
      <nav class="tabs" aria-label=${this.t("tabs.label")}>
        ${bh.map((e) => A`<button
            class="tab ${this.tab === e ? "on" : ""}"
            aria-current=${this.tab === e ? "page" : "false"}
            @click=${() => this.choose(e)}
          >
            ${this.t(`tabs.${e}`)}
          </button>`)}
      </nav>
      <main>
        ${this.retry.waiting ? A`<p class="note reconnecting">${this.t("panel.reconnecting")}</p>` : M}
        ${this.load.kind === "ready" && Pm(this.ownVersion, this.load.installation.page_version) ? A`<p class="stale" role="status">
              ${this.t("panel.stale")}
              <button class="reload" @click=${() => location.reload()}>${this.t("panel.reload")}</button>
            </p>` : M}
        ${this.body()}
      </main>
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      min-height: 100%;
      background: var(--primary-background-color);
      color: var(--primary-text-color);
      font-family: var(--ha-font-family-body, Roboto, sans-serif);
    }
    .toolbar {
      display: flex;
      align-items: center;
      gap: 8px;
      min-height: var(--header-height, 56px);
      padding: 0 16px;
      box-sizing: border-box;
      background: var(--app-header-background-color, var(--primary-color));
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
    }
    h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 400;
    }
    .tabs {
      display: flex;
      gap: 2px;
      padding: 0 8px;
      overflow-x: auto;
      background: var(--app-header-background-color, var(--primary-color));
    }
    .tab {
      appearance: none;
      border: 0;
      background: none;
      font: inherit;
      font-weight: 500;
      padding: 0 clamp(8px, 2.5vw, 16px);
      height: 44px;
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
      opacity: 0.75;
      border-bottom: 2px solid transparent;
      cursor: pointer;
      white-space: nowrap;
    }
    .tab.on {
      opacity: 1;
      border-bottom-color: var(--app-header-text-color, var(--text-primary-color, #fff));
    }
    .tab:focus-visible {
      outline: 2px solid var(--app-header-text-color, #fff);
      outline-offset: -4px;
    }
    [hidden] {
      display: none !important;
    }
    main {
      max-width: 1240px;
      margin: 0 auto;
      padding: 16px;
    }
    .note {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .reconnecting {
      margin: 0 0 8px;
      font-size: 14px;
    }
    .stale {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px 12px;
      margin: 0 0 12px;
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--warning-color, #ffa600);
      font-size: 14px;
    }
    button.reload {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      color: var(--text-primary-color, #fff);
      background: var(--primary-color, #03a9f4);
    }
    button.reload:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-panel") || customElements.define(yh, Sh);
export { yh as PANEL_TAG, Sh as SmartBoilerPanel };
