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
}, x = (e, t) => !l(e, t), ee = {
	attribute: !0,
	type: String,
	converter: b,
	reflect: !1,
	useDefault: !1,
	hasChanged: x
};
Symbol.metadata ??= Symbol("metadata"), h.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var S = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = ee) {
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
		return this.elementProperties.get(e) ?? ee;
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
S.elementStyles = [], S.shadowRootOptions = { mode: "open" }, S[y("elementProperties")] = /* @__PURE__ */ new Map(), S[y("finalized")] = /* @__PURE__ */ new Map(), v?.({ ReactiveElement: S }), (h.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var C = globalThis, te = (e) => e, ne = C.trustedTypes, re = ne ? ne.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, w = "$lit$", T = `lit$${Math.random().toFixed(9).slice(2)}$`, ie = "?" + T, ae = `<${ie}>`, E = document, oe = () => E.createComment(""), se = (e) => e === null || typeof e != "object" && typeof e != "function", ce = Array.isArray, le = (e) => ce(e) || typeof e?.[Symbol.iterator] == "function", ue = "[ 	\n\f\r]", de = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, fe = /-->/g, pe = />/g, me = RegExp(`>|${ue}(?:([^\\s"'>=/]+)(${ue}*=${ue}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), he = /'/g, ge = /"/g, _e = /^(?:script|style|textarea|title)$/i, ve = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), D = ve(1), O = ve(2), ye = Symbol.for("lit-noChange"), k = Symbol.for("lit-nothing"), be = /* @__PURE__ */ new WeakMap(), xe = E.createTreeWalker(E, 129);
function Se(e, t) {
	if (!ce(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return re === void 0 ? t : re.createHTML(t);
}
var Ce = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = de;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === de ? c[1] === "!--" ? o = fe : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = me) : (_e.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = me) : o = pe : o === me ? c[0] === ">" ? (o = i ?? de, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? me : c[3] === "\"" ? ge : he) : o === ge || o === he ? o = me : o === fe || o === pe ? o = de : (o = me, i = void 0);
		let d = o === me && e[t + 1].startsWith("/>") ? " " : "";
		a += o === de ? n + ae : l >= 0 ? (r.push(s), n.slice(0, l) + w + n.slice(l) + T + d) : n + T + (l === -2 ? t : d);
	}
	return [Se(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, we = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = Ce(t, n);
		if (this.el = e.createElement(l, r), xe.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = xe.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(w)) {
					let t = u[o++], n = i.getAttribute(e).split(T), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? ke : r[1] === "?" ? Ae : r[1] === "@" ? je : Oe
					}), i.removeAttribute(e);
				} else e.startsWith(T) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (_e.test(i.tagName)) {
					let e = i.textContent.split(T), t = e.length - 1;
					if (t > 0) {
						i.textContent = ne ? ne.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], oe()), xe.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], oe());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === ie) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(T, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += T.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = E.createElement("template");
		return n.innerHTML = e, n;
	}
};
function Te(e, t, n = e, r) {
	if (t === ye) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = se(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = Te(e, i._$AS(e, t.values), i, r)), t;
}
var Ee = class {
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? E).importNode(t, !0);
		xe.currentNode = r;
		let i = xe.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new De(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new Me(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = xe.nextNode(), a++);
		}
		return xe.currentNode = E, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, De = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = k, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = Te(this, e, t), se(e) ? e === k || e == null || e === "" ? (this._$AH !== k && this._$AR(), this._$AH = k) : e !== this._$AH && e !== ye && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? le(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== k && se(this._$AH) ? this._$AA.nextSibling.data = e : this.T(E.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = we.createElement(Se(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new Ee(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = be.get(e.strings);
		return t === void 0 && be.set(e.strings, t = new we(e)), t;
	}
	k(t) {
		ce(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(oe()), this.O(oe()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = te(e).nextSibling;
			te(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, Oe = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = k, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = k;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = Te(this, e, t, 0), a = !se(e) || e !== this._$AH && e !== ye, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = Te(this, r[n + o], t, o), s === ye && (s = this._$AH[o]), a ||= !se(s) || s !== this._$AH[o], s === k ? e = k : e !== k && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === k ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, ke = class extends Oe {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === k ? void 0 : e;
	}
}, Ae = class extends Oe {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== k);
	}
}, je = class extends Oe {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = Te(this, e, t, 0) ?? k) === ye) return;
		let n = this._$AH, r = e === k && n !== k || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== k && (n === k || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, Me = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		Te(this, e);
	}
}, Ne = C.litHtmlPolyfillSupport;
Ne?.(we, De), (C.litHtmlVersions ??= []).push("3.3.3");
var Pe = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new De(t.insertBefore(oe(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, Fe = globalThis, A = class extends S {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Pe(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return ye;
	}
};
A._$litElement$ = !0, A.finalized = !0, Fe.litElementHydrateSupport?.({ LitElement: A });
var Ie = Fe.litElementPolyfillSupport;
Ie?.({ LitElement: A }), (Fe.litElementVersions ??= []).push("4.2.2");
// src/localize.ts
var Le = {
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
			heat_burning: "The burner is lit",
			heat_called: "Called for heat — the burner is not lit right now",
			heat_off: "The boiler is not heating"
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
			burning_hot_water: "burning · hot water",
			pause: "pause between burns",
			idle: "idle",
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
			legend_hot: "hot water",
			legend_mixed: "mixed",
			legend_return: "return",
			legend_idle: "still",
			legend_moving: "white dashes — the water flows · green — a pump or valve at work",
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
				ramp_k_per_min: "How fast the water setpoint may change, in {unit} per minute. Too fast makes the burner's power jump; too slow warms the rooms late.",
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
		checks: {
			diagnosis_title: "Boiler diagnosis",
			history: "History",
			not_known: "Not known",
			since: "Monitoring since {date}",
			since_read_back: "Monitoring since {date}; the days kept from before it ({count}) were read back from Home Assistant's history.",
			under_control: "days under control: {count}",
			diagnosis_hint: "The boiler's own figures, with or without control: what each means, and whether it is fine or worth a look. Only heating burns count.",
			split_guessed: "No hot-water signal is linked, so which burns heated hot water is a guess.",
			provisional: "Provisional: firm from 21 days with heating and 60 % of the heating season seen",
			provisional_days_without_bands: "Provisional: some of its days were read back from Home Assistant's history without their heating hours by outdoor temperature, so how much of the heating season it has seen is not known yet.",
			provisional_season_not_seen: "Provisional: less than 60 % of the heating season seen so far.",
			provisional_too_few_days: "Provisional: fewer than 21 days with heating so far.",
			heating_days: "days with heating: {count}",
			season_unseen: "not seen yet: {value} of the heating season ({reference})",
			reference_average_climate: "the average European season",
			reference_own_year: "this house's own year",
			under_3_min: "under 3 min: {value}",
			under_10_min: "burns under 10 min: {value}",
			mean_return: "mean return {value}",
			mean_return_days: "mean return {value} (days: {days})",
			span_window: " (days: {days})",
			method_season: "Weighted to a whole heating season by the outdoor temperature.",
			method_plain: "Not weighted to a season: some of these days were read back from Home Assistant's history, without their heating hours by outdoor temperature.",
			last_24h: "in the last 24 h: {value} an hour",
			sizing: "The boiler against the house",
			sizing_min: "smallest output {value} kW",
			sizing_max: "largest output {value} kW",
			sizing_load: "the house needs about {value} kW at {outdoor} (its design load)",
			sizing_fits: "The smallest output is {ratio} of what the house needs at {outdoor}: well matched (too large from {large}).",
			sizing_too_large: "The smallest output is {ratio} of what the house needs at {outdoor}: too large for mild days (from {large}).",
			breaks_title: "Breaks by outdoor temperature",
			breaks_hint: "Each time the flame went out in the last days ({days}), by what ended the burn, at the outdoor temperature then. Burning: the hours the flame was on in that weather. Out: the flame went out while heat was still asked for.",
			breaks_band: "Outdoor",
			breaks_burning: "Burning",
			breaks_rest: "Rests",
			breaks_cycling_rooms_short: "Out, rooms short",
			breaks_cycling_at_setpoint: "Out, rooms at setpoint",
			breaks_short_gap: "Short call gaps",
			breaks_hot_water: "Hot water",
			breaks_hours: "{value} h",
			breaks_range: "{low} to {high}",
			breaks_no_outdoor: "not known",
			breaks_crossover: "◆ holds {crossover}: above it the house needs less than the boiler's smallest flame.",
			breaks_not_told: "Not told: {count}",
			breaks_restart: "across a restart of Home Assistant: {count}",
			breaks_interface_restart: "across a restart of the boiler's interface: {count}",
			kind_problem: "worth a look",
			kind_info: "information",
			kind_missing: "not checked",
			kind_data: "data still needed",
			kind_fine: "fine",
			why_monitored_days: "{value} of the {limit} days needed so far.",
			why_heating_burns: "{value} of the {limit} heating burns needed so far.",
			why_no_burner_signal: "Without the burner's on and off signal no burn can be counted. Link it in the settings.",
			why_checks_made: "Only {value} of the checks below could be made; {limit} are needed to call the boiler fine.",
			why_frequent_starts: "{value} starts an hour of heating{span}: frequent above {limit}. Each start costs a little fuel and wears the boiler.",
			why_some_starts: "{value} starts an hour of heating{span}: few up to {limit}, frequent above {upper}.",
			why_few_starts: "{value} starts an hour of heating{span}: few up to {limit}.",
			why_start_loss_high: "About {value} of the fuel goes on starting and stopping{span}: much from {limit}. Short burns are judged by this loss.",
			why_start_loss_low: "About {value} of the fuel goes on starting and stopping{span}: little below {limit}. Short burns are judged by this loss.",
			why_low_condensing: "The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: little below {limit}. Cooler water saves fuel.",
			why_some_condensing: "The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: good from {upper} for this fuel.",
			why_good_condensing: "The water came back below {line}, cool enough for the boiler to condense, for {value} of the burn time{span}: good from {limit} for this fuel.",
			why_condensing_unknown: "No return water temperature is linked, or too little of it so far.",
			why_load_rounds: "Above about {crossover} the house needs less than the boiler's smallest flame ({power}), so the boiler heats in rounds: {value} of the heating time over the days kept ({season}).",
			why_load_often_below_min_power: "In the last days the boiler went out under a call mostly above that temperature. Fine while the rounds are long: here about {burn} each on average over the last days ({window}).",
			why_load_below_min_fast_cycles: "In the last days the boiler went out under a call mostly above that temperature, and the rounds are short: about {burn} each on average over the last days ({window}), with frequent starts or much fuel lost to starts.",
			why_load_below_min_room_control: "But in the last days most breaks came from the rooms' control: the rooms were warm, or the call paused within a control period. Not mild days.",
			why_load_below_min_warm_water: "But in the last days the boiler mostly went out on its own while heat was asked, the rooms at their setpoint, at or below that temperature, where it could match the house: the water is warmer than the rooms take. The heating curve may be set too high.",
			why_load_below_min_cold_water: "But in the last days the boiler mostly went out on its own while heat was asked and a room was still short: the water is too cold for the boiler to run without breaks. At this water temperature the radiators cannot take the boiler's smallest flame. See the sensor Minimum flow temperature for mild weather.",
			why_load_below_min_cause_unknown: "What ended the burns of the last days is not known: the call for heat was not kept, or no cause leads.",
			why_load_below_min_large_boiler: "Its smallest output is {ratio} of what the house needs at {outdoor}: too large for mild days (from {large}).",
			why_load_sometimes_below_min_power: "Sometimes: rarely below {limit}, often from {upper}.",
			why_load_rarely_below_min_power: "Rarely: below {limit}.",
			why_load_unknown: "Needs the boiler's smallest output, the house's heat loss and the outdoor temperature.",
			alarms: "Alarms",
			alarms_count: "{active} active of {all}",
			no_alarm: "No alarm or warning is active.",
			clear: "{count} clear",
			not_applicable: "{count} not applicable",
			alarms_hint: "Pick one for its history. The monitor's alarms only inform: they never change control.",
			shortfall_recent_readings: "still readings in the last {hours} h: {samples}, needed: {needed}",
			shortfall_baseline_readings: "still readings from 4 to 8 days ago: {samples}, needed: {needed}",
			shortfall_recent_pauses: "burner pauses while asked, last {hours} h: {samples}, needed: {needed}",
			shortfall_baseline_pauses: "burner pauses while asked, 4 to 8 days ago: {samples}, needed: {needed}",
			shortfall_recent_samples: "samples in the last {hours} h: {samples}, needed: {needed}",
			shortfall_baseline_samples: "samples from 4 to 8 days ago: {samples}, needed: {needed}",
			severity_alarm: "Alarm",
			severity_warning: "Warning",
			severity_unknown: "Not known",
			severity_not_applicable: "Does not apply",
			severity_clear: "Clear",
			signals: "Signals",
			link_on: "Boiler link fine",
			link_off: "Boiler link lost",
			signal_ok: "Fine",
			signal_stale: "Not reported for long",
			signal_unavailable: "Unavailable",
			signal_not_mapped: "Not mapped",
			no_signal: "No signal is mapped.",
			not_mapped: "Not mapped: {names}",
			building: "Building",
			building_hint: "What the plugin knows about the house: a value you entered wins over a measured one.",
			entered: "entered {value}",
			measured: "measured {value}, confidence {confidence} %",
			measured_range: "measured {value} (likely {from}–{to}), confidence {confidence} %",
			not_measured: "not measured yet",
			mismatch: "Entered and measured disagree",
			admin_only: "Only an administrator can forget a measured value.",
			reset_body: "The measured value is forgotten and measured again from now on. A value you entered stays; control and the settings do not change.",
			reset: "Forget",
			cancel: "Cancel",
			reset_failed: "The value could not be forgotten: {message}",
			lowest_water_hint: "The flow temperature below which the radiators cannot take the boiler's minimum output, so on mild days the boiler must keep stopping and starting. A value to consider for the curve's lowest water temperature in the settings; the plugin never sets it.",
			lowest_water_why: {
				no_data: "Nothing proposed yet: too few complete heating burns counted to judge.",
				inactive: "Nothing proposed: a signal it needs is missing.",
				good_enough: "Nothing proposed: most heating burns last long enough, so the boiler does not keep stopping.",
				not_applicable: "Nothing proposed now: nothing heats, or no higher value fits under the water's maximum."
			},
			by_trigger: "VT called {call} · lit again {restart} · after hot water {hot_water} · not told {unknown}",
			by_trigger_interface: "VT called {call} · lit again {restart} · after hot water {hot_water} · after the boiler's interface restarted {interface} · not told {unknown}",
			by_trigger_days: "days: {days} — {split}",
			cause: "Likely cause: {cause}. {advice}",
			mixing_signal: "{name}: mixed water",
			mixing_lost: "Lost"
		},
		journal: {
			title: "Journal",
			hint: "What the plugin decided and why, over {days} days ({max} entries at most); drag across the lanes to zoom in.",
			zoomed: "From {from} to {to}.",
			unzoom: "Show the whole window",
			error: "The journal could not be read: {message}",
			lane_control: "Control",
			lane_call: "Heat call",
			lane_water: "Water",
			lane_alarm: "Alarms",
			lane_settings: "Settings",
			summary: "Entries: {count}; heat calls: {calls}; alarms: {alarms}",
			list: "Entries",
			filter: "Show",
			group_control: "Control",
			group_call: "Heat call",
			group_water: "Water",
			group_alarm: "Alarms",
			group_settings: "Settings",
			empty: "Nothing in this time.",
			more: "Show more ({count} left)",
			started: "The plugin started",
			stopped: "The plugin stopped",
			call_on: "Heat call on",
			call_off: "Heat call off",
			water_first: "Water set to {value}",
			water: "Water {value} (was {previous})",
			circuit_need: "A circuit's need holds the water at {value}",
			circuit_need_end: "A circuit's need no longer holds the water",
			delay_hold: "Heating held on through VT's activation delay",
			took_over: "Control holds the boiler",
			handed_back: "Control handed the boiler back",
			hand_back_unconfirmed: "Hand-back sent, not confirmed yet: sent again at the next start",
			raised_alarm: "Alarm raised",
			raised_warning: "Warning raised",
			cleared: "Cleared",
			started_home_assistant: "Home Assistant started",
			started_reload: "After a reload",
			started_settings: "After a settings save",
			started_disabled: "The integration enabled again",
			started_update: "A new version",
			started_unknown: "Cause not known",
			stopped_home_assistant: "Home Assistant stopping",
			stopped_reload: "A reload",
			stopped_settings: "A settings save",
			stopped_disabled: "The integration disabled",
			still_on: "Still on after the restart",
			still_on_since: "Still on after the restart, on since {since}",
			level_warning: "warning",
			level_alarm: "alarm",
			changed: "Changed: {from} → {to}",
			changed_plain: "Changed",
			no_finding: "nothing found",
			ended_cleared: "Cleared",
			ended_stopped: "Ended: the plugin stopped",
			ended_settings: "Ended: the settings changed",
			lasted: "after {duration}",
			last_found: "last found: {finding}",
			about_alarm_pressure_low: "The water pressure is below the \"add water\" level you set.",
			about_alarm_pressure_high: "The water pressure is above the limit you set.",
			about_alarm_pressure_falling: "The water pressure has been falling over days, its temperature allowed for.",
			about_alarm_flue_gas_high: "The flue gas is hotter than the limit you set.",
			about_alarm_flue_gas_rising: "The flue gas runs hotter above the return than days before, at like power.",
			about_alarm_frequent_starts: "The burner starts more often than its limit.",
			about_alarm_unstable_ignition: "Burns are lost soon after ignition, or the boiler counts failed starts.",
			about_alarm_hysteresis_drift: "The boiler's on/off band drifts over time.",
			about_alarm_low_flow: "All valves are closed while the pump runs.",
			about_alarm_circuit_too_hot: "A circuit's water is above its alarm temperature for its time.",
			about_alarm_write_failed: "A write to the boiler did not go through; it is sent again every step.",
			about_alarm_write_ignored: "The boiler never took a value control sent.",
			about_alarm_outside_change: "Another device or automation wrote to the boiler.",
			about_alarm_hand_back_failed: "The hand-back to the boiler is not confirmed.",
			about_alarm_control_error: "An error in the plugin stopped control.",
			about_alarm_boiler_link_lost: "The boiler's data is lost while control is on.",
			about_alarm_correction_at_limit: "The comfort correction stays at its limit for hours.",
			about_alarm_outdoor_sensor_suspect: "Control leaves the outdoor sensor out: it is stuck or far from the weather.",
			about_alarm_monitor_failed: "The plugin's monitor keeps failing; control handed the boiler back.",
			about_alarm_handed_back_in_frost: "Control does not hold the boiler and a room is near freezing.",
			about_alarm_commands_lost: "Commands to the boiler were lost several times within a day.",
			about_alarm_confirmation_missing: "The boiler does not show the setpoint back.",
			about_alarm_no_zone_known: "No zone answers: nothing can ask for heat.",
			about_alarm_vt_decision_unknown: "VT's decision to heat is not known: nothing can ask for heat.",
			about_alarm_relay_unreachable: "The relay is out of reach.",
			about_alarm_boiler_not_responding: "Heating is on, with no sign that the boiler heats.",
			about_alarm_mixed_water_too_hot: "The mixed water stayed above its circuit's highest temperature for a minute: the valve is closed until it cools.",
			about_alarm_mixed_sensor_lost: "The mixed water's sensor gives no usable reading: the valve is closed until it does.",
			about_alarm_mixing_valve_not_closing: "The mixed water stayed too hot after the valve was closed: the boiler's water is held at the circuit's highest temperature.",
			about_long_burn: "The burner ran for hours and the rooms did not warm.",
			about_rooms_keep_calling: "A room called for hours and the boiler never rested.",
			about_outdoor_sensor_problem: "The outdoor sensor is stuck or disagrees with the weather entity.",
			settings: "Settings saved",
			settings_page: "Settings saved from this page",
			settings_unchanged: "nothing changed",
			change: "{field}: {before} → {after}",
			change_redacted: "{field}: changed",
			changes_more: "{count} more",
			value_none: "not set",
			value_on: "on",
			value_off: "off",
			section_signals: "Signals",
			section_weather: "Weather",
			section_boiler: "Boiler",
			section_parameters: "Boiler parameters",
			section_circuits: "Circuits",
			section_zones: "Zones",
			section_building: "Building",
			section_monitor: "Monitor",
			section_freshness: "Freshness",
			section_control: "Control",
			section_curve: "Heating curve",
			hot_water_request: "Heat hot water now: asked",
			hot_water_request_end: "Heat hot water now: request ended",
			request_end_charge_started: "the boiler started heating hot water",
			request_end_no_charge: "no charge within {waited}",
			request_end_unknown: "not known whether a charge started: no hot-water signal",
			request_end_cut_by_stop: "cut short as Home Assistant or the plugin stopped",
			asked_at: "asked at {time}",
			interface_restart: "The boiler's interface restarted",
			commands_again: "control sent its commands again after {duration}",
			commands_not_sent: "control was off, so nothing had to be sent again",
			vt_off_hold: "VT's \"off\" now held {value}",
			vt_off_hold_at_once: "VT's \"off\" now followed at once",
			vt_off_hold_plain: "The hold of VT's \"off\" changed",
			vt_off_hold_was: "was {previous}",
			vt_off_hold_default: "the default: too few samples yet, or VT's activation delay not known",
			vt_off_hold_learned: "learned: how soon the rooms called again over the last week",
			vt_off_hold_minimum: "the shortest: the rooms seldom called again soon, and VT has no activation delay",
			vt_off_hold_none: "none: the rooms seldom called again soon, and VT's activation delay keeps it from coming back sooner",
			mixing_circuit: "{circuit}: {text}",
			mixing_target_first: "Mixed water setpoint set to {value}",
			mixing_target: "Mixed water setpoint {value} (was {previous})",
			mixing_target_plain: "The mixed water's setpoint changed",
			mixing_target_detail: "the setpoint the plugin gives the mixing valve",
			mixing_closed: "Mixing valve closed for safety",
			mixing_closed_too_hot: "The mixed water was too hot.",
			mixing_closed_sensor_lost: "The mixed water's sensor was lost.",
			mixing_circuit_unknown: "A mixed circuit"
		},
		analyses: {
			signature: "Energy signature",
			observing: "Watching only",
			control: "Under control",
			not_fitted: "Not fitted (warm, or no heating gas)",
			signature_hint: "Each day's heating gas against its outdoor temperature, the days under control apart, so the two compare in the same weather.",
			no_days: "No day yet: a day shows once its gas and outdoor temperature are known.",
			y_unit: "Up: heating gas per day ({unit}). Across: the day's mean outdoor temperature.",
			y_estimated: "Up: heating gas per day, estimated from the modulation. Across: the day's mean outdoor temperature.",
			day: "{date}: {outdoor}, {gas} — {group}",
			line: "{slope} more for each degree colder; no heating gas from {balance} up ({days} days, R² {r2})",
			no_line_too_few_days: "no line yet — it needs {days} heating days or more",
			no_line_too_little_spread: "no line yet — the days' outdoor temperatures must spread over {spread} or more",
			no_line_not_heating: "no line — colder days did not take more gas",
			no_line_too_scattered: "no line — the days scatter too much for one",
			compare_less: "At {outdoor}: watching only {observing} a day, under control {control} — {percent} % less (likely {from}–{to} % less).",
			compare_more: "At {outdoor}: watching only {observing} a day, under control {control} — {percent} % more (likely {from}–{to} % more).",
			compare_none: "At {outdoor}: watching only {observing} a day, under control {control}; no clear difference yet.",
			signature_summary: "Days: {count}. Watching only: {observing}. Under control: {control}.",
			starts: "Burner starts by hour",
			starts_hint: "Heating starts in each hour of the last 4 weeks, darker for more; the bottom row is each hour's mean.",
			no_starts: "No day yet: a day shows once it is over and the plugin has kept its summary.",
			hours_zone: "Days and hours in Home Assistant's time zone ({zone}).",
			not_kept: "not kept (days before this version)",
			hour: "{date} {hour}:00 — starts: {count}",
			hour_not_kept: "{date}: its hours were not kept",
			mean: "Mean",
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
			finding_restarts: "The boiler's own restarts",
			finding_hot_water: "Right after hot water",
			finding_unknown: "Cause not told",
			finding_mixed: "No one cause",
			advice: "What to look at",
			advice_vt_setup: "Raise VT's device or power threshold, set its activation delay, or lengthen the rooms' cycle — see the VT thresholds tile on the Overview tab.",
			advice_vt_calls: "Set VT's activation delay or lengthen the rooms' cycle — see the VT thresholds tile on the Overview tab.",
			advice_boiler_minimum: "The boiler can only switch on and off while the house needs less than its smallest flame. Nothing to change in VT.",
			advice_water: "The burner stops on its own water temperature: the heating curve may be set too high.",
			advice_restarts: "Either the boiler's smallest flame is above the house's need, or the water is warmer than the rooms take. The house's heat loss, once known, tells which.",
			advice_hot_water: "Nothing to change for heating.",
			advice_unknown: "VT's call or hot water was not seen around most starts.",
			advice_mixed: "See the starts below.",
			window: "Starts counted over",
			starts: "Starts",
			by_call: "VT called",
			by_restart: "The burner lit again",
			by_hot_water: "After hot water",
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
				analyses: "Analyses",
				journal: "Journal",
				status: "Status and alarms",
				settings: "Settings"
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
			heat_burning: "Palnik pali",
			heat_called: "Kocioł wezwany do grzania — palnik w tej chwili nie pali",
			heat_off: "Kocioł nie grzeje"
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
			burning_hot_water: "pali · ciepła woda",
			pause: "przerwa między paleniami",
			idle: "stoi",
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
			legend_hot: "gorąca woda",
			legend_mixed: "zmieszana",
			legend_return: "powrót",
			legend_idle: "stoi",
			legend_moving: "białe kreski — woda płynie · zielone — pompa lub zawór pracuje",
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
			state_no_value: "sterownik nie przyjmuje żadnej wartości do najwyższej temperatury obiegu",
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
				ramp_k_per_min: "Jak szybko może się zmieniać nastawa wody, w {unit} na minutę. Za szybko daje skoki mocy palnika; za wolno pokoje nagrzewają się późno.",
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
			change: "Wczoraj wobec przedwczoraj",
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
		checks: /* @__PURE__ */ JSON.parse("{\"diagnosis_title\":\"Diagnoza kotła\",\"history\":\"Historia\",\"not_known\":\"Nieznany\",\"since\":\"Obserwacja od {date}\",\"since_read_back\":\"Obserwacja od {date}; zachowane dni sprzed niej ({count}) odczytano z historii Home Assistanta.\",\"under_control\":\"dni pod sterowaniem: {count}\",\"diagnosis_hint\":\"Liczby samego kotła, ze sterowaniem i bez: co każda znaczy i czy jest w porządku, czy warto się przyjrzeć. Liczą się tylko palenia na ogrzewanie.\",\"split_guessed\":\"Nie wskazano sygnału ciepłej wody, więc to, które palenia grzały ciepłą wodę, jest zgadywane.\",\"provisional\":\"Wstępna: pewna od 21 dni z ogrzewaniem i 60 % sezonu grzewczego\",\"provisional_days_without_bands\":\"Wstępna: część dni odczytano z historii Home Assistanta bez godzin grzania według temperatury na zewnątrz, więc nie wiadomo jeszcze, ile sezonu grzewczego widać.\",\"provisional_season_not_seen\":\"Wstępna: dotąd widać mniej niż 60 % sezonu grzewczego.\",\"provisional_too_few_days\":\"Wstępna: dotąd mniej niż 21 dni z ogrzewaniem.\",\"heating_days\":\"dni z ogrzewaniem: {count}\",\"season_unseen\":\"jeszcze niewidziane: {value} sezonu grzewczego ({reference})\",\"reference_average_climate\":\"przeciętny sezon europejski\",\"reference_own_year\":\"własny rok tego domu\",\"under_3_min\":\"poniżej 3 min: {value}\",\"under_10_min\":\"palenia poniżej 10 min: {value}\",\"mean_return\":\"średni powrót {value}\",\"mean_return_days\":\"średni powrót {value} (dni: {days})\",\"span_window\":\" (dni: {days})\",\"method_season\":\"Ważone do całego sezonu grzewczego według temperatury na zewnątrz.\",\"method_plain\":\"Bez ważenia do sezonu: część tych dni odczytano z historii Home Assistanta, bez godzin grzania według temperatury na zewnątrz.\",\"last_24h\":\"w ostatnich 24 h: {value} na godzinę\",\"sizing\":\"Kocioł a dom\",\"sizing_min\":\"najmniejsza moc {value} kW\",\"sizing_max\":\"największa moc {value} kW\",\"sizing_load\":\"dom potrzebuje około {value} kW przy {outdoor} (obciążenie projektowe)\",\"sizing_fits\":\"Najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: dobrze dobrana (za duża od {large}).\",\"sizing_too_large\":\"Najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: za duża na łagodne dni (od {large}).\",\"breaks_title\":\"Przerwy według temperatury na zewnątrz\",\"breaks_hint\":\"Każde zgaśnięcie płomienia w ostatnich dniach ({days}) według tego, co zakończyło palenie, przy ówczesnej temperaturze na zewnątrz. Palenie: godziny z płomieniem przy takiej pogodzie. Zgasł: płomień zgasł, choć ciepło było jeszcze wzywane.\",\"breaks_band\":\"Na zewnątrz\",\"breaks_burning\":\"Palenie\",\"breaks_rest\":\"Odpoczynki\",\"breaks_cycling_rooms_short\":\"Zgasł, pomieszczenia niedogrzane\",\"breaks_cycling_at_setpoint\":\"Zgasł, pomieszczenia w nastawie\",\"breaks_short_gap\":\"Krótkie przerwy wezwania\",\"breaks_hot_water\":\"Ciepła woda\",\"breaks_hours\":\"{value} h\",\"breaks_range\":\"od {low} do {high}\",\"breaks_no_outdoor\":\"nieznana\",\"breaks_crossover\":\"◆ obejmuje {crossover}: powyżej dom potrzebuje mniej niż najmniejszy płomień kotła.\",\"breaks_not_told\":\"Nieustalone: {count}\",\"breaks_restart\":\"przez restart Home Assistanta: {count}\",\"breaks_interface_restart\":\"przez restart interfejsu kotła: {count}\",\"kind_problem\":\"warto się przyjrzeć\",\"kind_info\":\"informacja\",\"kind_missing\":\"nie sprawdzono\",\"kind_data\":\"potrzeba jeszcze danych\",\"kind_fine\":\"w porządku\",\"why_monitored_days\":\"{value} z {limit} potrzebnych dni.\",\"why_heating_burns\":\"{value} z {limit} potrzebnych paleń c.o.\",\"why_no_burner_signal\":\"Bez sygnału włączenia i wyłączenia palnika nie da się policzyć paleń. Wskaż go w ustawieniach.\",\"why_checks_made\":\"Udało się zrobić tylko {value} ze sprawdzeń poniżej; żeby uznać, że kocioł jest w porządku, potrzeba {limit}.\",\"why_frequent_starts\":\"Starty na godzinę grzania{span}: {value} — często powyżej {limit}. Każdy start kosztuje trochę paliwa i zużywa kocioł.\",\"why_some_starts\":\"Starty na godzinę grzania{span}: {value} — mało do {limit}, często powyżej {upper}.\",\"why_few_starts\":\"Starty na godzinę grzania{span}: {value} — mało do {limit}.\",\"why_start_loss_high\":\"Około {value} paliwa idzie na rozruchy i wyłączenia{span}: dużo od {limit}. Krótkie palenia ocenia się po tej stracie.\",\"why_start_loss_low\":\"Około {value} paliwa idzie na rozruchy i wyłączenia{span}: mało poniżej {limit}. Krótkie palenia ocenia się po tej stracie.\",\"why_low_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: mało poniżej {limit}. Chłodniejsza woda oszczędza paliwo.\",\"why_some_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: dobrze od {upper} dla tego paliwa.\",\"why_good_condensing\":\"Woda wracała poniżej {line}, dość chłodna, by kocioł kondensował, przez {value} czasu palenia{span}: dobrze od {limit} dla tego paliwa.\",\"why_condensing_unknown\":\"Nie wskazano temperatury powrotu albo jest jej jeszcze za mało.\",\"why_load_rounds\":\"Powyżej około {crossover} dom potrzebuje mniej niż najmniejszy płomień kotła ({power}), więc kocioł grzeje z przerwami: {value} czasu grzania w zachowanych dniach ({season}).\",\"why_load_often_below_min_power\":\"W ostatnich dniach kocioł gasł przy wezwaniu głównie powyżej tej temperatury. To w porządku, dopóki palenia są długie: tu średnio około {burn} każde w ostatnich dniach ({window}).\",\"why_load_below_min_fast_cycles\":\"W ostatnich dniach kocioł gasł przy wezwaniu głównie powyżej tej temperatury, a palenia są krótkie: średnio około {burn} każde w ostatnich dniach ({window}), przy częstych startach albo dużej stracie paliwa na starty.\",\"why_load_below_min_room_control\":\"Ale w ostatnich dniach większość przerw dało sterowanie w pomieszczeniach: pomieszczenia były ciepłe albo wezwanie przerwało się w jednym okresie sterowania. To nie łagodne dni.\",\"why_load_below_min_warm_water\":\"Ale w ostatnich dniach kocioł gasł głównie sam, gdy ciepło było potrzebne, a pomieszczenia miały swoją nastawę, w tej temperaturze lub niżej, gdzie mógłby dopasować się do domu: woda jest cieplejsza, niż pomieszczenia odbierają. Krzywa grzewcza może być ustawiona za wysoko.\",\"why_load_below_min_cold_water\":\"Ale w ostatnich dniach kocioł gasł głównie sam, gdy ciepło było potrzebne, a któreś pomieszczenie było niedogrzane: woda jest za zimna, by kocioł pracował bez przerw. Przy tej temperaturze wody grzejniki nie odbiorą najmniejszego płomienia kotła. Zobacz czujnik Minimalna temperatura zasilania na łagodne dni.\",\"why_load_below_min_cause_unknown\":\"Nie wiadomo, co kończyło palenia w ostatnich dniach: wezwanie ciepła nie było zapisane albo żadna przyczyna nie przeważa.\",\"why_load_below_min_large_boiler\":\"Jego najmniejsza moc to {ratio} tego, czego dom potrzebuje przy {outdoor}: za duży na łagodne dni (od {large}).\",\"why_load_sometimes_below_min_power\":\"Czasem: rzadko poniżej {limit}, często od {upper}.\",\"why_load_rarely_below_min_power\":\"Rzadko: poniżej {limit}.\",\"why_load_unknown\":\"Potrzebna najmniejsza moc kotła, straty ciepła domu i temperatura zewnętrzna.\",\"alarms\":\"Alarmy\",\"alarms_count\":\"aktywne: {active} z {all}\",\"no_alarm\":\"Żaden alarm ani ostrzeżenie nie jest aktywne.\",\"clear\":\"W porządku: {count}\",\"not_applicable\":\"Nie dotyczy: {count}\",\"alarms_hint\":\"Wybierz jeden, by zobaczyć jego historię. Alarmy obserwacji tylko informują: nigdy nie zmieniają sterowania.\",\"shortfall_recent_readings\":\"spokojne odczyty z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_readings\":\"spokojne odczyty sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"shortfall_recent_pauses\":\"przerwy palnika w trakcie wezwania z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_pauses\":\"przerwy palnika w trakcie wezwania sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"shortfall_recent_samples\":\"próbki z ostatnich {hours} h: {samples}, potrzeba: {needed}\",\"shortfall_baseline_samples\":\"próbki sprzed 4–8 dni: {samples}, potrzeba: {needed}\",\"severity_alarm\":\"Alarm\",\"severity_warning\":\"Ostrzeżenie\",\"severity_unknown\":\"Nieznany\",\"severity_not_applicable\":\"Nie dotyczy\",\"severity_clear\":\"W porządku\",\"signals\":\"Sygnały\",\"link_on\":\"Łącze z kotłem działa\",\"link_off\":\"Łącze z kotłem utracone\",\"signal_ok\":\"Działa\",\"signal_stale\":\"Długo bez odczytu\",\"signal_unavailable\":\"Niedostępny\",\"signal_not_mapped\":\"Nieprzypisany\",\"no_signal\":\"Żaden sygnał nie jest przypisany.\",\"not_mapped\":\"Nieprzypisane: {names}\",\"building\":\"Budynek\",\"building_hint\":\"Co wtyczka wie o domu: wartość wpisana przez Ciebie wygrywa ze zmierzoną.\",\"entered\":\"wpisana {value}\",\"measured\":\"zmierzona {value}, pewność {confidence} %\",\"measured_range\":\"zmierzona {value} (prawdopodobnie {from}–{to}), pewność {confidence} %\",\"not_measured\":\"jeszcze niezmierzona\",\"mismatch\":\"Wpisana i zmierzona się różnią\",\"admin_only\":\"Tylko administrator może zapomnieć zmierzoną wartość.\",\"reset_body\":\"Zmierzona wartość zostanie zapomniana i zmierzona od nowa od tej chwili. Wartość wpisana przez Ciebie zostaje; sterowanie i ustawienia się nie zmieniają.\",\"reset\":\"Zapomnij\",\"cancel\":\"Anuluj\",\"reset_failed\":\"Nie udało się zapomnieć wartości: {message}\",\"lowest_water_hint\":\"Temperatura zasilania, poniżej której grzejniki nie odbiorą minimalnej mocy kotła, więc w łagodne dni kocioł musi się raz za razem wyłączać i włączać. Wartość do rozważenia jako najniższa temperatura wody krzywej w ustawieniach; wtyczka nigdy jej sama nie ustawia.\",\"lowest_water_why\":{\"no_data\":\"Na razie bez propozycji: policzono za mało pełnych cykli grzania, by ocenić.\",\"inactive\":\"Bez propozycji: brakuje potrzebnego sygnału.\",\"good_enough\":\"Bez propozycji: większość cykli grzania trwa dość długo, więc kocioł nie wyłącza się raz za razem.\",\"not_applicable\":\"Teraz bez propozycji: nic nie grzeje albo wyższa wartość nie mieści się pod maksimum wody.\"},\"by_trigger\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · nie wiadomo {unknown}\",\"by_trigger_interface\":\"wezwał VT {call} · zapalił się ponownie {restart} · po ciepłej wodzie {hot_water} · po restarcie interfejsu kotła {interface} · nie wiadomo {unknown}\",\"by_trigger_days\":\"dni: {days} — {split}\",\"cause\":\"Prawdopodobna przyczyna: {cause}. {advice}\",\"mixing_signal\":\"{name}: woda zmieszana\",\"mixing_lost\":\"Utracony\"}"),
		journal: {
			title: "Dziennik",
			hint: "Co wtyczka zdecydowała i dlaczego, z {days} dni (najwyżej {max} wpisów); przeciągnij po pasach, by przybliżyć.",
			zoomed: "Od {from} do {to}.",
			unzoom: "Pokaż cały czas",
			error: "Nie udało się odczytać dziennika: {message}",
			lane_control: "Sterowanie",
			lane_call: "Wezwanie ciepła",
			lane_water: "Woda",
			lane_alarm: "Alarmy",
			lane_settings: "Ustawienia",
			summary: "Wpisy: {count}; wezwania ciepła: {calls}; alarmy: {alarms}",
			list: "Wpisy",
			filter: "Pokaż",
			group_control: "Sterowanie",
			group_call: "Wezwanie ciepła",
			group_water: "Woda",
			group_alarm: "Alarmy",
			group_settings: "Ustawienia",
			empty: "W tym czasie nic.",
			more: "Pokaż więcej (zostało {count})",
			started: "Wtyczka wystartowała",
			stopped: "Wtyczka się zatrzymała",
			call_on: "Wezwanie ciepła włączone",
			call_off: "Wezwanie ciepła wyłączone",
			water_first: "Woda ustawiona na {value}",
			water: "Woda {value} (było {previous})",
			circuit_need: "Potrzeba obiegu trzyma wodę na {value}",
			circuit_need_end: "Potrzeba obiegu już nie trzyma wody",
			delay_hold: "Grzanie podtrzymane przez opóźnienie włączenia VT",
			took_over: "Sterowanie trzyma kocioł",
			handed_back: "Sterowanie oddało kocioł",
			hand_back_unconfirmed: "Oddanie kotła wysłane, jeszcze niepotwierdzone: wtyczka ponowi je po starcie",
			raised_alarm: "Alarm",
			raised_warning: "Ostrzeżenie",
			cleared: "Ustąpił",
			started_home_assistant: "Home Assistant wystartował",
			started_reload: "Po przeładowaniu",
			started_settings: "Po zapisaniu ustawień",
			started_disabled: "Integracja znów włączona",
			started_update: "Nowa wersja",
			started_unknown: "Przyczyna nieznana",
			stopped_home_assistant: "Home Assistant się zatrzymuje",
			stopped_reload: "Przeładowanie",
			stopped_settings: "Zapisanie ustawień",
			stopped_disabled: "Integracja wyłączona",
			still_on: "Nadal trwa po ponownym starcie",
			still_on_since: "Nadal trwa po ponownym starcie, od {since}",
			level_warning: "ostrzeżenie",
			level_alarm: "alarm",
			changed: "Zmiana: {from} → {to}",
			changed_plain: "Zmiana",
			no_finding: "nic nie ustalono",
			ended_cleared: "Ustąpił",
			ended_stopped: "Koniec: wtyczka się zatrzymała",
			ended_settings: "Koniec: zmieniono ustawienia",
			lasted: "po {duration}",
			last_found: "ostatnio ustalono: {finding}",
			about_alarm_pressure_low: "Ciśnienie wody jest poniżej ustawionego progu „dolej wody”.",
			about_alarm_pressure_high: "Ciśnienie wody jest powyżej ustawionej granicy.",
			about_alarm_pressure_falling: "Ciśnienie wody spada od kilku dni, z poprawką na jej temperaturę.",
			about_alarm_flue_gas_high: "Spaliny są gorętsze niż ustawiona granica.",
			about_alarm_flue_gas_rising: "Spaliny są cieplejsze od powrotu bardziej niż kilka dni temu, przy podobnej mocy.",
			about_alarm_frequent_starts: "Palnik startuje częściej, niż pozwala granica.",
			about_alarm_unstable_ignition: "Płomień gaśnie zaraz po zapłonie albo kocioł liczy nieudane starty.",
			about_alarm_hysteresis_drift: "Próg włączania i wyłączania kotła przesuwa się z czasem.",
			about_alarm_low_flow: "Wszystkie zawory są zamknięte, a pompa pracuje.",
			about_alarm_circuit_too_hot: "Woda w obiegu jest powyżej jego temperatury alarmowej przez jego czas.",
			about_alarm_write_failed: "Zapis do kotła nie przeszedł; jest ponawiany co krok.",
			about_alarm_write_ignored: "Kocioł nie przyjął wartości wysłanej przez sterowanie.",
			about_alarm_outside_change: "Inne urządzenie lub automatyka zapisała coś do kotła.",
			about_alarm_hand_back_failed: "Oddanie kotła nie jest potwierdzone.",
			about_alarm_control_error: "Błąd we wtyczce zatrzymał sterowanie.",
			about_alarm_boiler_link_lost: "Dane kotła zniknęły, gdy sterowanie jest włączone.",
			about_alarm_correction_at_limit: "Korekta komfortu od godzin stoi na swojej granicy.",
			about_alarm_outdoor_sensor_suspect: "Sterowanie pomija czujnik zewnętrzny: stoi w miejscu albo odbiega od pogody.",
			about_alarm_monitor_failed: "Monitor wtyczki stale zawodzi; sterowanie oddało kocioł.",
			about_alarm_handed_back_in_frost: "Sterowanie nie trzyma kotła, a w pomieszczeniu grozi zamarznięcie.",
			about_alarm_commands_lost: "Polecenia do kotła zginęły kilka razy w ciągu doby.",
			about_alarm_confirmation_missing: "Kocioł nie odsyła nastawy.",
			about_alarm_no_zone_known: "Żadna strefa nie odpowiada: nic nie może wezwać ciepła.",
			about_alarm_vt_decision_unknown: "Decyzja VT o grzaniu jest nieznana: nic nie może wezwać ciepła.",
			about_alarm_relay_unreachable: "Przekaźnik jest poza zasięgiem.",
			about_alarm_boiler_not_responding: "Grzanie jest włączone, a nie widać, by kocioł grzał.",
			about_alarm_mixed_water_too_hot: "Woda zmieszana przez minutę była powyżej najwyższej temperatury obiegu: zawór jest zamknięty, aż ostygnie.",
			about_alarm_mixed_sensor_lost: "Czujnik wody zmieszanej nie daje użytecznego odczytu: zawór jest zamknięty, aż znów go da.",
			about_alarm_mixing_valve_not_closing: "Woda zmieszana została za gorąca po zamknięciu zaworu: woda kotła jest ograniczona do najwyższej temperatury obiegu.",
			about_long_burn: "Palnik pali się od godzin, a pomieszczenia się nie nagrzewają.",
			about_rooms_keep_calling: "Pokój wołał godzinami, a kocioł ani razu nie odpoczął.",
			about_outdoor_sensor_problem: "Czujnik zewnętrzny stoi w miejscu albo odbiega od encji pogody.",
			settings: "Zapisano ustawienia",
			settings_page: "Zapisano ustawienia z tej strony",
			settings_unchanged: "nic się nie zmieniło",
			change: "{field}: {before} → {after}",
			change_redacted: "{field}: zmieniono",
			changes_more: "jeszcze {count}",
			value_none: "nie ustawiono",
			value_on: "wł.",
			value_off: "wył.",
			section_signals: "Sygnały",
			section_weather: "Pogoda",
			section_boiler: "Kocioł",
			section_parameters: "Parametry kotła",
			section_circuits: "Obiegi",
			section_zones: "Strefy",
			section_building: "Budynek",
			section_monitor: "Obserwacja",
			section_freshness: "Świeżość",
			section_control: "Sterowanie",
			section_curve: "Krzywa grzewcza",
			hot_water_request: "Grzej wodę teraz: prośba",
			hot_water_request_end: "Grzej wodę teraz: koniec prośby",
			request_end_charge_started: "kocioł zaczął grzać ciepłą wodę",
			request_end_no_charge: "kocioł nie zaczął grzać w ciągu {waited}",
			request_end_unknown: "nie wiadomo, czy kocioł zaczął grzać: brak sygnału ciepłej wody",
			request_end_cut_by_stop: "przerwana, bo Home Assistant albo wtyczka się zatrzymały",
			asked_at: "prośba o {time}",
			interface_restart: "Interfejs kotła uruchomił się ponownie",
			commands_again: "sterowanie wysłało polecenia ponownie po {duration}",
			commands_not_sent: "sterowanie było wyłączone, więc nie trzeba było nic wysyłać",
			vt_off_hold: "„Wyłącz” VT przytrzymywane teraz {value}",
			vt_off_hold_at_once: "„Wyłącz” VT wykonywane teraz od razu",
			vt_off_hold_plain: "Zmieniło się przytrzymanie „wyłącz” VT",
			vt_off_hold_was: "było {previous}",
			vt_off_hold_default: "domyślne: jeszcze za mało próbek albo nieznane opóźnienie włączenia VT",
			vt_off_hold_learned: "wyuczone: jak szybko pokoje wołały znowu w ostatnim tygodniu",
			vt_off_hold_minimum: "najkrótsze: pokoje rzadko wołały znowu szybko, a VT nie ma opóźnienia włączenia",
			vt_off_hold_none: "brak: pokoje rzadko wołały znowu szybko, a opóźnienie włączenia VT i tak nie pozwala mu wrócić wcześniej",
			mixing_circuit: "{circuit}: {text}",
			mixing_target_first: "Zadana wody zmieszanej ustawiona na {value}",
			mixing_target: "Zadana wody zmieszanej {value} (było {previous})",
			mixing_target_plain: "Zmieniła się zadana wody zmieszanej",
			mixing_target_detail: "zadana, którą wtyczka daje zaworowi mieszającemu",
			mixing_closed: "Zawór mieszający zamknięty dla bezpieczeństwa",
			mixing_closed_too_hot: "Woda zmieszana była za gorąca.",
			mixing_closed_sensor_lost: "Utracono czujnik wody zmieszanej.",
			mixing_circuit_unknown: "Obieg mieszany"
		},
		analyses: {
			signature: "Sygnatura energetyczna",
			observing: "Tylko obserwacja",
			control: "Pod sterowaniem",
			not_fitted: "Poza linią (ciepło albo bez gazu na grzanie)",
			signature_hint: "Gaz na grzanie każdego dnia wobec temperatury zewnętrznej, dni pod sterowaniem osobno, więc oba zestawy da się porównać przy tej samej pogodzie.",
			no_days: "Jeszcze żadnego dnia: dzień pojawia się, gdy znany jest jego gaz i temperatura zewnętrzna.",
			y_unit: "W górę: gaz na grzanie na dzień ({unit}). W poprzek: średnia temperatura zewnętrzna dnia.",
			y_estimated: "W górę: gaz na grzanie na dzień, oszacowany z modulacji. W poprzek: średnia temperatura zewnętrzna dnia.",
			day: "{date}: {outdoor}, {gas} — {group}",
			line: "o {slope} więcej na każdy stopień chłodniej; bez gazu na grzanie od {balance} w górę (dni: {days}, R² {r2})",
			no_line_too_few_days: "jeszcze bez linii — potrzeba co najmniej {days} dni grzania",
			no_line_too_little_spread: "jeszcze bez linii — temperatury zewnętrzne dni muszą się rozkładać na co najmniej {spread}",
			no_line_not_heating: "bez linii — zimniejsze dni nie brały więcej gazu",
			no_line_too_scattered: "bez linii — dni są zbyt rozrzucone",
			compare_less: "Przy {outdoor}: tylko obserwacja {observing} na dzień, pod sterowaniem {control} — o {percent} % mniej (prawdopodobnie o {from}–{to} % mniej).",
			compare_more: "Przy {outdoor}: tylko obserwacja {observing} na dzień, pod sterowaniem {control} — o {percent} % więcej (prawdopodobnie o {from}–{to} % więcej).",
			compare_none: "Przy {outdoor}: tylko obserwacja {observing} na dzień, pod sterowaniem {control}; na razie bez wyraźnej różnicy.",
			signature_summary: "Dni: {count}. Tylko obserwacja: {observing}. Pod sterowaniem: {control}.",
			starts: "Starty palnika według godzin",
			starts_hint: "Starty grzania w każdej godzinie ostatnich 4 tygodni, ciemniej znaczy więcej; dolny wiersz to średnia każdej godziny.",
			no_starts: "Jeszcze żadnego dnia: dzień pojawia się, gdy się skończy i wtyczka zapisze jego podsumowanie.",
			hours_zone: "Dni i godziny w strefie czasowej Home Assistanta ({zone}).",
			not_kept: "nie zapisano (dni sprzed tej wersji)",
			hour: "{date} {hour}:00 — starty: {count}",
			hour_not_kept: "{date}: godzin nie zapisano",
			mean: "Średnia",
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
			finding_restarts: "Samodzielne starty kotła",
			finding_hot_water: "Zaraz po ciepłej wodzie",
			finding_unknown: "Przyczyna nieznana",
			finding_mixed: "Brak jednej przyczyny",
			advice: "Na co spojrzeć",
			advice_vt_setup: "Podnieś w VT próg urządzeń albo mocy, ustaw opóźnienie załączenia albo wydłuż cykl pomieszczeń — zobacz kafelek „Progi VT” w zakładce Przegląd.",
			advice_vt_calls: "Ustaw w VT opóźnienie załączenia albo wydłuż cykl pomieszczeń — zobacz kafelek „Progi VT” w zakładce Przegląd.",
			advice_boiler_minimum: "Kocioł może tylko włączać się i wyłączać, gdy dom potrzebuje mniej niż jego najmniejszy płomień. W VT nie ma czego zmieniać.",
			advice_water: "Palnik gaśnie sam, na temperaturze wody: krzywa grzewcza może być ustawiona za wysoko.",
			advice_restarts: "Albo najmniejszy płomień kotła przewyższa potrzeby domu, albo woda jest cieplejsza, niż pomieszczenia odbierają. Rozstrzygną to straty ciepła domu, gdy będą znane.",
			advice_hot_water: "Dla ogrzewania nie ma czego zmieniać.",
			advice_unknown: "Przy większości startów nie było widać wezwania VT ani ciepłej wody.",
			advice_mixed: "Zobacz starty poniżej.",
			window: "Starty liczone z",
			starts: "Starty",
			by_call: "Wezwał VT",
			by_restart: "Palnik zapalił się ponownie",
			by_hot_water: "Po ciepłej wodzie",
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
				analyses: "Analizy",
				journal: "Dziennik",
				status: "Stan i alarmy",
				settings: "Ustawienia"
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
function Re(e) {
	if (!e) return Le.en;
	let t = e.toLowerCase();
	return Le[t] ?? Le[t.split("-")[0]] ?? Le.en;
}
function ze(e, t) {
	let n = e;
	for (let e of t.split(".")) {
		if (typeof n != "object") return;
		n = n[e];
	}
	return typeof n == "string" ? n : void 0;
}
function j(e, t, n) {
	let r = ze(Re(e), t) ?? ze(Le.en, t) ?? t;
	return n ? r.replace(/\{(\w+)\}/g, (e, t) => n[t] ?? e) : r;
}
// src/time.ts
var Be = 6e4, Ve = 1440;
function He(e) {
	try {
		let t = new Intl.DateTimeFormat(e, { hour: "numeric" }).resolvedOptions().hourCycle;
		return t === "h12" || t === "h11";
	} catch {
		return !1;
	}
}
function M(e) {
	let t = e?.locale?.language ?? e?.language ?? "en", n = e?.locale?.time_format, r = n === "12" ? !0 : n === "24" ? !1 : n === "system" ? He(void 0) : null;
	if (r === null || t.includes("-u-")) return t;
	let i = `${t}-u-hc-${r ? "h12" : "h23"}`;
	try {
		return Intl.getCanonicalLocales(i)[0] ?? t;
	} catch {
		return t;
	}
}
function N(e) {
	return e?.locale?.time_zone === "server" ? e.config?.time_zone : void 0;
}
function P(e) {
	return e?.config?.time_zone;
}
function Ue(e) {
	let t = P(e);
	return t ? (N(e) ?? new Intl.DateTimeFormat().resolvedOptions().timeZone) !== t : !1;
}
var We = /* @__PURE__ */ new Map();
function Ge(e) {
	let t = e ?? "", n = We.get(t);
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
		We.set(t, n);
	}
	return n;
}
function Ke(e, t) {
	let n = Object.fromEntries(Ge(t).formatToParts(e).map((e) => [e.type, e.value])), r = (e) => e.padStart(2, "0");
	return {
		date: `${n.year}-${r(n.month)}-${r(n.day)}`,
		day: Number(n.day),
		hour: Number(n.hour),
		minute: Number(n.minute)
	};
}
function qe(e, t) {
	return Ke(e, t).date;
}
function Je(e, t) {
	return Ke(e, t).hour;
}
function Ye(e, t) {
	return Ke(e, t).day;
}
function Xe(e, t) {
	let { hour: n, minute: r } = Ke(e, t);
	return `${String(n).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
function F(e, t) {
	let n = Ke(e, t), r = Math.floor(e / Be) * Be + (Ve - n.hour * 60 - n.minute) * Be, i = Ke(r, t), a = i.hour * 60 + i.minute;
	return a !== 0 && (r += (a > Ve / 2 ? Ve - a : -a) * Be), Ke(r, t).date === n.date && (r += 60 * Be), r;
}
function Ze(e, t) {
	let n = F(e - 1560 * Be, t);
	for (let r = F(n, t); r <= e; r = F(n, t)) n = r;
	return n;
}
var Qe = 864e5, $e = [
	"last_24h",
	"today",
	"yesterday",
	"days_7"
], et = [...$e, "days_14"], I = {
	kind: "preset",
	preset: "last_24h"
}, tt = [
	"window_reversed",
	"window_too_long",
	"window_outside"
];
function nt(e, t, n = 8) {
	let r = [], i = Ze(e, t), a = F(e, t);
	for (let e = 0; e < n; e += 1) r.unshift({
		date: qe(i, t),
		start: i,
		end: a
	}), a = i, i = Ze(i - 1, t);
	return r;
}
function rt(e, t) {
	return t.find((t) => t.date === e) ?? (e < t[0].date ? t[0] : t[t.length - 1]);
}
function it(e, t, n, r, i = 8) {
	let a = nt(n, r, i), [o, s] = [rt(e, a).date, rt(t, a).date].sort();
	return {
		kind: "days",
		from: o,
		to: s
	};
}
function L(e, t, n, r = 8) {
	let i = nt(t, n, r), a = i[i.length - 1], o = (e) => i[Math.max(0, i.length - e)];
	if (e.kind === "days") {
		let [n, o] = [rt(e.from, i), rt(e.to, i)].sort((e, t) => e.start - t.start), s = o === a;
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
function R(e, t) {
	return e.kind === "preset" ? t.kind === "preset" && e.preset === t.preset : t.kind === "days" && e.from === t.from && e.to === t.to;
}
function at(e, t) {
	return t.end <= t.start ? null : e.kind === "preset" && e.preset === "last_24h" ? {} : {
		start: t.start / 1e3,
		end: t.end / 1e3
	};
}
function ot(e, t) {
	let n = [];
	for (let r = e.start; r < e.end;) {
		let i = Math.min(F(r, t), e.end);
		n.push({
			date: qe(r, t),
			start: r,
			end: i
		}), r = i;
	}
	return n;
}
function st(e) {
	return {
		kind: "days",
		from: e,
		to: e
	};
}
function ct(e, t, n) {
	return e.kind === "preset" && e.preset === "last_24h" ? !1 : ot(t, n).length > 1;
}
var lt = /* @__PURE__ */ new Set([1, 3]);
function z(e, t = 0) {
	if (typeof e == "number") return Number.isFinite(e) ? { code: e } : {};
	if (typeof e == "string") return e.trim() ? { message: e } : {};
	if (typeof e != "object" || !e) return {};
	let n = e.error;
	if (n != null && t < 3) {
		let e = z(n, t + 1);
		if (e.code !== void 0 || e.message !== void 0) return e;
	}
	let r = e.code, i = e.message, a = {};
	return (typeof r == "string" || typeof r == "number" && Number.isFinite(r)) && (a.code = r), typeof i == "string" && i.trim() && (a.message = i), a;
}
function ut(e) {
	let t = z(e).code;
	return typeof t == "number" && lt.has(t);
}
function B(e, t) {
	if (e instanceof dt) return j(t, "panel.incomplete_answer");
	if (ut(e)) return j(t, "panel.connection_lost");
	let { code: n, message: r } = z(e);
	return typeof n == "string" && tt.includes(n) ? j(t, `range.refused.${n}`, { days: "8" }) : r || (n === void 0 ? j(t, "panel.unknown_error") : j(t, "panel.error_code", { code: String(n) }));
}
var dt = class extends Error {
	constructor(e) {
		super(`The answer has no ${e}`), this.part = e, this.name = "IncompleteAnswer";
	}
};
function ft(e) {
	return typeof e == "object" && !!e && !Array.isArray(e);
}
function pt(e, t) {
	let n = ft(e) ? e[t] : void 0;
	if (!Array.isArray(n)) throw new dt(t);
	return n;
}
function mt(e) {
	if (!(ft(e) && ft(e.entities) && ft(e.signals) && ft(e.boiler) && Array.isArray(e.circuits))) throw new dt("installation");
	return e;
}
// src/reconnect.ts
var ht = 2e3, gt = 3e4, V = class {
	constructor(e, t) {
		this.reads = /* @__PURE__ */ new Map(), this.running = 0, this.attempt = 0, this.live = !0, this.host = e, this.connection = t, e.addController(this);
	}
	get waiting() {
		return this.reads.size > 0 || this.running > 0;
	}
	dropped(e, t, n) {
		return ut(e) ? (this.reads.set(t, n), this.arm(), this.host.requestUpdate(), !0) : (this.done(t), !1);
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
		let t = Math.min(gt, ht * 2 ** this.attempt);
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
function _t(e) {
	return e?.code === "not_running";
}
async function vt(e, t) {
	let n = Math.max(1, Math.floor(t.withinMs / t.everyMs));
	for (let r = 1; r <= n; r += 1) {
		await t.wait(t.everyMs);
		try {
			return {
				kind: "ready",
				value: await e()
			};
		} catch (e) {
			if (!_t(e)) return {
				kind: "error",
				error: e
			};
		}
	}
	return { kind: "not_running" };
}
// src/analyses.ts
function yt(e) {
	let { change_low: t, change_high: n } = e;
	return !e.shown || t == null || n == null ? null : e.change <= 0 ? [Math.abs(n), Math.abs(t)] : [t, n];
}
function bt(e, t, n = 5) {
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
function xt(e) {
	let t = e.days.map((e) => e.outdoor), n = e.days.map((e) => e.gas);
	for (let r of [e.observing, e.control]) r.line && (t.push(r.line.low, r.line.high), n.push(r.line.intercept + r.line.slope * r.line.low));
	if (!t.length) return {
		x: [-10, 20],
		y: [0, 10]
	};
	let r = bt(Math.min(...t) - 1, Math.max(...t) + 1), i = bt(0, Math.max(...n, .1));
	return {
		x: [r.low, r.high],
		y: [0, i.high]
	};
}
function St(e, t, n = 5) {
	let { step: r } = bt(e, t, n), i = [];
	for (let n = Math.ceil(e / r - 1e-9) * r; n <= t + 1e-9; n += r) i.push(Math.round(n * 1e6) / 1e6 || 0);
	return i;
}
function Ct(e, t, n) {
	return [...e].sort((e, t) => t.start - e.start).slice(0, t).map((e) => {
		let t = e.hourly_starts;
		if (!Array.isArray(t)) return {
			start: e.start,
			hours: Array(24).fill(null),
			total: e.starts
		};
		let r = Array(24).fill(0);
		return t.forEach((t, i) => {
			let a = Je((e.start + i * 3600) * 1e3, n);
			r[a] = (r[a] ?? 0) + t;
		}), {
			start: e.start,
			hours: r,
			total: e.starts
		};
	});
}
function wt(e) {
	let t = e.filter((e) => e.hours[0] != null);
	return Array.from({ length: 24 }, (e, n) => t.length ? t.reduce((e, t) => e + (t.hours[n] ?? 0), 0) / t.length : null);
}
function Tt(e, t) {
	return e <= 0 || t <= 0 ? 0 : Math.min(5, Math.max(1, Math.ceil(e / t * 5)));
}
// src/units.ts
var Et = /* @__PURE__ */ new Set([
	"unknown",
	"unavailable",
	"none",
	""
]);
function Dt(e) {
	if (e == null || Et.has(e)) return null;
	let t = Number(e);
	return Number.isFinite(t) ? t : null;
}
var Ot = "°C";
function kt(e) {
	Ot = e?.config?.unit_system?.temperature === "°F" ? "°F" : "°C";
}
function H() {
	return Ot;
}
var At = 9 / 5;
function jt(e) {
	return Ot === "°F" ? e * At + 32 : e;
}
function Mt(e) {
	return Ot === "°F" ? (e - 32) / At : e;
}
function Nt(e) {
	return Ot === "°F" ? e * At : e;
}
function Pt(e) {
	return Ot === "°F" ? e / At : e;
}
function Ft(e, t) {
	if (e == null || !Number.isFinite(e)) return null;
	let n = t == null || t === "" ? Ot === "°C" ? "°C" : null : t;
	return n === "°C" || n === "C" ? e : n === "°F" || n === "F" ? (e - 32) / At : n === "K" ? e - 273.15 : null;
}
function U(e) {
	return e ? Ft(Dt(e.state), e.attributes.unit_of_measurement) : null;
}
function W(e, t) {
	return Ft(typeof e == "number" ? e : Dt(typeof e == "string" ? e : null), t ?? Ot);
}
function It(e) {
	return e ? W(e.attributes.temperature, e.attributes.temperature_unit) : null;
}
// src/format.ts
var Lt = /* @__PURE__ */ new Set([
	"unknown",
	"unavailable",
	"none",
	""
]);
function G(e) {
	if (e == null || Lt.has(e)) return null;
	let t = Number(e);
	return Number.isFinite(t) ? t : null;
}
function K(e, t, n = 1) {
	if (e == null || !Number.isFinite(e)) return "—";
	try {
		return new Intl.NumberFormat(t, {
			minimumFractionDigits: n,
			maximumFractionDigits: n
		}).format(e);
	} catch {
		return e.toFixed(n);
	}
}
function q(e, t, n = 1) {
	return e == null || !Number.isFinite(e) ? "—" : `${K(jt(e), t, n)} ${H()}`;
}
function Rt(e, t, n = 1) {
	return e == null || !Number.isFinite(e) ? "—" : `${K(Nt(e), t, n)} ${H()}`;
}
// src/mixing.ts
var zt = [
	"off",
	"recognition",
	"idle",
	"safety",
	"regulating",
	"held",
	"full_open",
	"no_value"
], Bt = ["too_hot", "sensor_lost"], Vt = [20, 70], Ht = [.2, 4], Ut = [-15, 15], Wt = [10, 95], Gt = [-40, 120];
function Kt(e, [t, n]) {
	return typeof e == "number" && Number.isFinite(e) && e >= t && e <= n ? e : null;
}
function qt(e) {
	return typeof e != "number" || !Number.isFinite(e) ? null : Kt(W(e), Gt);
}
function Jt(e) {
	return e.control === "mixing_valve";
}
function Yt(e) {
	if (!Jt(e)) return null;
	let t = e.mixing_target === "fixed" || e.mixing_target === "curve" ? e.mixing_target : null, n = e.mixing_drive === "target" || e.mixing_drive === "position" ? e.mixing_drive : null;
	return {
		mode: t,
		fixed: Kt(e.mixing_temperature, Vt),
		slope: Kt(e.mixing_slope, Ht),
		shift: Kt(e.mixing_shift, Ut),
		drive: n,
		maximum: Kt(e.max_flow, Wt)
	};
}
function Xt(e) {
	if (typeof e != "object" || !e || Array.isArray(e)) return null;
	let t = e;
	if (typeof t.circuit != "string" || !t.circuit) return null;
	let n = t.drive === "target" || t.drive === "position" ? t.drive : null, r = (e) => n === "target" ? qt(e) : n === "position" ? Kt(e, [0, 100]) : null, i = zt.find((e) => e === t.state) ?? null;
	return {
		circuit: t.circuit,
		drive: n,
		target: qt(t.target),
		mixed: qt(t.mixed_water),
		command: r(t.command),
		readBack: r(t.read_back),
		state: i,
		safety: Bt.find((e) => e === t.safety) ?? null,
		notClosing: t.valve_not_closing === !0,
		driveFailed: t.drive_failed === !0
	};
}
function Zt(e) {
	let t = e?.attributes.mixing_circuits;
	if (!Array.isArray(t)) return [];
	let n = /* @__PURE__ */ new Set();
	return t.flatMap((e) => {
		let t = Xt(e);
		return !t || n.has(t.circuit) ? [] : (n.add(t.circuit), [t]);
	});
}
function Qt(e, t) {
	return e.find((e) => e.circuit === t) ?? null;
}
function $t(e) {
	return (e % 3 + 3) % 3;
}
function en(e, t) {
	return e.notClosing ? t("mixing.not_closing") : e.state === "safety" || e.safety ? e.safety ? t(`mixing.safety_${e.safety}`) : t("mixing.state_safety") : e.state ? t(`mixing.state_${e.state}`) : null;
}
function tn(e, t, n) {
	return e.command == null ? null : e.drive === "position" ? n("mixing.command_position", { value: `${K(e.command, t, 0)} %` }) : n("mixing.command_target", { value: q(e.command, t) });
}
function nn(e) {
	return e != null && (e.notClosing || e.state === "safety" || e.safety != null || e.driveFailed);
}
function rn(e, t, n, r) {
	let i = t?.target ?? null, a = i ?? (e?.mode === "fixed" ? e.fixed : null), o = a == null ? e?.mode === "curve" ? r("schematic.plugin_valve_curve") : r("schematic.plugin_valve") : r("schematic.plugin_valve_target", { value: q(a, n, i == null ? 0 : 1) }), s = [], c = [];
	if (t) {
		t.mixed != null && s.push(r("mixing.mixed", { value: q(t.mixed, n) }));
		let e = tn(t, n, r);
		e && (s.push(e), t.drive === "target" && t.target != null && Math.abs((t.command ?? 0) - t.target) < .05 || c.push(e));
		let i = en(t, r);
		i && !nn(t) && (s.push(i), c.push(t.state ? r(`mixing.short_${t.state}`) : i));
	}
	return {
		fed: o,
		parts: s,
		brief: c,
		warning: t ? t.notClosing || t.state === "safety" || t.safety ? en(t, r) : t.driveFailed ? r("mixing.drive_failed") : null : null
	};
}
function an(e, t, n) {
	let r = (e) => sn(t, e), i = e.mixing_setpoint ? t[e.mixing_setpoint] : void 0, a = e.mixing_setpoint ? i?.attributes.drive_state : n?.state;
	return {
		mixed: e.mixing_sensor ? r(e.mixing_sensor) : n?.mixed ?? null,
		setpoint: e.mixing_setpoint ? r(e.mixing_setpoint) : n?.target ?? null,
		state: zt.find((e) => e === a) ?? null
	};
}
function on(e) {
	return typeof e.own_water == "boolean" ? e.own_water : e.control !== "unmixed_shared";
}
function sn(e, t) {
	let n = t ? e[t] : void 0;
	return n ? Kt(U(n), Gt) : null;
}
function cn(e, t, n) {
	if (!e) return null;
	let r = e.maximum == null ? null : q(e.maximum, t, 0);
	if (e.mode === "curve" && e.slope != null && e.shift != null) {
		let i = {
			slope: K(e.slope, t, 2),
			shift: Rt(e.shift, t, 1)
		};
		return r == null ? n("mixing.own_curve", i) : n("mixing.own_curve_max", {
			...i,
			max: r
		});
	}
	if (e.mode === "fixed" && e.fixed != null) {
		let i = q(e.fixed, t, 0);
		return r == null ? n("mixing.own_fixed", { value: i }) : n("mixing.own_fixed_max", {
			value: i,
			max: r
		});
	}
	return null;
}
function ln(e, t, n) {
	let r = Zt(t);
	return e.filter(Jt).map((e) => {
		let t = Qt(r, e.id), i = typeof e.mixing_sensor == "string" && e.mixing_sensor ? e.mixing_sensor : null, a = i ? n[i]?.state : void 0, o = t?.safety === "sensor_lost" || a === "unavailable" ? "unavailable" : t?.mixed == null ? "unknown" : "ok";
		return {
			id: e.id,
			name: e.name,
			entity: i,
			status: o
		};
	});
}
// src/timeline.ts
var un = 36e5;
function dn(e) {
	let t = [
		"control_state",
		"control_setpoint",
		"demand_count",
		"boiler_called",
		"control"
	].map((t) => e.entities[t]).filter((e) => !!e), n = e.circuits.flatMap((e) => [...Jt(e) ? [e.mixing_sensor, e.mixing_setpoint] : [], ...on(e) ? [e.supply_sensor, e.return_sensor] : []]), r = e.hot_water_controls ?? {}, i = [r.dhw_setpoint_control, r.dhw_enable_control].filter((e) => !!e);
	return [.../* @__PURE__ */ new Set([
		...Object.values(e.signals),
		...t,
		...e.weather ? [e.weather] : [],
		...e.heat_demand ? [e.heat_demand] : [],
		...i,
		...n.filter((e) => typeof e == "string" && e.length > 0)
	])];
}
function fn(e, t) {
	let n = e.signals, r = e.hot_water_controls?.dhw_setpoint_control, i = n.dhw_setpoint ? Cn(t[n.dhw_setpoint]) : r?.startsWith("water_heater.") || r?.startsWith("climate.") ? Cn(t[r], "temperature") : [];
	return {
		temperature: n.dhw_temperature ? Cn(t[n.dhw_temperature]) : [],
		setpoint: i
	};
}
function pn(e, t, n, r, i) {
	let a = [
		["demand", e.heat_demand ?? e.entities.boiler_called],
		["flame", e.signals.flame],
		["ch", e.signals.ch_active],
		["dhw", e.signals.dhw_active]
	], o = [];
	for (let [e, s] of a) {
		if (!s) continue;
		let a = t[s], c = bn(a, i)?.state;
		o.push({
			key: e,
			stretches: On(a, n, r, (e) => e === "on"),
			on: c === "on" || c !== "off" && null
		});
	}
	return o;
}
var mn = /* @__PURE__ */ new Set([
	"regulating",
	"full_open",
	"held"
]);
function hn(e, t, n, r, i) {
	return e.circuits.filter(Jt).map((e, a) => {
		let o = typeof e.mixing_sensor == "string" ? t[e.mixing_sensor] : void 0, s = typeof e.mixing_setpoint == "string" ? t[e.mixing_setpoint] : void 0, c = (e) => e.attributes.drive_state, l = bn(s, i), u = l ? c(l) : null;
		return {
			id: e.id,
			name: e.name,
			colour: $t(a),
			mixed: Cn(o),
			setpoint: Cn(s),
			driven: kn(s, n, r, (e) => mn.has(String(c(e)))),
			safety: kn(s, n, r, (e) => c(e) === "safety"),
			state: zt.find((e) => e === u) ?? null,
			recorded: typeof e.mixing_setpoint == "string" && e.mixing_setpoint.length > 0
		};
	});
}
function gn(e, t, n, r, i) {
	let a = new Map(hn(e, t, n, r, i).map((e) => [e.id, e])), o = a.size, s = (e) => typeof e == "string" && e.length > 0;
	return e.circuits.flatMap((e) => {
		if (!on(e)) return [];
		let n = a.get(e.id) ?? null, r = s(e.supply_sensor) ? e.supply_sensor : e.mixing_sensor, i = e.return_sensor;
		return !s(r) && !s(i) && !n ? [] : [{
			id: e.id,
			name: e.name,
			colour: n ? n.colour : $t(o++),
			supply: s(r) ? Cn(t[r]) : [],
			ret: s(i) ? Cn(t[i]) : [],
			supplyNamed: s(r),
			returnNamed: s(i),
			mixing: n
		}];
	});
}
function _n(e) {
	return {
		key: "mixing",
		stretches: e.driven,
		on: e.state == null ? null : mn.has(e.state),
		circuit: {
			id: e.id,
			name: e.name,
			colour: e.colour,
			safety: e.safety,
			state: e.state
		}
	};
}
function vn(e) {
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
function yn(e, t, n, r) {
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
function bn(e, t) {
	if (!e?.length || e[0].t > t) return;
	let n = 0, r = e.length - 1;
	for (; n < r;) {
		let i = n + r + 1 >> 1;
		e[i].t <= t ? n = i : r = i - 1;
	}
	return e[n];
}
function xn(e, t, n) {
	let r = { ...n };
	for (let [i, a] of Object.entries(e)) {
		if (!a.length) continue;
		let e = bn(a, t), o = new Date(e?.t ?? t).toISOString();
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
function Sn(e, t) {
	return (e ?? []).map((e) => {
		let n = t ? e.attributes[t] : e.state, r = typeof n == "number" ? n : G(typeof n == "string" ? n : null);
		return [e.t, Number.isFinite(r) ? r : null];
	});
}
function Cn(e, t) {
	return (e ?? []).map((e) => t ? [e.t, W(e.attributes[t])] : [e.t, Ft(G(e.state), e.attributes.unit_of_measurement)]);
}
function wn(e) {
	return (e ?? []).map((e) => "requested" in e.attributes ? [e.t, W(e.attributes.requested)] : [e.t, Ft(G(e.state), e.attributes.unit_of_measurement)]);
}
function Tn(e) {
	return e.map(([e, t]) => [e, t == null ? null : jt(t)]);
}
function En(e) {
	return e.some(([, e]) => e != null);
}
function Dn(e, t) {
	let n = null;
	for (let [r, i] of e) {
		if (r > t) break;
		n = i;
	}
	return n;
}
function On(e, t, n, r) {
	return kn(e, t, n, (e) => r(e.state));
}
function kn(e, t, n, r) {
	let i = [], a = null, o = e ?? [], s = bn(o, t);
	s && r(s) && (a = t);
	for (let e of o) e.t <= t || e.t > n || (r(e) && a == null && (a = e.t), !r(e) && a != null && (i.push([a, e.t]), a = null));
	return a != null && i.push([a, n]), i;
}
function An(e, t, n, r, i, a, o) {
	let s = (e) => (Math.min(n, Math.max(t, e)) - t) / (n - t) * a, c = (e) => (i - e) / (i - r) * o, l = "", u = !1;
	for (let r = 0; r < e.length; r++) {
		let [i, a] = e[r], o = r + 1 < e.length ? e[r + 1][0] : n;
		o <= t || i >= n || (a == null ? u = !1 : (l += `${u ? "L" : "M"}${s(Math.max(i, t)).toFixed(1)} ${c(a).toFixed(1)}L${s(o).toFixed(1)} ${c(a).toFixed(1)}`, u = !0));
	}
	return l;
}
function jn(e, t, n, r, i) {
	let a = [], o = Math.ceil(e / (n * un)) * n * un;
	for (let e = o; e <= t; e += n * un) a.push({
		t: e,
		label: J(e, r, i)
	});
	return a;
}
function J(e, t, n) {
	try {
		let r = He(t) ? "numeric" : "2-digit";
		return new Intl.DateTimeFormat(t, {
			hour: r,
			minute: "2-digit",
			timeZone: n
		}).format(e);
	} catch {
		return Xe(e, n);
	}
}
function Y(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			weekday: "short",
			day: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return String(Ye(e, n));
	}
}
function Mn(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			day: "numeric",
			month: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return String(Ye(e, n));
	}
}
function Nn(e, t, n, r, i) {
	let a = (t - e) * .04, o = (n) => n.t >= e + a && n.t <= t - a;
	if (t - e <= 1296e5) return jn(e, t, n ? 8 : 4, r, i).filter(o);
	let s = n && t - e > 3456e5 ? 2 : 1, c = [], l = 0;
	for (let n = F(e, i); n < t; n = F(n, i), l++) l % s === 0 && c.push({
		t: n,
		label: Y(n, r, i)
	});
	return c.filter(o);
}
function Pn(e) {
	let t = Math.min(100, Math.max(0, e)).toFixed(3);
	return `left: ${t}%; transform: translateX(-${t}%)`;
}
var Fn = .25;
function In(e, t, n, r) {
	let i = r - n, a = (e) => i > 0 ? Math.min(100, Math.max(0, (e - n) / i * 100)) : 0, o = a(e), s = Math.min(100, Math.max(Fn, a(t) - o));
	return o + s >= 100 ? `right: 0%; width: ${s.toFixed(3)}%` : `left: ${o.toFixed(3)}%; width: ${s.toFixed(3)}%`;
}
function Ln(e, t, n, r) {
	let i = J(e, n, r);
	return t.live && t.to - t.from <= 1296e5 ? i : `${Y(e, n, r)} ${i}`;
}
// src/journal.ts
var Rn = 36e5, zn = 24 * Rn, Bn = [
	"control",
	"call",
	"water",
	"alarm",
	"settings"
], Vn = {
	started: "control",
	stopped: "control",
	took_over: "control",
	handed_back: "control",
	hand_back_unconfirmed: "control",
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
	mixing_closed: "control"
};
function Hn(e) {
	return Vn[e.kind] ?? "control";
}
var Un = /* @__PURE__ */ new Set(["mqtt_top", "mqtt_node"]);
function Wn(e) {
	let t = e.changes;
	return Array.isArray(t) ? t.flatMap((e) => {
		if (typeof e != "object" || !e || Array.isArray(e)) return [];
		let t = e, n = t.field;
		if (typeof n != "string" || !n.trim()) return [];
		let r = t.redacted === !0 || Un.has(n.split(".").pop() ?? "");
		return [{
			field: n,
			before: r ? null : t.before,
			after: r ? null : t.after,
			unit: typeof t.unit == "string" && t.unit.trim() ? t.unit : null,
			redacted: r
		}];
	}) : null;
}
function Gn(e, t, n) {
	if (e == null || e === "") return n.t("journal.value_none");
	if (typeof e == "boolean") return n.t(e ? "journal.value_on" : "journal.value_off");
	if (typeof e == "number") {
		if (!Number.isFinite(e)) return "—";
		let r = new Intl.NumberFormat(n.language, { maximumFractionDigits: 3 }).format(e);
		return t ? `${r} ${t}` : r;
	}
	if (typeof e == "string") return e;
	if (Array.isArray(e)) return e.length ? e.map((e) => Gn(e, null, n)).join(", ") : n.t("journal.value_none");
	let r = JSON.stringify(e) ?? "—";
	return r.length > 80 ? `${r.slice(0, 79)}…` : r;
}
var Kn = [
	"connection",
	"mode",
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
function qn(e, t, n) {
	let r = e.split(".").filter(Boolean), i = r.pop() ?? e, a = n(i) || i.replace(/_/g, " ");
	return [...r.map((e, n) => n === 0 ? t(e) ?? e : e), a].join(" · ");
}
var Jn = (e) => e.at * 1e3;
function Yn(e, t, n, r, i) {
	let a = [], o = null;
	for (let s of e) {
		let e = Jn(s);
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
function Xn(e, t, n) {
	return Yn(e, t, n, (e) => e.kind === "call_on", (e) => e.kind === "call_off");
}
function Zn(e, t, n) {
	return Yn(e, t, n, (e) => e.kind === "took_over", (e) => e.kind === "handed_back");
}
var Qn = /* @__PURE__ */ new Set([
	"alarm_on",
	"alarm_changed",
	"alarm_off"
]);
function $n(e, t, n) {
	return [...new Set(e.filter((e) => Qn.has(e.kind) && e.subject != null).map((e) => e.subject ?? ""))].flatMap((r) => {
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
			let e = Jn(i);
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
function er(e, t, n) {
	let r = [], i = null;
	for (let a of e) {
		let e = Jn(a);
		if (e > n) break;
		let o = i;
		if (a.kind === "water" && typeof a.value == "number") o = a.value;
		else if (a.kind === "handed_back" || a.kind === "stopped" || a.kind === "started") o = null;
		else continue;
		e < t || (r.length || r.push([t, i]), r.push([e, o])), i = o;
	}
	return r.length || r.push([t, i]), r.push([n, i]), r;
}
function tr(e, t, n, r) {
	return e.filter((e) => Jn(e) >= t && Jn(e) <= n && r.has(Hn(e))).reverse();
}
function nr(e, t, n, r = !1, i) {
	let a = t - e;
	if (a <= 1296e5) {
		let o = (a <= 432e5 ? 2 : r ? 6 : 3) * Rn, s = [];
		for (let r = Math.ceil(e / o) * o; r <= t; r += o) s.push({
			t: r,
			label: J(r, n, i)
		});
		return s;
	}
	let o = a / zn, s = o > 8 ? r ? 4 : 2 : r && o > 4 ? 2 : 1, c = [], l = 0;
	for (let r = F(e, i); r <= t; r = F(r, i), l++) l % s || c.push({
		t: r,
		label: Y(r, n, i)
	});
	return c;
}
function rr(e) {
	let t = e.flatMap(([, e]) => e == null ? [] : [e]);
	if (!t.length) return [20, 60];
	let n = Math.floor((Math.min(...t) - 1) / 5) * 5, r = Math.ceil((Math.max(...t) + 1) / 5) * 5;
	return r - n < 10 && (r = n + 10), [n, r];
}
// src/analyses-view.ts
var ir = "vtherm-smart-boiler-analyses", ar = 18e5, or = 28, sr = 300, X = {
	left: 44,
	right: 20,
	top: 12,
	bottom: 30
}, cr = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 },
			width: { state: !0 },
			hovered: { state: !0 }
		};
	}
	constructor() {
		super(), this.retry = new V(this, () => this.hass?.connection), this.answer = null, this.error = "", this.width = 640, this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchDays(), ar);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer), this.resize?.disconnect();
	}
	firstUpdated() {
		this.fetchDays();
	}
	willUpdate() {
		this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0);
	}
	updated() {
		let e = this.renderRoot.querySelector(".plot");
		e && !this.resize && (this.resize = new ResizeObserver(([e]) => {
			let t = Math.round(e.contentRect.width);
			t > 0 && Math.abs(t - this.width) > 1 && (this.width = t);
		}), this.resize.observe(e));
	}
	async fetchDays() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/days" });
			pt(e, "days"), this.answer = e, this.error = "", this.retry.done("days");
		} catch (e) {
			if (this.retry.dropped(e, "days", () => this.fetchDays())) return;
			this.error = this.t("analyses.error", { message: B(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	gas(e, t) {
		return `${K(e, this.language, e < 10 ? 2 : 1)}${t ? ` ${t}` : ""}`;
	}
	dayText(e, t) {
		return this.t("analyses.day", {
			date: Y(e.start * 1e3, this.language, P(this.hass)),
			outdoor: q(e.outdoor, this.language),
			gas: this.gas(e.gas, t),
			group: this.t(e.controlled ? "analyses.control" : "analyses.observing")
		});
	}
	fitText(e, t) {
		let n = e.line;
		if (!n) {
			let t = this.answer?.signature;
			return this.t(`analyses.no_line_${e.reason ?? "too_few_days"}`, {
				days: String(t?.min_days ?? 7),
				spread: Rt(t?.min_spread_k ?? 8, this.language, 0)
			});
		}
		return this.t("analyses.line", {
			slope: this.gas(-n.slope * Pt(1), t),
			balance: q(n.balance, this.language),
			days: String(n.days),
			r2: K(n.r_squared, this.language, 2)
		});
	}
	plot(e, t) {
		let n = Math.max(260, this.width), { x: [r, i], y: [a, o] } = xt(e), [s, c] = [jt(r), jt(i)], l = (e) => X.left + (e - s) / (c - s) * (n - X.left - X.right), u = (e) => l(jt(e)), d = (e) => sr - X.bottom - (e - a) / (o - a) * (sr - X.top - X.bottom), f = ["observing", "control"].flatMap((t) => {
			let n = e[t].line;
			if (!n) return [];
			let r = (e) => n.intercept + n.slope * e;
			return [O`<line class="fit ${t}" x1=${u(n.low)} y1=${d(r(n.low))} x2=${u(n.high)} y2=${d(r(n.high))}></line>`];
		}), p = (e) => O`<circle
        class="day ${e.controlled ? "control" : "observing"} ${e.fitted ? "" : "hollow"}"
        cx=${u(e.outdoor)}
        cy=${d(e.gas)}
        r="4.5"
        @mouseenter=${() => this.hovered = this.dayText(e, t)}
        @mouseleave=${() => this.hovered = ""}
      ><title>${this.dayText(e, t)}</title></circle>`;
		return D`<svg
      class="signature"
      width=${n}
      height=${sr}
      viewBox="0 0 ${n} ${sr}"
      role="img"
      aria-label=${this.t("analyses.signature_summary", {
			count: String(e.days.length),
			observing: this.fitText(e.observing, t),
			control: this.fitText(e.control, t)
		})}
    >
      ${St(a, o).map((e) => O`<line class="grid" x1=${X.left} x2=${n - X.right} y1=${d(e)} y2=${d(e)}></line>
          <text class="tick" x=${X.left - 6} y=${d(e) + 4} text-anchor="end">${K(e, this.language, +(e < 1 && e > 0))}</text>`)}
      ${St(s, c, n < 420 ? 4 : 6).map((e) => O`<line class="grid" x1=${l(e)} x2=${l(e)} y1=${X.top} y2=${sr - X.bottom}></line>
          <text class="tick" x=${l(e)} y=${sr - X.bottom + 16} text-anchor=${l(e) > n - X.right - 20 ? "end" : "middle"}>${K(e, this.language, 0)} ${H()}</text>`)}
      ${f}
      ${e.days.filter((e) => !e.controlled).map(p)}
      ${e.days.filter((e) => e.controlled).map(p)}
    </svg>`;
	}
	empty(e, t) {
		return D`<p class="empty"><b>${e}</b> <span class="muted">${t}</span></p>`;
	}
	signatureCard(e) {
		let t = e.signature, n = e.gas_unit ?? "", r = t?.comparison;
		return !t || t.days.length === 0 ? this.empty(this.t("analyses.signature"), this.t("analyses.no_days")) : D`<section class="card">
      <div class="head">
        <h3>${this.t("analyses.signature")}</h3>
        <div class="legend">
          <span><i class="dot observing"></i>${this.t("analyses.observing")}</span>
          <span><i class="dot control"></i>${this.t("analyses.control")}</span>
          <span><i class="dot hollow"></i>${this.t("analyses.not_fitted")}</span>
        </div>
      </div>
      <p class="muted small">${this.t("analyses.signature_hint")}</p>
      <div class="plot">${this.plot(t, n)}</div>
            <p class="muted small axis-note">
              ${n ? this.t("analyses.y_unit", { unit: n }) : this.t("analyses.y_estimated")}
            </p>
            <p class="hover small" aria-live="polite">${this.hovered || "\xA0"}</p>
            <div class="fits">
              <p><i class="dot observing"></i><b>${this.t("analyses.observing")}:</b> ${this.fitText(t.observing, n)}</p>
              <p><i class="dot control"></i><b>${this.t("analyses.control")}:</b> ${this.fitText(t.control, n)}</p>
              ${r ? D`<p class="compare">${this.compareText(r, n)}</p>` : k}
            </div>
    </section>`;
	}
	compareText(e, t) {
		let n = {
			outdoor: q(e.outdoor, this.language),
			observing: this.gas(e.observing, t),
			control: this.gas(e.control, t)
		}, r = yt(e);
		if (!e.shown || !r) return this.t("analyses.compare_none", n);
		let i = (e) => K(e * 100, this.language, 0);
		return this.t(e.change <= 0 ? "analyses.compare_less" : "analyses.compare_more", {
			...n,
			percent: i(Math.abs(e.change)),
			from: i(r[0]),
			to: i(r[1])
		});
	}
	startsCard(e) {
		let t = P(this.hass), n = Ct(e.days, or, t), r = wt(n);
		if (n.length === 0) return this.empty(this.t("analyses.starts"), this.t("analyses.no_starts"));
		let i = Math.max(1, ...n.flatMap((e) => e.hours.map((e) => e ?? 0))), a = this.language, o = (e) => String(e).padStart(2, "0");
		return D`<section class="card">
      <div class="head">
        <h3>${this.t("analyses.starts")}</h3>
        <div class="legend scale" aria-hidden="true">
          <span>0</span>${[
			1,
			2,
			3,
			4,
			5
		].map((e) => D`<i class="cell l${e}"></i>`)}<span>${i}</span>
          <span><i class="cell none"></i>${this.t("analyses.not_kept")}</span>
        </div>
      </div>
      <p class="muted small">${this.t("analyses.starts_hint")}</p>
      ${Ue(this.hass) && t ? D`<p class="muted small">${this.t("analyses.hours_zone", { zone: t })}</p>` : k}
      <div class="calendar" role="table" aria-label=${this.t("analyses.starts")}>
            <div class="row head-row" role="row">
              <span class="day" role="columnheader"></span>
              ${Array.from({ length: 24 }, (e, t) => D`<span class="hour" role="columnheader">${t % 3 == 0 ? o(t) : ""}</span>`)}
              <span class="sum" role="columnheader">Σ</span>
            </div>
            ${n.map((e) => D`<div class="row" role="row">
                <span class="day" role="rowheader"
                  ><span class="long">${Y(e.start * 1e3, a, t)}</span
                  ><span class="short">${Mn(e.start * 1e3, a, t)}</span></span
                >
                ${e.hours.map((n, r) => {
			let s = n == null ? this.t("analyses.hour_not_kept", { date: Y(e.start * 1e3, a, t) }) : this.t("analyses.hour", {
				date: Y(e.start * 1e3, a, t),
				hour: o(r),
				count: String(n)
			});
			return D`<span
                    class="cell ${n == null ? "none" : `l${Tt(n, i)}`}"
                    role="cell"
                    title=${s}
                    aria-label=${s}
                    @mouseenter=${() => this.hovered = s}
                  ></span>`;
		})}
                <span class="sum" role="cell">${e.total}</span>
              </div>`)}
            <div class="row means" role="row">
              <span class="day" role="rowheader">${this.t("analyses.mean")}</span>
              ${r.map((e) => {
			let t = e == null ? 0 : Math.max(2, e / Math.max(...r.map((e) => e ?? 0), .01) * 100);
			return D`<span class="bar" role="cell" title=${e == null ? "" : K(e, a, 1)}>
                  <i style="height: ${t.toFixed(1)}%"></i>
                </span>`;
		})}
              <span class="sum"></span>
            </div>
          </div>
    </section>`;
	}
	render() {
		if (!this.hass || !this.installation) return k;
		let e = this.answer;
		if (this.error) return D`<p class="error card" role="alert">${this.error}</p>`;
		let t = this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k;
		return e ? D`${t}${this.signatureCard(e)} ${this.startsCard(e)}` : t;
	}
	static {
		this.styles = o`
    :host {
      display: flex;
      flex-direction: column;
      gap: 16px;
      container-type: inline-size;
      --sb-observing: #2a78d6;
      --sb-control: #eb6834;
      --sb-heat: 42, 120, 214;
    }
    :host([dark]) {
      --sb-observing: #5b9cf0;
      --sb-control: #f08a5d;
      --sb-heat: 91, 156, 240;
    }
    .empty {
      margin: 0;
      font-size: 14px;
    }
    .empty + .empty {
      margin-top: -10px; /* the parts with nothing yet, one under the other */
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
      color: var(--error-color, #db4437);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px 14px;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .legend.scale {
      gap: 3px;
    }
    .legend.scale span + span {
      margin-left: 10px;
    }
    .dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      margin-right: 6px;
      vertical-align: -1px;
    }
    .legend .dot {
      margin-right: 0;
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
    .plot {
      width: 100%;
      overflow: hidden;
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
    .hover {
      min-height: 1.4em;
    }
    .fits p {
      font-size: 13px;
    }
    .compare {
      font-weight: 600;
    }
    .calendar {
      display: flex;
      flex-direction: column;
      gap: 2px;
      margin-top: 8px;
      font-variant-numeric: tabular-nums;
    }
    .row {
      display: grid;
      grid-template-columns: 64px repeat(24, minmax(0, 1fr)) 32px;
      gap: 2px;
      align-items: center;
    }
    .day {
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
      overflow: hidden;
    }
    .day .short {
      display: none;
    }
    /* A narrow card: the day by its date alone ("29.11"), which fits its column — the weekday
       would be cut (U4). */
    @container (max-width: 600px) {
      .row {
        grid-template-columns: 48px repeat(24, minmax(0, 1fr)) 24px;
        gap: 1px;
      }
      .day .long {
        display: none;
      }
      .day .short {
        display: inline;
      }
    }
    .hour {
      font-size: 10px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    .sum {
      font-size: 11px;
      text-align: right;
      color: var(--secondary-text-color);
    }
    .cell {
      display: block;
      height: 14px;
      border-radius: 2px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    }
    .legend .cell {
      display: inline-block;
      width: 14px;
    }
    .cell.l1 {
      background: rgba(var(--sb-heat), 0.22);
    }
    .cell.l2 {
      background: rgba(var(--sb-heat), 0.4);
    }
    .cell.l3 {
      background: rgba(var(--sb-heat), 0.58);
    }
    .cell.l4 {
      background: rgba(var(--sb-heat), 0.78);
    }
    .cell.l5 {
      background: rgba(var(--sb-heat), 1);
    }
    .cell.none {
      background: repeating-linear-gradient(
        45deg,
        transparent 0 3px,
        var(--divider-color, rgba(0, 0, 0, 0.12)) 3px 5px
      );
    }
    .means {
      margin-top: 4px;
      height: 36px;
      align-items: end;
    }
    .bar {
      height: 100%;
      display: flex;
      align-items: flex-end;
    }
    .bar i {
      display: block;
      width: 100%;
      background: rgba(var(--sb-heat), 0.7);
      border-radius: 2px 2px 0 0;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-analyses") || customElements.define(ir, cr);
// src/burner.ts
var lr = [
	0,
	5,
	10,
	15,
	20,
	30,
	45
];
function ur(e, t, n) {
	return e.filter((e) => e.end > t - n && e.start <= t).sort((e, t) => e.start - t.start);
}
function dr(e) {
	let t = e?.attributes.under_3_min;
	return typeof t == "number" && Number.isFinite(t) ? t : null;
}
function fr(e) {
	return e.start_seen && e.end_seen;
}
function pr(e, t, n) {
	let r = 0, i = 0;
	for (let a of e) a.kind !== "ch" || fr(a) || (!a.start_seen && a.start > t + 60 || !a.end_seen && a.end < n - 60 ? i += 1 : r += 1);
	return {
		window: r,
		gap: i
	};
}
function mr(e, t) {
	let n = [.../* @__PURE__ */ new Set([...lr, t])].filter((e) => e >= 0).sort((e, t) => e - t), r = n.map((e, r) => ({
		from: e,
		to: r + 1 < n.length ? n[r + 1] : Infinity,
		count: 0,
		short: e < t
	}));
	for (let t of e) {
		if (t.kind !== "ch" || !fr(t)) continue;
		let e = (t.end - t.start) / 60, n = r.find((t) => e >= t.from && e < t.to);
		n && (n.count += 1);
	}
	return r;
}
var hr = /* @__PURE__ */ new Set(["median_burn", "short_burn_share"]);
function gr(e, t) {
	return t != null && hr.has(e) && t.complete < 5;
}
function _r(e, t) {
	if (e.heating) return {
		starts: e.heating.starts,
		complete: e.heating.complete_burns,
		shown: t
	};
	let n = e.burns.filter((e) => e.kind === "ch");
	return {
		starts: n.filter((e) => e.start_seen).length,
		complete: n.filter(fr).length,
		shown: t
	};
}
function vr(e, t) {
	return e.filter((e) => e.start < t).length;
}
function yr(e) {
	return Math.max(1, Math.round((e.end - e.start) / 60));
}
function br(e, t, n, r, i) {
	let a = new Map(t.map((e) => [qe(e.start * 1e3, i), e]));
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
// src/circuit-name.ts
function xr(e, t) {
	return /^\d+$/.test(e) ? t("schematic.circuit_number", { number: e }) : e;
}
// src/live.ts
var Sr = "/config/integrations/integration/versatile_thermostat", Cr = [30, 70];
function wr(e) {
	let t = e.boiler?.condensing_return, [n, r] = Cr;
	return typeof t == "number" && Number.isFinite(t) && t >= n && t <= r ? t : 55;
}
function Tr(e, t) {
	return t ? e.states[t] : void 0;
}
function Er(e, t) {
	return Tr(e, e.installation.signals[t]);
}
function Dr(e, t) {
	return Tr(e, e.installation.entities[t]);
}
function Or(e) {
	let t = Dr(e, "demand_count")?.attributes.calling_circuits;
	return Array.isArray(t) ? t.filter((e) => typeof e == "string") : [];
}
function kr(e) {
	return Er(e, "flame")?.state === "on";
}
var Ar = /* @__PURE__ */ new Set(["heating", "fallback"]);
function jr(e, t) {
	if (t) return "burning";
	let n = Dr(e, "boiler_called");
	if (n && n.state !== "unavailable" && n.state !== "unknown") return n.state === "on" ? "called" : "off";
	let r = Dr(e, "control_state");
	return r && Ar.has(r.state) ? "called" : "off";
}
function Mr(e, t, n) {
	let r = e.attributes[`${t}_text`], i = typeof r == "string" ? r : "", a = e.attributes[t];
	if (!n || !Array.isArray(a) || !a.length) return i;
	let o = a.map((e) => n(String(e)));
	return o.every(Boolean) ? o.join(", ") : i;
}
function Nr(e, t) {
	if (t.state === "not_allowed") {
		let n = Mr(t, "blockers", e.blockerText);
		if (n) return n;
	}
	return Mr(t, "reasons", e.reasonText);
}
function Pr(e) {
	let { t } = e, n = kr(e), r = jr(e, n), i = Dr(e, "control_state");
	if (i && i.state !== "unavailable") return {
		title: e.stateText(i),
		detail: Nr(e, i),
		heat: r,
		code: i.state
	};
	let a = Er(e, "flame") ? t(n ? "status.burner_on" : "status.burner_off") : t("status.monitoring_detail");
	return {
		title: t("status.monitoring"),
		detail: a,
		heat: r,
		code: "monitoring"
	};
}
function Fr(e) {
	let t = e.installation.entities.control, n = Tr(e, t);
	return !t || !n ? null : {
		entityId: t,
		on: n.state === "on",
		available: n.state !== "unavailable"
	};
}
function Ir(e) {
	let { t, language: n, installation: r } = e, i = [], a = Dr(e, "control_setpoint");
	if (a) {
		let e = !("requested" in a.attributes), r = e ? U(a) : W(a.attributes.requested), o = W(a.attributes.read_back), s = r != null && (e || o != null && Math.abs(r - o) < .5);
		i.push({
			key: "water",
			label: t("tiles.water"),
			value: q(r, n),
			detail: t(r == null ? "tiles.water_none" : s ? "tiles.water_confirmed" : "tiles.water_waiting")
		});
	}
	let o = Er(e, "flow");
	o && i.push({
		key: "flow",
		label: t("tiles.flow"),
		value: q(U(o), n),
		detail: t("tiles.flow_detail")
	});
	let s = Er(e, "return");
	if (s) {
		let e = U(s), a = wr(r), o = r.boiler.condensing && e != null && e < a;
		i.push({
			key: "return",
			label: t("tiles.return"),
			value: q(e, n),
			detail: o ? t("tiles.return_condensing", { value: q(a, n, 0) }) : t("tiles.return_detail")
		});
	}
	let c = Er(e, "outdoor"), l = It(Tr(e, r.weather));
	if (c || l != null) {
		let e = U(c);
		i.push({
			key: "outdoor",
			label: t("tiles.outdoor"),
			value: q(e ?? l, n),
			detail: t(e == null ? "tiles.outdoor_weather" : "tiles.outdoor_sensor")
		});
	}
	let u = Er(e, "flame");
	if (u) {
		let r = u.state === "on", a = G(Er(e, "modulation")?.state), o = Er(e, "dhw_active")?.state === "on";
		i.push({
			key: "flame",
			label: t("tiles.flame"),
			value: t(r ? "tiles.flame_on" : "tiles.flame_off"),
			detail: r && o ? t("tiles.flame_hot_water") : r && a != null ? t("tiles.flame_modulation", { value: K(a, n, 0) }) : ""
		});
	}
	i.push(...Lr(e));
	let d = Dr(e, "demand_count"), f = r.vt_reload_needed === !0;
	if (d || f) {
		let e = Rr(r, d), a = f ? null : G(d?.state);
		i.push({
			key: "rooms",
			label: t("tiles.rooms"),
			value: K(a == null ? null : e?.length ?? a, n, 0),
			detail: f ? t("tiles.rooms_reload") : e?.length ? t("tiles.rooms_named", { names: e.join(", ") }) : t("tiles.rooms_detail"),
			link: {
				path: Sr,
				text: t("tiles.rooms_link")
			}
		});
	}
	return i;
}
function Lr(e) {
	let { t, language: n, installation: r, states: i } = e, a = Zt(Dr(e, "control_state"));
	return r.circuits.filter(Jt).map((e) => {
		let { mixed: r, setpoint: o, state: s } = an(e, i, Qt(a, e.id)), c = s ? t(`mixing.short_${s}`) : null, l = q(o, n);
		return {
			key: `mixing:${e.id}`,
			label: t("tiles.mixing", { name: xr(e.name, t) }),
			value: q(r, n),
			detail: o != null && c ? t("tiles.mixing_detail", {
				setpoint: l,
				state: c
			}) : o == null ? c ?? "" : t("tiles.mixing_setpoint", { setpoint: l })
		};
	});
}
function Rr(e, t) {
	let n = e.room_names, r = t?.attributes.calling_zones;
	if (!n || !Array.isArray(r)) return null;
	let i = r.filter((e) => typeof e == "string").map((e) => n[e] ?? e);
	return [...new Set(i)];
}
function zr(e) {
	return {
		status: Pr(e),
		control: Fr(e),
		tiles: Ir(e)
	};
}
// src/range-picker.ts
var Br = "vtherm-smart-boiler-range";
function Vr(e, t) {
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
function Hr(e, t, n) {
	if (e.kind === "preset") return n(`range.heading.${e.preset}`);
	let r = Vr(e.from, t);
	return e.from === e.to ? r : n("range.heading.days", {
		from: r,
		to: Vr(e.to, t)
	});
}
function Ur(e) {
	return new CustomEvent("range-changed", {
		detail: e,
		bubbles: !0,
		composed: !0
	});
}
var Wr = class extends A {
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
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	pick(e) {
		this.open = !1, R(e, this.range) || this.dispatchEvent(Ur(e));
	}
	toggleOwn() {
		if (this.open = !this.open, !this.open) return;
		let e = P(this.hass), t = Date.now(), n = ot(L(this.range, t, e, this.keep), e), r = nt(t, e, this.keep).at(-1);
		this.from = n[0]?.date ?? r.date, this.to = n.at(-1)?.date ?? r.date;
	}
	showOwn() {
		let e = P(this.hass);
		this.pick(it(this.from, this.to, Date.now(), e, this.keep));
	}
	daysNow() {
		let e = P(this.hass), t = Date.now(), n = `${JSON.stringify(this.range)}|${e}|${this.keep}|${Math.floor(t / 6e4)}`;
		return this.known.key !== n && (this.known = {
			key: n,
			live: L(this.range, t, e, this.keep).live,
			days: nt(t, e, this.keep)
		}), this.known;
	}
	render() {
		let { live: e, days: t } = this.daysNow(), n = this.language, r = (e) => [...t].reverse().map((t) => D`<option value=${t.date} ?selected=${t.date === e}>${Vr(t.date, n)}</option>`);
		return D`
      <div class="bar" role="group" aria-label=${this.t("range.label")}>
        ${this.presets.map((e) => {
			let t = this.range.kind === "preset" && this.range.preset === e;
			return D`<button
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
          ${this.range.kind === "days" ? Hr(this.range, n, (e, t) => this.t(e, t)) : this.t("range.own")}
        </button>
        ${e ? D`<span class="note"><i class="dot" aria-hidden="true"></i>${this.t("range.live")}</span>` : k}
      </div>
      ${this.open ? D`<form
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
          </form>` : k}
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
customElements.get("vtherm-smart-boiler-range") || customElements.define(Br, Wr);
// src/burner-view.ts
var Gr = "vtherm-smart-boiler-burner", Kr = 86400, qr = 3e5, Jr = [
	["starts_per_hour", 1],
	["median_burn", 0],
	["short_burn_share", 0],
	["burner_hours", 1],
	["condensing_share", 0]
], Yr = /* @__PURE__ */ new Set(["starts_per_hour", "burner_hours"]), Xr = class extends A {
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
		}, this.retry = new V(this, () => this.hass?.connection), this.range = I, this.answer = null, this.days = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => {
			L(this.range, Date.now(), P(this.hass)).live && this.fetchBurns();
		}, qr);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	updated() {
		this.hass && !(this.fetchedFor && R(this.fetchedFor, this.range)) && (this.fetchedFor = this.range, this.fetchBurns());
	}
	async fetchBurns() {
		let e = this.hass;
		if (!e) return;
		let t = this.range, n = P(e), r = Date.now(), i = L(t, r, n), a = ++this.asking;
		try {
			if (ct(t, i, n)) {
				let t = ot(i, n), o = qe(r, n), s = t[t.length - 1], [c, l, u] = await Promise.all([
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
						if (ut(e)) throw e;
						return null;
					})
				]);
				if (a !== this.asking) return;
				this.days = br(t, pt(c, "days"), l, o, n), this.answer = u;
			} else {
				let n = at(t, i), o = n === null ? {
					at: r / 1e3,
					start: i.start / 1e3,
					end: i.end / 1e3,
					burns: []
				} : await e.callWS({
					type: "vtherm_smart_boiler/burns",
					...n
				});
				if (a !== this.asking) return;
				pt(o, "burns"), this.answer = o, this.days = null;
			}
			this.shownFor = t, this.error = "", this.retry.done("burns");
		} catch (e) {
			if (a !== this.asking || this.retry.dropped(e, "burns", () => this.fetchBurns())) return;
			this.shownFor = t, this.error = this.t("burner.error", { message: B(e, this.hass?.language) });
		}
	}
	pickDay(e) {
		this.dispatchEvent(Ur(st(e)));
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	tileValues(e) {
		let t = this.hass, n = this.installation, r = !R(this.range, I);
		return Jr.flatMap(([i]) => {
			let a = t.states[n.entities[i] ?? ""];
			if (!r) {
				if (!a) return [];
				let e = i === "short_burn_share" ? dr(a) : null;
				return [{
					key: i,
					value: G(a.state),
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
		let t = this.installation, n = this.language, r = q(wr(t), n, 0), i = K(t.short_burn_min, n, 0), a = !R(this.range, I), o = new Map(Jr), s = e?.at == null ? null : _r(e, 0);
		return this.tileValues(e).map(({ key: e, value: t, unit: c, under: l }) => {
			let u = gr(e, s), d = t == null || u ? "—" : `${K(t, n, o.get(e) ?? 0)}${typeof c == "string" && c !== "/h" ? ` ${c}` : ""}`, f = a && Yr.has(e) ? this.t("burner.heating_shown") : this.t(`burner.${e}_detail`, {
				value: i,
				return: r
			});
			return D`<div class="card tile" data-key=${e}>
        <div class="tile-label">${this.t(`burner.${e}`)}</div>
        <div class="tile-value">${d}</div>
        <div class="muted small">${f}</div>
        ${u ? D`<div class="muted small few">
              ${this.t("burner.too_few_burns", {
				count: String(s?.complete ?? 0),
				least: "5"
			})}
            </div>` : l == null ? k : D`<div class="muted small">${this.t("burner.under_3_min", { value: K(l, n, 0) })}</div>`}
      </div>`;
		});
	}
	counted(e, t, n = 0) {
		if (e?.at == null) return k;
		let r = _r(e, t?.length ?? 0), i = {
			starts: String(r.starts),
			complete: String(r.complete),
			shown: String(r.shown),
			before: String(t ? vr(t, n) : 0)
		};
		return D`<p class="muted small counted">
      ${this.t(t == null ? "burner.counted_days" : "burner.counted", i)}
    </p>`;
	}
	burnText(e, t) {
		return this.t("burner.burn", {
			from: J(e.start * 1e3, t, N(this.hass)),
			to: J(e.end * 1e3, t, N(this.hass)),
			minutes: String(yr(e)),
			kind: this.t(`burner.${e.kind === "ch" ? "heat" : e.kind}`)
		});
	}
	render() {
		if (!this.hass || !this.installation) return k;
		let e = Hr(this.range, this.language, (e, t) => this.t(e, t)), t = this.shownFor !== null && R(this.shownFor, this.range), n = this.severalDays();
		return D`
      <vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>
      ${n ? this.daysPart(e, t) : this.burnsPart(e, t)}
    `;
	}
	severalDays() {
		let e = P(this.hass), t = Date.now(), n = `${JSON.stringify(this.range)}|${e}|${Math.floor(t / 6e4)}`;
		return this.known.key !== n && (this.known = {
			key: n,
			several: ct(this.range, L(this.range, t, e), e)
		}), this.known.several;
	}
	state(e) {
		return D`${this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k}
    ${this.error && e ? D`<p class="error" role="alert">${this.error}</p>` : e ? k : D`<p class="muted">${this.t("burner.loading")}</p>`}`;
	}
	burnsPart(e, t) {
		let n = this.installation, r = this.language, i = t && !this.error ? this.answer : null, a = i?.start != null && i.end != null, o = a ? i.end : Date.now() / 1e3, s = a ? i.start : o - Kr, c = Math.max(1, o - s), l = i ? ur(i.burns, o, o - s) : [], u = mr(l, n.short_burn_min), d = Math.max(4, ...u.map((e) => e.count)), f = u.filter((e) => e.short).reduce((e, t) => e + t.count, 0), p = pr(l, ...a ? [s, o] : [(i?.at ?? o) - Kr, i?.at ?? o]), m = [...p.window ? [this.t("burner.cut_by_window", { count: String(p.window) })] : [], ...p.gap ? [this.t("burner.cut_by_gap", { count: String(p.gap) })] : []], h = (e) => (Math.min(Math.max(e, s), o) - s) / c * 100, g = (e) => `${h(e).toFixed(3)}%`, _ = (e) => String(l.filter((t) => t.kind === e).length), v = (e, t) => t === Infinity ? `${K(e, r, 0)}+` : `${K(e, r, 0)}–${K(t, r, 0)}`, y = Nn(s * 1e3, o * 1e3, this.offsetWidth < 560, r, N(this.hass)), b = this.tiles(i);
		return D`
      ${b.length ? D`<section class="tiles">${b}</section>${this.counted(i, l, s)}` : k}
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
        ${i ? i.at == null ? D`<p class="muted">${this.t("burner.no_analysis")}</p>` : D`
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
                  ${y.map((e) => D`<span class="hour" style="left: ${g(e.t / 1e3)}"></span>`)}
                  ${l.map((e) => D`<span
                      class="burn ${e.kind}"
                      style=${In(e.start, e.end, s, o)}
                      @mouseenter=${() => this.hovered = this.burnText(e, r)}
                      @mouseleave=${() => this.hovered = ""}
                    ></span>`)}
                </div>
                <div class="xaxis" aria-hidden="true">
                  ${y.map((e) => D`<span style=${Pn(h(e.t / 1e3))}>${e.label}</span>`)}
                </div>
                <p class="muted small hover" aria-live="polite">
                  ${this.hovered || (l.length ? i.metrics ? this.t("burner.worked_out", { time: J(i.at * 1e3, r, N(this.hass)) }) : this.t("burner.as_of", { time: J(i.at * 1e3, r, N(this.hass)) }) : this.t("burner.none"))}
                </p>
              ` : k}
      </section>
      ${i?.at == null ? k : D`<section class="card">
            <div class="head">
              <h3>${this.t("burner.lengths")}</h3>
              ${f ? D`<span class="chip warn">${this.t("burner.short", {
			count: String(f),
			value: K(n.short_burn_min, r, 0)
		})}</span>` : k}
            </div>
            <p class="muted small">${this.t("burner.lengths_hint")}</p>
            ${m.length ? D`<p class="muted small" data-cut>${this.t("burner.cut_left_out", { parts: m.join("; ") })}</p>` : k}
            <div class="bars" role="img" aria-label=${u.map((e) => this.t("burner.count", {
			label: v(e.from, e.to),
			count: String(e.count)
		})).join("; ")}>
              ${u.map((e) => D`<div class="bar-cell">
                  <span class="bar-count">${e.count || ""}</span>
                  <span class="bar ${e.short ? "short" : ""}" style="height: ${(e.count / d * 100).toFixed(1)}%"></span>
                </div>`)}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${u.map((e) => D`<span>${v(e.from, e.to)}</span>`)}
            </div>
            <div class="muted small center">${this.t("burner.minutes")}</div>
          </section>`}
    `;
	}
	daysPart(e, t) {
		let n = t && !this.error ? this.days : null, r = t && !this.error ? this.answer : null, i = this.tiles(r);
		return D`${i.length ? D`<section class="tiles">${i}</section>${this.counted(r, null)}` : k}<section class="card">
      <div class="head">
        <div>
          <h3>${this.t("burner.by_day")}</h3>
          <div class="muted small">${e}</div>
        </div>
      </div>
      <p class="muted small">${this.t("burner.by_day_hint")}</p>
      ${this.state(t)} ${n ? this.dayCharts(n) : k}
    </section>`;
	}
	dayCharts(e) {
		let t = this.language, n = P(this.hass), r = K(this.installation.short_burn_min, t, 0), i = (e) => e == null ? "—" : K(e, t, 0), a = [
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
		return D`
      ${a.map(([t, n, r]) => {
			let a = Math.max(1, ...e.map((e) => r(e) ?? 0));
			return D`<div class="day-chart ${t}">
          <div class="day-title">${n}</div>
          <div class="day-bars" aria-hidden="true">
            ${e.map((e) => {
				let t = r(e);
				return D`<div class="day-cell ${e.today ? "today" : ""}" @click=${() => this.pickDay(e.date)}>
                <span class="bar-count">${i(t)}</span>
                <span class="day-bar" style="height: calc((100% - 18px) * ${t == null ? 0 : (t / a).toFixed(3)})"></span>
              </div>`;
			})}
          </div>
        </div>`;
		})}
      <div class="day-picks">
        ${e.map((e) => {
			let n = Vr(e.date, t), r = e.starts == null ? this.t("burner.day_none", { day: n }) : this.t("burner.day_button", {
				day: n,
				starts: i(e.starts),
				short: i(e.short),
				mean: i(e.meanMin)
			});
			return D`<button class="day ${e.today ? "today" : ""}" aria-label=${r} title=${r} @click=${() => this.pickDay(e.date)}>
            <span>${o(e.start, { weekday: "short" })}</span><span class="num">${o(e.start, { day: "numeric" })}</span>
          </button>`;
		})}
      </div>
      ${e.some((e) => e.starts == null && !e.today) ? D`<p class="muted small">${this.t("burner.day_missing")}</p>` : k}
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
      min-width: 2px;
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
customElements.get("vtherm-smart-boiler-burner") || customElements.define(Gr, Xr);
// src/alarms.ts
var Zr = (e) => typeof e == "number" && Number.isInteger(e) && e >= 0;
function Qr(e) {
	if (typeof e != "object" || !e || Array.isArray(e)) return null;
	let { window: t, samples: n, needed: r, hours: i } = e;
	if (t !== "recent" && t !== "baseline" || !Zr(n) || !Zr(r) || r <= n) return null;
	let a = typeof i == "number" && Number.isFinite(i) && i > 0 ? i : null;
	return i != null && a == null ? null : {
		window: t,
		samples: n,
		needed: r,
		hours: a
	};
}
function $r(e) {
	let t = pt(e, "alarms"), n = pt(e, "unknown"), r = pt(e, "checks");
	if (!t.every((e) => typeof e?.key == "string" && (e.level === "alarm" || e.level === "warning"))) throw new dt("alarms");
	if (!r.every((e) => typeof e?.key == "string" && typeof e.state == "string" && Array.isArray(e.codes))) throw new dt("checks");
	let i = e.shortfalls, a = {};
	if (typeof i == "object" && i && !Array.isArray(i)) for (let [e, t] of Object.entries(i)) {
		let r = n.includes(e) ? Qr(t) : null;
		r && (a[e] = r);
	}
	return {
		alarms: t,
		unknown: n,
		shortfalls: a,
		checks: r
	};
}
function ei(e, t, n) {
	let r = t === "alarm_pressure_falling" ? "readings" : t === "alarm_hysteresis_drift" ? "pauses" : "samples", i = {
		samples: String(n.samples),
		needed: String(n.needed)
	};
	return n.window === "baseline" ? e(`checks.shortfall_baseline_${r}`, i) : e(`checks.shortfall_recent_${r}`, {
		...i,
		hours: String(Math.round(n.hours ?? 24))
	});
}
function ti(e) {
	let t = e.alarms.filter((e) => e.level === "alarm").length;
	return {
		alarms: t,
		warnings: e.alarms.length - t
	};
}
function ni(e) {
	let { alarms: t, warnings: n } = ti(e);
	return t ? "alarm" : n ? "warning" : e.checks.some((e) => e.state === "problem") ? "attention" : e.unknown.length || e.checks.some((e) => e.state === "unknown") ? "unknown" : "well";
}
// src/status.ts
var Z = "vtherm_smart_boiler";
function Q(e, t, n, r, i) {
	return e?.(`component.vtherm_smart_boiler.entity.${t}.${n}.${r}`) || i;
}
var ri = (e) => typeof e == "number" && Number.isFinite(e) && e >= 0;
function ii(e) {
	if (typeof e != "object" || !e) return null;
	let t = e, n = [
		"call",
		"restart",
		"hot_water",
		"unknown",
		"short_calls"
	];
	return n.every((e) => ri(t[e])) ? {
		...Object.fromEntries(n.map((e) => [e, t[e]])),
		interface_restart: ri(t.interface_restart) ? t.interface_restart : 0
	} : null;
}
var ai = [
	"problem",
	"info",
	"missing",
	"data",
	"fine"
], oi = [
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
], si = {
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
	load_below_min_cause_unknown: "share",
	load_sometimes_below_min_power: "share",
	load_rarely_below_min_power: "share"
};
function ci(e) {
	let t = e?.attributes.reasons;
	if (!Array.isArray(t)) return [];
	let n = t.flatMap((e) => {
		if (typeof e != "object" || !e) return [];
		let t = e;
		if (typeof t.code != "string" || !ai.includes(t.kind)) return [];
		let n = ii(t.triggers);
		return [{
			code: t.code,
			kind: t.kind,
			value: typeof t.value == "number" ? t.value : null,
			limit: typeof t.limit == "number" ? t.limit : null,
			...typeof t.detail == "string" ? { detail: t.detail } : {},
			...Object.fromEntries(oi.flatMap((e) => typeof t[e] == "number" ? [[e, t[e]]] : [])),
			...n ? { triggers: n } : {},
			...typeof t.cause == "string" ? { cause: t.cause } : {}
		}];
	});
	return ai.flatMap((e) => n.filter((t) => t.kind === e));
}
var li = [
	"days_without_bands",
	"season_not_seen",
	"too_few_days"
], ui = ["plain", "season"];
function di(e, t) {
	return typeof e == "string" && t.includes(e) ? e : null;
}
function fi(e) {
	let t = e?.attributes;
	if (!t) return null;
	let n = t.days_read_back, r = {
		provisional: t.provisional === !0,
		heatingDays: $(t.heating_days),
		unseen: $(t.season_unseen),
		reference: typeof t.season_reference == "string" ? t.season_reference : null,
		underControl: $(t.days_under_control),
		splitGuessed: t.burn_split_guessed === !0,
		provisionalCause: di(t.provisional_cause, li),
		startsMethod: di(t.starts_method, ui),
		daysReadBack: ri(n) ? Math.round(n) : null
	}, i = r.heatingDays != null || r.unseen != null || r.underControl != null;
	return r.provisional || r.splitGuessed || i ? r : null;
}
function pi(e) {
	let t = e?.attributes.days_read_back;
	return ri(t) && Math.round(t) > 0 ? Math.round(t) : null;
}
function mi(e, t) {
	return e.window_days == null ? t.find((e) => e.window_days != null)?.window_days ?? null : e.window_days;
}
var hi = /* @__PURE__ */ new Set([
	"frequent_starts",
	"some_starts",
	"few_starts",
	"start_loss_high",
	"start_loss_low",
	"low_condensing",
	"some_condensing",
	"good_condensing"
]), gi = /* @__PURE__ */ new Set([
	"frequent_starts",
	"some_starts",
	"few_starts"
]), _i = {
	window: null,
	method: null,
	day: null
};
function vi(e) {
	let t = e?.attributes.sizing;
	if (typeof t != "object" || !t) return null;
	let n = t, r = {
		minPower: $(n.min_power_kw),
		maxPower: $(n.max_power_kw),
		designLoad: $(n.design_load_kw),
		designOutdoor: $(n.design_outdoor),
		minToDesign: $(n.min_to_design),
		largeFrom: $(n.large_from),
		tooLarge: typeof n.too_large == "boolean" ? n.too_large : null
	};
	return r.minPower == null && r.maxPower == null && r.designLoad == null ? null : r;
}
var yi = "—";
function bi(e, t, n, r = _i) {
	let i = si[e.code], a = (e) => e == null ? yi : `${n.number(e * 100, 0)} %`, o = (e) => e == null ? yi : i === "share" ? a(e) : i === "loss" ? `${n.number(e * 100, 1)} %` : i === "per_hour" || i === "days" ? n.number(e, 1) : n.number(e, 0), s = hi.has(e.code) && r.window != null, c = {
		value: o(e.value),
		limit: o(e.limit),
		upper: o(e.upper),
		line: e.condensing_return == null ? yi : n.temperature(e.condensing_return),
		crossover: e.crossover == null ? yi : n.temperature(e.crossover),
		power: e.min_power_kw == null ? yi : `${n.number(e.min_power_kw, 1)} kW`,
		burn: e.mean_burn_min == null ? yi : `${n.number(e.mean_burn_min, 0)} min`,
		season: e.season_days == null ? yi : n.number(e.season_days, 0),
		window: e.window_days == null ? yi : n.number(e.window_days, 0),
		ratio: a(e.min_to_design),
		outdoor: t?.designOutdoor == null ? yi : n.temperature(t.designOutdoor),
		large: a(t?.largeFrom),
		span: s ? n.t("checks.span_window", { days: n.number(r.window, 0) }) : ""
	}, l = n.t(`checks.why_${e.code}`, c);
	return e.code.startsWith("load_") && e.code !== "load_unknown" ? `${n.t("checks.why_load_rounds", c)} ${l}` : gi.has(e.code) && r.method ? `${l} ${n.t(`checks.method_${r.method}`)}` : l;
}
function xi(e, t, n = _i) {
	let r = (e) => `${t.number(e * 100, 0)} %`, i = (e) => e == null ? null : t.number(e, 0), a = [];
	if (gi.has(e.code) && n.day != null && a.push(t.t("checks.last_24h", { value: t.number(n.day, 1) })), e.short_share != null && a.push(t.t("checks.under_10_min", { value: r(e.short_share) })), e.very_short_share != null && a.push(t.t("checks.under_3_min", { value: r(e.very_short_share) })), e.mean_return != null) {
		let n = t.temperature(e.mean_return), r = i(e.mean_return_days);
		a.push(r == null ? t.t("checks.mean_return", { value: n }) : t.t("checks.mean_return_days", {
			value: n,
			days: r
		}));
	}
	let o = e.triggers;
	if (o && o.call + o.restart + o.hot_water + o.interface_restart + o.unknown > 0) {
		let n = (e) => t.number(e, 0), r = {
			call: n(o.call),
			restart: n(o.restart),
			hot_water: n(o.hot_water),
			interface: n(o.interface_restart),
			unknown: n(o.unknown)
		}, s = t.t(o.interface_restart > 0 ? "checks.by_trigger_interface" : "checks.by_trigger", r), c = i(e.triggers_days);
		a.push(c == null ? s : t.t("checks.by_trigger_days", {
			days: c,
			split: s
		}));
	}
	return a;
}
function Si(e, t) {
	return e.cause ? t.t("checks.cause", {
		cause: t.t(`why.finding_${e.cause}`),
		advice: t.t(`why.advice_${e.cause}`)
	}) : "";
}
var Ci = [
	"rest",
	"cycling_rooms_short",
	"cycling_at_setpoint",
	"short_gap",
	"hot_water",
	"restart",
	"unknown"
];
function wi(e) {
	if (typeof e != "object" || !e) return [];
	let t = e;
	if (!ri(t.burn_h) || !Ci.every((e) => ri(t[e]))) return [];
	let n = (e) => t[e];
	return [{
		low: $(t.low),
		high: $(t.high),
		burnHours: t.burn_h,
		rest: n("rest"),
		cyclingRoomsShort: n("cycling_rooms_short"),
		cyclingAtSetpoint: n("cycling_at_setpoint"),
		shortGap: n("short_gap"),
		hotWater: n("hot_water"),
		restart: n("restart"),
		interfaceRestart: ri(t.interface_restart) ? t.interface_restart : 0,
		unknown: n("unknown"),
		crossover: t.crossover === !0
	}];
}
function Ti(e) {
	let t = e?.attributes.breaks;
	if (typeof t != "object" || !t) return null;
	let n = t, r = Array.isArray(n.bands) ? n.bands.flatMap(wi) : [], i = (e) => e.burnHours + e.rest + e.cyclingRoomsShort + e.cyclingAtSetpoint + e.shortGap + e.hotWater + e.restart + e.interfaceRestart + e.unknown;
	if (!r.some((e) => i(e) > 0)) return null;
	let a = $(n.span_h);
	return {
		days: a == null || !(a >= 0) ? null : a / 24,
		crossover: $(n.crossover),
		rows: r,
		restart: r.reduce((e, t) => e + t.restart, 0),
		interfaceRestart: r.reduce((e, t) => e + t.interfaceRestart, 0),
		unknown: r.reduce((e, t) => e + t.unknown, 0)
	};
}
function Ei(e, t) {
	let n = (e) => t.number(e, 0);
	return [
		e.unknown ? t.t("checks.breaks_not_told", { count: n(e.unknown) }) : "",
		e.restart ? t.t("checks.breaks_restart", { count: n(e.restart) }) : "",
		e.interfaceRestart ? t.t("checks.breaks_interface_restart", { count: n(e.interfaceRestart) }) : ""
	].filter(Boolean).join(" · ");
}
function Di(e, t) {
	return e.low == null || e.high == null ? t.t("checks.breaks_no_outdoor") : t.t("checks.breaks_range", {
		low: t.temperature(e.low),
		high: t.temperature(e.high)
	});
}
var Oi = [
	"connection",
	"long_burn",
	"outdoor_sensor_problem"
], ki = [
	"alarm",
	"warning",
	"unknown",
	"not_applicable",
	"clear"
], Ai = /* @__PURE__ */ new Set(["burns_follow_call", "circuit_not_measured"]);
function ji(e, t) {
	let n = t.state;
	if (n === "unavailable" || n === "unknown") return "unknown";
	if (e === "connection") return n === "off" ? "alarm" : "clear";
	let r = t.attributes.reason;
	return n === "off" && typeof r == "string" && Ai.has(r) ? "not_applicable" : n === "on" ? t.attributes.level === "warning" || e === "long_burn" || e === "outdoor_sensor_problem" ? "warning" : "alarm" : "clear";
}
function Mi(e, t, n = {}) {
	let r = Object.keys(e).filter((e) => e.startsWith("alarm_") || Oi.includes(e)), i = t[e.features ?? ""]?.attributes ?? {}, a = (e, t) => t.state === "unavailable" && n[e] != null && i[n[e]] === "inactive";
	return r.flatMap((n) => {
		let r = t[e[n]];
		if (!r || a(n, r)) return [];
		let i = r.attributes, o = typeof i.reason == "string" ? i.reason : n === "outdoor_sensor_problem" && typeof i.status == "string" ? i.status : null;
		return [{
			key: n,
			entityId: r.entity_id,
			severity: ji(n, r),
			reason: o,
			limit: typeof i.limit == "number" ? i.limit : null,
			cause: typeof i.cause == "string" ? i.cause : null,
			shortfall: i.samples_window == null ? null : Qr({
				window: i.samples_window,
				samples: i.samples,
				needed: i.samples_needed,
				hours: i.samples_hours
			})
		}];
	}).sort((e, t) => ki.indexOf(e.severity) - ki.indexOf(t.severity) || e.key.localeCompare(t.key));
}
var Ni = [
	"unavailable",
	"stale",
	"ok",
	"not_mapped"
];
function Pi(e) {
	let t = e?.attributes.signals;
	if (typeof t != "object" || !t || Array.isArray(t)) return [];
	let n = Object.entries(t).flatMap(([e, t]) => Ni.includes(t) ? [{
		signal: e,
		status: t
	}] : []);
	return Ni.flatMap((e) => n.filter((t) => t.status === e));
}
var $ = (e) => typeof e == "number" ? e : null;
function Fi(e) {
	if (!e) return null;
	let t = e.attributes, n = t.measured_range;
	return {
		value: G(e.state),
		unit: typeof t.unit_of_measurement == "string" ? t.unit_of_measurement : "",
		source: typeof t.source == "string" ? t.source : null,
		confidence: $(t.confidence),
		entered: $(t.entered),
		measured: $(t.measured),
		measuredConfidence: $(t.measured_confidence),
		measuredRange: Array.isArray(n) && n.length === 2 && n.every((e) => typeof e == "number") ? [n[0], n[1]] : null,
		mismatch: t.mismatch === !0
	};
}
var Ii = [
	"no_data",
	"inactive",
	"good_enough",
	"not_applicable"
];
function Li(e) {
	let t = e?.attributes.state;
	return typeof t == "string" && Ii.includes(t) ? `checks.lowest_water_why.${t}` : null;
}
// src/curve.ts
function Ri(e) {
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
function zi(e) {
	let { lowest: t, highest: n } = Ri(e), r = t ?? e.room;
	return {
		outdoorFrom: Math.min(-20, Math.floor(e.design_outdoor / 5) * 5 - 5),
		outdoorTo: 20,
		waterFrom: Math.max(0, Math.floor(r / 5) * 5 - 5),
		waterTo: Math.ceil(Math.max(n, e.design_flow) / 5) * 5 + 5
	};
}
function Bi(e, t, n) {
	return {
		x: (t - e.outdoorFrom) / (e.outdoorTo - e.outdoorFrom),
		y: (e.waterTo - n) / (e.waterTo - e.waterFrom)
	};
}
function Vi(e, t, n, r) {
	return t.map(([t, i], a) => {
		let { x: o, y: s } = Bi(e, t, i);
		return `${a ? "L" : "M"}${(o * n).toFixed(1)} ${(s * r).toFixed(1)}`;
	}).join("");
}
function Hi(e, t, n) {
	let r = [];
	for (let i = Math.ceil(e / n) * n; i <= t + 1e-9; i += n) r.push(Math.round(i * 10) / 10);
	return r;
}
function Ui(e, t, n) {
	return H() === "°C" ? Hi(e, t, n).map((e) => ({
		at: e,
		label: e + 0
	})) : Hi(jt(e), jt(t), n * 2).map((e) => ({
		at: Mt(e),
		label: e + 0
	}));
}
function Wi(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function Gi(e) {
	let t = e?.attributes ?? {}, n = Wi(t.curve_outdoor) == null ? null : W(t.curve_outdoor), r = Wi(t.target) == null ? null : W(t.target);
	return n == null || r == null ? null : {
		outdoor: n,
		water: r
	};
}
function Ki(e) {
	let t = e?.attributes.curve_outdoor_now;
	return Wi(t) == null ? null : W(t);
}
function qi(e, t) {
	return U(e) ?? W(t?.attributes.read_back);
}
function Ji(e, t, n) {
	let r = e == null || !t ? null : xa(t, e);
	return r == null && n == null ? null : {
		outdoor: e,
		water: r,
		boiler: n
	};
}
function Yi(e) {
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
function Xi(e) {
	return [...new Set(Object.values(e).filter((e) => !!e))];
}
function Zi(e, t) {
	let n = bn(e, t);
	return n ? Ft(G(n.state), n.attributes.unit_of_measurement) : null;
}
function Qi(e, t, n) {
	let r = t.outdoor ? Zi(e[t.outdoor], n) : null;
	if (r != null) return r;
	let i = t.weather ? bn(e[t.weather], n) : void 0;
	return i ? W(i.attributes.temperature, i.attributes.temperature_unit) : null;
}
function $i(e, t) {
	let n = [], r = -Infinity;
	for (let i of [...new Set(e)].sort((e, t) => e - t)) {
		let e = Math.floor(i / 36e5);
		if (e === r) continue;
		let a = t(i);
		a && (r = e, n.push(a));
	}
	return n;
}
function ea(e, t) {
	let n = t.control ? e[t.control] ?? [] : [];
	return $i(n.filter((e) => e.state === "heating").map((e) => e.t), (r) => {
		let i = bn(n, r)?.attributes ?? {}, a = Wi(i.curve_outdoor) == null ? null : W(i.curve_outdoor), o = (t.setpoint ? Zi(e[t.setpoint], r) : null) ?? (t.boilerSetpoint ? Zi(e[t.boilerSetpoint], r) : null) ?? (Wi(i.target) == null ? null : W(i.target));
		return a == null || o == null ? null : [a, o];
	});
}
var ta = /* @__PURE__ */ new Set([
	"disabled",
	"not_allowed",
	"handed_back"
]);
function na(e, t) {
	let { boilerSetpoint: n, heating: r, flame: i, hotWater: a, control: o } = t;
	if (!n || !(r || i)) return [];
	let s = (t, n) => t ? bn(e[t], n)?.state === "on" : !1, c = (e) => r ? s(r, e) : s(i, e) && !s(a, e), l = (t) => {
		let n = o ? bn(e[o], t)?.state : void 0;
		return n != null && ta.has(n);
	};
	return $i(Xi(t).flatMap((t) => (e[t] ?? []).map((e) => e.t)), (r) => {
		if (!c(r) || !l(r)) return null;
		let i = Zi(e[n], r), a = Qi(e, t, r);
		return i == null || a == null ? null : [a, i];
	});
}
var ra = {
	min: .2,
	max: 4,
	step: .05
}, ia = {
	min: -15,
	max: 15,
	step: .5
}, aa = [
	"slope",
	"shift",
	"ramp_k_per_min",
	"decision_interval_min"
], oa = ["slope", "shift"], sa = (e, t, n) => Math.min(n, Math.max(t, e));
function ca(e) {
	let t = e.page;
	return t ? aa.filter((e) => e in t) : [...oa];
}
function la(e, t) {
	let n = e.page?.[t];
	if (n) return n;
	if (t === "slope") return {
		...ra,
		unit: null
	};
	let r = H() === "°F";
	return {
		min: Nt(ia.min),
		max: Nt(ia.max),
		step: r ? 1 : ia.step,
		unit: H()
	};
}
function ua(e) {
	return e.unit?.startsWith("°F") ? 9 / 5 : 1;
}
function da(e, t) {
	return e * ua(t);
}
function fa(e, t) {
	return e / ua(t);
}
function pa(e, t) {
	let n = {};
	for (let [r, i] of Object.entries(_a(e, t))) {
		let t = la(e, r);
		n[r] = ma(da(i, t), t);
	}
	return n;
}
function ma(e, t) {
	let n = Math.max(0, -Math.floor(Math.log10(t.step)) + 1), r = Math.round((e - t.min) / t.step) * t.step + t.min;
	return sa(Number(r.toFixed(n)), t.min, t.max);
}
function ha(e, t) {
	let n = e[t];
	return typeof n == "number" && Number.isFinite(n) ? n : null;
}
function ga(e) {
	let t = {
		slope: e.slope,
		shift: e.shift
	};
	for (let n of ca(e)) {
		let r = ha(e, n);
		r != null && (t[n] = r);
	}
	return t;
}
function _a(e, t) {
	let n = {};
	for (let r of ca(e)) {
		let i = t[r];
		i != null && i !== ha(e, r) && (n[r] = i);
	}
	return n;
}
function va(e) {
	return sa(Number((Math.round(e / ra.step) * ra.step).toFixed(2)), ra.min, ra.max);
}
function ya(e, t) {
	return e.room + t.slope * (e.room - e.design_outdoor) + t.shift;
}
function ba(e, t, n, r) {
	return { slope: va((e.waterTo - sa(t, 0, 1) * (e.waterTo - e.waterFrom) - r.shift - n.room) / (n.room - n.design_outdoor)) };
}
function xa(e, t) {
	for (let n = 1; n < e.length; n++) {
		let [r, i] = e[n - 1], [a, o] = e[n];
		if (t >= r && t <= a) return a === r ? i : i + (o - i) * (t - r) / (a - r);
	}
	return null;
}
function Sa(e, t) {
	let n = Zt(t);
	return e.circuits.filter(Jt).map((e, t) => ({
		id: e.id,
		name: e.name,
		control: e.control,
		colour: $t(t),
		settings: Yt(e),
		target: Qt(n, e.id)?.target ?? null
	}));
}
function Ca(e) {
	let { mode: t, slope: n, shift: r, maximum: i } = e;
	return t !== "curve" || n == null || r == null || i == null || i <= 10 ? null : {
		slope: n,
		shift: r,
		hard_min: 10,
		hard_max: i
	};
}
function wa(e, t) {
	if (t.mode !== "fixed" || t.fixed == null) return null;
	let n = t.maximum == null ? t.fixed : Math.min(t.fixed, t.maximum);
	return [[e.outdoorFrom, n], [e.outdoorTo, n]];
}
function Ta(e, t, n) {
	if (e == null) return null;
	let r = t ?? (n ? xa(n, e) : null);
	return r == null ? null : {
		outdoor: e,
		water: r
	};
}
function Ea(e, t) {
	let n = Math.min(...t.filter((e) => Number.isFinite(e)));
	return !Number.isFinite(n) || n - 2 >= e.waterFrom ? e : {
		...e,
		waterFrom: Math.max(0, Math.floor(n / 5) * 5 - 5)
	};
}
function Da(e) {
	return typeof e == "number" && Number.isFinite(e) && Math.abs(e) <= 40;
}
function Oa(e, t) {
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
var ka = ["slope", "shift"], Aa = {
	slope: "mixing_slope",
	shift: "mixing_shift"
};
function ja(e, t) {
	return `${Aa[t]}.${e}`;
}
function Ma(e, t) {
	let n = e.page;
	return n ? t.filter((e) => e.settings.mode === "curve" && e.settings.slope != null && e.settings.shift != null && ka.every((t) => ja(e.id, t) in n)) : [];
}
function Na(e, t, n) {
	return e.page?.[ja(t, n)] ?? la({
		...e,
		page: void 0
	}, n);
}
function Pa(e) {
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
function Fa(e, t) {
	let n = {};
	if (!t) return n;
	for (let r of ka) t[r] !== e.settings[r] && (n[r] = t[r]);
	return n;
}
function Ia(e, t, n) {
	let r = {};
	for (let i of t) {
		let t = Fa(i, n[i.id]);
		for (let [n, a] of Object.entries(t)) {
			let t = Na(e, i.id, n);
			(r[i.id] ??= {})[Aa[n]] = ma(da(a, t), t);
		}
	}
	return r;
}
// src/schematic.ts
var La = {
	x: 0,
	y: 70,
	width: 1e3,
	height: 500
}, Ra = 440, za = 320, Ba = 540, Va = 180, Ha = 20, Ua = 150, Wa = 470, Ga = 345, Ka = 416, qa = 216, Ja = 396, Ya = 245, Xa = 252, Za = 205, Qa = 255, $a = 230, eo = 185, to = 292, no = 368, ro = 414, io = 32, ao = 180, oo = 11, so = 4, co = 2, lo = 68, uo = 6, fo = 478, po = 448, mo = 8;
function ho(e) {
	switch (e.type) {
		case "single_tank": return "tank";
		case "combi":
		case "combi_tank": return "instant";
		case "single": return "none";
	}
	return e.dhw === "storage" ? "tank" : e.dhw === "combi" ? "instant" : "none";
}
function go(e) {
	switch (e.control) {
		case "passive_fixed": return "fixed_valve";
		case "separate": return "other";
		case "through_boiler": return "boiler_mixed";
		case "mixing_valve": return "plugin_valve";
		default: return "direct";
	}
}
function _o(e, t, n) {
	if (!/^\d+$/.test(e)) return e;
	if (!t) return n("schematic.circuit_number", { number: e });
	let r = go({ control: t });
	return n("settings.circuit_unnamed", {
		number: e,
		kind: r === "fixed_valve" ? n("schematic.fixed_valve", { value: "" }).trim() : n(`schematic.${r}`)
	});
}
function vo(e, t, n = !1) {
	return n ? !1 : e !== "direct" || t.length === 1 && t[0] === "floor";
}
function yo(e) {
	let t = e.zones.some((e) => e.emitter === "underfloor"), n = e.zones.some((e) => e.emitter !== "underfloor");
	return t && n ? ["radiator", "floor"] : t ? ["floor"] : ["radiator"];
}
function bo(e) {
	let t = (t) => e.states[e.installation.signals[t] ?? ""];
	return t("dhw_active")?.state === "on" ? "dhw" : e.states[e.installation.entities.boiler_called ?? ""]?.state === "on" || t("flame")?.state === "on" ? "heat" : "idle";
}
function xo(e, t, n) {
	return `M${e - n} ${t}a${n} ${n} 0 1 0 ${2 * n} 0a${n} ${n} 0 1 0 ${-2 * n} 0`;
}
function So(e, t, n) {
	let r = 8.25;
	switch (n) {
		case "left": return `M${e - 11} ${t - r}L${e} ${t}L${e - 11} ${t + r}Z`;
		case "right": return `M${e + 11} ${t - r}L${e} ${t}L${e + 11} ${t + r}Z`;
		case "top": return `M${e - r} ${t - 11}L${e} ${t}L${e + r} ${t - 11}Z`;
		case "bottom": return `M${e - r} ${t + 11}L${e} ${t}L${e + r} ${t + 11}Z`;
	}
}
function Co() {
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
var wo = {
	top: 296,
	bottom: 384,
	bar: 10,
	on: "radOn",
	off: "radOff"
};
function To(e, t, n, r, i = wo) {
	let a = 2 * n, o = Math.max(3, Math.round((a - i.bar) / (i.bar + 4.6)) + 1), s = (a - i.bar) / (o - 1);
	for (let a = 0; a < o; a++) {
		let o = t - n + a * s;
		e[r ? i.on : i.off] += `M${o.toFixed(1)} ${i.top}h${i.bar}v${i.bottom - i.top}h${-i.bar}Z`, r && (e.flow += `M${(o + i.bar / 2).toFixed(1)} ${i.top + 4}V${i.bottom - 4}`);
	}
}
function Eo(e, t, n, r, i, a) {
	let o = `M${r} 290V300H${t + n}V318H${t - n}V336H${t + n}V354H${t - n}V372H${i}V390`;
	a ? (e.floorOn += o, e.flow += o) : e.floorOff += o;
}
function Do(e, t, n, r) {
	let i = `M${n} ${to}`;
	[
		300,
		317,
		334,
		351
	].forEach((e, r) => {
		i += `V${e}H${r % 2 ? n : t}`;
	}), i += `V${no}`, r ? (e.branchFloorOn += i, e.flow += i) : e.branchFloorOff += i;
}
function Oo(e, t) {
	return e - Math.min(lo, t / 2 - co - 3.5);
}
function ko(e, t, n, r) {
	let [i, a, o] = e === "radiator" ? [
		n + .5,
		41.5,
		.5
	] : [
		n,
		42,
		3
	], s = t === "direct" ? n - r / 2 + so : Oo(n, r) + 3.5 + uo, c = n + r / 2 - so;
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
function Ao(e, t, n) {
	let r = Math.max(t - n / 2 + so, t - ao / 2);
	e !== "direct" && (r = Math.max(r, Oo(t, n) + 3.5 + uo));
	let i = Math.min(t + n / 2 - so, r + ao), a = Math.min(44, Math.max(io, (i - r) / 4)), o = (i - r - a) / 2;
	return {
		radiator: [r, r + o],
		floor: [i - o, i]
	};
}
function jo(e) {
	return e.branches ? Math.min(e.cx + 35, e.branches.floor[1] - 3.5) : e.cx + 35;
}
function Mo(e, t, n, r, i, a) {
	let o = vo(e, t, i) ? n - 25 - 13.75 : n - 25 - 3.5;
	if (e !== "direct") return Oo(n, r) - 3.5;
	if (a) return Math.min(o, a.radiator[0]);
	let { x: s, half: c } = ko(t[0], e, n, r);
	return Math.min(o, t[0] === "radiator" ? s - c - .5 : s - c - 3);
}
function No(e) {
	let t = Math.max(1, e.circuits.length);
	return {
		from: ho(e.boiler) === "tank" ? Ra : za,
		share: Math.min(Va, Ba / t),
		count: t
	};
}
function Po(e) {
	let { from: t, share: n, count: r } = No(e), i = ho(e.boiler) === "instant" ? -60 : 0;
	return {
		x: i,
		y: La.y,
		width: t + n * r + Ha - i,
		height: La.height
	};
}
function Fo(e, t, n, r = /* @__PURE__ */ new Set()) {
	let i = Co(), a = (e, t, n) => {
		i[t] += e, n && (i.flow += e);
	}, o = t === "heat", s = ho(e.boiler), c = s === "tank", l = t === "dhw" && c, { from: u, share: d } = No(e), f = e.circuits.length === 1, p = e.circuits.map((e, t) => {
		let r = go(e), i = yo(e), a = u + d * (t + .5), s = i.length > 1 ? Ao(r, a, d) : void 0;
		return {
			id: e.id,
			name: e.name,
			kind: r,
			pump: vo(r, i, f),
			emitters: i,
			...s ? { branches: s } : {},
			active: o && n.has(e.id),
			cx: a,
			left: Mo(r, i, a, d, f, s),
			setting: e.fixed_temperature,
			need: e.needed
		};
	}), m = p.length ? p[p.length - 1].cx - 25 : 300, h = p.length ? jo(p[p.length - 1]) : 300;
	i.body += "M60 124a14 14 0 0 1 14-14h122a14 14 0 0 1 14 14v222a14 14 0 0 1-14 14h-122a14 14 0 0 1-14-14Z";
	let g = o || l;
	if (a(`M210 ${Ua}H300`, g ? "red" : "gray", g), a(`M300 ${Ua}H${m}`, o ? "red" : "gray", o), a(`M${h} ${Wa}H300`, o ? "blue" : "gray", o), a(`M300 ${Wa}H135V360`, g ? "blue" : "gray", g), i.pumps += xo(Ya, Ua, 13), i[g ? "pumpOn" : "pumpOff"] += `M239 143L253 ${Ua}L239 157Z`, c) {
		i.body += "M255 205a45 10 0 0 1 90 0V410a45 10 0 0 1-90 0Z", a("M300 161V228", l ? "red" : "gray", l);
		let e = "M300 228H272V243H328V258H272V273H328V288H272V303H328V318H272V333H328V348H300V412";
		l ? (i.coilOn += e, i.flow += e) : i.coilOff += e, a(`M300 412V${Wa}`, l ? "blue" : "gray", l), i.tapHot += `M${Ga} ${qa}H404`, i.arrRed += `M402 209L${Ka} ${qa}L402 223Z`, i.tapCold += `M${Ka} ${Ja}H${Ga}`, i.arrBlue += `M408 389L394 ${Ja}L408 403Z`, i[g ? "valveOn" : "valveOff"] += So(300, Ua, "left"), i[o ? "valveOn" : "valveOff"] += So(300, Ua, "right"), i[l ? "valveOn" : "valveOff"] += So(300, Ua, "bottom");
	} else s === "instant" && (a("M60 300H30", "red", t === "dhw"), i.arrRed += "M32 292L18 300L32 308Z", a("M16 330H50", "blue", t === "dhw"), i.arrBlue += "M48 322L62 330L48 338Z");
	for (let e of p) {
		let t = e.cx - 25, n = jo(e), o = Oo(e.cx, d), s = e.active, c = e.kind !== "direct", l = e.branches ? Qa : 290, u = e.branches ? $a : Xa, f = e.branches ? eo : Za;
		if (c) {
			a(`M${t} ${Ua}V${f - 11}`, s ? "red" : "gray", s), a(`M${t} ${f + 11}V${l}`, s ? "mix" : "gray", s);
			let c = r.has(e.id);
			for (let e of [
				"top",
				"bottom",
				"left"
			]) c ? i.valveWarn = (i.valveWarn ?? "") + So(t, f, e) : i[s ? "valveOn" : "valveOff"] += So(t, f, e);
			a(`M${n} 432H${o}V${f}H${t - 11}`, s ? "blue" : "gray", s);
		} else a(`M${t} ${Ua}V${l}`, s ? "red" : "gray", s);
		e.pump && (i.pumps += xo(t, u, 13), i[s ? "pumpOn" : "pumpOff"] += `M${t - 7} ${u - 6}L${t + 7} ${u - 6}L${t} ${u + 8}Z`);
		let p = s ? c ? "mix" : "red" : "gray", m = s ? "blue" : "gray";
		if (e.branches) {
			let [r, o] = e.branches.radiator, [c, l] = e.branches.floor, u = r + 3.5, d = l - 3.5, f = o - 3.5;
			i[p] += xo(t, Qa, 3), a(`M${t} ${Qa}H${u}V${to}H${f}`, p, s), a(`M${t} ${Qa}H${d}V${to}`, p, s);
			let h = o - r;
			To(i, (r + o) / 2, h / 2 - .5, s, {
				top: 298,
				bottom: 362,
				bar: Math.round(Math.min(10, h / 5) * 10) / 10,
				on: "branchRadOn",
				off: "branchRadOff"
			}), Do(i, c + 3, d, s), a(`M${f} ${no}H${u}V${ro}H${n}`, m, s), a(`M${d} ${no}V${ro}H${n}`, m, s), n < d - 6 && (i[m] += xo(n, ro, 3));
		} else if (e.emitters[0] === "radiator") {
			let { x: r, half: o } = ko("radiator", e.kind, e.cx, d);
			a(`M${t} 290H${r + o - 4}`, p, s), To(i, r, o, s), a(`M${r - o + 3} 390H${n}`, m, s);
		} else {
			let { x: r, half: a } = ko("floor", e.kind, e.cx, d);
			Eo(i, r, a, t, n, s);
		}
		a(`M${n} ${e.branches ? ro : 390}V${Wa}`, m, s);
	}
	return {
		paths: i,
		circuits: p,
		hotWater: s
	};
}
function Io(e, t, n) {
	return e.kind === "plugin_valve" ? e.mixing ? [e.mixing.fed, ...e.mixing.parts].join(" · ") : n("schematic.plugin_valve") : e.kind === "fixed_valve" && e.setting != null ? n("schematic.fixed_valve", { value: q(e.setting, t, 0) }) : e.kind === "other" && e.need != null ? n("schematic.other_need", { value: q(e.need, t, 0) }) : n(`schematic.${e.kind}`);
}
function Lo(e) {
	let { installation: t, states: n, language: r, t: i } = e, a = bo(e), o = t.circuits.length === 1 ? [t.circuits[0].id] : [], s = /* @__PURE__ */ new Set([...Or(e), ...o]), c = Zt(n[t.entities.control_state ?? ""]), l = /* @__PURE__ */ new Map(), u = /* @__PURE__ */ new Set();
	for (let e of t.circuits) {
		if (!Jt(e)) continue;
		let t = Qt(c, e.id), n = rn(Yt(e), t, r, i);
		l.set(e.id, {
			...n,
			mixed: t?.mixed ?? null,
			live: t != null
		});
		let a = t != null && (t.state === "safety" || t.safety != null);
		a && !t.notClosing && s.delete(e.id), (a || t?.notClosing) && u.add(e.id);
	}
	let d = Fo(t, a, s, u), { paths: f, hotWater: p } = d, m = d.circuits.map((e) => {
		let a = {
			...e,
			name: xr(e.name, i)
		}, o = l.get(e.id), s = o ? {
			...a,
			mixing: o
		} : a, c = t.circuits.find((t) => t.id === e.id), u = c && on(c) ? [c.supply_sensor && !o?.live ? i("schematic.circuit_supply", { value: q(sn(n, c.supply_sensor), r) }) : null, c.return_sensor ? i("schematic.circuit_return", { value: q(sn(n, c.return_sensor), r) }) : null].filter((e) => e != null) : [];
		return u.length ? {
			...s,
			water: u.join(" · ")
		} : s;
	}), h = Po(t), { from: g, share: _, count: v } = No(t), y = (e) => n[t.signals[e] ?? ""], b = y("flame")?.state === "on", x = [{
		kind: "inside",
		x: 135,
		y: 132,
		text: i("schematic.boiler"),
		minor: !0
	}], ee = i(b ? a === "dhw" ? "schematic.burning_hot_water" : "schematic.burning_heating" : a === "heat" ? "schematic.pause" : "schematic.idle");
	x.push({
		kind: "inside",
		x: 135,
		y: 262,
		text: ee,
		wrap: !0
	});
	let S = G(y("modulation")?.state);
	b && S != null && x.push({
		kind: "inside",
		x: 135,
		y: 298,
		minor: !0,
		text: i("tiles.flame_modulation", { value: K(S, r, 0) })
	});
	let C = y("flow");
	C && x.push({
		kind: "value",
		x: Ya,
		y: 132.25,
		above: !0,
		text: q(U(C), r)
	});
	let te = y("return");
	te && x.push({
		kind: "value",
		x: 220,
		y: 492,
		text: q(U(te), r)
	});
	let ne = y("pressure");
	if (ne) {
		let e = G(ne.state);
		x.push({
			kind: "value",
			x: 88,
			y: 390,
			text: e == null ? "—" : `${K(e, r, 1)} bar`
		});
	}
	let re = U(y("outdoor"));
	if (re != null) {
		let e = h.x + h.width - 75;
		x.push({
			kind: "value",
			x: e,
			y: 108,
			text: q(re, r),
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
	let w = m.length >= 4;
	for (let e of m) {
		let a = e.mixing?.live && !w ? [e.mixing.fed, ...e.mixing.brief].join(" · ") : Io(e, r, i);
		if (x.push({
			kind: "text",
			x: e.cx,
			y: fo,
			text: e.name,
			detail: a,
			room: _ - mo,
			minor: !0,
			...w ? { small: !0 } : {},
			...e.mixing?.live && !w ? { full: [e.mixing.fed, ...e.mixing.parts].join(" · ") } : {}
		}), e.mixing?.live && !w) {
			let t = e.branches ? eo : Za;
			x.push({
				kind: "value",
				x: e.cx - 25 + 17,
				y: t,
				start: !0,
				minor: !0,
				text: q(e.mixing.mixed, r)
			});
		}
		let o = t.circuits.find((t) => t.id === e.id);
		if (o && on(o) && !w) {
			if (o.supply_sensor && !e.mixing?.live) {
				let t = e.branches ? eo : Za;
				x.push({
					kind: "value",
					x: e.cx - 25 + 17,
					y: t,
					start: !0,
					minor: !0,
					text: q(sn(n, o.supply_sensor), r)
				});
			}
			o.return_sensor && x.push({
				kind: "value",
				x: jo(e) - 6,
				y: po,
				end: !0,
				minor: !0,
				text: q(sn(n, o.return_sensor), r)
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
				x: e.branches.radiator[0] + oo,
				y: t ? 382 : 391,
				start: !0,
				text: i("schematic.emitter_radiator")
			}), x.push({
				...n,
				x: e.branches.floor[1] - oo,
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
		mode: a,
		labels: x,
		flame: b,
		box: h,
		warnings: m.flatMap((e) => e.mixing?.warning ? [{
			id: e.id,
			name: e.name,
			text: e.mixing.warning
		}] : [])
	};
}
// src/curve-card.ts
var Ro = "vtherm-smart-boiler-curve", zo = 1e3, Bo = 280, Vo = 864e5, Ho = {
	slope: 2,
	shift: 1,
	ramp_k_per_min: 1,
	decision_interval_min: 0
};
function Uo(e) {
	return (Array.isArray(e?.points) ? e.points : []).filter((e) => Array.isArray(e) && e.length === 2 && e.every((e) => typeof e == "number" && Number.isFinite(e)));
}
var Wo = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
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
		super(), this.mixingKey = "", this.savedKey = void 0, this.historyAsked = !1, this.asking = !1, this.askAgain = !1, this.textsFor = "", this.retry = new V(this, () => this.hass?.connection), this.saved = null, this.draft = null, this.draftAnswer = null, this.past = [], this.pastOwn = [], this.error = "", this.confirmSave = !1, this.saving = !1, this.saveNote = "", this.settingsTexts = null, this.mixingPoints = {}, this.circuitDrafts = {}, this.circuitAnswers = {}, this.circuitAsking = 0, this.chosen = "";
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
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
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("options", Z).then((e) => this.settingsTexts = e, () => this.settingsTexts = null)), this.toggleAttribute("dark", e?.themes?.darkMode === !0);
		let t = this.settings;
		if (!e || !t) return;
		let n = `${t.slope}:${t.shift}:${t.hard_min}:${t.hard_max}`;
		n !== this.savedKey && (this.savedKey = n, this.askSaved());
		let r = this.mixing().flatMap((e) => {
			let t = Ca(e.settings);
			return t ? [{
				id: e.id,
				fields: t
			}] : [];
		}), i = JSON.stringify([zi(t).outdoorFrom, r]);
		i !== this.mixingKey && (this.mixingKey = i, this.askMixing(r)), this.historyAsked || (this.historyAsked = !0, this.askHistory());
	}
	async curve(e) {
		let t = zi(this.settings);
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
			let e = await this.curve({});
			this.saved = e.points, this.error = "", this.retry.done("saved");
		} catch (e) {
			if (this.retry.dropped(e, "saved", () => this.askSaved())) return;
			this.error = this.t("curve.loading_error", { message: B(e, this.hass?.language) });
		}
	}
	mixing() {
		return this.installation ? Sa(this.installation, this.controlState()) : [];
	}
	async askMixing(e) {
		if (!e.length) {
			Object.keys(this.mixingPoints).length && (this.mixingPoints = {});
			return;
		}
		let t = this.mixingKey, n = {};
		try {
			for (let { id: t, fields: r } of e) {
				let e = Uo(await this.curve(r));
				e.length > 1 && (n[t] = e);
			}
			this.retry.done("mixing");
		} catch (t) {
			if (this.retry.dropped(t, "mixing", () => this.askMixing(e))) return;
		}
		t === this.mixingKey && (this.mixingPoints = n);
	}
	async askHistory() {
		let e = this.installation ? Yi(this.installation) : {}, t = Xi(e);
		if (!e.control || !this.hass) return;
		let n = /* @__PURE__ */ new Date();
		try {
			let r = vn(await this.hass.callWS({
				type: "history/history_during_period",
				start_time: (/* @__PURE__ */ new Date(n.getTime() - 7 * Vo)).toISOString(),
				end_time: n.toISOString(),
				entity_ids: t,
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			}));
			this.past = ea(r, e), this.pastOwn = na(r, e), this.retry.done("past");
		} catch (e) {
			if (this.retry.dropped(e, "past", () => this.askHistory())) return;
			this.past = [], this.pastOwn = [];
		}
	}
	offNow() {
		let e = this.installation, t = this.hass?.states ?? {};
		if (!e) return null;
		let n = qi(t[e.signals.ch_setpoint ?? ""], ((n) => t[e.entities[n] ?? ""])("control_setpoint"));
		return Ji(Ki(this.controlState()), this.saved, n);
	}
	offText(e) {
		let t = (e) => q(e, this.language).replace(/ (?=°)/g, "\xA0"), n = [...e.outdoor != null && e.water != null ? [this.t("curve.where_curve", {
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
				this.draftAnswer = await this.curve({
					slope: e.slope,
					shift: e.shift
				}), this.retry.done("draft");
			} catch (e) {
				this.retry.dropped(e, "draft", () => this.askDraft()) || (this.error = this.t("curve.loading_error", { message: B(e, this.hass?.language) }));
			} finally {
				this.asking = !1, this.askAgain && (this.askAgain = !1, this.askDraft());
			}
		}
	}
	setDraft(e) {
		this.draft && (this.draft = {
			...this.draft,
			...e
		}, oa.some((t) => t in e) && this.askDraft());
	}
	togglePreview() {
		let e = this.settings;
		this.chosen = "", this.circuitAnswers = {}, this.draft || !e ? (this.draft = null, this.draftAnswer = null, this.circuitDrafts = {}) : (this.draft = ga(e), this.circuitDrafts = Pa(Ma(e, this.mixing())), this.askDraft());
	}
	editable(e) {
		return this.draft ? Ma(e, this.mixing()) : [];
	}
	changedCircuits(e) {
		return this.editable(e).filter((e) => Object.keys(Fa(e, this.circuitDrafts[e.id])).length > 0);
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
		let t = this.mixing().find((t) => t.id === e), n = this.circuitDrafts[e], r = t && n ? Ca({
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
							points: Uo(t),
							problems: n
						}
					};
				}
				this.retry.done(`draft-${e}`);
			} catch (t) {
				this.retry.dropped(t, `draft-${e}`, () => this.askCircuitDraft(e)) || (this.error = this.t("curve.loading_error", { message: B(t, this.hass?.language) }));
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
		i && this.draft && this.setDraft(ba(t, (e.clientY - r.top) / r.height, i, this.draft));
	}
	onKey(e) {
		let t = this.draft;
		if (!t) return;
		let n = {
			ArrowUp: ra.step,
			ArrowDown: -ra.step
		}[e.key];
		n && (e.preventDefault(), this.setDraft({ slope: va(t.slope + n) }));
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	canSave(e) {
		let t = this.draft;
		if (!t || !this.isAdmin || this.saving || this.asking || this.circuitAsking > 0 || this.draftAnswer == null || this.draftAnswer.problems.length) return !1;
		let n = this.changedCircuits(e);
		return n.some((e) => (this.circuitAnswers[e.id]?.problems.length ?? 0) > 0) ? !1 : Object.keys(_a(e, t)).length > 0 || n.length > 0;
	}
	problemText(e) {
		let t = this.settingsTexts?.(`component.${Z}.options.error.${e}`);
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
		if (!e || !t || !n || !this.hass) return;
		this.saving = !0, this.saveNote = "";
		let r = Ia(t, this.editable(t), this.circuitDrafts);
		try {
			let e = await this.hass.callWS({
				type: "vtherm_smart_boiler/curve/save",
				...pa(t, n),
				...Object.keys(r).length ? { circuits: r } : {}
			});
			e.saved ? (this.saveNote = this.t("curve.saved"), this.draft = null, this.draftAnswer = null, this.circuitDrafts = {}, this.circuitAnswers = {}, this.chosen = "", this.dispatchEvent(new CustomEvent("installation-changed", {
				bubbles: !0,
				composed: !0
			}))) : this.saveNote = this.t("curve.refused", { reason: this.reason(e.errors) });
		} catch (e) {
			this.saveNote = this.t("curve.refused", { reason: B(e, this.hass?.language) });
		} finally {
			this.saving = !1;
		}
	}
	updated() {
		let e = this.renderRoot.querySelector("dialog");
		e && (this.confirmSave && !e.open && e.showModal(), !this.confirmSave && e.open && e.close());
	}
	valueText(e, t, n) {
		let r = la(e, t);
		return `${K(n == null ? null : da(n, r), this.language, Ho[t])}${r.unit && n != null ? ` ${r.unit}` : ""}`;
	}
	control(e, t, n) {
		let r = la(e, n), i = t[n] ?? ha(e, n), a = i == null ? r.min : ma(da(i, r), r), o = `help-${n}`;
		return D`<div class="param">
      <label class="field">
        <span>${this.t(`curve.param.${n}`)} <b>${this.valueText(e, n, i == null ? null : fa(a, r))}</b></span>
        <input
          type="range"
          min=${r.min}
          max=${r.max}
          step=${r.step}
          .value=${String(a)}
          aria-describedby=${o}
          @input=${(e) => this.setDraft({ [n]: fa(ma(Number(e.target.value), r), r) })}
        />
      </label>
      <p class="muted small" id=${o}>
        ${this.t(`curve.help.${n}`, { unit: H() })}
      </p>
    </div>`;
	}
	circuitValueText(e, t, n, r) {
		let i = Na(e, t, n);
		return `${K(da(r, i), this.language, Ho[n])}${i.unit ? ` ${i.unit}` : ""}`;
	}
	circuitControl(e, t, n) {
		let r = this.circuitDrafts[t.id];
		if (!r) return k;
		let i = Na(e, t.id, n), a = ma(da(r[n], i), i), o = `help-${t.id}-${n}`;
		return D`<div class="param" data-circuit=${t.id}>
      <label class="field">
        <span>${this.t(`curve.param.${n}`)} <b>${this.circuitValueText(e, t.id, n, fa(a, i))}</b></span>
        <input
          type="range"
          min=${i.min}
          max=${i.max}
          step=${i.step}
          .value=${String(a)}
          aria-describedby=${o}
          @input=${(e) => this.setCircuitDraft(t.id, { [n]: fa(ma(Number(e.target.value), i), i) })}
        />
      </label>
      <p class="muted small" id=${o}>${this.t(`curve.help_mixing.${n}`)}</p>
    </div>`;
	}
	mixingDrawn(e, t) {
		let n = (e, t) => this.t(e, t);
		return this.mixing().map((r) => {
			let i = wa(e, r.settings) ?? this.mixingPoints[r.id] ?? null;
			return {
				line: r,
				points: i,
				at: Ta(t, r.target, i),
				name: _o(r.name, r.control, n)
			};
		});
	}
	mixingWhereText(e) {
		return this.t("curve.where_mixing", {
			name: e.name,
			water: q(e.at?.water ?? null, this.language)
		});
	}
	mixingLegend(e) {
		let { mode: t, fixed: n } = e.line.settings;
		return t === "fixed" && n != null ? this.t("curve.legend_mixing_fixed", {
			name: e.name,
			value: q(n, this.language, 0)
		}) : this.t("curve.legend_mixing", { name: e.name });
	}
	mixingSetting(e) {
		let t = this.language, { mode: n, fixed: r, slope: i, shift: a, maximum: o } = e.settings, s = n === "fixed" && r != null ? this.t("curve.mixing_fixed", { value: q(r, t, 0) }) : n === "curve" && i != null && a != null ? this.t("curve.mixing_curve", {
			slope: K(i, t, 2),
			shift: Rt(a, t, 1)
		}) : "—";
		return o == null ? s : `${s} · ${this.t("curve.mixing_max", { value: q(o, t, 0) })}`;
	}
	render() {
		let e = this.settings;
		if (!this.hass || !this.installation) return k;
		if (!e) return this.frame(D`<p class="muted">${this.t("curve.no_curve")}</p>`);
		let t = this.draft, n = Gi(this.controlState()), r = n ? null : this.offNow(), i = n ?? (r?.outdoor != null && r.water != null ? {
			outdoor: r.outdoor,
			water: r.water
		} : null), a = this.hass.states[this.installation.entities.control ?? ""]?.state === "off", o = (a ? this.pastOwn : this.past).filter((e) => Da(e[0])), s = this.language, c = (e) => q(e, s), l = this.mixingDrawn(zi(e), n?.outdoor ?? r?.outdoor ?? null), u = i && Da(i.outdoor) ? i : null, d = r?.outdoor != null && r.boiler != null && Da(r.outdoor) ? {
			outdoor: r.outdoor,
			water: r.boiler
		} : null, f = l.flatMap((e) => e.at && Da(e.at.outdoor) ? [{
			id: e.line.id,
			at: e.at
		}] : []), p = Oa(Ea(zi(e), l.flatMap((e) => [...(e.points ?? []).map((e) => e[1]), ...e.at && Da(e.at.outdoor) ? [e.at.water] : []])), [
			...u ? [u.outdoor] : [],
			...d ? [d.outdoor] : [],
			...o.map((e) => e[0]),
			...f.map((e) => e.at.outdoor)
		]), m = t ? this.draftAnswer?.points ?? null : null, h = (e, t) => {
			let n = Bi(p, e, t);
			return {
				left: `${(n.x * 100).toFixed(2)}%`,
				top: `${(n.y * 100).toFixed(2)}%`
			};
		}, g = Ui(p.waterFrom + 5, p.waterTo, 10), _ = g.map((e) => `M0 ${(Bi(p, 0, e.at).y * Bo).toFixed(1)}H${zo}`).join(""), v = Bi(p, 0, p.waterFrom).x * zo, y = Ri(e), b = [y.lowest, y.highest].filter((e) => e !== null).map((e) => `M0 ${(Bi(p, 0, e).y * Bo).toFixed(1)}H${zo}`).join(""), x = u ? h(u.outdoor, u.water) : null, ee = d ? h(d.outdoor, d.water) : null, S = t ? h(e.design_outdoor, ya(e, t)) : null, C = i?.outdoor ?? 0, te = [i ? `${this.t("curve.where")}: ${c(i.outdoor)} → ${c(i.water)}${r ? `. ${this.offText(r)}` : ""}` : this.t("curve.title"), ...l.map((e) => this.mixingWhereText(e))].join(". "), ne = this.saved ? xa(this.saved, C) : null, re = m ? xa(m, C) : null, w = ca(e), T = w.filter((e) => !oa.includes(e)), ie = t ? _a(e, t) : {}, ae = this.editable(e), E = l.find((e) => e.line.id === this.chosen && ae.some((t) => t.id === e.line.id)) ?? null, oe = new Set(this.changedCircuits(e).map((e) => e.id)), se = l.filter((e) => oe.has(e.line.id)), ce = E?.points ? xa(E.points, C) : null, le = E && oe.has(E.line.id) ? this.circuitAnswers[E.line.id]?.points ?? null : null, ue = E ? le ? xa(le, C) : oe.has(E.line.id) ? null : ce : null;
		return this.frame(D`<div class="cols"><div class="col">
      <div class="where">
        <div class="muted small">${this.t("curve.where")}</div>
        ${i ? D`<div class="big">${c(i.outdoor)} → ${c(i.water)}</div>` : k}
        ${n ? D`<div class="muted small">${this.t("curve.where_detail")}</div>` : r ? D`<div class="off">${this.offText(r)}</div>` : D`<div class="muted">${this.t("curve.where_none")}</div>`}
        ${l.length ? D`<ul class="mixing-where">
              ${l.map((e) => D`<li data-circuit=${e.line.id}>
                  <i class="dot mix-dot c${e.line.colour}" aria-hidden="true"></i><span>${this.mixingWhereText(e)}</span>
                </li>`)}
            </ul>` : k}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${g.map((e) => D`<span style="top: ${h(0, e.at).top}">${e.label}</span>`)}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${te}>
            <svg viewBox="0 0 ${zo} ${Bo}" preserveAspectRatio="none" aria-hidden="true">
              ${O`
                <path class="grid" d=${_ + `M${v.toFixed(1)} 0V${Bo}`}></path>
                <path class="limit" d=${b}></path>
                <path class=${t ? "saved" : "line"} d=${this.saved ? Vi(p, this.saved, zo, Bo) : ""}></path>
                <path class="line" d=${m ? Vi(p, m, zo, Bo) : ""}></path>
              `}
              ${l.map((e) => e.points ? O`<path class="mixing c${e.line.colour}" data-circuit=${e.line.id} d=${Vi(p, e.points, zo, Bo)}></path>` : k)}
              ${se.map((e) => {
			let t = this.circuitAnswers[e.line.id]?.points;
			return t && t.length > 1 ? O`<path class="mixing-draft c${e.line.colour}" data-circuit-draft=${e.line.id} d=${Vi(p, t, zo, Bo)}></path>` : k;
		})}
            </svg>
            ${o.map((e) => {
			let t = h(e[0], e[1]);
			return D`<span class="past" style="left: ${t.left}; top: ${t.top}"></span>`;
		})}
            ${l.map((e) => {
			if (!e.at || !Da(e.at.outdoor)) return k;
			let t = h(e.at.outdoor, e.at.water);
			return D`<span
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
            ${x ? D`<span class="now" style="left: ${x.left}; top: ${x.top}"></span>` : k}
            ${ee ? D`<span class="boiler" style="left: ${ee.left}; top: ${ee.top}"></span>` : k}
            ${S && t && !E ? D`<button
                  class="handle"
                  style="left: ${S.left}; top: ${S.top}"
                  aria-label=${this.t("curve.handle", {
			outdoor: c(e.design_outdoor),
			water: c(ya(e, t))
		})}
                  @pointerdown=${(e) => this.onPointer(e, p)}
                  @pointermove=${(e) => this.onPointer(e, p)}
                  @pointerup=${(e) => this.onPointer(e, p)}
                  @pointercancel=${(e) => this.onPointer(e, p)}
                  @keydown=${(e) => this.onKey(e)}
                ></button>` : k}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${Ui(p.outdoorFrom, p.outdoorTo, 10).map((e) => {
			let t = Bi(p, e.at, p.waterFrom).x;
			return D`<span class=${t < .04 ? "first" : t > .96 ? "last" : ""} style="left: ${h(e.at, p.waterFrom).left}">${K(e.label, s, 0)}</span>`;
		})}
          </div>
          <div class="muted small center">${this.t("curve.axis", { unit: H() })}</div>
        </div>
      </div>
      <div class="legend">
        <span><i class="dot now-dot"></i>${this.t("curve.legend_now")}</span>
        ${ee ? D`<span><i class="diamond"></i>${this.t("curve.legend_boiler")}</span>` : k}
        ${a ? o.length ? D`<span><i class="dot past-dot"></i>${this.t("curve.legend_days_boiler")}</span>` : k : D`<span><i class="dot past-dot"></i>${this.t("curve.legend_days")}</span>`}
        ${t ? D`<span><i class="dash"></i>${this.t("curve.legend_saved")}</span>
              <span><i class="solid"></i>${this.t("curve.legend_draft")}</span>` : k}
        ${l.map((e) => D`<span data-circuit=${e.line.id}><i class="mix-dash c${e.line.colour}"></i>${this.mixingLegend(e)}</span>`)}
        ${se.map((e) => D`<span data-circuit-draft=${e.line.id}
            ><i class="mix-solid c${e.line.colour}"></i>${this.t("curve.legend_mixing_draft", { name: e.name })}</span
          >`)}
      </div>
      </div><div class="col">
      ${t ? D`<div class="preview">
            <p class="muted small">${this.t("curve.preview_hint")}</p>
            ${ae.length ? D`<div class="which" role="group" aria-labelledby="which-label">
                  <span class="muted small" id="which-label">${this.t("curve.which")}</span>
                  <button
                    class="outline"
                    data-curve="main"
                    aria-pressed=${E ? "false" : "true"}
                    @click=${() => this.chosen = ""}
                  >
                    ${this.t("curve.which_main")}
                  </button>
                  ${l.filter((e) => ae.some((t) => t.id === e.line.id)).map((e) => D`<button
                        class="outline"
                        data-curve=${e.line.id}
                        aria-pressed=${E?.line.id === e.line.id ? "true" : "false"}
                        @click=${() => this.chosen = e.line.id}
                      >
                        <i class="dot mix-dot c${e.line.colour}" aria-hidden="true"></i>${e.name}
                      </button>`)}
                </div>` : k}
            ${E ? D`${ka.map((t) => this.circuitControl(e, E.line, t))}
                  ${ce != null && ue != null ? D`<p>
                        ${this.t("curve.preview_effect_mixing", {
			name: E.name,
			outdoor: c(C),
			saved: c(ce),
			draft: c(ue)
		})}
                      </p>` : k}
                  ${(oe.has(E.line.id) ? this.circuitAnswers[E.line.id]?.problems ?? [] : []).map((e) => D`<p class="problem" role="alert">${this.problemText(e)}</p>`)}` : D`${w.filter((e) => oa.includes(e)).map((n) => this.control(e, t, n))}
                  ${ne != null && re != null ? D`<p>${this.t("curve.preview_effect", {
			outdoor: c(C),
			saved: c(ne),
			draft: c(re)
		})}</p>` : k}
                  ${(this.draftAnswer?.problems ?? []).map((e) => D`<p class="problem" role="alert">${this.problemText(e)}</p>`)}`}
            ${T.length ? D`<h4>${this.t("curve.pace")}</h4>
                  ${T.map((n) => this.control(e, t, n))}` : k}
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
			this.setDraft(ga(e)), this.circuitDrafts = Pa(ae), this.circuitAnswers = {};
		}}
              >
                ${this.t("curve.reset")}
              </button>
            </div>
            ${this.isAdmin ? k : D`<p class="muted small">${this.t("curve.admin_only")}</p>`}
            <p class="muted small">${this.t("curve.preview_note")}</p>
            <dialog aria-labelledby="save-title" @cancel=${() => this.confirmSave = !1}>
              <h2 id="save-title">${this.t("curve.save_title")}</h2>
              <dl>
                ${w.filter((e) => e in ie).map((t) => D`<dt>${this.t(`curve.param.${t}`)}</dt>
                      <dd>
                        ${this.valueText(e, t, ha(e, t))}
                        → ${this.valueText(e, t, ie[t] ?? null)}
                      </dd>`)}
                ${oa.some((e) => e in ie) ? D`<dt>${this.t("curve.save_point")}</dt>
                      <dd>${c(e.design_flow)} → ${c(ya(e, t))}</dd>` : k}
                ${se.map((t) => {
			let n = Fa(t.line, this.circuitDrafts[t.line.id]);
			return ka.filter((e) => e in n).map((r) => D`<dt data-circuit=${t.line.id}>
                        ${this.t("curve.param_mixing", {
				name: t.name,
				param: this.t(`curve.param.${r}`)
			})}
                      </dt>
                      <dd>
                        ${this.circuitValueText(e, t.line.id, r, t.line.settings[r] ?? 0)}
                        → ${this.circuitValueText(e, t.line.id, r, n[r] ?? 0)}
                      </dd>`);
		})}
              </dl>
              <p class="muted">${this.t("curve.save_body")}</p>
              <div class="actions end">
                <button class="text" @click=${() => this.save(!1)}>${this.t("control.cancel")}</button>
                <button class="primary" @click=${() => this.save(!0)}>${this.t("curve.save")}</button>
              </div>
            </dialog>
          </div>` : D`<dl>
            <dt>${this.t("curve.param.slope")}</dt>
            <dd>${this.valueText(e, "slope", e.slope)}</dd>
            <dt>${this.t("curve.param.shift")}</dt>
            <dd>${this.valueText(e, "shift", e.shift)}</dd>
            <dt>${this.t("curve.design_point")}</dt>
            <dd>${c(e.design_outdoor)} → ${c(e.design_flow)}</dd>
            <dt>${this.t("curve.limits")}</dt>
            <dd>${y.lowest === null ? "—" : c(y.lowest)} / ${c(y.highest)}</dd>
            ${y.lowest === null ? D`<dd class="hint">${this.t("curve.lowest_missing")}</dd>` : k}
            ${T.map((t) => D`<dt>${this.t(`curve.param.${t}`)}</dt>
                <dd>${this.valueText(e, t, ha(e, t))}</dd>`)}
            ${l.map((e) => D`<dt data-circuit=${e.line.id}>${e.name}</dt>
                <dd>${this.mixingSetting(e.line)}</dd>`)}
          </dl>`}
      ${this.saveNote ? D`<p class="note" role="status">${this.saveNote}</p>` : k}
      ${this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k}
      ${this.error ? D`<p class="problem" role="alert">${this.error}</p>` : k}
      <a class="settings" href="/config/integrations/integration/vtherm_smart_boiler">${this.t("curve.open_settings")}</a>
    </div></div>`);
	}
	frame(e) {
		let t = this.settings != null, n = this.draft ? this.t("curve.preview_close") : this.t("curve.preview");
		return D`<section class="card">
      <div class="head">
        <h3>${this.t("curve.title")}</h3>
        ${t ? D`<button class="outline" aria-pressed=${this.draft ? "true" : "false"} @click=${() => this.togglePreview()}>
              ${n}
            </button>` : k}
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
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 6px 16px;
      margin: 0;
    }
    dt {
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
customElements.get("vtherm-smart-boiler-curve") || customElements.define(Ro, Wo);
function Go(e) {
	if (e.boiler.dhw === "none") return !1;
	let t = e.signals, n = e.hot_water_controls ?? {};
	return !!(t.dhw_active || t.dhw_temperature || t.dhw_setpoint || t.dhw_enabled || n.dhw_setpoint_control);
}
function Ko(e) {
	let t = typeof e == "number" ? e : typeof e == "string" ? G(e) : null;
	return t != null && Number.isFinite(t) ? t : null;
}
var qo = 1, Jo = /* @__PURE__ */ new Set(["water_heater", "climate"]);
function Yo(e) {
	return Jo.has(e.split(".", 1)[0]);
}
function Xo(e) {
	if (!e || e.state === "unavailable") return null;
	let t = e.entity_id.split(".", 1)[0], n = e.attributes, r = typeof n.unit_of_measurement == "string" ? n.unit_of_measurement : H(), i = null;
	if (t === "number" || t === "input_number") {
		let t = Ko(n.min), r = Ko(n.max);
		if (t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Ko(n.step) ?? 1,
			value: G(e.state)
		};
	} else if (Yo(e.entity_id)) {
		let e = Ko(n.supported_features) ?? 0, t = Ko(n.min_temp), r = Ko(n.max_temp);
		if (!(e & qo) || t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Ko(n.target_temp_step) ?? .5,
			value: Ko(n.temperature)
		};
	}
	return i ? {
		entityId: e.entity_id,
		domain: t,
		unit: r,
		...i
	} : null;
}
function Zo(e, t) {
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
function Qo(e, t) {
	let n = e.signals.dhw_setpoint, r = e.hot_water_controls?.dhw_setpoint_control;
	if (n) return {
		value: U(t[n]),
		confirmed: n !== r
	};
	if (!r) return {
		value: null,
		confirmed: !1
	};
	let i = t[r];
	return i ? {
		value: Yo(r) ? W(i.attributes.temperature) : U(i),
		confirmed: !1
	} : {
		value: null,
		confirmed: !1
	};
}
function $o(e) {
	let t = G(e?.state);
	if (t == null) return null;
	let n = e?.attributes.unit_of_measurement ?? H();
	return n === "°F" || n === "F" ? t / 1.8 : t;
}
function es(e, t, n, r) {
	return n != null && Math.abs(n - e) <= .5 ? null : r - t > 12e4 ? "not_confirmed" : "waiting";
}
var ts = /* @__PURE__ */ new Set([
	"on",
	"1",
	"true",
	"yes",
	"enabled",
	"enable"
]), ns = /* @__PURE__ */ new Set([
	"off",
	"0",
	"false",
	"no",
	"disabled",
	"disable"
]);
function rs(e) {
	if (!e) return null;
	let t = e.state.trim().toLowerCase();
	return ts.has(t) ? !0 : !ns.has(t) && null;
}
function is(e) {
	return e?.state === "on" || e?.state !== "off" && null;
}
function as(e, t, n) {
	let r = rs(e), i = is(t);
	if (r == null || i == null || r === i || !e || !t) return !1;
	let a = Math.max(Date.parse(e.last_changed), Date.parse(t.last_changed));
	return Number.isFinite(a) && n - a > 6e4;
}
function os(e, t) {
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
function ss(e, t) {
	let n = e.hot_water_controls?.dhw_setpoint_control;
	if (!n) return "no_entity";
	let r = t[n];
	return !r || r.state === "unavailable" ? "unavailable" : Xo(r) ? null : "no_range";
}
var cs = [
	"charge_started",
	"no_charge",
	"unknown",
	"cut_by_stop"
];
function ls(e) {
	return typeof e == "object" && e && !Array.isArray(e) ? e : null;
}
function us(e) {
	return typeof e == "number" && Number.isFinite(e) && e > 0 ? e : null;
}
function ds(e) {
	return typeof e == "string" && e.trim() !== "" ? e : null;
}
function fs(e) {
	let t = ls(e);
	if (!t) return null;
	let n = ls(t.view) ?? t, r = n.limit_s, i = ls(n.last), a = i ? us(i.asked_at) : null, o = i?.outcome;
	return {
		available: n.available === !0,
		on: n.on === !0,
		asked_at: us(n.asked_at),
		until: us(n.until),
		limit_s: typeof r == "number" && Number.isFinite(r) && r > 0 ? r : 300,
		refusal: ds(n.refusal),
		last: i && a != null ? {
			asked_at: a,
			ended_at: us(i.ended_at),
			outcome: cs.includes(o) ? o : "unknown",
			charge_at: us(i.charge_at)
		} : null
	};
}
function ps(e) {
	return ds(ls(e)?.refused);
}
function ms(e, t, n) {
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
function hs(e, t) {
	return e != null && e.available && !e.on && !t && e.refusal == null;
}
function gs(e, t) {
	return e == null || t == null ? null : [e - Math.abs(t), e];
}
function _s(e) {
	return e.boiler.dhw === "storage" && e.boiler.dhw_priority !== !1;
}
function vs(e, t) {
	return Ze(e, t);
}
function ys(e) {
	let t = Math.max(0, Math.round(e / 60));
	return {
		hours: Math.floor(t / 60),
		minutes: t % 60
	};
}
// src/hot-water-card.ts
var bs = "vtherm-smart-boiler-hot-water", xs = 3e5, Ss = 5e3, Cs = 6e4, ws = class extends A {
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
		super(), this.activeSeen = "", this.requestSeen = "", this.retry = new V(this, () => this.hass?.connection), this.replay = !1, this.charges = null, this.asked = null, this.draft = "", this.error = "", this.tick = 0, this.request = null, this.asking = !1;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => {
			this.tick += 1, this.tick * Ss % xs === 0 && this.askCharges(), (this.request?.on || this.tick * Ss % Cs === 0) && this.askRequest();
		}, Ss);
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
		let e = Qo(this.installation, this.hass.states).value, t = Ft(this.asked.value, this.asked.unit);
		return t == null ? null : es(t, this.asked.at, e, Date.now());
	}
	async askCharges() {
		let e = this.hass;
		if (e && this.installation?.signals.dhw_active) try {
			this.charges = await e.callWS({
				type: `${Z}/hot_water`,
				since: vs(Date.now(), N(e)) / 1e3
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
			this.request = fs(await e.callWS({ type: `${Z}/hot_water_request` })), this.retry.done("hot_water_request");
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
				let t = await e.callWS({ type: `${Z}/hot_water_request/start` }), n = fs(t);
				n && (this.request = n);
				let r = ps(t);
				r && (this.error = this.refusalText(r));
			} catch (e) {
				this.error = this.t("failed", { message: B(e, this.hass?.language) });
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
		return j(this.hass?.language, `hot_water.${e}`, t);
	}
	get language() {
		return M(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	duration(e) {
		let { hours: t, minutes: n } = ys(e);
		return t ? this.t("hours", {
			hours: String(t),
			minutes: String(n).padStart(2, "0")
		}) : this.t("minutes", { minutes: String(n) });
	}
	time(e) {
		return J(e * 1e3, this.language, N(this.hass));
	}
	moment(e) {
		if (e == null) return "—";
		let t = N(this.hass), n = e * 1e3;
		return qe(n, t) === qe(Date.now(), t) ? this.time(e) : `${Y(n, this.language, t)} ${this.time(e)}`;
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
			return this.error = this.t("failed", { message: B(e, this.hass?.language) }), !1;
		}
	}
	render() {
		let e = this.installation, t = this.states ?? this.hass?.states;
		if (!e || !t || !this.hass || !Go(e)) return k;
		let n = this.language, r = e.signals, i = e.hot_water_controls ?? {}, a = e.boiler.dhw === "storage", o = is(r.dhw_active ? t[r.dhw_active] : void 0), s = r.dhw_temperature ? U(t[r.dhw_temperature]) : null, c = Qo(e, t), l = this.replay ? null : this.wait(), u = r.dhw_hysteresis ? $o(t[r.dhw_hysteresis]) : null, d = gs(c.value, u), f = is(r.dhw_enabled ? t[r.dhw_enabled] : void 0), p = i.dhw_enable_control ? this.hass.states[i.dhw_enable_control] : void 0, m = !this.replay && as(p, r.dhw_enabled ? this.hass.states[r.dhw_enabled] : void 0, Date.now());
		return D`<section class="card" aria-label=${this.t("title")}>
      <div class="head">
        <h3>${this.t("title")}</h3>
        ${o == null ? k : D`<span class="chip ${o ? "on" : ""}" role="status">${this.t(o ? "heating" : "idle")}</span>`}
      </div>
      <div class="facts">
        ${this.fact(this.t("now"), q(s, n), this.t(a ? "now_tank" : "now_combi"))}
        ${r.dhw_setpoint || i.dhw_setpoint_control ? this.fact(this.t("setpoint"), q(c.value, n), l ? this.t(l) : this.t(c.confirmed ? "confirmed" : "from_entity"), l === "not_confirmed") : k}
        ${this.bandFact(d, a, r.dhw_hysteresis)}
        ${r.dhw_active ? this.lastFact(a) : k}
        ${r.dhw_active ? this.todayFact(e, a) : k}
      </div>
      ${f === !1 ? D`<p class="warning" role="alert">${this.t("disabled")}</p>` : k}
      ${m && p ? D`<p class="warning" role="alert">
            ${this.t("not_taken", { state: this.hass.formatEntityState?.(p) ?? p.state })}
          </p>` : k}
      ${this.actions(e, i)}
      ${this.replay ? k : this.requestLine()}
      ${this.error ? D`<p class="warning" role="alert">${this.error}</p>` : k}
    </section>`;
	}
	fact(e, t, n, r = !1) {
		return D`<div class="fact">
      <div class="label">${e}</div>
      <div class="value">${t}</div>
      <div class="detail ${r ? "alert" : ""}">${n}</div>
    </div>`;
	}
	bandFact(e, t, n) {
		let r = this.language;
		if (n) return this.fact(this.t("band"), e ? this.t("band_value", {
			low: q(e[0], r),
			high: q(e[1], r)
		}) : "—", e ? this.t("band_detail", { low: q(e[0], r) }) : "");
		if (!t || !this.installation?.signals.dhw_active || !this.installation.signals.dhw_temperature) return k;
		let i = this.charges?.start_difference;
		return this.fact(this.t("seen"), i ? this.t("seen_value", { value: Rt(Math.round(i.kelvin * 2) / 2, r, 1) }) : "—", i ? this.t("seen_detail", { count: String(i.charges) }) : this.t("seen_none", { count: String(this.charges?.min_charges ?? 3) }));
	}
	lastFact(e) {
		let t = this.language, n = this.charges?.ongoing ?? null, r = this.charges?.last ?? null;
		if (n) {
			let r = this.t(e ? "ongoing_tank" : "ongoing_combi", {
				time: this.time(n.start),
				from: q(n.temperature_start, t)
			}), i = this.t(e ? "ongoing_tank_label" : "ongoing_combi_label");
			return this.fact(i, this.duration(Date.now() / 1e3 - n.start), r);
		}
		let i = this.t(e ? "last_tank" : "last_combi");
		if (!r || r.end == null) return this.fact(i, "—", "");
		let a = r.temperature_start == null && r.temperature_end == null ? "" : this.t("temperatures", {
			from: q(r.temperature_start, t),
			to: q(r.temperature_end, t)
		}), o = r.start_seen && r.end_seen ? this.duration(r.seconds) : "";
		return this.fact(i, this.time(r.start), [o, a].filter(Boolean).join(" · "));
	}
	todayFact(e, t) {
		let n = this.charges;
		if (!n) return this.fact(this.t("today"), "—", "");
		if (!n.count) return this.fact(this.t("today"), this.t("none"), "");
		let r = this.t(t ? "today_tank" : "today_combi", { count: String(n.count) });
		return this.fact(this.t("today"), this.duration(n.seconds), _s(e) ? `${r} — ${this.t("today_rooms")}` : r);
	}
	actions(e, t) {
		if (this.replay) return k;
		let n = this.hass, r = t.dhw_setpoint_control, i = r ? Xo(n.states[r]) : null, a = t.dhw_enable_control, o = this.request?.available === !0 ? this.request : null, s = i ? null : ss(e, n.states), c = s ? D`<p class="muted small why">
          ${this.t(`setpoint_why.${s}`, { name: r ? this.name(r) : "" })}
        </p>` : k;
		return !i && !a && !o ? c : this.isAdmin ? D`<div class="actions">
        ${i ? this.setpointForm(i) : k} ${a ? this.enableControl(a) : k}
        ${o ? this.requestButton(o) : k}
      </div>
      ${c}` : D`${c}<p class="muted small">${this.t("admin_only")}</p>`;
	}
	requestButton(e) {
		let t = String(Math.max(1, Math.round(e.limit_s / 60))), n = !e.on && e.refusal ? this.refusalText(e.refusal) : "";
		return D`<div class="action">
      <button class="filled" ?disabled=${!hs(e, this.asking)} @click=${() => this.askHotWater()}>
        ${this.t("heat_now")}
      </button>
      <span class="muted small">${n || this.t("request_hint", { minutes: t })}</span>
    </div>`;
	}
	requestLine() {
		let e = this.charges?.ongoing, t = ms(this.request, e ? e.start : null, Date.now() / 1e3);
		if (!t) return k;
		let n = this.t(`request_state.${t.key}`, {
			asked: this.moment(t.asked),
			charge: this.moment(t.charge),
			minutes: String(t.minutes)
		});
		return D`<p class="${t.key === "no_charge" || t.key === "cut_by_stop" ? "warning" : "muted small"}" role="status">${n}</p>`;
	}
	setpointForm(e) {
		let t = this.language, n = (n) => `${K(n, t, +(e.step < 1))} ${e.unit}`;
		return D`<form class="action" @submit=${async (t) => {
			t.preventDefault();
			let n = Number(this.draft.replace(",", "."));
			if (!Number.isFinite(n)) return;
			let r = Zo(e, n), i = Number(r.data.value ?? r.data.temperature);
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
		let t = this.hass.states[e], n = e.split(".", 1)[0], r = D`<span class="label">${this.t("enable")}</span>`;
		if (n === "select") {
			let n = Array.isArray(t?.attributes.options) ? t.attributes.options.map(String) : [];
			return D`<label class="action">
        ${r}
        <select
          .value=${t?.state ?? ""}
          ?disabled=${!n.length}
          @change=${(t) => this.call(os(e, { option: t.target.value }))}
        >
          ${n.map((e) => D`<option value=${e} ?selected=${e === t?.state}>${e}</option>`)}
        </select>
      </label>`;
		}
		let i = t?.state === "on", a = t?.state === "off";
		return D`<div class="action">
      ${r}
      <span class="pills" role="group" aria-label=${this.t("enable")}>
        <button class="pill ${i ? "on" : ""}" aria-pressed=${i ? "true" : "false"} @click=${() => this.call(os(e, { on: !0 }))}>
          ${this.t("on")}
        </button>
        <button class="pill ${a ? "on" : ""}" aria-pressed=${a ? "true" : "false"} @click=${() => this.call(os(e, { on: !1 }))}>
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
customElements.get("vtherm-smart-boiler-hot-water") || customElements.define(bs, ws);
// src/modulation.ts
var Ts = [
	0,
	20,
	40,
	60,
	80,
	100
];
function Es(e, t) {
	let n = e.signals.modulation;
	if (!n) return { kind: "not_mapped" };
	let r = e.signals.flame;
	if (r && t[r]?.state === "off") return { kind: "off" };
	let i = G(t[n]?.state);
	return i == null ? { kind: "unknown" } : {
		kind: "value",
		value: i
	};
}
function Ds(e, t, n, r) {
	let i = Sn(t[e.signals.modulation ?? ""]), a = t[e.signals.flame ?? ""], o = !!a?.length, s = o ? Os(i, a.map((e) => [e.t, e.state])) : i;
	return {
		series: s,
		byFlame: o,
		off: o ? On(a, n, r, (e) => e === "off") : [],
		highest: As(s, n, r),
		mean: o ? js(s, n, r) : null
	};
}
function Os(e, t) {
	let n = [.../* @__PURE__ */ new Set([...e.map(([e]) => e), ...t.map(([e]) => e)])].sort((e, t) => e - t), r = [], i = -1, a = -1;
	for (let o of n) {
		for (; i + 1 < e.length && e[i + 1][0] <= o;) i++;
		for (; a + 1 < t.length && t[a + 1][0] <= o;) a++;
		let n = a >= 0 && t[a][1] === "on";
		r.push([o, n && i >= 0 ? e[i][1] : null]);
	}
	return r;
}
function ks(e, t, n) {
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
function As(e, t, n) {
	let r = null;
	for (let i of ks(e, t, n)) (!r || i.value > r.value) && (r = {
		t: i.start,
		value: i.value
	});
	return r;
}
function js(e, t, n) {
	let r = 0, i = 0;
	for (let a of ks(e, t, n)) r += a.value * (a.end - a.start), i += a.end - a.start;
	return i > 0 ? r / i : null;
}
function Ms(e, t) {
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
function Ns(e, t, n, r, i, a) {
	return [(Math.min(r, Math.max(n, e)) - n) / (r - n) * i, (100 - Math.min(100, Math.max(0, t))) / 100 * a];
}
function Ps(e, t, n, r, i) {
	let a = "", o = "", s = [], c = () => {
		if (s.length) {
			let e = s.map(([e, t]) => `${e.toFixed(1)} ${t.toFixed(1)}`);
			a += `M${e.join("L")}`, o += `M${s[0][0].toFixed(1)} ${i}L${e.join("L")}L${s[s.length - 1][0].toFixed(1)} ${i}Z`;
		}
		s = [];
	}, l = null;
	for (let a of ks(e, t, n)) {
		l !== a.start && c();
		let [e, o] = Ns(a.start, a.value, t, n, r, i), [u] = Ns(a.end, a.value, t, n, r, i);
		s.push([e, o], [u, o]), l = a.end;
	}
	return c(), {
		line: a,
		area: o
	};
}
function Fs(e, t, n) {
	return (Math.min(n, Math.max(t, e)) - t) / (n - t) * 100;
}
// src/modulation-card.ts
var Is = "vtherm-smart-boiler-modulation", Ls = 1e3, Rs = 140, zs = class extends A {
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
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	percent(e) {
		return e == null ? "—" : `${K(e, this.language, 0)} %`;
	}
	render() {
		let e = this.hass, t = this.installation;
		if (!e || !t) return k;
		let n = Es(t, e.states);
		if (n.kind === "not_mapped") return D`<section class="card">
        <h3>${this.t("modulation.title")}</h3>
        <p class="muted">${this.t("modulation.not_mapped")}</p>
      </section>`;
		let r = this.status === "ready" && this.to > this.from ? Ds(t, this.history ?? {}, this.from, this.to) : null, i = !this.live, a = i ? D`<span class="label">${this.t("modulation.mean")}</span>
          <span class="big">${this.percent(r?.mean ?? null)}</span>` : n.kind === "off" ? D`<span class="big off">${this.t("modulation.off")}</span>` : D`<span class="big">${this.percent(n.kind === "value" ? n.value : null)}</span>`;
		return D`<section class="card">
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
          ${i ? k : D`<div>
                <dt>${this.t("modulation.mean")}</dt>
                <dd>${this.percent(r?.mean ?? null)}</dd>
              </div>`}
        </dl>
      </div>
      ${this.status === "loading" ? D`<p class="muted">${this.t("modulation.loading")}</p>` : this.status === "reconnecting" ? D`<p class="muted">${this.t("panel.reconnecting")}</p>` : this.status === "ready" ? r && this.history?.[t.signals.modulation]?.length ? this.chart(r) : D`<p class="muted">${this.t("modulation.no_history")}</p>` : D`<p class="error" role="alert">${this.t("modulation.error", { message: this.status })}</p>`}
    </section>`;
	}
	chart(e) {
		let { from: t, to: n } = this, r = this.language, i = N(this.hass), { line: a, area: o } = Ps(e.series, t, n, Ls, Rs), s = Ts.map((e) => `M0 ${((100 - e) / 100 * Rs).toFixed(1)}H${Ls}`).join(""), c = (e) => `${Fs(e, t, n).toFixed(3)}%`, l = (e) => `${(100 - Math.min(100, Math.max(0, e))).toFixed(2)}%`, u = (e) => {
			let r = Fs(e, t, n);
			return r < 8 ? "start" : r > 92 ? "end" : "";
		}, d = e.highest, f = this.at == null ? null : Ms(e, this.at);
		return D`
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${Ts.map((e) => D`<span style="top: ${100 - e}%">${e} %</span>`)}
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
            <svg viewBox="0 0 ${Ls} ${Rs}" preserveAspectRatio="none" aria-hidden="true">
              ${O`
                <path class="grid" d=${s}></path>
                <path class="area" d=${o}></path>
                <path class="line" d=${a}></path>
              `}
            </svg>
            ${d ? D`<span class="dot" style="left: ${c(d.t)}; top: ${l(d.value)}"></span>
                  <span
                    class="mark ${d.value > 80 ? Fs(d.t, t, n) > 85 ? "left" : "right" : u(d.t)}"
                    style="left: ${c(d.t)}; top: ${l(d.value)}"
                    >${this.percent(d.value)}</span
                  >` : k}
            ${this.at != null && f ? D`<span class="cursor" style="left: ${c(this.at)}"></span>
                  ${f.value == null ? k : D`<span class="dot now" style="left: ${c(this.at)}; top: ${l(f.value)}"></span>`}
                  <span class="moment ${u(this.at)}" style="left: ${c(this.at)}"
                    >${Ln(this.at, {
			from: t,
			to: n,
			live: this.live
		}, r, i)} ·
                    ${f.value == null ? f.off ? this.t("modulation.off") : "—" : this.percent(f.value)}</span
                  >` : k}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${Nn(t, n, this.offsetWidth < 560, r, i).map((e) => D`<span style=${Pn(Fs(e.t, t, n))}>${e.label}</span>`)}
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
customElements.get("vtherm-smart-boiler-modulation") || customElements.define(Is, zs);
// src/schematic-card.ts
var Bs = "vtherm-smart-boiler-schematic";
function Vs(e, t = 1) {
	return {
		width: e.width * t,
		height: e.height * t
	};
}
var Hs = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";
function Us(e, t, n) {
	return `${((e - t) / n * 100).toFixed(2)}%`;
}
var Ws = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			scale: { type: Number },
			bare: {
				type: Boolean,
				reflect: !0
			}
		};
	}
	constructor() {
		super(), this.scale = 1, this.bare = !1;
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	inputs() {
		let e = this.hass;
		return !e || !this.installation ? null : {
			installation: this.installation,
			states: e.states,
			language: M(e),
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state
		};
	}
	render() {
		let e = this.inputs();
		if (!e) return k;
		let t = Lo(e), { paths: n } = t, r = t.circuits.filter((e) => e.active).map((e) => e.name), i = t.labels[1]?.text ?? "", { box: a } = t, o = `${a.x} ${a.y} ${a.width} ${a.height}`, s = Vs(a, this.scale);
		return D`
      <section class="card">
        ${this.bare ? k : D`<h3>${this.t("schematic.title")}</h3>`}
        <div
          class="drawing"
          style=${`--sb-vbw: ${a.width}; --sb-vbh: ${a.height}; max-width: ${s.width}px`}
          role="img"
          aria-label=${this.t("schematic.aria", {
			status: i,
			circuits: r.length ? r.join(", ") : this.t("schematic.nobody")
		})}
        >
          <svg viewBox=${o} aria-hidden="true">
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
            ${O`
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
              ${n.valveWarn ? O`<path class="valve warn" d=${n.valveWarn}></path>` : k}
              <path class="pump" d=${n.pumps}></path>
              <path class="pump-mark off" d=${n.pumpOff}></path>
              <path class="pump-mark on" d=${n.pumpOn}></path>
            `}
          </svg>
          <svg
            class="flame ${t.flame ? "lit" : ""}"
            viewBox="0 0 24 24"
            aria-hidden="true"
            style="left: ${Us(135, a.x, a.width)}; top: ${Us(185, a.y, a.height)}; width: ${Us(40, 0, a.width)}"
          >
            <path d=${Hs}></path>
          </svg>
          ${t.labels.map((e) => {
			let t = e.room == null ? "" : `; max-width: ${Us(e.room, 0, a.width)}`, n = `left: ${Us(e.x, a.x, a.width)}; top: ${Us(e.y, a.y, a.height)}${t}`;
			if (e.detail != null) {
				let t = e.detail.replace(/ (?=°)/g, "\xA0");
				return D`<span
                class="text named${e.minor ? " minor" : ""}${e.small ? " small" : ""}"
                style=${n}
                title=${`${e.text}\n${e.full ?? e.detail}`}
                ><span class="name">${e.text}</span><span class="fed">${t}</span></span
              >`;
			}
			return e.caption ? D`<span class="captioned" style=${n}
                  ><span class="text">${e.caption}</span><span class="${e.kind}">${e.text}</span></span
                >` : D`<span
                  class="${e.kind}${e.minor ? " minor" : ""}${e.end ? " end" : ""}${e.start ? " start" : ""}${e.above ? " above" : ""}${e.small ? " small" : ""}${e.wrap ? " wrap" : ""}${e.pipe ? ` pipe ${e.pipe}` : ""}"
                  style=${n}
                  >${e.text}</span
                >`;
		})}
        </div>
        ${t.circuits.length && !this.bare ? D`<ul class="circuits">
              ${t.circuits.map((e) => D`<li class="${e.active ? "on" : ""}${e.mixing ? " mixing" : ""}">
                  <span class="strong">${e.name}</span>
                  <span class=${e.active ? "takes" : "muted"}
                    >${e.active ? this.t("schematic.takes_heat") : this.t("schematic.no_heat")}</span
                  >
                  ${e.mixing || e.water ? D`<span class="detail muted"
                        >${[...e.mixing ? [e.mixing.fed, ...e.mixing.parts] : [], ...e.water ? [e.water] : []].join(" · ")}</span
                      >` : k}
                </li>`)}
            </ul>` : k}
        ${t.warnings.length && !this.bare ? D`<ul class="warnings" role="status">
              ${t.warnings.map((e) => D`<li data-circuit=${e.id}>
                  <span class="mark" aria-hidden="true">!</span
                  ><span>${this.t("schematic.mixing_warning", {
			name: e.name,
			text: e.text
		})}</span>
                </li>`)}
            </ul>` : k}
        <div class="legend">
          <span><i class="hot"></i>${this.t("schematic.legend_hot")}</span>
          <span><i class="mixed"></i>${this.t("schematic.legend_mixed")}</span>
          <span><i class="cold"></i>${this.t("schematic.legend_return")}</span>
          <span><i class="still"></i>${this.t("schematic.legend_idle")}</span>
          <span>${this.t("schematic.legend_moving")}</span>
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
    .circuits li.mixing {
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
customElements.get("vtherm-smart-boiler-schematic") || customElements.define(Bs, Ws);
// src/thresholds.ts
var Gs = ["devices", "power"];
function Ks(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function qs(e, t) {
	let n = e.vt_thresholds;
	return n ? Gs.flatMap((e) => {
		let r = n[e];
		if (!r) return [];
		let i = t[r], a = i?.attributes ?? {};
		return [{
			key: e,
			entityId: r,
			found: i != null,
			value: G(i?.state),
			unit: typeof a.unit_of_measurement == "string" ? a.unit_of_measurement : "",
			min: Ks(a.min),
			max: Ks(a.max),
			step: Ks(a.step)
		}];
	}) : [];
}
function Js(e) {
	return e && e.known_s > 0 ? e.waiting_s : null;
}
function Ys(e) {
	let t = e.zones_call?.zones ?? [], n = [];
	for (let e of t) (e.answer === "never" || e.answer === "from" || e.answer === "above") && n.push({
		entityId: e.entity_id,
		name: e.name,
		answer: e.answer,
		fromPercent: e.answer === "never" ? null : e.from_percent,
		daySeconds: Js(e.day),
		weekSeconds: Js(e.week)
	});
	let r = (e) => e.answer === "never" ? 102 : (e.fromPercent ?? 100) + (e.answer === "above" ? .5 : 0);
	return n.sort((e, t) => r(t) - r(e) || e.name.localeCompare(t.name));
}
function Xs(e) {
	let t = e.filter((e) => (e.weekSeconds ?? 0) > 0 || (e.daySeconds ?? 0) > 0);
	return t.sort((e, t) => (t.weekSeconds ?? 0) - (e.weekSeconds ?? 0) || e.name.localeCompare(t.name)), {
		waited: t,
		rest: e.filter((e) => !t.includes(e))
	};
}
function Zs(e) {
	let t = e.zones_call?.activation_delay_s;
	return typeof t == "number" && Number.isFinite(t) && t > 0 ? t : null;
}
function Qs(e) {
	return e.found && e.value === 0;
}
function $s(e) {
	return e.some((e) => e.key === "devices" && e.value === 1);
}
function ec(e) {
	let t = e.zones_call;
	return !t || !t.zones.some((e) => e.partial) ? null : t.devices == null && t.power_w != null ? "devices" : t.power_w == null && t.devices != null ? "power" : null;
}
function tc(e, t) {
	let n = t.trim().replace(",", "."), r = Number(n);
	return n === "" || !Number.isFinite(r) || e.min != null && r < e.min || e.max != null && r > e.max ? null : r;
}
// src/thresholds-tile.ts
var nc = "vtherm-smart-boiler-vt-thresholds", rc = "/config/integrations/integration/vtherm_smart_boiler", ic = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			typed: { state: !0 },
			busy: { state: !0 },
			note: { state: !0 },
			showAll: { state: !0 }
		};
	}
	constructor() {
		super(), this.typed = {}, this.busy = !1, this.note = "", this.showAll = !1;
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	shownValue(e) {
		if (!e.found) return this.t("vt_thresholds.missing");
		if (Qs(e)) return this.t("vt_thresholds.off");
		let t = +(e.step != null && e.step < 1);
		return `${K(e.value, this.language, t)}${e.unit ? ` ${e.unit}` : ""}`;
	}
	async set(e) {
		let t = tc(e, this.typed[e.key] ?? "");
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
				this.note = this.t("vt_thresholds.failed", { message: B(e, this.hass?.language) });
			} finally {
				this.busy = !1;
			}
		}
	}
	open(e) {
		e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || (e.preventDefault(), window.history.pushState(null, "", rc), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } })));
	}
	render() {
		let e = this.installation;
		if (!this.hass || !e || e.vt_thresholds == null) return k;
		let t = qs(e, this.hass.states);
		return D`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("vt_thresholds.title")}</div>
      ${t.length ? D`<div class="rows">${t.map((e) => this.row(e))}</div>
            <p class="muted small">
              ${this.t("vt_thresholds.hint")}${$s(t) ? ` ${this.t("vt_thresholds.hint_one")}` : ""}
            </p>` : D`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? D`<p class="problem small" role="alert">${this.note}</p>` : k}
      ${this.alone(e)}
      ${this.isAdmin && !t.length ? D`<a class="small" href=${rc} @click=${(e) => this.open(e)}
            >${this.t("vt_thresholds.settings")}</a
          >` : k}
    </section>`;
	}
	duration(e) {
		if (e == null) return "—";
		let { hours: t, minutes: n } = ys(e);
		return (t ? this.t("vt_thresholds.hours", {
			hours: String(t),
			minutes: String(n).padStart(2, "0")
		}) : this.t("vt_thresholds.minutes", { minutes: String(n) })).replace(/ /g, "\xA0");
	}
	alone(e) {
		let t = Ys(e);
		if (!t.length) return k;
		let n = ec(e), { waited: r, rest: i } = Xs(t), a = this.showAll ? [...r, ...i] : r, o = String(i.length), s = Zs(e);
		return D`<div class="alone">
      <div class="label">${this.t("vt_thresholds.alone_title")}</div>
      ${a.length ? D`<ul>
            ${a.map((e) => this.aloneRow(e))}
          </ul>` : k}
      ${i.length ? D`<p class="muted small">
            ${this.t(r.length ? "vt_thresholds.alone_rest" : "vt_thresholds.alone_none_waited", { count: o })}
            <button class="more" aria-expanded=${this.showAll ? "true" : "false"} @click=${() => this.showAll = !this.showAll}>
              ${this.t(this.showAll ? "vt_thresholds.alone_show_fewer" : "vt_thresholds.alone_show_all")}
            </button>
          </p>` : k}
      <p class="muted small">${this.t("vt_thresholds.alone_hint")}</p>
      ${s == null ? k : D`<p class="muted small">${this.t("vt_thresholds.alone_delay", { delay: this.duration(s) })}</p>`}
      ${n ? D`<p class="muted small">${this.t(`vt_thresholds.alone_partial_${n}`)}</p>` : k}
    </div>`;
	}
	aloneRow(e) {
		let t = e.answer === "never" ? this.t("vt_thresholds.alone_never") : this.t(`vt_thresholds.alone_${e.answer}`, { percent: String(e.fromPercent ?? "—") }), n = e.daySeconds == null && e.weekSeconds == null ? this.t("vt_thresholds.alone_wait_unknown") : this.t("vt_thresholds.alone_wait", {
			day: this.duration(e.daySeconds),
			week: this.duration(e.weekSeconds)
		});
		return D`<li>
      <span class="name">${e.name}</span>
      <span>${t}</span>
      <span class="muted small wait">${n}</span>
    </li>`;
	}
	row(e) {
		let t = this.t(`vt_thresholds.${e.key}`), n = this.typed[e.key], r = n ?? (e.value == null ? "" : String(e.value)), i = n != null && tc(e, n) != null && tc(e, n) !== e.value;
		return D`<div class="row">
      <div class="muted small">${t}</div>
      <div class="line">
        <div class="value">${this.shownValue(e)}</div>
        ${this.isAdmin && e.found ? D`<input
              type="number"
              inputmode="decimal"
              aria-label=${this.t("vt_thresholds.new_value", { name: t })}
              min=${e.min ?? k}
              max=${e.max ?? k}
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
            </button>` : k}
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
customElements.get("vtherm-smart-boiler-vt-thresholds") || customElements.define(nc, ic);
// src/chart-slices.ts
var ac = 36e5, oc = 9e5, sc = 2e3, cc = 100, lc = 500, uc = [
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
], dc = 96, fc = 1e-6;
function pc(e) {
	return typeof e == "number" && Number.isFinite(e);
}
function mc(e) {
	let t = e.filter(([e]) => Number.isFinite(e));
	for (let e = 1; e < t.length; e++) if (t[e][0] < t[e - 1][0]) return t.sort((e, t) => e[0] - t[0]);
	return t;
}
function hc(e, t, n, r) {
	let i = Math.floor(r);
	if (!(i >= 1) || !Number.isFinite(t) || !Number.isFinite(n) || t >= n) return [];
	let a = n - t, o = (e) => e >= i ? n : t + a * e / i, s = new Float64Array(i).fill(Infinity), c = new Float64Array(i).fill(-Infinity), l = new Float64Array(i), u = new Float64Array(i), d = (e) => {
		let n = Math.min(i - 1, Math.max(0, Math.floor((e - t) / a * i)));
		for (; n > 0 && e < o(n);) n--;
		for (; n < i - 1 && e >= o(n + 1);) n++;
		return n;
	}, f = mc(e);
	for (let e = 0; e < f.length; e++) {
		let r = f[e][1], a = Math.max(f[e][0], t), p = Math.min(e + 1 < f.length ? f[e + 1][0] : n, n);
		if (!(p <= a || !pc(r))) for (let e = d(a); e < i && o(e) < p; e++) {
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
function gc(e) {
	return Number.isNaN(e) ? 1 : Math.min(sc, Math.max(1, Math.floor(e / 2)));
}
function _c(e) {
	return Number(e.toPrecision(12)) + 0;
}
function vc(e, t, n) {
	if (!(n > 0) || !Number.isFinite(n) || !Number.isFinite(t - e) || t < e) return [];
	let r = n;
	for (; (t - e) / r > cc;) r *= 10;
	let i = [], a = Math.floor(t / r + 1e-9);
	for (let t = Math.ceil(e / r - 1e-9); t <= a; t++) i.push(_c(t * r));
	return i;
}
function yc(e, t) {
	let n = Infinity, r = -Infinity;
	for (let t of e) pc(t) && (t < n && (n = t), t > r && (r = t));
	if (n > r) {
		let [e, n] = t.fallback;
		return {
			low: e,
			high: n,
			ticks: vc(e, n, t.tickStep)
		};
	}
	let i = t.round > 0 && Number.isFinite(t.round) ? t.round : 0, a = (e) => i ? Math.floor(e / i) * i : e, o = (e) => i ? Math.ceil(e / i) * i : e, s = (e) => i ? Math.round(e / i) * i : e, c = t.minSpan > 0 && Number.isFinite(t.minSpan) ? t.minSpan : 0, l = a(n), u = o(r);
	if (u - l < c) {
		let e = i ? Math.ceil(c / i - 1e-9) * i : c;
		l = Math.min(s((n + r) / 2 - e / 2), a(n)), u = Math.max(l + e, o(r));
	}
	return l = _c(l), u = _c(u), {
		low: l,
		high: u,
		ticks: vc(l, u, t.tickStep)
	};
}
var bc = /* @__PURE__ */ new Map();
function xc(e) {
	let t = e ?? "", n = bc.get(t);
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
		bc.set(t, n);
	}
	return n;
}
function Sc(e, t) {
	let n = {};
	for (let r of xc(t).formatToParts(e)) n[r.type] = Number(r.value);
	return Date.UTC(n.year, n.month - 1, n.day, n.hour, n.minute, n.second) - Math.floor(e / 1e3) * 1e3;
}
function Cc(e, t) {
	let n = Sc(e, t);
	for (let r = 0; r < 3; r++) {
		let r = Math.ceil((e + n) / ac) * ac - n, i = Sc(r, t);
		if (i === n) return r;
		n = i;
	}
	for (let n = Math.ceil(e / oc) * oc; n < e + 48 * ac; n += oc) if ((n + Sc(n, t)) % ac === 0) return n;
	return Infinity;
}
function wc(e, t, n, r, i) {
	if (!Number.isFinite(e) || !Number.isFinite(t) || e >= t || !(n > 0) || !Number.isFinite(n)) return [];
	let a = r > 0 && Number.isFinite(r) ? r : 0, o = t - e, s = n / o, c = (e) => e * ac * s >= a - fc && o / (e * ac) <= lc, l = uc.find(c) ?? uc[uc.length - 1];
	for (; !c(l) && Number.isFinite(l);) l *= 2;
	if (!Number.isFinite(l)) return [];
	let u = [], d = Cc(e, i);
	for (let e = 0; d <= t && e < 2100; e++) {
		let e = ((Math.round((d + Sc(d, i)) / ac) - dc) % l + l) % l;
		e === 0 && u.push(d);
		let t = e === 0 ? l : l - e;
		d = Cc(d + Math.max(0, t - 2) * ac + 1, i);
	}
	let f = [];
	for (let e of u) (t - e) * s < a / 2 || f.length && (e - f[f.length - 1]) * s < a - fc || f.push(e);
	return f;
}
function Tc(e, t) {
	let n = e[e.length - 1];
	if (n && n[0] === t[0] && n[1] === t[1]) return;
	let r = e[e.length - 2];
	n && r && r[1] === n[1] && n[1] === t[1] ? e[e.length - 1] = t : e.push(t);
}
function Ec(e) {
	return e.map(([e, t], n) => `${n ? "L" : "M"}${e} ${t}`).join("");
}
function Dc(e, t, n) {
	let r = (e) => e.toFixed(1), i = "", a = "", o = [], s = () => {
		if (!o.length) return;
		let e = [];
		for (let t of o) Tc(e, [r(t.x0), r(t.high)]), Tc(e, [r(t.x1), r(t.high)]);
		let t = [];
		for (let e = o.length - 1; e >= 0; e--) Tc(t, [r(o[e].x1), r(o[e].low)]), Tc(t, [r(o[e].x0), r(o[e].low)]);
		let n = e[e.length - 1];
		n[0] === t[0][0] && n[1] === t[0][1] && t.shift(), i += `${Ec([...e, ...t])}Z`;
		let s = [[r(o[0].x0), r(o[0].mean)]];
		for (let e of o) Tc(s, [r(e.middle), r(e.mean)]);
		let c = o[o.length - 1];
		Tc(s, [r(c.x1), r(c.mean)]), a += Ec(s), o = [];
	};
	for (let r of e) {
		let { low: e, high: i, mean: a } = r;
		if (!pc(e) || !pc(i) || !pc(a)) {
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
		Object.values(c).every(pc) ? o.push(c) : s();
	}
	return s(), {
		band: i,
		mean: a
	};
}
// src/timeline-card.ts
var Oc = "vtherm-smart-boiler-timeline", kc = 720, Ac = 100;
function jc(e, t, n) {
	if (!He(t)) return J(e, t, n);
	try {
		return new Intl.DateTimeFormat(t, {
			hour: "numeric",
			timeZone: n
		}).format(e);
	} catch {
		return J(e, t, n);
	}
}
var Mc = 600, Nc = {
	flow: "timeline.legend_flow",
	return: "timeline.legend_return",
	setpoint: "timeline.legend_setpoint",
	tank: "timeline.legend_dhw",
	"tank-setpoint": "timeline.legend_dhw_setpoint",
	mixed: "timeline.legend_mixed",
	"mixed-setpoint": "timeline.legend_setpoint",
	supply: "timeline.legend_flow",
	"circuit-return": "timeline.legend_return"
}, Pc = /* @__PURE__ */ new Set([
	"setpoint",
	"tank-setpoint",
	"mixed-setpoint"
]);
function Fc(e, t) {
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
var Ic = class extends A {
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
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	emit(e) {
		this.dispatchEvent(new CustomEvent("at-change", {
			detail: e,
			bubbles: !0,
			composed: !0
		}));
	}
	stepOf(e) {
		return e == null || this.to <= this.from ? kc : Math.round((e - this.from) / (this.to - this.from) * kc);
	}
	timeOf(e) {
		return e >= kc ? this.live ? null : this.to : this.from + (this.to - this.from) * e / kc;
	}
	moment(e, t) {
		return Ln(e, {
			from: this.from,
			to: this.to,
			live: this.live
		}, t, N(this.hass));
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
			e += this.speed, e >= kc ? (this.stop(), this.emit(this.timeOf(kc))) : this.emit(this.timeOf(e));
		}, Ac);
	}
	toggle(e) {
		let t = new Set(this.hiddenLines);
		t.has(e) ? t.delete(e) : t.add(e), this.hiddenLines = t;
	}
	render() {
		if (!this.installation || !this.hass) return k;
		let e = this.language, t = this.status === "loading" ? D`<p class="muted">${this.t("timeline.loading")}</p>` : this.status === "reconnecting" ? D`<p class="muted">${this.t("panel.reconnecting")}</p>` : this.status === "ready" ? this.chart(e) : D`<p class="error" role="alert">${this.t("timeline.error", { message: this.status })}</p>`;
		return D`<section class="card">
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
            ${this.playing ? D`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"></rect><rect x="14" y="5" width="4" height="14" rx="1"></rect></svg>` : D`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"></path></svg>`}
          </button>
          ${[1, 4].map((e) => D`<button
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
			H()
		];
		if (this.drawn && this.drawn.key.every((e, t) => e === r[t])) return this.drawn.drawing;
		let { from: i, to: a } = this, o = gc(n), s = e.signals, c = (n) => t[e.entities[n] ?? ""], l = (e) => s[e] ? Cn(t[s[e]]) : [], u = (e, t, n) => {
			let r = Tn(t);
			return {
				key: n ? `${e}:${n.id}` : e,
				kind: e,
				colour: n?.colour,
				celsius: t,
				shown: r,
				slices: hc(r, i, a, o)
			};
		}, d = c("control_setpoint") ? wn(c("control_setpoint")) : Cn(c("control_state"), "target"), { temperature: f, setpoint: p } = fn(e, t), m = [];
		s.flow && m.push(u("flow", l("flow"))), s.return && m.push(u("return", l("return"))), En(d) && m.push(u("setpoint", d));
		let h = [];
		s.dhw_temperature && h.push(u("tank", f)), (s.dhw_setpoint || p.length) && h.push(u("tank-setpoint", p));
		let g = {
			water: m,
			hotWater: h,
			mixing: gn(e, t, i, a, a).map((e) => {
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
		let t = this.installation, n = this.history ?? {}, { from: r, to: i } = this, a = this.plotWidth > 0 ? this.plotWidth : Mc, { water: o, hotWater: s, mixing: c } = this.drawing(t, n, a), l = this.at ?? i, u = hn(t, n, r, i, l), d = [...pn(t, n, r, i, l), ...u.filter((e) => e.recorded).map(_n)];
		if (!([
			...o,
			...s,
			...c.flatMap((e) => e.lines)
		].some((e) => En(e.celsius)) || d.some((e) => e.stretches.length || e.on != null)) || !(i > r)) return D`<p class="muted">${this.t("timeline.no_history")}</p>`;
		let f = Math.max(1, i - r), p = (e) => Math.min(100, Math.max(0, (e - r) / f * 100)), m = N(this.hass), h = wc(r, i, a, 40, m), g = i - r > 36 * un, _ = (t) => g && Je(t, m) === 0 ? Y(t, e, m) : jc(t, e, m), v = {
			from: r,
			to: i,
			width: a,
			moment: l,
			lang: e,
			marks: h,
			cursor: this.at != null || this.live ? `${p(l).toFixed(3)}%` : null
		}, y = D`<div class="rowgrid moment-row">
      <span></span>
      <div class="moment-at">
        <span class="time" data-moment-label style=${Pn(p(l))}>${this.at == null ? "" : this.moment(this.at, e)}</span>
      </div>
    </div>`, b = d.find((e) => e.key === "dhw")?.stretches ?? [], x = [];
		o.length && x.push(() => this.plotBlock("water", o, 150, v, null, b));
		for (let e of c) {
			if (!e.lines.length) continue;
			let t = u.find((t) => t.id === e.id)?.safety ?? [];
			x.push(() => this.plotBlock("circuit", e.lines, 80, v, null, t, e));
		}
		return s.length && x.push(() => this.plotBlock("hot-water", s, 80, v, null, [])), d.length && x.push(() => this.workBlock(d, v, null)), D`
      <div class="charts">
        ${x.length ? y : k}
        ${x.map((e) => e())}
        <div class="rowgrid">
          <span></span>
          <div class="axis-col">
            <input
              class="scrub"
              type="range"
              min="0"
              max=${kc}
              step="1"
              .value=${String(this.stepOf(this.at))}
              aria-label=${this.t("timeline.slider")}
              aria-valuetext=${this.at == null ? this.t("timeline.now") : this.moment(this.at, e)}
              @input=${(e) => {
			this.stop(), this.emit(this.timeOf(Number(e.target.value)));
		}}
            />
            <div class="xaxis" aria-hidden="true">
              ${h.map((e) => D`<span data-hour-mark style=${Pn(p(e))}>${_(e)}</span>`)}
            </div>
            ${this.live ? D`<div class="xaxis-now" aria-hidden="true">
                  <span class="now" data-now>${this.t("timeline.axis_now")}</span>
                </div>` : k}
          </div>
        </div>
      </div>
    `;
	}
	plotBlock(e, t, n, r, i, a, o) {
		let { from: s, to: c, width: l, moment: u, lang: d, marks: f } = r, p = t.filter((e) => !this.hiddenLines.has(e.key)), { low: m, high: h, ticks: g } = yc(p.flatMap((e) => e.slices.flatMap((e) => [e.low, e.high]).filter((e) => e != null)), Fc(e, H())), _ = Math.max(1, c - s), v = (e) => (Math.min(c, Math.max(s, e)) - s) / _ * l, y = (e) => (h - e) / (h - m) * n, b = g.map((e) => `M0 ${y(e).toFixed(1)}H${l}`).join("") + f.map((e) => `M${v(e).toFixed(1)} 0V${n}`).join(""), x = o ? this.t("timeline.chart_circuit", { name: xr(o.name, (e, t) => this.t(e, t)) }) : this.t(e === "water" ? "timeline.chart_water" : "timeline.chart_hot_water"), ee = (e) => q(Dn(e.celsius, u), d), S = (e) => this.t(Nc[e.kind]), C = (e) => e.colour == null ? "" : ` c${e.colour}`, te = o ? "safety" : "charge", ne = [...p.filter((e) => !Pc.has(e.kind)), ...p.filter((e) => Pc.has(e.kind))];
		return D`<div class="block" data-chart=${e} data-circuit=${o?.id ?? k}>
      <div class="legend" role="group" aria-label=${x}>
        ${o ? D`<span class="key title">${xr(o.name, (e, t) => this.t(e, t))}</span>` : k}
        ${t.map((e) => {
			let t = !this.hiddenLines.has(e.key);
			return D`<button
            class="entry"
            data-series=${e.key}
            aria-pressed=${t ? "true" : "false"}
            @click=${() => this.toggle(e.key)}
          >
            <i class="swatch ${e.kind}${C(e)}" aria-hidden="true"></i>
            <span class="text">
              <span class="name">${S(e)}</span>
              <span class="value">${ee(e)}</span>
            </span>
          </button>`;
		})}
        ${a.length ? D`<span class="key"><i class="swatch ${te}" aria-hidden="true"></i>${this.t(o ? "timeline.legend_safety" : "timeline.legend_dhw_charge")}</span>` : k}
      </div>
      ${i ?? k}
      <div class="rowgrid">
        <div class="yaxis" aria-hidden="true">
          ${g.map((e) => D`<span style="top: ${((h - e) / (h - m) * 100).toFixed(2)}%">${e}</span>`)}
        </div>
        <div
          class="plot"
          style="height: ${n}px"
          role="img"
          aria-label=${`${x}: ${t.map((e) => `${S(e)} ${ee(e)}`).join(", ")}`}
        >
          <svg viewBox="0 0 ${l} ${n}" preserveAspectRatio="none" aria-hidden="true">
            ${a.map(([e, t]) => {
			let r = Math.max(1, v(t) - v(e));
			return O`<rect class=${te} x=${Math.min(v(e), l - r).toFixed(1)} y="0" width=${r.toFixed(1)} height=${n}></rect>`;
		})}
            ${O`<path class="grid" d=${b}></path>`}
            ${ne.map((e) => {
			if (Pc.has(e.kind)) return O`<path class="line dashed${C(e)}" data-line=${e.key} d=${An(e.shown, s, c, m, h, l, n)}></path>`;
			let t = Dc(e.slices, v, y);
			return e.kind === "flow" ? O`<path class="band" data-line="flow-band" d=${t.band}></path><path class="line flow" data-line="flow" d=${t.mean}></path>` : O`<path class="line ${e.kind}${C(e)}" data-line=${e.key} d=${t.mean}></path>`;
		})}
          </svg>
          ${r.cursor ? D`<span class="cursor" data-moment style="left: ${r.cursor}"></span>` : k}
        </div>
      </div>
    </div>`;
	}
	workBlock(e, t, n) {
		let { from: r, to: i } = t;
		return D`<div class="block" data-chart="work">
      ${n ?? k}
      <div class="rowgrid">
        <span></span>
        <div class="lanes" role="group" aria-label=${this.t("timeline.chart_work")}>
          ${e.map((e) => {
			let t = e.circuit, n = t ? this.t("timeline.lane_mixing", { name: xr(t.name, (e, t) => this.t(e, t)) }) : this.t(`timeline.lane_${e.key}`), a = t ? t.state == null ? "—" : this.t(`mixing.short_${t.state}`) : e.on == null ? "—" : this.t(e.on ? "timeline.lane_on" : "timeline.lane_off");
			return D`<div
              class="lane ${e.key}${t ? ` c${t.colour}` : ""}"
              data-lane=${t ? `mixing:${t.id}` : e.key}
            >
              <div class="lane-name" aria-hidden="true">
                <span>${n}</span
                ><span class="lane-now ${e.on ? "on" : ""} ${t?.state === "safety" ? "alert" : ""}">${a}</span>
              </div>
              <div class="strip" role="img" aria-label=${`${n}: ${a}`}>
                ${e.stretches.map(([e, t]) => D`<span class="burn" style=${In(e, t, r, i)}></span>`)}
                ${(t?.safety ?? []).map(([e, t]) => D`<span class="burn safety" style=${In(e, t, r, i)}></span>`)}
              </div>
            </div>`;
		})}
          ${t.cursor ? D`<span class="cursor" data-moment style="left: ${t.cursor}"></span>` : k}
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
      min-width: 2px;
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
customElements.get("vtherm-smart-boiler-timeline") || customElements.define(Oc, Ic);
// src/overview.ts
var Lc = "vtherm-smart-boiler-overview", Rc = "/config/integrations/integration/vtherm_smart_boiler", zc = [
	"status",
	"schematic",
	"curve",
	"timeline",
	"modulation"
], Bc = ["timeline", "modulation"], Vc = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";
function Hc(e) {
	let t = e <= 3 ? Math.max(1, e) : Math.ceil(e / 2), n = (t) => e % t ? t - e % t + 1 : 1;
	return {
		tiles: Math.max(1, e),
		half: t,
		lastHalf: n(t),
		lastTwo: n(2)
	};
}
var Uc = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			parts: { attribute: !1 },
			range: { attribute: !1 },
			picker: { attribute: !1 },
			plain: { type: Boolean },
			history: { state: !0 },
			historyStatus: { state: !0 },
			at: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.window = [0, 0], this.live = !0, this.startUntil = 0, this.askedFor = null, this.asking = 0, this.retry = new V(this, () => this.hass?.connection), this.parts = zc, this.history = null, this.historyStatus = "loading", this.at = null, this.texts = null, this.range = I, this.picker = !1, this.plain = !1;
	}
	willUpdate(e) {
		let t = this.hass;
		t?.loadBackendTranslation && this.textsFor !== t.language && (this.textsFor = t.language, t.loadBackendTranslation("entity", Z).then((e) => this.texts = e, () => this.texts = null));
		let n = Bc.some((e) => this.parts.includes(e));
		this.hass && this.installation && n && !(this.askedFor && R(this.askedFor, this.range)) ? (this.askedFor && (this.history = null, this.historyStatus = "loading", this.at = null), this.askedFor = this.range, this.askHistory()) : e.has("hass") && this.hass && this.installation && this.history && this.live && (this.window = this.windowNow(Date.now()), this.history = yn(this.history, this.hass.states, dn(this.installation), this.window[0]));
	}
	windowNow(e) {
		if (R(this.range, I)) return [e - Qe, e];
		if (e < this.startUntil) return [this.window[0], e];
		let t = P(this.hass);
		return this.startUntil = F(e, t), [L(this.range, e, t).start, e];
	}
	async askHistory() {
		let e = this.hass, t = ++this.asking, n = Date.now(), { start: r, end: i, live: a } = L(this.range, n, P(e));
		this.window = [r, i], this.live = a, this.startUntil = F(n, P(e));
		try {
			let n = await e.callWS({
				type: "history/history_during_period",
				start_time: new Date(r).toISOString(),
				end_time: new Date(i).toISOString(),
				entity_ids: dn(this.installation),
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			});
			if (t !== this.asking) return;
			this.history = vn(n), this.historyStatus = "ready", this.retry.done("history");
		} catch (e) {
			if (t !== this.asking) return;
			if (this.retry.dropped(e, "history", () => this.askHistory())) {
				this.history || (this.historyStatus = "reconnecting");
				return;
			}
			this.historyStatus = B(e, this.hass?.language);
		}
	}
	shown() {
		let e = this.hass;
		return !e || this.at == null || !this.history ? e : {
			...e,
			states: xn(this.history, this.at, e.states)
		};
	}
	moveTo(e) {
		this.at = e, e == null && this.live && Date.now() - this.window[1] > 3e5 && this.askHistory();
	}
	showMoment(e) {
		let { start: t, end: n } = L(this.range, Date.now(), P(this.hass));
		return !this.parts.includes("timeline") || !(e >= t && e <= n) ? !1 : (this.moveTo(e), this.updateComplete.then(() => this.renderRoot?.querySelector("vtherm-smart-boiler-timeline")?.scrollIntoView?.({ block: "center" })), !0);
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	view() {
		let e = this.shown();
		return !e || !this.installation ? null : zr({
			installation: this.installation,
			states: e.states,
			language: M(e),
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state,
			reasonText: (e) => Q(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, ""),
			blockerText: (e) => Q(this.texts, "sensor", "control_state", `state_attributes.blockers.state.${e}`, "")
		});
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	open(e) {
		window.history.pushState(null, "", e), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
	}
	link(e) {
		return D`<a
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
		if (!e) return k;
		let { status: t, control: n, tiles: r } = e, i = this.at != null, a = n !== null && this.isAdmin && !i, o = this.shown(), s = n ? i ? this.t("control.replay_hint") : n.available ? this.isAdmin ? this.t("control.hint_settings") : this.t("control.admin_only") : this.t("control.unavailable") : "", c = (e) => this.parts.includes(e), l = c("schematic"), u = c("curve"), d = Hr(this.range, this.language, (e, t) => this.t(e, t));
		return D`
      ${c("status") ? this.statusPart(t, n, r, i, a, s) : k}
      ${l ? D`<div class="row single">
            <vtherm-smart-boiler-schematic
              ?plain=${this.plain}
              .hass=${o}
              .installation=${this.installation}
            ></vtherm-smart-boiler-schematic>
          </div>` : k}
      ${c("status") ? this.hotWaterPart(i) : k}
      ${u ? D`<div class="row single">
            <vtherm-smart-boiler-curve .hass=${o} .installation=${this.installation}></vtherm-smart-boiler-curve>
          </div>` : k}
      ${this.picker && Bc.some(c) ? D`<vtherm-smart-boiler-range .hass=${this.hass} .range=${this.range}></vtherm-smart-boiler-range>` : k}
      ${c("modulation") ? D`<vtherm-smart-boiler-modulation
            .hass=${o}
            .installation=${this.installation}
            .history=${this.history}
            .from=${this.window[0]}
            .to=${this.window[1]}
            .at=${this.at}
            .status=${this.historyStatus}
            .heading=${d}
            .live=${this.live}
          ></vtherm-smart-boiler-modulation>` : k}
      ${c("timeline") ? D`<vtherm-smart-boiler-timeline
            ?plain=${this.plain}
            .hass=${this.hass}
            .installation=${this.installation}
            .history=${this.history}
            .from=${this.window[0]}
            .to=${this.window[1]}
            .at=${this.at}
            .status=${this.historyStatus}
            .alone=${this.parts.length === 1}
            .heading=${d}
            .live=${this.live}
            @at-change=${(e) => this.moveTo(e.detail)}
          ></vtherm-smart-boiler-timeline>` : k}
    `;
	}
	statusPart(e, t, n, r, i, a) {
		return D`
      <section class="card hero">
        <div class="status">
          <div
            class="flame ${e.heat}"
            role="img"
            aria-label=${this.t(`status.heat_${e.heat}`)}
            title=${this.t(`status.heat_${e.heat}`)}
          >
            <svg viewBox="0 0 24 24"><path d=${Vc}></path></svg>
          </div>
          <div class="words">
            <div class="title-row">
              <h2>${e.title}</h2>
              ${r ? D`<span class="chip"
                    >${this.t("control.replay", { time: Ln(this.at, {
			from: this.window[0],
			to: this.window[1],
			live: this.live
		}, this.language, N(this.hass)) })}</span
                  >` : k}
            </div>
            ${e.detail ? D`<p>${e.detail}</p>` : k}
          </div>
        </div>
        ${t ? D`<div class="control">
              <div class="label">
                <div>${this.t("control.label")}</div>
                <div class="muted small">${a}</div>
              </div>
              <span class="pill ${t.on ? "on" : ""}" role="status">
                ${t.on ? this.t("control.on") : this.t("control.off")}
              </span>
              ${i ? D`<button class="text" @click=${() => this.open(Rc)}>
                    ${this.t("control.settings")}
                  </button>` : k}
            </div>` : k}
      </section>

      ${n.length ? D`<section class="tiles" aria-label=${this.t("panel.title")}>
            <div class="tile-grid" style=${this.tileStyle(n.length)}>
              ${n.map((e) => D`<div class="card tile">
                  <div class="tile-label">${e.label}</div>
                  <div class="tile-value">${e.value}</div>
                  <div class="muted small">${e.detail}</div>
                  ${e.link && this.isAdmin ? this.link(e.link) : k}
                </div>`)}
            </div>
            <vtherm-smart-boiler-vt-thresholds
              .hass=${this.hass}
              .installation=${this.installation}
            ></vtherm-smart-boiler-vt-thresholds>
          </section>` : k}
    `;
	}
	tileStyle(e) {
		let { tiles: t, half: n, lastHalf: r, lastTwo: i } = Hc(e);
		return `--tiles: ${t}; --half: ${n}; --last-half: ${r}; --last-two: ${i}`;
	}
	hotWaterPart(e) {
		return this.installation && Go(this.installation) ? D`<vtherm-smart-boiler-hot-water
          .hass=${this.hass}
          .states=${this.shown()?.states}
          .installation=${this.installation}
          .replay=${e}
        ></vtherm-smart-boiler-hot-water>` : k;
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
    /* Called for heat between burns: the flame in the heating colour, outlined; lit: filled, on
       a warm ground. */
    .flame.called,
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
customElements.get("vtherm-smart-boiler-overview") || customElements.define(Lc, Uc);
// src/cards.ts
var Wc = [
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
], Gc = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			load: { state: !0 }
		};
	}
	constructor() {
		super(), this.kind = Wc[0], this.requested = !1, this.retry = new V(this, () => this.hass?.connection), this.load = { kind: "loading" };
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
		kt(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
	}
	async fetchInstallation() {
		if (this.hass) try {
			let e = mt(await this.hass.callWS({ type: "vtherm_smart_boiler/installation" }));
			this.retry.done("installation"), this.load = {
				kind: "ready",
				installation: e
			};
		} catch (e) {
			if (this.retry.dropped(e, "installation", () => this.fetchInstallation())) return;
			this.load = z(e).code === "not_running" ? { kind: "not_running" } : {
				kind: "error",
				message: B(e, this.hass?.language)
			};
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	render() {
		let e = this.retry.waiting ? this.t("panel.reconnecting") : "";
		switch (this.load.kind) {
			case "loading": return D`<div class="card note">
          ${this.t("panel.loading")} ${e ? D`<div class="small">${e}</div>` : k}
        </div>`;
			case "not_running": return D`<div class="card note">${this.t("panel.not_running")}</div>`;
			case "error": return D`<div class="card note error" role="alert">${this.t("panel.error", { message: this.load.message })}</div>`;
			case "ready": return D`${e ? D`<div class="note small">${e}</div>` : k}<vtherm-smart-boiler-overview
          .parts=${[this.kind.part]}
          .hass=${this.hass}
          .installation=${this.load.installation}
          @installation-changed=${() => window.setTimeout(() => void this.fetchInstallation(), 3e3)}
        ></vtherm-smart-boiler-overview>`;
		}
		return k;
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
function Kc(e) {
	for (let e of Wc) customElements.get(e.tag) || customElements.define(e.tag, class extends Gc {
		constructor(...t) {
			super(...t), this.kind = e;
		}
		static getStubConfig() {
			return {};
		}
	});
	let t = window;
	t.customCards = t.customCards ?? [];
	for (let n of Wc) {
		if (t.customCards.some((e) => e.type === n.tag)) continue;
		let r = {
			type: n.tag,
			preview: !0
		};
		Object.defineProperties(r, {
			name: {
				enumerable: !0,
				get: () => j(e(), `cards.${n.part}`)
			},
			description: {
				enumerable: !0,
				get: () => j(e(), `cards.${n.part}_detail`)
			}
		}), t.customCards.push(r);
	}
}
Kc(() => document.documentElement.lang || navigator.language);
var qc = "vtherm-smart-boiler-dashboard-overview", Jc = "vtherm-smart-boiler-dashboard-room", Yc = "vtherm-smart-boiler-dashboard-alarms", Xc = "vtherm-smart-boiler-dashboard-boiler-now", Zc = "vtherm-smart-boiler-dashboard-day", Qc = "vtherm-smart-boiler-dashboard-burner", $c = "vtherm-smart-boiler-dashboard-use", el = "vtherm-smart-boiler-dashboard-analyses", tl = "vtherm-smart-boiler-dashboard-journal", nl = "vtherm-smart-boiler-dashboard-status", rl = "vtherm-smart-boiler-dashboard-settings", il = [
	"room",
	"outside",
	"parent",
	"unknown"
], al = 3e4, ol = 3e5, sl = 6e4, cl = /* @__PURE__ */ new Map();
function ll(e, t) {
	cl.set(e, { hiddenUntil: Date.now() + t });
}
function ul(e, t) {
	t.role === "unknown" ? ll(e, ol) : cl.set(e, { zone: t });
}
function dl(e, t = Date.now()) {
	let n = cl.get(e);
	return !(n !== void 0 && "hiddenUntil" in n && t < n.hiddenUntil);
}
function fl(e) {
	if (!(typeof e == "object" && e && il.includes(e.role) && Array.isArray(e.circuits) && Array.isArray(e.children))) throw new dt("zone");
	return e;
}
function pl(e) {
	if (!dl(e)) return { kind: "hidden" };
	let t = cl.get(e);
	return t !== void 0 && "zone" in t ? {
		kind: "zone",
		zone: t.zone
	} : { kind: "loading" };
}
function ml(e) {
	return e ? M(e) : void 0;
}
var hl = class extends A {
	static {
		this.properties = {
			thermostatId: { attribute: !1 },
			narrow: { attribute: !1 },
			shown: { state: !0 }
		};
	}
	static shownFor(e, t = Date.now()) {
		return dl(e, t);
	}
	constructor() {
		super(), this.asking = 0, this.retry = new V(this, () => this.current?.connection), this.thermostatId = "", this.narrow = !1, this.shown = { kind: "loading" };
	}
	get hass() {
		return this.current;
	}
	set hass(e) {
		let t = this.current;
		this.current = e, kt(e), (t === void 0 || ml(t) !== ml(e)) && this.requestUpdate();
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.ask(), al);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.timer !== void 0 && window.clearInterval(this.timer), this.timer = void 0;
	}
	willUpdate(e) {
		e.has("thermostatId") && (this.shown = pl(this.thermostatId)), this.current && this.thermostatId && this.askedFor !== this.thermostatId && (this.askedFor = this.thermostatId, this.ask());
	}
	async ask() {
		let e = this.current, t = this.thermostatId;
		if (!e || !t) return;
		this.asking += 1;
		let n = this.asking, r = () => n === this.asking && t === this.thermostatId;
		try {
			let n = fl(await e.callWS({
				type: `${Z}/zone`,
				vt_entry_id: t
			}));
			this.retry.done("zone"), ul(t, n), r() && (this.shown = pl(t));
		} catch (n) {
			if (this.retry.dropped(n, "zone", () => this.ask())) return;
			z(n).code === "not_running" ? (ll(t, sl), r() && (this.shown = { kind: "hidden" })) : r() && (this.shown = {
				kind: "error",
				message: B(n, ml(e))
			});
		}
	}
	t(e, t) {
		return j(ml(this.current), `dashboard.widget.room.${e}`, t);
	}
	missing() {
		return D`<span aria-label=${this.t("unavailable")}>—</span>`;
	}
	yesNo(e) {
		return e === null ? this.missing() : this.t(e ? "yes" : "no");
	}
	line(e, t) {
		return D`<div><dt>${e}</dt><dd>${t}</dd></div>`;
	}
	room(e) {
		let t = ml(this.current) ?? "en", n = e.deficit, r = n !== null && n < 0, i = (e, n) => j(t, e, n), a = e.circuits.map((e) => _o(e.name, e.control, i)).join(", ");
		return D`<dl>
      ${this.line(this.t("calling"), this.yesNo(e.calling))}
      ${this.line(this.t("counted"), this.t("yes"))}
      ${this.line(this.t("circuit"), a || this.missing())}
      ${this.line(this.t("critical"), this.yesNo(e.critical))}
      ${this.line(this.t(r ? "above" : "below"), n === null ? this.missing() : Rt(Math.abs(n), t))}
      ${this.line(this.t("window"), e.window === null ? this.missing() : this.t(`window_${e.window}`))}
    </dl>`;
	}
	content(e) {
		switch (e.role) {
			case "room": return this.room(e);
			case "outside": return D`<p class="note">${this.t(e.on_purpose ? "outside_on_purpose" : "outside")}</p>`;
			case "parent": return D`<p class="note">${this.t("parent", { names: e.children.join(", ") || "—" })}</p>`;
		}
		return k;
	}
	render() {
		let e = this.shown;
		if (e.kind === "hidden") return k;
		let t = D`<h3>${this.t("title")}</h3>`, n = ml(this.current);
		switch (e.kind) {
			case "loading": return D`${t}<p class="note">${j(n, "panel.loading")}</p>`;
			case "error": return D`${t}
          <p class="note error" role="alert">${j(n, "panel.error", { message: e.message })}</p>`;
			case "zone": return e.zone.role === "unknown" ? k : D`${t}${this.content(e.zone)}`;
		}
		return k;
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
customElements.get("vtherm-smart-boiler-dashboard-room") || customElements.define(Jc, hl);
// src/why.ts
function gl(e, t, n) {
	let r = e.t(t, n);
	return r === t ? null : r;
}
function _l(e, t) {
	let [n, r, i] = e;
	if (i === "difference" && typeof r == "number" && r < 0) {
		let e = gl(t, `why.${n}_negative`);
		if (e) return e;
	}
	return gl(t, `why.${n}`) ?? n;
}
function vl(e, t) {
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
function yl(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			day: "numeric",
			month: "short",
			hour: He(t) ? "numeric" : "2-digit",
			minute: "2-digit",
			timeZone: n
		}).format(e);
	} catch {
		return `${Y(e, t, n)} ${J(e, t, n)}`;
	}
}
function bl(e, t) {
	return e < 1e3 ? `${K(e, t, 0)} W` : `${K(e / 1e3, t, 1)} kW`;
}
function xl(e, t, n = []) {
	let [r, i, a] = e;
	if (i == null) return "—";
	let o = t.language;
	switch (a) {
		case "temperature": return typeof i == "number" ? q(i, o) : "—";
		case "difference": return typeof i == "number" ? Rt(i < 0 && gl(t, `why.${r}_negative`) ? -i : i, o) : "—";
		case "duration": return typeof i == "number" ? vl(i, t) : "—";
		case "percent": return typeof i == "number" ? `${K(i, o, 0)} %` : "—";
		case "moment": return typeof i == "number" ? yl(i * 1e3, o, t.timeZone) : "—";
		case "count": return typeof i == "number" ? K(i, o, 0) : "—";
		case "power": return typeof i == "number" ? bl(i, o) : "—";
		case "code": return typeof i == "string" ? gl(t, `why.${r}_${i}`) ?? i : "—";
		case "rows": {
			let e = new Map(n.map((e) => [e.key, e.label || e.key]));
			return Array.isArray(i) ? i.map((t) => e.get(t) ?? t).join(", ") : "—";
		}
		default: return String(i);
	}
}
function Sl(e) {
	let t = e.facts.filter(([e]) => e.startsWith("rule_"));
	return {
		told: e.facts.filter(([e]) => !e.startsWith("rule_")),
		rule: t
	};
}
function Cl(e) {
	let t = [];
	for (let n of e.rows) for (let [e] of n.facts) t.includes(e) || t.push(e);
	return t;
}
function wl(e) {
	return Cl({
		facts: [],
		rows: e.starts ?? []
	}).filter((e) => e !== "at");
}
function Tl(e, t) {
	let n = El(e, "at")?.[1];
	return typeof n == "number" ? J(n * 1e3, t.language, t.timeZone) : e.key;
}
function El(e, t) {
	return e.facts.find(([e]) => e === t);
}
var Dl = /* @__PURE__ */ new Set([
	"window",
	"window_pausing",
	"window_hold",
	"window_hold_pausing",
	"raised",
	"not_trusted"
]);
function Ol(e) {
	let t = El(e, "status")?.[1];
	return typeof t == "string" && Dl.has(t);
}
function kl(e, t) {
	let n = e.at * 1e3;
	return n <= t && t - n <= 864e5;
}
function Al(e) {
	return `${e.at}|${e.kind}|${e.subject ?? ""}|${(e.reasons ?? []).join(",")}`;
}
// src/journal-view.ts
var jl = "vtherm-smart-boiler-journal", Ml = 6e4, Nl = 100, Pl = 12, Fl = 1e3, Il = 64, Ll = class extends A {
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
		super(), this.optionTextsFor = "", this.retry = new V(this, () => this.hass?.connection), this.now = Date.now(), this.texts = null, this.chart = !0, this.answer = null, this.error = "", this.range = I, this.zoom = null, this.groups = new Set(Bn), this.hovered = "", this.selection = null, this.limit = Nl, this.unfolded = /* @__PURE__ */ new Set(), this.optionTexts = null;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchJournal(), Ml);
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
		e?.loadBackendTranslation && this.optionTextsFor !== e.language && (this.optionTextsFor = e.language, e.loadBackendTranslation("options", Z).then((e) => this.optionTexts = e, () => this.optionTexts = null));
	}
	async fetchJournal() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/journal" });
			pt(e, "entries"), this.answer = e, this.now = Date.now(), this.error = "", this.retry.done("journal");
		} catch (e) {
			if (this.retry.dropped(e, "journal", () => this.fetchJournal())) return;
			this.error = this.t("journal.error", { message: B(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	known(e, t) {
		let n = this.t(e, t);
		return n === e ? null : n;
	}
	get language() {
		return M(this.hass);
	}
	shownWindow() {
		if (this.zoom) return this.zoom;
		let { start: e, end: t } = L(this.range, this.now, P(this.hass), 14);
		return [e, t];
	}
	pickRange(e) {
		(!R(e, this.range) || this.zoom) && (this.range = e, this.zoom = null, this.limit = Nl, this.now = Date.now());
	}
	toggle(e) {
		let t = new Set(this.groups);
		t.has(e) ? t.delete(e) : t.add(e), this.groups = t, this.limit = Nl;
	}
	reasons(e) {
		return (e ?? []).map((e) => Q(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, e)).join(", ");
	}
	alarmName(e) {
		let t = e ?? "", n = this.hass?.states[this.installation?.entities[t] ?? ""]?.attributes.friendly_name;
		return Q(this.texts, "binary_sensor", t, "name", typeof n == "string" ? n : t);
	}
	finding(e, t) {
		return t ? this.known(`why.finding_${t}`) ?? (Q(this.texts, "binary_sensor", e ?? "", `state_attributes.status.state.${t}`, "") || t) : null;
	}
	about(e) {
		return e ? this.known(`journal.about_${e}`) : null;
	}
	water(e) {
		return q(e, this.language);
	}
	circuitName(e) {
		let t = this.installation?.circuits, n = Array.isArray(t) ? t.find((t) => t?.id === e) : void 0;
		return n && typeof n.name == "string" && n.name.trim() ? _o(n.name, n.control, (e, t) => this.t(e, t)) : typeof e == "string" && e.trim() ? e : this.t("journal.mixing_circuit_unknown");
	}
	ofCircuit(e, t) {
		return this.t("journal.mixing_circuit", {
			circuit: this.circuitName(e),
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
		for (let n of Kn) {
			let r = t(`component.${Z}.options.step.${n}.data.${e}`);
			if (r) return r;
		}
		return "";
	}
	changeText(e) {
		let t = qn(e.field, (e) => this.known(`journal.section_${e}`), (e) => this.optionLabel(e));
		if (e.redacted) return this.t("journal.change_redacted", { field: t });
		let n = {
			t: (e) => this.t(e),
			language: this.language
		};
		return this.t("journal.change", {
			field: t,
			before: Gn(e.before, e.unit, n),
			after: Gn(e.after, e.unit, n)
		});
	}
	entryText(e) {
		switch (e.kind) {
			case "call_off": {
				let t = e.reasons?.[0], n = t ? Q(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${t}`, t) : "";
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
				let t = e.since == null ? null : yl(e.since * 1e3, this.language, N(this.hass)), n = e.cause === "still_on" ? t ? this.t("journal.still_on_since", { since: t }) : this.t("journal.still_on") : this.t(e.level === "warning" ? "journal.raised_warning" : "journal.raised_alarm"), r = this.finding(e.subject, e.reasons?.[0]) ?? this.about(e.subject);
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
				let r = e.was_reason, i = e.reasons?.[0];
				if (r !== i) {
					let t = (t) => this.finding(e.subject, t) ?? this.t("journal.no_finding");
					n.push(this.t("journal.changed", {
						from: t(r),
						to: t(i)
					}));
				}
				return {
					title: this.alarmName(e.subject),
					detail: n.join(" · ") || this.t("journal.changed_plain")
				};
			}
			case "alarm_off": {
				let t = e.cause ? this.known(`journal.ended_${e.cause}`) : null, n = typeof e.duration == "number" ? this.t("journal.lasted", { duration: vl(e.duration, this.words) }) : "", r = this.finding(e.subject, e.reasons?.[0]);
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
				let t = this.t(e.subject === "page" ? "journal.settings_page" : "journal.settings"), n = Wn(e), r = (e.reasons ?? []).map((e) => this.known(`journal.section_${e}`) ?? e);
				if (n?.length) {
					let e = n.slice(0, Pl).map((e) => this.changeText(e));
					return n.length > Pl && e.push(this.t("journal.changes_more", { count: String(n.length - Pl) })), {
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
				let t = typeof e.since == "number" && Number.isFinite(e.since) ? e.since : null, n = this.seconds(e.duration), r = t == null ? null : this.seconds(e.at - t), i = e.cause ?? "", a = this.known(`journal.request_end_${i}`, { waited: r == null ? "—" : vl(r, this.words) }) ?? i, o = i === "charge_started" && n != null ? this.t("journal.lasted", { duration: vl(n, this.words) }) : "", s = t == null ? "" : this.t("journal.asked_at", { time: yl(t * 1e3, this.language, N(this.hass)) });
				return {
					title: this.t("journal.hot_water_request_end"),
					detail: [o ? `${a} ${o}` : a, s].filter(Boolean).join(" · ")
				};
			}
			case "interface_restart": {
				let t = this.seconds(e.duration);
				return {
					title: this.t("journal.interface_restart"),
					detail: t == null ? this.t("journal.commands_not_sent") : this.t("journal.commands_again", { duration: vl(t, this.words) })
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
			default: return {
				title: this.t(`journal.${e.kind}`),
				detail: this.reasons(e.reasons)
			};
		}
	}
	get words() {
		return {
			language: this.language,
			timeZone: N(this.hass),
			t: (e, t) => this.t(e, t)
		};
	}
	toggleWhy(e) {
		let t = Al(e), n = new Set(this.unfolded);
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
		let r = this.words, { told: i, rule: a } = Sl(t), o = Cl(t), s = t.starts ?? [], c = wl(t), l = (e) => e.map((e) => D`<tr>
          <th scope="row">${_l(e, r)}</th>
          <td>${xl(e, r, t.rows)}</td>
        </tr>`);
		return D`<div class="why" id=${n}>
      <table class="facts">
        <tbody>
          ${l(i)}
        </tbody>
      </table>
      ${t.rows.length ? D`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.rooms")}>
            <table class="rooms">
              <caption>
                ${this.t("why.rooms")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.room")}</th>
                  ${o.map((e) => D`<th scope="col">${this.t(`why.${e}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${t.rows.map((e) => D`<tr class=${Ol(e) ? "out" : ""}>
                    <th scope="row">${e.label || e.key}</th>
                    ${o.map((n) => {
			let i = El(e, n);
			return D`<td class=${n}>${i ? xl(i, r, t.rows) : "—"}</td>`;
		})}
                  </tr>`)}
              </tbody>
            </table>
          </div>` : k}
      ${t.cut ? D`<p class="muted small">${this.t("why.cut", { count: String(t.cut) })}</p>` : k}
      ${s.length ? D`<div class="scroll" tabindex="0" role="region" aria-label=${this.t("why.starts")}>
            <table class="rooms starts">
              <caption>
                ${this.t("why.starts")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">${this.t("why.at")}</th>
                  ${c.map((e) => D`<th scope="col">${this.t(`why.${e}`)}</th>`)}
                </tr>
              </thead>
              <tbody>
                ${s.map((e) => D`<tr>
                    <th scope="row">${Tl(e, r)}</th>
                    ${c.map((t) => {
			let n = El(e, t);
			return D`<td class=${t}>${n ? xl(n, r) : "—"}</td>`;
		})}
                  </tr>`)}
              </tbody>
            </table>
          </div>` : k}
      ${t.starts_cut ? D`<p class="muted small">${this.t("why.starts_cut", { count: String(t.starts_cut) })}</p>` : k}
      ${a.length ? D`<table class="facts rule">
            <caption>
              ${this.t("why.rule")}
            </caption>
            <tbody>
              ${l(a)}
            </tbody>
          </table>` : k}
      ${this.chart && kl(e, Date.now()) ? D`<button class="link to-chart" @click=${() => this.showOnChart(e)}>${this.t("why.show_on_chart")}</button>` : k}
    </div>`;
	}
	when(e) {
		let t = e.at * 1e3, n = N(this.hass);
		return `${Y(t, this.language, n)} ${J(t, this.language, n)}`;
	}
	share(e, [t, n]) {
		return (e - t) / (n - t) * 100;
	}
	spanStyle(e, t) {
		return In(e.start, e.end, t[0], t[1]);
	}
	marker(e, t, n) {
		let { title: r, detail: i } = this.entryText(e);
		return D`<span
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
		r - n >= .02 && a - i >= 6e5 && (this.zoom = [i, a], this.limit = Nl);
	}
	lanes(e, t) {
		let [n, r] = t, i = e.filter((e) => e.at * 1e3 >= n && e.at * 1e3 <= r), a = Zn(e, n, r), o = Xn(e, n, r), s = $n(e, n, r), c = [...new Set(s.map((e) => e.subject))].sort(), l = Math.max(1, Math.min(4, c.length)), u = er(e, n, r), [d, f] = rr(u), p = (e) => (e - n) / (r - n) * Fl, m = (e) => 60 - (e - d) / (f - d) * 56, h = "", g = null;
		for (let [e, t] of u) t == null ? g = null : (h += g == null ? `M${p(e).toFixed(1)},${m(t).toFixed(1)}` : `H${p(e).toFixed(1)}V${m(t).toFixed(1)}`, g = t);
		let _ = this.offsetWidth > 0 && this.offsetWidth < 600, v = nr(n, r, this.language, _, N(this.hass)), y = this.selection, b = i.filter((e) => this.groups.has(Hn(e)));
		return D`<div class="chart">
      <div class="labels" aria-hidden="true">
        <div class="label lane-control">${this.t("journal.lane_control")}</div>
        <div class="label lane-call">${this.t("journal.lane_call")}</div>
        <div class="label lane-water">
          ${this.t("journal.lane_water")}
          <span class="muted small"
            >${K(jt(d), this.language, 0)}–${q(f, this.language, 0)}</span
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
        ${v.map((e) => D`<span class="grid" style="left: ${this.share(e.t, t).toFixed(3)}%"></span>`)}
        <div class="track lane-control">
          ${a.map((e) => D`<span class="span control ${e.open ? "open" : ""}" style=${this.spanStyle(e, t)}></span>`)}
          ${this.groups.has("control") ? i.filter((e) => Hn(e) === "control").map((e) => this.marker(e, t, e.kind)) : k}
        </div>
        <div class="track lane-call">
          ${o.map((e) => D`<span class="span call" style=${this.spanStyle(e, t)}></span>`)}
          ${this.groups.has("call") ? i.filter((e) => e.kind === "hot_water_request" || e.kind === "hot_water_request_end").map((e) => this.marker(e, t, e.kind === "hot_water_request" ? "request" : "request end")) : k}
        </div>
        <div class="track lane-water">
          <svg viewBox="0 0 ${Fl} ${Il}" preserveAspectRatio="none" aria-hidden="true">
            ${h ? O`<path class="water" d=${h}></path>` : k}
          </svg>
          ${this.groups.has("water") ? i.filter((e) => e.kind === "circuit_need").map((e) => this.marker(e, t, "need")) : k}
          ${this.groups.has("water") ? i.filter((e) => e.kind === "mixing_target").map((e) => this.marker(e, t, "mixing")) : k}
        </div>
        <div class="track lane-alarm" style="height: ${l * 12 + 12}px">
          ${s.map(({ subject: e, level: n, span: r }) => {
			let i = Math.min(l - 1, c.indexOf(e));
			return D`<span
              class="span alarm ${n}"
              style="${this.spanStyle(r, t)}; top: ${6 + i * 12}px"
              title=${this.alarmName(e)}
            ></span>`;
		})}
        </div>
        <div class="track lane-settings">
          ${this.groups.has("settings") ? i.filter((e) => e.kind === "settings").map((e) => this.marker(e, t, "settings")) : k}
        </div>
        ${y ? D`<span
              class="selection"
              style="left: ${(Math.min(...y) * 100).toFixed(3)}%; width: ${(Math.abs(y[1] - y[0]) * 100).toFixed(3)}%"
            ></span>` : k}
      </div>
      <div></div>
      <div class="xaxis" aria-hidden="true">
        ${v.map((e) => D`<span class="tick" style=${Pn(this.share(e.t, t))}>${e.label}</span>`)}
      </div>
    </div>`;
	}
	render() {
		if (!this.hass || !this.installation) return k;
		let e = this.answer, t = e?.entries ?? [], n = this.shownWindow(), r = tr(t, n[0], n[1], this.groups), i = new Map(Bn.map((e) => [e, 0]));
		for (let e of t) {
			let t = e.at * 1e3;
			t >= n[0] && t <= n[1] && i.set(Hn(e), (i.get(Hn(e)) ?? 0) + 1);
		}
		let a = this.language, o = this.zoom ? this.t("journal.zoomed", {
			from: `${Y(n[0], a, N(this.hass))} ${J(n[0], a, N(this.hass))}`,
			to: `${Y(n[1], a, N(this.hass))} ${J(n[1], a, N(this.hass))}`
		}) : "";
		return D`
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
          ${this.zoom ? D`${o} <button class="link" @click=${() => this.zoom = null}>${this.t("journal.unzoom")}</button>` : this.t("journal.hint", {
			days: String(e?.days ?? 14),
			max: K(e?.max ?? 2e3, a, 0)
		})}
        </p>
        ${this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k}
        ${this.error ? D`<p class="error" role="alert">${this.error}</p>` : e ? D`${this.lanes(t, n)}
                <p class="hover small" aria-live="polite">${this.hovered || "\xA0"}</p>` : k}
      </section>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.list")}</h3>
          <div class="filters" role="group" aria-label=${this.t("journal.filter")}>
            ${Bn.map((e) => D`<button
                class="chip ${e} ${this.groups.has(e) ? "on" : ""}"
                aria-pressed=${this.groups.has(e) ? "true" : "false"}
                @click=${() => this.toggle(e)}
              >
                <i class="dot ${e}"></i>${this.t(`journal.group_${e}`)}
                <span class="count">${i.get(e) ?? 0}</span>
              </button>`)}
          </div>
        </div>
        ${e ? r.length === 0 ? D`<p class="muted">${this.t("journal.empty")}</p>` : D`<ol class="list">
                ${r.slice(0, this.limit).map((e, t) => {
			let { title: n, detail: r } = this.entryText(e), i = Hn(e), a = e.kind === "alarm_on" || e.kind === "alarm_changed" ? e.level === "warning" ? "warning" : "alarm" : "", o = e.why, s = o != null && this.unfolded.has(Al(e)), c = `why-${t}`, l = D`<span>${n}</span>
                    ${r ? D`<span class="muted small">${r}</span>` : k}`;
			return D`<li class="item">
                    <time class="muted small" datetime=${(/* @__PURE__ */ new Date(e.at * 1e3)).toISOString()}>${this.when(e)}</time>
                    <i class="dot ${i} ${a} ${e.kind === "alarm_off" ? "cleared" : ""}" aria-hidden="true"></i>
                    <span class="what">
                      ${o ? D`<button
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
                      ${o && s ? this.whyPart(e, o, c) : k}
                    </span>
                  </li>`;
		})}
              </ol>
              ${r.length > this.limit ? D`<button class="more" @click=${() => this.limit += Nl}>
                    ${this.t("journal.more", { count: String(r.length - this.limit) })}
                  </button>` : k}` : k}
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
      height: ${Il}px;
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
customElements.get("vtherm-smart-boiler-journal") || customElements.define(jl, Ll);
// node_modules/@vtherm/dashboard-sdk/dist/ha-controls.js
var Rl = [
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
], zl = /* @__PURE__ */ new Set([
	"ha-progress-button",
	"ha-list-base",
	"ha-list-item-button"
]), Bl = () => Rl.filter((e) => !zl.has(e)), Vl = ["ha-spinner", "ha-circular-progress"], Hl = [
	"home-assistant",
	"home-assistant-main",
	"partial-panel-resolver"
], Ul;
function Wl(e = customElements) {
	let t = [...Rl, ...Vl], n = Object.fromEntries(t.map((t) => [t, e.get(t) !== void 0]));
	return {
		loaded: n["ha-selector"],
		defined: n,
		spinner: Vl.find((e) => n[e])
	};
}
var Gl = (e) => Bl().every((t) => e.defined[t]) && e.spinner !== void 0, Kl = (e) => new Promise((t) => setTimeout(t, e));
async function ql(e) {
	try {
		let t = document.createElement("partial-panel-resolver");
		if (typeof t.getRoutes != "function") return;
		await t.getRoutes([{
			component_name: "config",
			url_path: "a"
		}]).routes?.a?.load?.(), await e.whenDefined("ha-panel-config"), await document.createElement("ha-panel-config").routerOptions?.routes?.automation?.load?.();
	} catch {}
}
async function Jl(e, t) {
	let n = Wl(e);
	if (Gl(n) || !Hl.some((t) => e.get(t) !== void 0)) return n;
	let r = Bl().filter((e) => !n.defined[e]), i = Promise.all(r.map((t) => e.whenDefined(t)));
	return await Promise.race([i, Kl(t)]), Wl(e).loaded || (await ql(e), await Promise.race([e.whenDefined("ha-selector"), Kl(t / 2)])), Wl(e);
}
function Yl(e = {}) {
	return Ul ??= Jl(e.registry ?? customElements, e.timeout ?? 1e4), Ul;
}
// src/dashboard/settings-status.ts
var Xl = Symbol.for("vtherm_smart_boiler.settings.status");
function Zl(e) {
	globalThis[Xl] = e;
}
// src/settings.ts
var Ql = "vtherm_smart_boiler/settings", $l = "vtherm_smart_boiler/settings/save", eu = "level", tu = "level", nu = "advanced", ru = "simple", iu = "add_circuit", au = [
	{
		id: "boiler",
		items: [
			eu,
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
			iu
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
function ou(e) {
	return au.find((t) => t.items.some((t) => typeof t == "string" ? t === e : t.test(e)))?.id ?? "other";
}
function su(e) {
	return au.map((t) => {
		let n = e.filter((e) => ou(e.item) === t.id), r = n.filter((e) => e.item !== iu), i = "ok";
		return r.some((e) => e.state === "missing") ? i = "missing" : (r.length === 0 || r[0].state === "off") && (i = "off"), {
			id: t.id,
			items: n,
			state: i
		};
	}).filter((e) => e.id !== "other" || e.items.length > 0);
}
function cu(e) {
	return e.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
}
function lu(e, t, n) {
	let r = cu(n);
	return !r || cu(e.label).includes(r) ? t.fields : t.fields.filter((e) => cu(`${e.label} ${e.helper}`).includes(r));
}
function uu(e, t) {
	return e.forms.some((n) => lu(e, n, t).length > 0) || cu(e.label).includes(cu(t));
}
function du(e) {
	let t = {};
	for (let n of e) {
		t[n.item] = {};
		for (let e of n.forms) t[n.item][e.step_id] = { ...e.values };
	}
	return t;
}
function fu(e, t) {
	let n = (e) => e == null || e === "";
	return n(e) && n(t) ? !0 : JSON.stringify(e) === JSON.stringify(t);
}
function pu(e, t, n) {
	return t ? e.fields.some((e) => !fu(t[e.name], (n ?? {})[e.name])) : !1;
}
function mu(e, t, n) {
	return e.filter((e) => e.forms.some((r) => pu(r, t[e.item]?.[r.step_id], n[e.item]?.[r.step_id]))).map((e) => e.item);
}
function hu(e, t) {
	let n = {};
	for (let r of e.forms) {
		let i = t[e.item]?.[r.step_id] ?? {};
		n[r.step_id] = Object.fromEntries(r.fields.map((e) => [e.name, i[e.name] ?? null]));
	}
	return n;
}
function gu(e) {
	return Object.fromEntries(e.map((e) => [e.item, Object.fromEntries(e.forms.map((e) => [e.step_id, e.fields.map((e) => e.name)]))]));
}
function _u(e, t, n) {
	let r = e[t]?.[n.step_id] ?? [], i = [...r, ...n.fields.map((e) => e.name).filter((e) => !r.includes(e))];
	return {
		...e,
		[t]: {
			...e[t] ?? {},
			[n.step_id]: i
		}
	};
}
function vu(e) {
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
function yu(e, t) {
	let n = e.forms.findIndex((e) => e.step_id === t.step_id), r = n < 0 ? [...e.forms, t] : e.forms.map((e, r) => r === n ? t : e);
	return {
		...e,
		forms: r
	};
}
function bu(e, t) {
	let n = e.form?.step_id;
	return n && t.some((e) => e.item === n) ? n : e.item;
}
function xu(e) {
	let t = e.filter((e) => e.item !== "add_circuit" && e.state === "missing");
	return t.length === 0 ? { kind: "complete" } : {
		kind: "incomplete",
		missing: t.reduce((e, t) => e + Math.max(1, t.missing), 0)
	};
}
// src/settings-view.ts
var Su = class extends A {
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
		this.hass && !this.requested && (this.requested = !0, Yl().then((e) => {
			this.controls = e.loaded ? "loaded" : "missing";
		}), this.fetch());
	}
	t(e, t) {
		return j(this.hass?.language, `settings.${e}`, t);
	}
	async fetch(e, t = !1) {
		let n = this.hass;
		if (n) try {
			let r = await n.callWS({
				type: Ql,
				language: n.language,
				...e ? { level: e } : {}
			});
			this.apply(r, t), this.load = { kind: "ready" };
		} catch (e) {
			this.load = z(e).code === "not_configured" ? { kind: "not_configured" } : {
				kind: "error",
				message: B(e, n.language)
			};
		}
	}
	apply(e, t) {
		this.view = e;
		let n = du(e.items);
		if (this.seen = gu(e.items), !t) this.read = n, this.drafts = du(e.items), Zl(xu(e.items));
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
		let e = new Set(mu(this.items, this.drafts, this.read));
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
		let e = this.drafts[eu]?.[eu]?.[tu];
		return typeof e == "string" ? e : this.view?.level ?? "simple";
	}
	async setAdvanced(e) {
		let t = e ? nu : ru;
		this.setValue(eu, eu, tu, t), await this.fetch(t === this.view?.stored_level ? void 0 : t, !0);
	}
	discard() {
		this.view && (this.shownByStop.clear(), this.confirmations = {}, this.pending = void 0, this.note = void 0, this.view.level === this.view.stored_level ? (this.items = this.view.items, this.drafts = du(this.view.items), this.seen = gu(this.view.items)) : this.fetch());
	}
	discardItem(e) {
		let t = this.view?.items.find((t) => t.item === e);
		this.shownByStop.delete(e), this.items = this.items.map((n) => n.item === e && t ? t : n), t && (this.seen = {
			...this.seen,
			...gu([t])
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
		let n = Object.fromEntries(this.items.filter((e) => t.includes(e.item)).map((e) => [e.item, hu(e, this.drafts)]));
		try {
			let t = Object.fromEntries(Object.keys(n).map((e) => [e, this.seen[e] ?? {}])), r = await e.callWS({
				type: $l,
				language: e.language,
				sections: n,
				seen: t,
				confirm: this.confirmations
			});
			r.saved ? this.saved() : this.stopped(r.stop);
		} catch (t) {
			this.note = {
				kind: "error",
				text: B(t, e.language)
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
		let t = bu(e, this.items), n = {
			item: this.label(t),
			text: e.text ?? ""
		};
		if (e.form && (e.kind === "errors" || e.kind === "warning" || e.kind === "more") && t) {
			this.place(t, e.form), this.note = {
				kind: e.kind === "more" ? "info" : "error",
				text: this.t(`stop.${e.kind}`, n),
				item: t,
				...e.kind === "warning" ? {
					action: "keep",
					token: e.form.token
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
		this.items = this.items.map((n) => n.item === e ? yu(n, t) : n), this.seen = _u(this.seen, e, t);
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
		e.action === "keep" && e.token ? (this.confirmations = {
			...this.confirmations,
			[e.token]: {}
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
		if (e.selector?.entity && typeof t == "string") {
			let e = this.hass?.states[t]?.attributes.friendly_name;
			return typeof e == "string" ? e : t;
		}
		let r = e.selector?.number?.unit_of_measurement;
		return r ? `${String(t)} ${r}` : String(t);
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
		return !t && !n.length ? k : D`<div class="texts">
      ${t ? D`<h4>${t}</h4>` : k}
      ${n.map((e) => {
			let t = [], n = e;
			for (let e = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(n); e; e = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(n)) {
				t.push(n.slice(0, e.index));
				let r = /^https?:\/\//.test(e[2]);
				t.push(r ? D`<a href=${e[2]} target="_blank" rel="noreferrer">${e[1]}</a>` : e[1]), n = n.slice(e.index + e[0].length);
			}
			return t.push(n), D`<p class="description">${t}</p>`;
		})}
    </div>`;
	}
	field(e, t, n, r) {
		let i = e.errors[t.name], a = i ? e.error_texts[t.name] ?? i : void 0, o = vu(t), s = this.controls === "loaded" && o !== void 0;
		return D`<div class="field" data-field=${t.name}>
      ${s ? D`<ha-selector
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
          ></ha-selector>` : D`<div class="readonly">
            <span class="label">${t.label}</span>
            <span class="value">${this.valueText(t, n[t.name])}</span>
            ${t.helper ? D`<span class="helper">${t.helper}</span>` : k}
          </div>`}
      ${a ? D`<p class="error" role="alert">${a}</p>` : k}
    </div>`;
	}
	form(e, t) {
		let n = this.drafts[e.item]?.[t.step_id] ?? {}, r = lu(e, t, this.query), i = new Set(t.fields.map((e) => e.name)), a = Object.entries(t.errors).filter(([e]) => !i.has(e)), o = t.title && t.title !== e.label && !/^circuit_\d+$/.test(e.item);
		return D`<div class="form" data-step=${t.step_id}>
      ${this.text(this.query ? "" : t.description, o ? t.title : void 0)}
      ${a.map(([e, n]) => D`<p class="error" role="alert">${t.error_texts[e] ?? n}</p>`)}
      ${r.map((r) => this.field(t, r, n, (n, r) => this.setValue(e.item, t.step_id, n, r)))}
    </div>`;
	}
	noteView(e) {
		return D`<div class="note ${e.kind}" role=${e.kind === "error" ? "alert" : "status"}>
      <span>${e.text}</span>
      ${e.action && this.controls === "loaded" ? D`<ha-button data-action=${e.action} @click=${() => this.run(e)}>${this.t(e.action)}</ha-button>` : k}
    </div>`;
	}
	confirmation(e) {
		let t = e.values;
		return D`<div class="confirm" data-confirm role="alertdialog" aria-label=${e.form.title}>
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
		let n = this.opened.has(e.item) || this.query.trim() !== "", r = e.item === "add_circuit" || e.state === "ok" ? k : D`<span class="badge ${e.state}"
            >${e.state === "missing" && e.missing ? this.t("missing_count", { count: String(e.missing) }) : this.t(`state.${e.state}`)}</span
          >`, i = this.note?.item === e.item ? this.note : void 0, a = this.pending?.item === e.item ? this.pending : void 0;
		return D`<div class="item" data-item=${e.item}>
      <button class="head" aria-expanded=${n ? "true" : "false"} @click=${() => this.toggle(e.item)}>
        <span class="title">${this.itemLabel(e)}</span>
        ${t.has(e.item) ? D`<span class="badge changed">${this.t("changed")}</span>` : k} ${r}
        <span class="summary">${this.summary(e)}</span>
      </button>
      ${i ? this.noteView(i) : k}
      ${n ? D`<div class="body">
            ${e.forms.length ? e.forms.map((t) => this.form(e, t)) : D`<p class="description">${this.t("asks_nothing")}</p>`}
            ${a ? this.confirmation(a) : k}
          </div>` : k}
    </div>`;
	}
	toolbar() {
		let e = this.levelShown() === nu, t = this.items.some((e) => e.item === eu);
		return D`<div class="toolbar card">
      <input
        type="search"
        .value=${this.query}
        placeholder=${this.t("search")}
        aria-label=${this.t("search")}
        @input=${(e) => {
			this.query = e.target.value;
		}}
      />
      ${this.controls === "loaded" && t ? D`<label class="switch">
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
          </label>` : k}
    </div>`;
	}
	saveBar(e) {
		let t = this.note && !this.items.some((e) => e.item === this.note?.item) ? this.note : void 0, n = this.pending && this.pending.item === null ? this.pending : void 0, r = e.map((e) => this.label(e)).join(", ");
		return !n && !t && !e.length && this.controls !== "loaded" ? k : D`<div class="save-bar card">
      ${n ? this.confirmation(n) : k} ${t ? this.noteView(t) : k}
      ${e.length ? D`<p class="changes">${this.t("changed_sections", {
			count: String(e.length),
			names: r
		})}</p>` : k}
      ${this.controls === "loaded" ? D`<div class="actions">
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
          </div>` : k}
    </div>`;
	}
	render() {
		switch (this.load.kind) {
			case "loading": return D`<p class="card banner note">${this.t("loading")}</p>`;
			case "not_configured": return D`<p class="card banner note">${this.t("not_configured")}</p>`;
			case "error": return D`<p class="card banner note error" role="alert">${this.t("error", { message: this.load.message })}</p>`;
		}
		let e = this.changed(), t = new Set(e), n = this.query.trim(), r = su(this.items.map((e) => ({
			...e,
			label: this.itemLabel(e)
		}))).map((e) => ({
			...e,
			shown: n ? e.items.filter((e) => uu(e, n)) : e.items
		})).filter((e) => !n || e.shown.length > 0);
		return D`
      ${this.toolbar()}
      ${this.controls === "missing" ? D`<p class="card banner note warning">${this.t("no_controls")}</p>` : k}
      ${this.view?.hidden_advanced && this.levelShown() !== "advanced" ? D`<p class="card banner note">${this.t("hidden_advanced")}</p>` : k}
      ${n && r.length === 0 ? D`<p class="card banner note">${this.t("no_match", { query: n })}</p>` : k}
      ${r.map((e) => D`<section class="group card" data-group=${e.id} data-state=${e.state}>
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
customElements.get("vtherm-smart-boiler-dashboard-settings") || customElements.define(rl, Su);
// src/status-view.ts
var Cu = "vtherm-smart-boiler-status", wu = [[
	"loss_coefficient",
	"reset_loss_coefficient",
	3
], [
	"heating_threshold",
	"reset_heating_threshold",
	1
]], Tu = {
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
}, Eu = class extends A {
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
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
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
		return Q(this.texts, e, t, "name", typeof n == "string" ? n : t);
	}
	moreInfo(e) {
		e && this.dispatchEvent(new CustomEvent("hass-more-info", {
			detail: { entityId: e },
			bubbles: !0,
			composed: !0
		}));
	}
	number(e, t) {
		return K(e, this.language, t);
	}
	get format() {
		return {
			t: (e, t) => this.t(e, t),
			number: (e, t) => this.number(e, t),
			temperature: (e) => q(W(e), this.language, 0)
		};
	}
	diagnosisCard() {
		let e = this.entity("verdict");
		if (!e) return k;
		let t = e.state, n = [
			"fine",
			"worth_a_look",
			"not_enough_data"
		].includes(t), r = n ? Q(this.texts, "sensor", "verdict", `state.${t}`, this.hass?.formatEntityState?.(e) ?? t) : this.t("checks.not_known"), i = ci(e), a = n ? fi(e) : null, o = vi(e), s = this.format, c = G(this.entity("starts_per_hour")?.state);
		return D`<section class="card">
      <div class="head">
        <h3>${this.t("checks.diagnosis_title")}</h3>
        <button class="link" @click=${() => this.moreInfo(e.entity_id)}>${this.t("checks.history")}</button>
      </div>
      <div class="verdict ${n ? t : "none"}">${r}</div>
      ${a?.provisional && t !== "not_enough_data" ? D`<p class="muted small">
            ${this.t(a.provisionalCause ? `checks.provisional_${a.provisionalCause}` : "checks.provisional")}
          </p>` : k}
      ${this.seasonLine(a)} ${this.sinceLine(e)}
      <p class="muted small">
        ${this.t("checks.diagnosis_hint")}${a?.splitGuessed ? D` ${this.t("checks.split_guessed")}` : k}
      </p>
      ${i.length ? D`<ul class="rows">
            ${i.map((e) => {
			let t = e.detail ? Q(this.texts, "sensor", "verdict", `state_attributes.detail.state.${e.detail}`, "") : "", n = {
				window: mi(e, i),
				method: a?.startsMethod ?? null,
				day: c
			}, r = t || bi(e, o, s, n), l = xi(e, s, n).join(" · "), u = Si(e, s);
			return D`<li class="row">
                <span class="mark ${e.kind}" aria-hidden="true">${Tu[e.kind]}</span>
                <span class="what">
                  <span>${Q(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${e.code}`, e.code)}</span>
                  <span class="muted small">${r}</span>
                  ${l ? D`<span class="muted small value">${l}</span>` : k}
                  ${u ? D`<span class="small cause">${u}</span>` : k}
                </span>
                <span class="sr">${this.t(`checks.kind_${e.kind}`)}</span>
              </li>`;
		})}
          </ul>` : k}
      ${this.breaksTable(e)} ${this.sizingLine(o)}
    </section>`;
	}
	breaksTable(e) {
		let t = Ti(e);
		if (!t) return k;
		let n = this.format, r = (e) => this.number(e, 0), i = t.days == null ? "—" : this.number(t.days, 0), a = t.rows.some((e) => e.crossover) && t.crossover != null, o = (e) => e.replace(/ /g, "\xA0"), s = (e) => {
			if (e.low == null || e.high == null) return Di(e, n);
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
		].map((e) => this.t(`checks.breaks_${e}`)), l = (e, t) => D`<td role="cell" data-label=${c[e]}>${t}</td>`;
		return D`<div class="breaks">
      <h4>${this.t("checks.breaks_title")}</h4>
      <p class="muted small">${this.t("checks.breaks_hint", { days: i })}</p>
      <div class="scroll">
        <table class="small value" role="table">
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" role="columnheader">${this.t("checks.breaks_band")}</th>
              ${c.map((e) => D`<th scope="col" role="columnheader">${e}</th>`)}
            </tr>
          </thead>
          <tbody role="rowgroup">
            ${t.rows.map((e) => D`<tr role="row" class=${e.crossover ? "crossover" : ""}>
                <th scope="row" role="rowheader">${s(e)}${e.crossover ? "\xA0◆" : ""}</th>
                ${l(0, this.t("checks.breaks_hours", { value: this.number(e.burnHours, 1) }))}
                ${l(1, r(e.rest))} ${l(2, r(e.cyclingRoomsShort))}
                ${l(3, r(e.cyclingAtSetpoint))} ${l(4, r(e.shortGap))} ${l(5, r(e.hotWater))}
              </tr>`)}
          </tbody>
        </table>
      </div>
      ${a ? D`<p class="muted small">
            ${this.t("checks.breaks_crossover", { crossover: n.temperature(t.crossover) })}
          </p>` : k}
      ${t.unknown || t.restart || t.interfaceRestart ? D`<p class="muted small">${Ei(t, n)}</p>` : k}
    </div>`;
	}
	sinceLine(e) {
		let t = e.attributes.monitoring_since, n = typeof t == "string" ? new Date(t) : null;
		if (!n || Number.isNaN(n.getTime())) return k;
		let r = n.toLocaleDateString(this.language, {
			day: "numeric",
			month: "long",
			year: "numeric",
			timeZone: N(this.hass)
		}), i = pi(e);
		return D`<p class="muted small">
      ${i == null ? this.t("checks.since", { date: r }) : this.t("checks.since_read_back", {
			date: r,
			count: String(i)
		})}
    </p>`;
	}
	seasonLine(e) {
		if (!e) return k;
		let t = [];
		return e.heatingDays != null && t.push(this.t("checks.heating_days", { count: String(e.heatingDays) })), e.underControl && t.push(this.t("checks.under_control", { count: String(e.underControl) })), e.unseen != null && t.push(this.t("checks.season_unseen", {
			value: `${this.number(e.unseen * 100, 0)} %`,
			reference: this.t(`checks.reference_${e.reference ?? "average_climate"}`)
		})), t.length ? D`<p class="muted small">${t.join(" · ")}</p>` : k;
	}
	sizingLine(e) {
		if (!e) return k;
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
		return D`<p class="muted small"><b>${this.t("checks.sizing")}:</b> ${t.join(" · ")}</p>
      ${i ? D`<p class="muted small">${i}</p>` : k}`;
	}
	alarmReason(e) {
		if (!e.reason) return "";
		let t = e.key === "outdoor_sensor_problem" ? `state_attributes.status.state.${e.reason}` : `state_attributes.reason.state.${e.reason}`;
		return Q(this.texts, "binary_sensor", e.key, t, "");
	}
	alarmRow(e) {
		let t = e.severity === "clear" ? "" : this.alarmReason(e), n = Q(this.texts, "binary_sensor", e.key, "state_attributes.limit.name", ""), r = e.severity !== "clear" && e.severity !== "not_applicable", i = e.limit != null && r && n ? `${n}: ${this.number(e.limit, e.limit % 1 == 0 ? 0 : 1)}` : "", a = e.cause && e.severity !== "clear" ? this.t(`why.finding_${e.cause}`) : "", o = [
			t,
			e.shortfall && e.severity !== "clear" ? ei((e, t) => this.t(e, t), e.key, e.shortfall) : "",
			i,
			a
		].filter(Boolean).join(" · ");
		return D`<li>
      <button class="row action" @click=${() => this.moreInfo(e.entityId)}>
        <span class="mark ${e.severity}" aria-hidden="true">${Tu[e.severity]}</span>
        <span class="what">
          <span>${this.nameOf("binary_sensor", e.key)}</span>
          ${o ? D`<span class="muted small">${o}</span>` : k}
        </span>
        <span class="chip ${e.severity}">${this.t(`checks.severity_${e.severity}`)}</span>
      </button>
    </li>`;
	}
	alarmsCard() {
		let e = Mi(this.installation?.entities ?? {}, this.hass?.states ?? {}, this.installation?.features_of), t = e.filter((e) => e.severity !== "clear" && e.severity !== "not_applicable"), n = e.filter((e) => e.severity === "not_applicable"), r = e.filter((e) => e.severity === "clear"), i = t.filter((e) => e.severity === "alarm" || e.severity === "warning").length;
		return D`<section class="card">
      <div class="head">
        <h3>${this.t("checks.alarms")}</h3>
        <span class="muted small">${this.t("checks.alarms_count", {
			active: String(i),
			all: String(e.length)
		})}</span>
      </div>
      ${i === 0 ? D`<p class="calm"><span class="mark clear" aria-hidden="true">✓</span>${this.t("checks.no_alarm")}</p>` : k}
      ${t.length ? D`<ul class="rows">${t.map((e) => this.alarmRow(e))}</ul>` : k}
      ${n.length ? D`<details class="not-applicable">
            <summary>${this.t("checks.not_applicable", { count: String(n.length) })}</summary>
            <ul class="rows">${n.map((e) => this.alarmRow(e))}</ul>
          </details>` : k}
      ${r.length ? D`<details>
            <summary>${this.t("checks.clear", { count: String(r.length) })}</summary>
            <ul class="rows">${r.map((e) => this.alarmRow(e))}</ul>
          </details>` : k}
      <p class="muted small">${this.t("checks.alarms_hint")}</p>
    </section>`;
	}
	signalsCard() {
		let e = this.entity("signal_problems");
		if (!e) return k;
		let t = Pi(e), n = t.filter((e) => e.status !== "not_mapped"), r = t.filter((e) => e.status === "not_mapped"), i = (e) => Q(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${e}`, e), a = this.entity("connection"), o = this.installation ? ln(this.installation.circuits, this.entity("control_state"), this.hass?.states ?? {}) : [];
		return D`<section class="card">
      <div class="head">
        <h3>${this.t("checks.signals")}</h3>
        ${a ? D`<span class="chip ${a.state === "on" ? "ok" : a.state === "off" ? "unavailable" : "unknown"}">
              ${this.t(a.state === "on" ? "checks.link_on" : a.state === "off" ? "checks.link_off" : "checks.not_known")}
            </span>` : k}
      </div>
      ${n.length || o.length ? D`<ul class="rows">
            ${n.map((e) => D`<li>
                <button class="row action" @click=${() => this.moreInfo(this.installation?.signals[e.signal])}>
                  <span class="mark ${e.status}" aria-hidden="true">${Tu[e.status]}</span>
                  <span class="what"><span>${i(e.signal)}</span></span>
                  <span class="chip ${e.status}">${this.t(`checks.signal_${e.status}`)}</span>
                </button>
              </li>`)}
            ${o.map((e) => D`<li data-mixing-signal=${e.id}>
      <button class="row action" @click=${() => this.moreInfo(e.entity ?? void 0)}>
        <span class="mark ${e.status}" aria-hidden="true">${Tu[e.status]}</span>
        <span class="what"
          ><span>${this.t("checks.mixing_signal", { name: xr(e.name, (e, t) => this.t(e, t)) })}</span></span
        >
        <span class="chip ${e.status}">${this.t(e.status === "ok" ? "checks.signal_ok" : e.status === "unavailable" ? "checks.mixing_lost" : "checks.not_known")}</span>
      </button>
    </li>`)}
          </ul>` : D`<p class="muted">${this.t("checks.no_signal")}</p>`}
      ${r.length ? D`<p class="muted small">${this.t("checks.not_mapped", { names: r.map((e) => i(e.signal)).join(", ") })}</p>` : k}
    </section>`;
	}
	buildingRow([e, t, n]) {
		let r = this.entity(e), i = Fi(r);
		if (!r || !i) return k;
		let a = i.unit ? ` ${i.unit}` : "", o = i.source ? Q(this.texts, "sensor", e, `state_attributes.source.state.${i.source}`, i.source) : "", s = [];
		if (i.entered != null && s.push(this.t("checks.entered", { value: `${this.number(i.entered, n)}${a}` })), i.measured != null) {
			let e = i.measuredConfidence == null ? "" : this.number(i.measuredConfidence * 100, 0);
			s.push(i.measuredRange ? this.t("checks.measured_range", {
				value: `${this.number(i.measured, n)}${a}`,
				from: this.number(i.measuredRange[0], n),
				to: this.number(i.measuredRange[1], n),
				confidence: e
			}) : this.t("checks.measured", {
				value: `${this.number(i.measured, n)}${a}`,
				confidence: e
			}));
		} else s.push(this.t("checks.not_measured"));
		let c = this.installation?.entities[t], l = this.isAdmin && c != null && i.measured != null;
		return D`<div class="building">
      <div class="head">
        <span class="label">${this.nameOf("sensor", e)}</span>
        ${o ? D`<span class="chip source">${o}</span>` : k}
      </div>
      <div class="big">${i.value == null ? "—" : `${this.number(i.value, n)}${a}`}</div>
      <p class="muted small">${s.join(" · ")}</p>
      ${i.mismatch ? D`<p class="small warn-text">
            <span class="mark warning" aria-hidden="true">!</span>${Q(this.texts, "sensor", e, "state_attributes.mismatch.name", this.t("checks.mismatch"))}
          </p>` : k}
      ${c ? D`<button class="outline" ?disabled=${!l} @click=${() => this.ask(t)}>
            ${this.nameOf("button", t)}
          </button>` : k}
    </div>`;
	}
	buildingCard() {
		return D`<section class="card">
      <div class="head"><h3>${this.t("checks.building")}</h3></div>
      <p class="muted small">${this.t("checks.building_hint")}</p>
      <div class="buildings">${wu.map((e) => this.buildingRow(e))}</div>
      ${this.isAdmin ? k : D`<p class="muted small">${this.t("checks.admin_only")}</p>`}
      ${this.error ? D`<p class="error" role="alert">${this.error}</p>` : k}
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
			this.error = this.t("checks.reset_failed", { message: B(e, this.hass?.language) });
		}
	}
	lowestWaterCard() {
		let e = "lowest_water_suggestion", t = this.entity(e);
		if (!t) return k;
		let n = t.attributes, r = U(t), i = (e, t) => typeof e == "number" ? q(W(e), this.language, t) : null, a = (t, n) => typeof n == "string" ? Q(this.texts, "sensor", e, `state_attributes.${t}.state.${n}`, n) : "", o = (t) => Q(this.texts, "sensor", e, `state_attributes.${t}.name`, t), s = [], c = (e, t) => t && s.push(`${o(e)}: ${t}`);
		c("counted_burns", typeof n.counted_burns == "number" ? this.number(n.counted_burns, 0) : null), c("short_share", typeof n.short_share == "number" ? `${this.number(n.short_share, 0)} %` : null), c("reference", i(n.reference, 1)), c("window_days", typeof n.window_days == "number" ? this.number(n.window_days, 0) : null), typeof n.source == "string" && c("source", a("source", n.source));
		let l = i(n.estimate_from_power, 0), u = Array.isArray(n.missing) ? n.missing.filter((e) => typeof e == "string") : [], d = Li(t);
		return D`<section class="card">
      <div class="head"><h3>${this.nameOf("sensor", e)}</h3></div>
      <div class="big">${q(r, this.language, 0)}</div>
      ${d ? D`<p>${this.t(d)}</p>` : typeof n.state == "string" ? D`<p>${a("state", n.state)}</p>` : k}
      ${s.length ? D`<p class="muted small">${s.join(" · ")}</p>` : k}
      ${l ? D`<p class="muted small">${o("estimate_from_power")}: ${l}</p>` : typeof n.estimate_gap == "string" ? D`<p class="muted small">${o("estimate_gap")} ${a("estimate_gap", n.estimate_gap)}</p>` : k}
      ${u.length ? D`<p class="muted small">${o("missing")}: ${u.map((e) => a("missing", e)).join(", ")}</p>` : k}
      <p class="muted small">${this.t("checks.lowest_water_hint")}</p>
    </section>`;
	}
	render() {
		if (!this.hass || !this.installation) return k;
		let e = this.confirming;
		return D`
      <div class="grid">
        ${this.diagnosisCard()} ${this.alarmsCard()} ${this.signalsCard()} ${this.buildingCard()}
        ${this.lowestWaterCard()}
      </div>
      ${e ? D`<dialog aria-labelledby="reset-title" @cancel=${() => this.confirming = ""}>
            <h2 id="reset-title">${this.nameOf("button", e)}</h2>
            <p>${this.t("checks.reset_body")}</p>
            <div class="actions">
              <button class="text" @click=${() => void this.decide(!1)}>${this.t("checks.cancel")}</button>
              <button class="primary" @click=${() => void this.decide(!0)}>${this.t("checks.reset")}</button>
            </div>
          </dialog>` : k}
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
customElements.get("vtherm-smart-boiler-status") || customElements.define(Cu, Eu);
// src/use.ts
function Du(e) {
	let t = (e) => e == null ? e : e * Pt(1);
	return {
		...e,
		degree_days: e.degree_days == null ? null : Nt(e.degree_days),
		per_degree_day: t(e.per_degree_day) ?? null,
		low: t(e.low),
		high: t(e.high)
	};
}
function Ou(e) {
	return e.per_degree_day != null && e.low != null && e.high != null ? [e.low, e.high] : null;
}
var ku = 7;
function Au(e, t) {
	return (t - 1 - e) % 2 == 0;
}
function ju(e) {
	return e ? e.per_degree_day == null ? e.days < ku ? "days" : e.gas == null ? "gas" : e.degree_days == null ? "degree_days" : "mild" : null : "no_week";
}
function Mu(e, t, n) {
	let r = G(e);
	if (r == null) return null;
	let i = K(r, n, 1);
	return typeof t == "string" && t ? `${i} ${t}` : i;
}
function Nu(e) {
	return e ? e.degree_days == null ? e.days < ku ? "days" : "degree_days" : null : "no_week";
}
var Pu = [
	"weather",
	"dhw",
	"settings",
	"other"
];
function Fu(e) {
	let t = e.contributions ?? {}, n = Array.isArray(e.not_judged) ? e.not_judged : [], r = Pu.map((e) => {
		let n = t[e];
		return typeof n == "number" && Number.isFinite(n) ? n : null;
	}), i = Math.max(0, ...r.map((e) => Math.abs(e ?? 0)));
	return Pu.map((t, a) => {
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
function Iu(e) {
	let t = Math.max(0, ...e.map((e) => Ou(e)?.[1] ?? e.per_degree_day ?? 0));
	if (t <= 0) return 1;
	let n = t > 5 ? 2 : t > 1 ? 1 : .2;
	return Math.ceil(t * 1.1 / n) * n;
}
// src/use-view.ts
var Lu = "vtherm-smart-boiler-use";
function Ru(e) {
	return Math.abs(e) < 1 ? 2 : 1;
}
var zu = 18e5, Bu = class extends A {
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
		super(), this.retry = new V(this, () => this.hass?.connection), this.weeks = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchWeeks(), zu);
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
			this.weeks = pt(e, "weeks").map(Du), this.error = "", this.retry.done("weeks");
		} catch (e) {
			if (this.retry.dropped(e, "weeks", () => this.fetchWeeks())) return;
			this.error = this.t("use.error", { message: B(e, this.hass?.language) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return M(this.hass);
	}
	entity(e) {
		return this.hass?.states[this.installation?.entities[e] ?? ""];
	}
	date(e) {
		try {
			return new Intl.DateTimeFormat(this.language, {
				day: "numeric",
				month: "short",
				timeZone: P(this.hass)
			}).format(e * 1e3);
		} catch {
			return (/* @__PURE__ */ new Date(e * 1e3)).toISOString().slice(0, 10);
		}
	}
	degreeDaysDetail() {
		let e = this.entity("heating_threshold"), t = Mu(e?.state, e?.attributes.unit_of_measurement, this.language);
		return t ? this.t("use.degree_days_detail_threshold", { threshold: t }) : this.t("use.degree_days_detail");
	}
	render() {
		if (!this.hass || !this.installation) return k;
		let e = this.language, t = this.weeks?.[this.weeks.length - 1], n = (t, n, r) => {
			let i = this.entity(t);
			if (!i) return k;
			let a = G(i.state), o = a == null && this.weeks && !this.error ? this.t(`use.why.${r ?? "other"}`) : "", s = i.attributes.unit_of_measurement;
			return D`<div class="card tile">
        <div class="tile-label">${this.t(`use.${t}`)}</div>
        <div class="tile-value">${a == null ? "—" : K(a, e, n)}${a != null && typeof s == "string" ? D` <span class="unit">${s}</span>` : k}</div>
        <div class="muted small">${o || (t === "degree_days" ? this.degreeDaysDetail() : this.t(`use.${t}_detail`))}</div>
      </div>`;
		}, r = this.entity("gas_per_degree_day"), i = typeof r?.attributes.unit_of_measurement == "string" ? r.attributes.unit_of_measurement : "", a = this.weeks ?? [], o = Iu(a), s = this.entity("change_report"), c = s?.attributes ?? {}, l = Fu(c), u = typeof c.previous == "number" ? c.previous : null, d = typeof c.current == "number" ? c.current : null, f = typeof c.unit == "string" ? c.unit : "", p = G(s?.state), m = this.error ? null : a.length ? a.some((e) => e.per_degree_day != null) ? null : this.t(`use.why.${ju(t) ?? "other"}`) : this.t("use.weeks_none"), h = (e, t) => D`<p class="empty"><b>${this.t(e)}</b> <span class="muted">${t.charAt(0).toUpperCase()}${t.slice(1)}</span></p>`, g = () => D`<section class="card wide">
      <h3>${this.t("use.weeks")}</h3>
      <p class="muted small">${this.t("use.weeks_hint")}</p>
      ${this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k}
      ${this.error ? D`<p class="error" role="alert">${this.error}</p>` : D`
            <div class="bars" role="img" aria-label=${a.map((e) => this.weekText(e, i)).join("; ")}>
              ${a.map((t, n) => {
			let r = t.per_degree_day, s = r == null ? 0 : r / o * 100, c = Ou(t);
			return D`<div
                  class="bar-cell"
                  @mouseenter=${() => this.hovered = this.weekText(t, i)}
                  @mouseleave=${() => this.hovered = ""}
                >
                  ${n === a.length - 1 && r != null ? D`<span class="bar-count">${K(r, e, 2)}</span>` : k}
                  <span class="bar ${n === a.length - 1 ? "now" : ""} ${r == null ? "none" : ""}" style="height: ${r == null ? 100 : s.toFixed(1)}%"></span>
                  ${c ? D`<span
                        class="band"
                        aria-hidden="true"
                        style="bottom: ${(c[0] / o * 100).toFixed(1)}%; height: ${((c[1] - c[0]) / o * 100).toFixed(1)}%"
                      ></span>` : k}
                </div>`;
		})}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${a.map((e, t) => D`<span>${Au(t, a.length) ? this.date(e.start) : ""}</span>`)}
            </div>
            <p class="muted small hover" aria-live="polite">${this.hovered || i}</p>
          `}
    </section>`, _ = (t, n) => D`<section class="card side">
      <h3>${this.t("use.change")}</h3>
      <p class="big">
        ${this.t("use.total", {
			sign: n - t > 0 ? "+" : n - t < 0 ? "−" : "±",
			value: K(Math.abs(n - t), e, Ru(n - t)),
			unit: f,
			percent: p == null ? "—" : `${p > 0 ? "+" : ""}${K(p, e, 0)} %`
		})}
      </p>
      <p class="muted small">${this.t("use.change_hint")}</p>
      <div class="sides muted small"><span>← ${this.t("use.less")}</span><span>${this.t("use.more")} →</span></div>
      ${l.map((t) => D`<div class="cause">
          <div class="cause-head">
            <span>${this.t(`use.${t.cause}`)}
              ${t.normal ? D`<span class="muted small"> · ${this.t("use.normal")}</span>` : k}
              ${t.judged ? k : D`<span class="muted small"> · ${this.t("use.not_judged")}</span>`}</span>
            <b>${t.amount == null ? "—" : `${t.amount > 0 ? "+" : t.amount < 0 ? "−" : "±"}${K(Math.abs(t.amount), e, Ru(t.amount))} ${f}`}</b>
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
		return D`
      <section class="tiles">${n("gas_per_degree_day", 2, ju(t))}${n("degree_days", 0, Nu(t))}</section>
      ${m == null || v ? D`<div class="row">
            ${m == null ? g() : k}
            ${v ? _(u, d) : k}
          </div>` : k}
      ${m != null && this.retry.waiting ? D`<p class="muted small">${this.t("panel.reconnecting")}</p>` : k}
      ${m == null ? k : h("use.weeks", m)}
      ${v ? k : h("use.change", this.t("use.no_report"))}
    `;
	}
	weekText(e, t) {
		let n = this.date(e.start);
		if (e.per_degree_day == null) return this.t("use.week_none", {
			date: n,
			why: this.t(`use.why.${ju(e) ?? "other"}`)
		});
		let r = `${K(e.per_degree_day, this.language, 2)} ${t}`.trim(), i = Ou(e);
		return i ? this.t("use.week_band", {
			date: n,
			value: r,
			low: K(i[0], this.language, 2),
			high: K(i[1], this.language, 2)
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
customElements.get("vtherm-smart-boiler-use") || customElements.define(Lu, Bu);
// src/version.ts
function Vu(e) {
	try {
		return new URL(e).searchParams.get("v") || null;
	} catch {
		return null;
	}
}
function Hu(e, t) {
	return e != null && typeof t == "string" && t !== "" && t !== e;
}
// src/dashboard-views.ts
var Uu = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { attribute: !1 },
			load: { state: !0 }
		};
	}
	constructor() {
		super(), this.requested = !1, this.retry = new V(this, () => this.hass?.connection), this.narrow = !1, this.load = { kind: "loading" };
	}
	willUpdate() {
		kt(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
	}
	async ask() {
		let e = this.hass;
		return mt(await e.callWS({ type: "vtherm_smart_boiler/installation" }));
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
			this.load = z(e).code === "not_running" ? { kind: "not_running" } : {
				kind: "error",
				message: B(e, this.hass?.language)
			};
		}
	}
	async refetchSoon() {
		if (!this.hass) return;
		let e = await vt(() => this.ask(), {
			everyMs: 2e3,
			withinMs: 3e4,
			wait: (e) => new Promise((t) => window.setTimeout(t, e))
		});
		e.kind === "ready" ? (this.retry.done("installation"), this.load = {
			kind: "ready",
			installation: e.value
		}) : e.kind === "not_running" ? (this.retry.done("installation"), this.load = { kind: "not_running" }) : this.retry.dropped(e.error, "installation", () => this.refetchSoon()) || (this.load = {
			kind: "error",
			message: B(e.error, this.hass?.language)
		});
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	content(e) {
		return k;
	}
	render() {
		let e = this.retry.waiting ? this.t("panel.reconnecting") : "";
		switch (this.load.kind) {
			case "loading": return D`<p class="note">${this.t("panel.loading")}</p>
          ${e ? D`<p class="note">${e}</p>` : k}`;
			case "not_running": return D`<p class="note">${this.t("panel.not_running")}</p>`;
			case "error": return D`<p class="note error" role="alert">${this.t("panel.error", { message: this.load.message })}</p>`;
			case "ready": return D`${e ? D`<p class="note">${e}</p>` : k}${this.content(this.load.installation)}`;
		}
		return k;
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
}, Wu = Vu(import.meta.url), Gu = new class extends EventTarget {
	constructor(...e) {
		super(...e), this.range = I;
	}
	pick(e) {
		R(e, this.range) || (this.range = e, this.dispatchEvent(new Event("change")));
	}
}(), Ku = class extends Uu {
	constructor(...e) {
		super(...e), this.ownVersion = Wu, this.reload = () => window.location.reload();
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
		return D`${this.load.kind === "ready" && Hu(this.ownVersion, this.load.installation.page_version) ? D`<p class="stale" role="status">
          ${this.t("panel.stale")}
          <button class="reload" @click=${() => this.reload()}>${this.t("panel.reload")}</button>
        </p>` : k}${super.render()}`;
	}
	static {
		this.styles = o`
    ${Uu.styles}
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
}, qu = class extends Ku {
	static {
		this.properties = {
			...Ku.properties,
			range: { state: !0 }
		};
	}
	constructor() {
		super(), this.follow = () => {
			this.range = Gu.range;
		}, this.range = Gu.range;
	}
	connectedCallback() {
		super.connectedCallback(), Gu.addEventListener("change", this.follow), this.follow();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), Gu.removeEventListener("change", this.follow);
	}
	pick(e) {
		Gu.pick(e);
	}
}, Ju = class extends qu {
	content(e) {
		return D`<vtherm-smart-boiler-burner
      .hass=${this.hass}
      .installation=${e}
      .range=${this.range}
      @range-changed=${(e) => this.pick(e.detail)}
    ></vtherm-smart-boiler-burner>`;
	}
}, Yu = class extends Ku {
	content(e) {
		return D`<vtherm-smart-boiler-use .hass=${this.hass} .installation=${e}></vtherm-smart-boiler-use>`;
	}
}, Xu = class extends Ku {
	content(e) {
		return D`<vtherm-smart-boiler-analyses
      .hass=${this.hass}
      .installation=${e}
    ></vtherm-smart-boiler-analyses>`;
	}
}, Zu = class extends Ku {
	static {
		this.properties = {
			...Ku.properties,
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.texts = null;
	}
	willUpdate() {
		super.willUpdate();
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Z).then((e) => this.texts = e, () => this.texts = null));
	}
}, Qu = class extends Zu {
	content(e) {
		return D`<vtherm-smart-boiler-journal
      .hass=${this.hass}
      .installation=${e}
      .texts=${this.texts}
      .chart=${!1}
    ></vtherm-smart-boiler-journal>`;
	}
}, $u = class extends Zu {
	content(e) {
		return D`<vtherm-smart-boiler-status
      .hass=${this.hass}
      .installation=${e}
      .texts=${this.texts}
    ></vtherm-smart-boiler-status>`;
	}
};
for (let [e, t] of [
	[Qc, Ju],
	[$c, Yu],
	[el, Xu],
	[tl, Qu],
	[nl, $u]
]) customElements.get(e) || customElements.define(e, t);
var ed = class extends qu {
	content(e) {
		return D`<vtherm-smart-boiler-overview
      .parts=${zc}
      .hass=${this.hass}
      .installation=${e}
      .range=${this.range}
      .picker=${!0}
      @installation-changed=${() => void this.refetchSoon()}
      @range-changed=${(e) => this.pick(e.detail)}
    ></vtherm-smart-boiler-overview>`;
	}
};
customElements.get("vtherm-smart-boiler-dashboard-overview") || customElements.define(qc, ed);
// src/dashboard-widgets.ts
var td = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z", nd = 500, rd = 820, id = 6e4;
function ad(e) {
	let t = e.entities ?? {}, n = "";
	for (let [r, i] of Object.entries(t)) i?.platform === "vtherm_smart_boiler" && r.startsWith("binary_sensor.") && (n += `${r}=${e.states[r]?.state ?? ""};`);
	return n;
}
var od = class {
	constructor(e) {
		this.host = e, this.state = { kind: "loading" }, this.asking = !1, this.askedAt = 0, this.seen = "", e.addController(this), this.retry = new V(e, () => e.hass?.connection);
	}
	hostUpdate() {
		let e = this.host.hass;
		if (!e || this.asking) return;
		let t = ad(e);
		this.askedAt && t === this.seen && Date.now() - this.askedAt < id || (this.seen = t, this.ask());
	}
	async ask() {
		let e = this.host.hass;
		if (e) {
			this.asking = !0, this.askedAt = Date.now();
			try {
				let t = $r(await e.callWS({ type: "vtherm_smart_boiler/alarms" }));
				this.retry.done("alarms"), this.state = {
					kind: "ready",
					view: t
				};
			} catch (t) {
				this.retry.dropped(t, "alarms", () => this.ask()) || (this.state = z(t).code === "not_running" ? { kind: "not_running" } : {
					kind: "error",
					message: B(t, e.language)
				});
			} finally {
				this.asking = !1, this.host.requestUpdate();
			}
		}
	}
}, sd = D`<ha-spinner size="small" aria-hidden="true"></ha-spinner>`, cd = o`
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
`, ld = {
	ok: "✓",
	problem: "!",
	unknown: "?",
	off: "–",
	not_set_up: "–"
}, ud = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { attribute: !1 },
			open: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.feed = new od(this), this.narrow = !1, this.open = /* @__PURE__ */ new Set(), this.texts = null;
	}
	willUpdate() {
		kt(this.hass);
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Z).then((e) => this.texts = e, () => this.texts = null));
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	known(e, t) {
		let n = this.t(e, t);
		return n === e ? null : n;
	}
	get userLanguage() {
		return M(this.hass);
	}
	alarmName(e, t) {
		let n = t ? this.hass?.states[t]?.attributes.friendly_name : void 0;
		return Q(this.texts, "binary_sensor", e, "name", typeof n == "string" ? n : e);
	}
	signalName(e) {
		return Q(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${e}`, e);
	}
	toggle(e) {
		let t = new Set(this.open);
		t.has(e) ? t.delete(e) : t.add(e), this.open = t;
	}
	render() {
		let e = D`<h3>${this.t("dashboard.widget.alarms.title")}</h3>`, t = this.feed.state;
		switch (t.kind) {
			case "loading": return D`${e}<div class="waiting" role="status">${sd}<span>${this.t("panel.loading")}</span></div>`;
			case "not_running": return D`${e}<p class="muted">${this.t("panel.not_running")}</p>`;
			case "error": return D`${e}<p class="error" role="alert">${this.t("panel.error", { message: t.message })}</p>`;
			case "ready": return D`${e}${this.content(t.view)}`;
		}
		return k;
	}
	content(e) {
		let t = e.unknown.map((t) => {
			let n = e.shortfalls[t], r = this.alarmName(t);
			return n ? `${r} (${ei((e, t) => this.t(e, t), t, n)})` : r;
		}).join(", ");
		return D`
      ${this.summary(e)}
      ${e.alarms.length ? D`<ul class="alarms">${e.alarms.map((e) => this.alarmRow(e))}</ul>` : k}
      ${t ? D`<p class="muted small">${this.t("dashboard.widget.alarms.unknown_alarms", { names: t })}</p>` : k}
      <h4 class="muted small">${this.t("dashboard.widget.alarms.checks")}</h4>
      <ul class="checks">
        ${e.checks.map((e) => this.checkRow(e))}
      </ul>
    `;
	}
	summary(e) {
		let t = ni(e), { alarms: n, warnings: r } = ti(e), i = t === "alarm" || t === "warning" ? this.t("dashboard.widget.alarms.summary_counts", {
			alarms: String(n),
			warnings: String(r)
		}) : this.summaryText(t, e);
		return D`<p class="summary ${t}" role="status">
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
		let t = this.open.has(e.key), n = `why-${e.key}`;
		return D`<li class="alarm ${e.level}" data-key=${e.key}>
      <div class="line">
        <span class="mark ${e.level}" aria-hidden="true">!</span>
        <span class="name">${this.alarmName(e.key, e.entity_id)}</span>
        <span class="chip ${e.level}">${this.t(`checks.severity_${e.level}`)}</span>
        <button class="why" aria-expanded=${t ? "true" : "false"} aria-controls=${n} @click=${() => this.toggle(e.key)}>
          ${this.t("dashboard.widget.alarms.why")}
        </button>
      </div>
      ${t ? this.whyPart(e, n) : k}
    </li>`;
	}
	whyPart(e, t) {
		let n = e.key, r = [
			this.known(`journal.about_${n}`),
			e.reason ? Q(this.texts, "binary_sensor", n, `state_attributes.reason.state.${e.reason}`, "") : "",
			e.finding ? this.known(`why.finding_${e.finding}`) ?? Q(this.texts, "binary_sensor", n, `state_attributes.status.state.${e.finding}`, e.finding) : "",
			this.limitLine(e),
			e.since == null ? "" : this.t("dashboard.widget.alarms.since", { time: yl(e.since * 1e3, this.userLanguage, N(this.hass)) })
		].filter((e) => !!e), i = {
			language: this.userLanguage,
			timeZone: N(this.hass),
			t: (e, t) => this.t(e, t)
		}, a = e.why ? Sl(e.why).told : [];
		return D`<div class="why-part" id=${t}>
      ${r.map((e) => D`<p>${e}</p>`)}
      ${a.length ? D`<dl class="facts">
            ${a.map((t) => D`<div>
                <dt>${_l(t, i)}</dt>
                <dd>${xl(t, i, e.why?.rows ?? [])}</dd>
              </div>`)}
          </dl>` : k}
      ${!r.length && !a.length ? D`<p class="muted">${this.t("dashboard.widget.alarms.why_none")}</p>` : k}
    </div>`;
	}
	limitLine(e) {
		if (e.limit == null) return "";
		let t = Q(this.texts, "binary_sensor", e.key, "state_attributes.limit.name", "");
		return t ? `${t}: ${K(e.limit, this.userLanguage, e.limit % 1 == 0 ? 0 : 1)}` : "";
	}
	checkRow(e) {
		return D`<li class="check" data-key=${e.key}>
      <span class="mark ${e.state}" aria-hidden="true">${ld[e.state] ?? "?"}</span>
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
			let t = e.value == null ? "—" : `${K(e.value, this.userLanguage, 1)} bar`, n = i.map((e) => this.alarmName(e)).join(", ");
			return n ? `${t} · ${n}` : t;
		}
		if (n === "control" && i.length) return Q(this.texts, "sensor", "control_state", `state.${i[0]}`, i[0]);
		if (n === "verdict" && i.length) {
			let e = Q(this.texts, "sensor", "verdict", `state.${i[0]}`, i[0]), t = i.slice(1).map((e) => Q(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${e}`, e));
			return t.length ? `${e}: ${t.join(", ")}` : e;
		}
		return r === "not_set_up" ? n === "control" ? this.t("status.monitoring") : this.t("dashboard.widget.alarms.not_set_up") : r === "unknown" ? this.t("checks.not_known") : n === "link" ? r === "ok" ? this.t("dashboard.widget.alarms.link_ok") : [this.t("dashboard.widget.alarms.link_lost"), t(i)].filter(Boolean).join(": ") : r === "problem" && i.length ? t(i) : n === "signals" && r === "ok" ? this.t("dashboard.widget.alarms.signals_ok") : n === "boiler_fault" && r === "ok" ? this.t("dashboard.widget.alarms.boiler_fault_ok") : this.t(`dashboard.widget.alarms.state_${r}`);
	}
	static {
		this.styles = [cd, o`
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
}, dd = class extends Uu {
	waitingHeading() {
		return "";
	}
	render() {
		if (this.load.kind !== "loading") return super.render();
		let e = this.waitingHeading();
		return D`${e ? D`<h3>${e}</h3>` : k}
      <div class="waiting" role="status">${sd}<span>${this.t("panel.loading")}</span></div>`;
	}
	static {
		this.styles = o`
    ${Uu.styles}
    ${cd}
  `;
	}
};
function fd(e) {
	let { installation: t, states: n, language: r, t: i } = e, a = n[t.entities.demand_count ?? ""]?.attributes.calling_zones, o = Array.isArray(a) ? new Set(a.filter((e) => typeof e == "string")) : null, s = t.room_names ?? {}, c = Zt(n[t.entities.control_state ?? ""]), l = t.circuits.some(Jt), u = pd(e);
	return Lo(e).circuits.map((e) => {
		let a = t.circuits.find((t) => t.id === e.id), d = a?.zones ?? [], f = /* @__PURE__ */ new Map();
		for (let e of d) {
			let t = s[e.entity_id] ?? e.entity_id, n = o ? o.has(e.entity_id) : null, r = f.get(t);
			f.set(t, r === !0 || n === !0 ? !0 : n ?? r ?? null);
		}
		let p = e.mixing?.warning, m = Io(e, r, i), h, g = null, _ = a?.return_sensor ? q(sn(n, a.return_sensor), r) : null;
		if (a && Jt(a)) {
			let e = an(a, n, Qt(c, a.id));
			m = [i("mixing.kind"), e.state ? i(`mixing.short_${e.state}`) : null].filter(Boolean).join(" · "), h = [
				{
					key: "mixed",
					value: q(e.mixed, r)
				},
				..._ == null ? [] : [{
					key: "return",
					value: _
				}],
				{
					key: "setpoint",
					value: q(e.setpoint, r)
				}
			], g = cn(Yt(a), r, i);
		} else if (a && (a.supply_sensor || a.return_sensor) && on(a)) {
			let e = a.supply_sensor ? q(sn(n, a.supply_sensor), r) : null;
			h = [...e == null ? [] : [{
				key: "supply",
				value: e
			}], ..._ == null ? [] : [{
				key: "return",
				value: _
			}]];
		}
		return l && e.kind === "direct" && (g = u), {
			id: e.id,
			name: e.name,
			fed: m,
			active: e.active,
			rooms: [...f].map(([e, t]) => ({
				name: e,
				calls: t
			})),
			...p ? { warning: p } : {},
			...h ? { figures: h } : {},
			...g ? { setting: g } : {}
		};
	});
}
function pd(e) {
	let t = e.installation.curve, n = (e) => typeof e == "number" && Number.isFinite(e);
	return !t || !n(t.slope) || !n(t.shift) ? null : e.t("mixing.main_curve", {
		slope: K(t.slope, e.language, 2),
		shift: Rt(t.shift, e.language, 1)
	});
}
var md = class extends dd {
	constructor(...e) {
		super(...e), this.feed = new od(this);
	}
	waitingHeading() {
		return this.t("dashboard.widget.boiler_now.title");
	}
	get userLanguage() {
		return M(this.hass);
	}
	entity(e) {
		return e ? this.hass?.states[e] : void 0;
	}
	values(e, t) {
		let n = (e, t) => this.t(e, t), r = this.userLanguage, i = (e) => t.find((t) => t.key === e)?.value, a = e.signals, o = [];
		if (a.modulation) {
			let e = G(this.entity(a.modulation)?.state);
			o.push([
				"modulation",
				n("dashboard.widget.boiler_now.modulation"),
				e == null ? "—" : `${K(e, r, 0)} %`
			]);
		}
		let s = e.entities.curve_water_now;
		if (s && o.push([
			"curve",
			n("dashboard.widget.boiler_now.curve"),
			q(U(this.entity(s)), r)
		]), o.push([
			"flow",
			n("tiles.flow"),
			i("flow")
		], [
			"return",
			n("tiles.return"),
			i("return")
		]), a.pressure && o.push([
			"pressure",
			n("dashboard.widget.boiler_now.pressure"),
			this.pressure(a.pressure)
		]), a.dhw_active && Go(e)) {
			let e = this.entity(a.dhw_active)?.state, t = e === "on" ? n("dashboard.widget.boiler_now.hot_water_on") : e === "off" ? n("dashboard.widget.boiler_now.hot_water_off") : "—";
			o.push([
				"hot_water",
				n("dashboard.widget.boiler_now.hot_water"),
				t
			]);
		}
		o.push([
			"outdoor",
			n("tiles.outdoor"),
			i("outdoor")
		]);
		let c = i("rooms");
		if (c !== void 0) {
			let t = new Set(e.circuits.flatMap((t) => t.zones.map((t) => e.room_names?.[t.entity_id] ?? t.entity_id))).size, i = c === "—" || !t ? c : n("dashboard.widget.boiler_now.rooms_of", {
				calling: c,
				total: K(t, r, 0)
			});
			o.push([
				"rooms",
				n("dashboard.widget.boiler_now.rooms_calling"),
				i
			]);
		}
		let l = /* @__PURE__ */ new Map();
		for (let [e, t, n] of o) n !== void 0 && l.set(e, [t, n]);
		return l;
	}
	pressure(e) {
		let t = this.entity(e), n = G(t?.state);
		if (!t || n == null) return "—";
		let r = t.attributes.unit_of_measurement;
		return this.hass?.formatEntityState?.(t) ?? `${K(n, this.userLanguage, 1)}${typeof r == "string" ? ` ${r}` : ""}`;
	}
	alarmsLine() {
		let e = this.feed.state;
		if (e.kind !== "ready") return k;
		let t = ni(e.view), { alarms: n, warnings: r } = ti(e.view), i = n + r > 0, a = i ? this.t("dashboard.widget.alarms.summary_counts", {
			alarms: String(n),
			warnings: String(r)
		}) : this.t("dashboard.widget.boiler_now.no_alarm"), o = i ? t : "well", s = a.split(" · ");
		return D`<p class="alarms-line ${o}">
      <span class="mark ${o}" aria-hidden="true">${i ? "!" : "✓"}</span
      ><span
        >${s.map((e, t) => D`<span class="nobreak">${e}${t < s.length - 1 ? " ·" : ""}</span>${t < s.length - 1 ? " " : ""}`)}</span
      >
    </p>`;
	}
	pairs(e, t) {
		let n = t.filter((t) => e.has(t));
		return n.length ? D`<dl class="pairs">
      ${n.map((t) => {
			let [n, r] = e.get(t);
			return D`<div class="pair" data-key=${t}>
          <dt class="muted small">${n}</dt>
          <dd>${r}</dd>
        </div>`;
		})}
    </dl>` : k;
	}
	circuitsGroup(e) {
		return e.length ? D`<section class="group circuits" data-group="circuits">
      <h4>${this.t("dashboard.widget.boiler_now.group_circuits")}</h4>
      <ul class="circuit-list">
        ${e.map((e) => D`<li class="circuit ${e.active ? "on" : ""}" data-circuit=${e.id}>
            <div class="circuit-head">
              <strong>${e.name}</strong>
              <span class="pill ${e.active ? "on" : ""}"
                >${this.t(e.active ? "schematic.takes_heat" : "schematic.no_heat")}</span
              >
            </div>
            <div class="muted small">${e.fed}</div>
            ${e.figures?.length ? D`<dl class="figures">
                  ${e.figures.map((e) => D`<div data-figure=${e.key}>
                      <dt>${this.t(`mixing.${e.key}_label`)}</dt>
                      <dd>${e.value}</dd>
                    </div>`)}
                </dl>` : k}
            ${e.setting ? D`<div class="muted small setting">${e.setting}</div>` : k}
            ${e.warning ? D`<p class="mixing-warning small" role="status">
                  <span class="mark" aria-hidden="true">!</span><span>${e.warning}</span>
                </p>` : k}
            <ul class="rooms">
              ${e.rooms.length ? e.rooms.map((e) => D`<li class=${e.calls ? "calls" : ""}>
                      ${e.calls ? D`<span class="dot" aria-hidden="true"></span>` : k}${e.name}${e.calls ? D`<span class="calls-word"> · ${this.t("dashboard.widget.boiler_now.room_calls")}</span>` : k}
                    </li>`) : D`<li class="muted">${this.t("dashboard.widget.boiler_now.no_rooms")}</li>`}
            </ul>
          </li>`)}
      </ul>
    </section>` : k;
	}
	content(e) {
		let t = this.hass, n = {
			installation: e,
			states: t.states,
			language: this.userLanguage,
			t: (e, t) => this.t(e, t),
			stateText: (e) => t.formatEntityState?.(e) ?? e.state
		}, { status: r, tiles: i } = zr(n), a = this.values(e, i), o = Math.ceil(Vs(Po(e), 1).width), s = Math.min(rd, Math.max(nd, o));
		return D`
      <h3>${this.t("dashboard.widget.boiler_now.title")}</h3>
      <div class="now" style=${`--sb-drawing: ${s}px`}>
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
                <svg viewBox="0 0 24 24"><path d=${td}></path></svg>
              </span>
              <span class="words">
                <strong>${this.t(`status.heat_${r.heat}`)}</strong>
                <span class="muted small">${this.t("dashboard.widget.boiler_now.control")}: ${r.title}</span>
              </span>
            </div>
            ${this.pairs(a, ["modulation", "curve"])} ${this.alarmsLine()}
          </section>
          <section class="group" data-group="water">
            <h4>${this.t("dashboard.widget.boiler_now.group_water")}</h4>
            ${this.pairs(a, [
			"flow",
			"return",
			"pressure",
			"hot_water"
		])}
          </section>
          <section class="group" data-group="outside">
            <h4>${this.t(a.has("rooms") ? "dashboard.widget.boiler_now.group_outside_rooms" : "dashboard.widget.boiler_now.group_outside")}</h4>
            ${this.pairs(a, ["outdoor", "rooms"])}
          </section>
          </div>
          ${this.circuitsGroup(fd(n))}
        </div>
      </div>
    `;
	}
	static {
		this.styles = o`
    ${dd.styles}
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
}, hd = [
	[Yc, ud],
	[Xc, md],
	[Zc, class extends dd {
		waitingHeading() {
			return this.t("range.heading.last_24h");
		}
		content(e) {
			return D`<vtherm-smart-boiler-overview
      plain
      .parts=${["timeline"]}
      .hass=${this.hass}
      .installation=${e}
    ></vtherm-smart-boiler-overview>`;
		}
	}]
];
for (let [e, t] of hd) customElements.get(e) || customElements.define(e, t);
// src/panel.ts
var gd = Vu(import.meta.url), _d = "vtherm-smart-boiler-panel", vd = [
	"overview",
	"burner",
	"use",
	"analyses",
	"journal",
	"status"
];
function yd(e) {
	let t = e.replace(/^#/, "");
	return vd.includes(t) ? t : "overview";
}
var bd = class extends A {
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
		super(), this.requested = !1, this.textsFor = "", this.retry = new V(this, () => this.hass?.connection), this.ownVersion = gd, this.narrow = !1, this.load = { kind: "loading" }, this.tab = yd(location.hash), this.texts = null, this.range = I;
	}
	pickRange(e) {
		this.range = e;
	}
	choose(e) {
		this.tab = e, history.replaceState(history.state, "", e === "overview" ? location.pathname : `#${e}`);
	}
	async showMoment(e) {
		this.choose("overview");
		let { start: t, end: n } = L(this.range, Date.now(), P(this.hass));
		e >= t && e <= n || (this.range = I), await this.updateComplete, this.renderRoot.querySelector(Lc)?.showMoment(e);
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	willUpdate() {
		kt(this.hass), this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", Z).then((e) => this.texts = e, () => this.texts = null));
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
				let e = mt(await this.hass.callWS({ type: "vtherm_smart_boiler/installation" }));
				this.retry.done("installation"), this.load = {
					kind: "ready",
					installation: e
				};
			} catch (e) {
				if (this.retry.dropped(e, "installation", () => this.fetchInstallation(!1))) return;
				this.load = z(e).code === "not_running" ? { kind: "not_running" } : {
					kind: "error",
					message: B(e, this.hass?.language)
				};
			}
		}
	}
	async refetchSoon() {
		let e = this.hass;
		e && await vt(async () => mt(await e.callWS({ type: "vtherm_smart_boiler/installation" })), {
			everyMs: 2e3,
			withinMs: 3e4,
			wait: (e) => new Promise((t) => window.setTimeout(t, e))
		}).then((e) => {
			e.kind === "ready" ? (this.retry.done("installation"), this.load = {
				kind: "ready",
				installation: e.value
			}) : e.kind === "not_running" ? (this.retry.done("installation"), this.load = { kind: "not_running" }) : this.retry.dropped(e.error, "installation", () => this.refetchSoon()) || (this.load = {
				kind: "error",
				message: B(e.error, this.hass?.language)
			});
		});
	}
	body() {
		switch (this.load.kind) {
			case "loading": return D`<p class="note">${this.t("panel.loading")}</p>`;
			case "not_running": return D`<p class="note">${this.t("panel.not_running")}</p>`;
			case "error": return D`<p class="note error" role="alert">
          ${this.t("panel.error", { message: this.load.message })}
        </p>`;
			case "ready": return D`<vtherm-smart-boiler-overview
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
		return D`
      <header class="toolbar">
        ${this.narrow ? D`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : k}
        <h1>${this.t("panel.title")}</h1>
      </header>
      <nav class="tabs" aria-label=${this.t("tabs.label")}>
        ${vd.map((e) => D`<button
            class="tab ${this.tab === e ? "on" : ""}"
            aria-current=${this.tab === e ? "page" : "false"}
            @click=${() => this.choose(e)}
          >
            ${this.t(`tabs.${e}`)}
          </button>`)}
      </nav>
      <main>
        ${this.retry.waiting ? D`<p class="note reconnecting">${this.t("panel.reconnecting")}</p>` : k}
        ${this.load.kind === "ready" && Hu(this.ownVersion, this.load.installation.page_version) ? D`<p class="stale" role="status">
              ${this.t("panel.stale")}
              <button class="reload" @click=${() => location.reload()}>${this.t("panel.reload")}</button>
            </p>` : k}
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
customElements.get("vtherm-smart-boiler-panel") || customElements.define(_d, bd);
export { _d as PANEL_TAG, bd as SmartBoilerPanel };
