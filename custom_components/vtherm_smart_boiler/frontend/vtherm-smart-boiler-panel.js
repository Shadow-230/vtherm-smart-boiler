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
}, ee = (e, t) => !l(e, t), te = {
	attribute: !0,
	type: String,
	converter: b,
	reflect: !1,
	useDefault: !1,
	hasChanged: ee
};
Symbol.metadata ??= Symbol("metadata"), h.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var x = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = te) {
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
		return this.elementProperties.get(e) ?? te;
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
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? ee)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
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
x.elementStyles = [], x.shadowRootOptions = { mode: "open" }, x[y("elementProperties")] = /* @__PURE__ */ new Map(), x[y("finalized")] = /* @__PURE__ */ new Map(), v?.({ ReactiveElement: x }), (h.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var ne = globalThis, re = (e) => e, ie = ne.trustedTypes, ae = ie ? ie.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, oe = "$lit$", S = `lit$${Math.random().toFixed(9).slice(2)}$`, se = "?" + S, ce = `<${se}>`, C = document, le = () => C.createComment(""), ue = (e) => e === null || typeof e != "object" && typeof e != "function", de = Array.isArray, fe = (e) => de(e) || typeof e?.[Symbol.iterator] == "function", pe = "[ 	\n\f\r]", me = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, he = /-->/g, ge = />/g, w = RegExp(`>|${pe}(?:([^\\s"'>=/]+)(${pe}*=${pe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), _e = /'/g, ve = /"/g, ye = /^(?:script|style|textarea|title)$/i, be = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), T = be(1), E = be(2), xe = Symbol.for("lit-noChange"), D = Symbol.for("lit-nothing"), Se = /* @__PURE__ */ new WeakMap(), O = C.createTreeWalker(C, 129);
function Ce(e, t) {
	if (!de(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return ae === void 0 ? t : ae.createHTML(t);
}
var we = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = me;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === me ? c[1] === "!--" ? o = he : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = w) : (ye.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = w) : o = ge : o === w ? c[0] === ">" ? (o = i ?? me, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? w : c[3] === "\"" ? ve : _e) : o === ve || o === _e ? o = w : o === he || o === ge ? o = me : (o = w, i = void 0);
		let d = o === w && e[t + 1].startsWith("/>") ? " " : "";
		a += o === me ? n + ce : l >= 0 ? (r.push(s), n.slice(0, l) + oe + n.slice(l) + S + d) : n + S + (l === -2 ? t : d);
	}
	return [Ce(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, Te = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = we(t, n);
		if (this.el = e.createElement(l, r), O.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = O.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(oe)) {
					let t = u[o++], n = i.getAttribute(e).split(S), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? ke : r[1] === "?" ? Ae : r[1] === "@" ? je : Oe
					}), i.removeAttribute(e);
				} else e.startsWith(S) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (ye.test(i.tagName)) {
					let e = i.textContent.split(S), t = e.length - 1;
					if (t > 0) {
						i.textContent = ie ? ie.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], le()), O.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], le());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === se) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(S, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += S.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = C.createElement("template");
		return n.innerHTML = e, n;
	}
};
function k(e, t, n = e, r) {
	if (t === xe) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = ue(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = k(e, i._$AS(e, t.values), i, r)), t;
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? C).importNode(t, !0);
		O.currentNode = r;
		let i = O.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new De(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new Me(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = O.nextNode(), a++);
		}
		return O.currentNode = C, r;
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
		this.type = 2, this._$AH = D, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = k(this, e, t), ue(e) ? e === D || e == null || e === "" ? (this._$AH !== D && this._$AR(), this._$AH = D) : e !== this._$AH && e !== xe && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? fe(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== D && ue(this._$AH) ? this._$AA.nextSibling.data = e : this.T(C.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = Te.createElement(Ce(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new Ee(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = Se.get(e.strings);
		return t === void 0 && Se.set(e.strings, t = new Te(e)), t;
	}
	k(t) {
		de(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(le()), this.O(le()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = re(e).nextSibling;
			re(e).remove(), e = t;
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
		this.type = 1, this._$AH = D, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = D;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = k(this, e, t, 0), a = !ue(e) || e !== this._$AH && e !== xe, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = k(this, r[n + o], t, o), s === xe && (s = this._$AH[o]), a ||= !ue(s) || s !== this._$AH[o], s === D ? e = D : e !== D && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === D ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, ke = class extends Oe {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === D ? void 0 : e;
	}
}, Ae = class extends Oe {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== D);
	}
}, je = class extends Oe {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = k(this, e, t, 0) ?? D) === xe) return;
		let n = this._$AH, r = e === D && n !== D || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== D && (n === D || r);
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
		k(this, e);
	}
}, Ne = ne.litHtmlPolyfillSupport;
Ne?.(Te, De), (ne.litHtmlVersions ??= []).push("3.3.3");
var Pe = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new De(t.insertBefore(le(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, Fe = globalThis, A = class extends x {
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
		return xe;
	}
};
A._$litElement$ = !0, A.finalized = !0, Fe.litElementHydrateSupport?.({ LitElement: A });
var Ie = Fe.litElementPolyfillSupport;
Ie?.({ LitElement: A }), (Fe.litElementVersions ??= []).push("4.2.2");
// src/localize.ts
var Le = {
	en: {
		panel: {
			title: "Boiler",
			loading: "Loading…",
			not_running: "Smart Boiler is not running. Check its entry under Settings → Devices & services.",
			error: "The page could not read Smart Boiler's data: {message}"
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
			experimental: "(experimental)",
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
			water: "Water — the plugin asks",
			water_confirmed: "confirmed by the boiler",
			water_waiting: "waiting for the boiler to confirm",
			water_none: "nothing asked now",
			flow: "Flow",
			flow_detail: "water leaving the boiler",
			return: "Return",
			return_detail: "water coming back",
			return_condensing: "below 55 °C — the boiler condenses",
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
			rooms_link: "Rooms in Versatile Thermostat"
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
			seen_value: "about {value} K",
			seen_detail: "seen at the last {count} charges — approximate: a reading can be a minute old",
			seen_none: "seen from {count} charges on",
			disabled: "Hot water is switched off at the boiler or the gateway: the boiler heats none.",
			not_taken: "Your hot-water on/off says “{state}”, and the boiler does not show it: the command was not taken.",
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
			change_elsewhere: "It is changed in the gateway's own integration.",
			admin_only: "Only an administrator can change it.",
			enable: "Hot water on/off",
			on: "On",
			off: "Off",
			heat_now: "Heat hot water now",
			heat_now_hint: "runs your {name}",
			heat_now_builtin_hint: "raises the setpoint to {raised} until the boiler starts (at most 3 minutes), then puts {original} back",
			heat_now_runs_left: "{left} of {max} runs left in 24 hours",
			heat_now_refusal: {
				no_tank: "Only for a boiler with a hot-water tank.",
				no_control: "Needs your entity that changes the setpoint.",
				busy: "A run is under way.",
				limit: "It ran {max} times in the last 24 hours: no more for now. A gateway stores the setpoint in its memory at each write.",
				control_unavailable: "Your setpoint entity is unavailable, or its range or unit is not known.",
				setpoint_unknown: "The setpoint the boiler confirms is not known now.",
				temperature_unknown: "The tank's temperature is not known now.",
				charge_unknown: "It is not known whether the boiler heats hot water now.",
				enabled_unknown: "It is not known whether hot water is switched on.",
				hot_water_off: "Hot water is switched off.",
				not_confirmed: "The boiler has not confirmed the last setpoint change yet.",
				charging: "The boiler is heating hot water already.",
				tank_warm: "The tank is at its setpoint already.",
				no_room: "Your entity's maximum leaves no room to raise the setpoint enough.",
				not_saved: "The setpoint to put back could not be stored, so nothing was raised."
			},
			heat_now_state: {
				raising: "Heat now: raising the setpoint…",
				waiting: "Heat now: waiting for the boiler to start charging (at most 3 minutes).",
				started: "Heat now: the charge has started. The setpoint goes back to {value} in a moment.",
				returning: "Heat now: putting the setpoint back to {value}…",
				retrying: "Heat now: putting the setpoint back to {value} has not worked yet. The plugin tries again every minute.",
				done_started: "Heat now at {time}: the charge started, and the setpoint is back at {value}.",
				done_no_charge: "Heat now at {time}: no charge started within 3 minutes. The setpoint is back at {value}.",
				done_not_taken: "Heat now at {time}: the boiler did not take the raised setpoint, so no charge started. The setpoint is back at {value}.",
				done_left: "Heat now at {time}: the setpoint was changed meanwhile, so it was left as it was set.",
				done_recovered: "Heat now at {time}: a run cut short by a restart was finished. The setpoint is back at {value}."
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
			hot_water: "hot water",
			cold_water: "cold",
			tank_hot_water: "Hot water",
			tank_cold_water: "Cold water",
			direct: "straight from the boiler",
			fixed_valve: "thermostatic valve {value} °C",
			other: "other automation",
			other_need: "other automation · needs {value} °C",
			boiler_mixed: "mixed by the boiler",
			takes_heat: "takes heat",
			no_heat: "takes no heat",
			legend_hot: "hot water",
			legend_mixed: "mixed",
			legend_return: "return",
			legend_idle: "still",
			legend_moving: "white dashes — the water flows · green — a pump or valve at work",
			aria: "Installation: {status}. Circuits taking heat: {circuits}.",
			nobody: "none"
		},
		curve: {
			title: "Heating curve",
			preview: "Preview changes",
			preview_close: "Close the preview",
			where: "Where we are",
			where_detail: "outdoors, as the curve reads it → water",
			where_none: "No water decided yet.",
			no_curve: "Control does not set the water here, so there is no curve.",
			legend_now: "where we are",
			legend_days: "the last 7 days",
			legend_saved: "saved",
			legend_draft: "draft",
			axis: "Outdoor temperature (°C), colder to the right — up: water (°C)",
			highest: "highest {value}",
			lowest: "lowest {value}",
			design_point: "Water at the hardest frost",
			limits: "Lowest / highest water",
			correction: "Comfort correction",
			correction_on: "on, up to {value} K",
			correction_off: "off",
			preview_hint: "Each change is drawn on the chart before you save: dashed, the saved curve; solid, the new one. You can also drag the blue point at the hardest frost, or use the arrow keys, to change the slope.",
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
			save_body: "The plugin's settings save them with their own checks and reload once; control goes on with the new values.",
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
				slope: "How much warmer the water gets for each degree colder outside. It turns the curve around its point at 20 °C outdoors, so it changes the water most in frost. Too steep wastes gas and makes the burner cycle; too flat leaves rooms cold in frost.",
				shift: "Moves the whole curve up or down by the same amount at every outdoor temperature. Raise it when rooms are short in mild weather; lower it when they overheat. Up wastes gas; down leaves rooms cold.",
				ramp_k_per_min: "How fast the water setpoint may change, in K per minute. Slower is gentler on the boiler and rooms overshoot less; too slow and rooms warm up late. It does not move the curve.",
				decision_interval_min: "How often the plugin decides the water temperature again, in minutes. Shorter follows the weather sooner but moves the water more often; longer is steadier. Heating on and off follows VT's central boiler at once anyway. It does not move the curve."
			}
		},
		timeline: {
			title: "The last 24 h",
			hint: "Scroll or play the day back: the tiles, the schematic, the curve and the modulation show that moment.",
			hint_alone: "Scroll or play the day back: the chart, the boiler's states and the legend show that moment.",
			play: "Play the day",
			pause: "Stop",
			now: "Now",
			slider: "Moment of the day",
			legend_requested: "the plugin asks",
			legend_flow: "flow",
			legend_return: "return",
			legend_dhw: "hot water",
			legend_dhw_setpoint: "hot-water setpoint",
			lane_demand: "VT asks for heat",
			lane_flame: "flame",
			lane_ch: "heating",
			lane_dhw: "hot water",
			lane_on: "on",
			lane_off: "off",
			loading: "Loading the history…",
			no_history: "No history: the recorder keeps none for these entities.",
			error: "The history could not be read: {message}"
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
			burner_hours: "Burner hours",
			burner_hours_detail: "heating, the last 24 h",
			condensing_share: "Condensing",
			condensing_share_detail: "heating burn time with the return below 55 °C",
			timeline: "Burns — the last 24 h",
			heat: "heating",
			dhw: "hot water",
			unknown: "unknown kind",
			burn: "{from}–{to} · {minutes} min · {kind}",
			summary: "{count} burns in the last 24 h: {heat} heating, {dhw} hot water, {unknown} of unknown kind.",
			lengths: "How long the heating burns lasted",
			lengths_hint: "Burns of the last 24 h by length. Short burns wear the boiler and waste gas.",
			short: "{count} short (under {value} min)",
			minutes: "minutes",
			count: "{label} min: {count}",
			as_of: "As the monitor's analysis of {time} sees them.",
			none: "No burns in the last 24 h.",
			no_analysis: "The monitor has not analysed the burns yet.",
			error: "The burns could not be read: {message}"
		},
		use: {
			gas_per_degree_day: "Gas per degree-day",
			gas_per_degree_day_detail: "the last 7 days — measured with a gas meter, else estimated",
			degree_days: "Degree-days",
			degree_days_detail: "the last 7 days, from the heating threshold",
			weeks: "Gas per degree-day — 12 weeks",
			weeks_hint: "How much gas the house needs for each degree of cold. The weather evens out, so the weeks compare. Lower is better.",
			week: "Week of {date}: {value}",
			week_none: "Week of {date}: {why}",
			week_band: "Week of {date}: {value} (likely {low}–{high}, from the house's own day-to-day scatter)",
			why: {
				no_week: "not known yet — the daily summaries are filled day by day",
				days: "not known yet — it needs 7 whole days of data",
				gas: "not known — gas is missing on at least one day: no gas meter reading, and no estimate from the modulation",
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
			settings: "Settings",
			other: "The rest",
			normal: "within normal day-to-day variation",
			not_judged: "not judged",
			no_report: "No report yet: it needs two days of data.",
			error: "The use could not be read: {message}"
		},
		checks: {
			history: "History",
			not_known: "Not known",
			since: "Monitoring since {date}",
			left_out: "{count} days left out: the plugin controlled the boiler in them",
			verdict_hint: "Whether control is worth enabling, from the days the plugin only watched the boiler. The reasons below say why.",
			days: "{value} days",
			against: "{value} (limit {limit})",
			under_3_min: "under 3 min: {value}",
			sizing: "The boiler against the house",
			sizing_min: "lowest output {value} kW",
			sizing_max: "highest output {value} kW",
			sizing_load: "the house needs about {value} kW at {outdoor} °C (its design load)",
			kind_problem: "a problem",
			kind_missing: "not judged",
			kind_data: "data still needed",
			kind_fine: "fine",
			alarms: "Alarms",
			alarms_count: "{active} active of {all}",
			no_alarm: "No alarm or warning is active.",
			clear: "{count} clear",
			alarms_hint: "Pick one for its history. The monitor's alarms only inform: they never change control.",
			severity_alarm: "Alarm",
			severity_warning: "Warning",
			severity_unknown: "Not known",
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
			building_hint: "What the plugin knows about the house. A value you entered always wins; a measured one is fitted from the monitored days.",
			entered: "entered {value}",
			measured: "measured {value}, confidence {confidence} %",
			measured_range: "measured {value} (likely {from}–{to}), confidence {confidence} %",
			not_measured: "not measured yet",
			mismatch: "Entered and measured disagree",
			admin_only: "Only an administrator can forget a measured value.",
			reset_body: "The measured value is forgotten and fitted again from the days that start after now. A value you entered stays and wins as before. Control and the settings do not change.",
			reset: "Forget",
			cancel: "Cancel",
			reset_failed: "The value could not be forgotten: {message}",
			lowest_water_hint: "The plugin never applies it: a value to consider for the curve's lowest water temperature, in the settings."
		},
		journal: {
			title: "Journal",
			window: "Time shown",
			days_1: "24 h",
			days_3: "3 days",
			days_7: "7 days",
			days_14: "14 days",
			hint: "What the plugin decided and why. Drag across the lanes to zoom in. It keeps {days} days, {max} entries at most.",
			zoomed: "From {from} to {to}.",
			unzoom: "Show the whole window",
			error: "The journal could not be read: {message}",
			lane_control: "Control",
			lane_call: "Heat call",
			lane_water: "Water",
			lane_alarm: "Alarms",
			lane_settings: "Settings",
			summary: "{count} entries: {calls} heat calls, {alarms} alarms",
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
			took_over: "Control holds the boiler",
			handed_back: "Control handed the boiler back",
			raised_alarm: "Alarm raised",
			raised_warning: "Warning raised",
			cleared: "Cleared",
			settings: "Settings saved",
			settings_page: "Settings saved from this page",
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
			section_curve: "Heating curve"
		},
		analyses: {
			signature: "Energy signature",
			observing: "Watching only",
			control: "Under control",
			not_fitted: "Not fitted (warm, or no heating gas)",
			signature_hint: "Each day's heating gas against its mean outdoor temperature. Colder days take more; the line says how much more per degree. Days under control are drawn apart, so the two compare in the same weather.",
			no_days: "No day yet: the daily summaries are filled day by day, where gas and the outdoor temperature are known.",
			y_unit: "Up: heating gas per day ({unit}). Across: the day's mean outdoor temperature.",
			y_estimated: "Up: heating gas per day, estimated from the modulation in the unit of the boiler's gas figures. Across: the day's mean outdoor temperature.",
			day: "{date}: {outdoor} °C, {gas} — {group}",
			line: "{slope} more for each degree colder; no heating gas from {balance} °C up ({days} days, R² {r2})",
			no_line_too_few_days: "no line yet — it needs {days} heating days or more",
			no_line_too_little_spread: "no line yet — the days' outdoor temperatures must spread over {spread} K or more",
			no_line_not_heating: "no line — colder days did not take more gas",
			no_line_too_scattered: "no line — the days scatter too much for one",
			compare_less: "At {outdoor} °C: watching only {observing} a day, under control {control} — {percent} % less (likely {from}–{to} % less).",
			compare_more: "At {outdoor} °C: watching only {observing} a day, under control {control} — {percent} % more (likely {from}–{to} % more).",
			compare_none: "At {outdoor} °C: watching only {observing} a day, under control {control}. No difference shown: the days scatter more than the two lines lie apart.",
			signature_summary: "{count} days. Watching only: {observing}. Under control: {control}.",
			starts: "Burner starts by hour",
			starts_hint: "Heating starts in each hour of the last 4 weeks, darker for more. Many hours in a row with starts mean the boiler cycles; the bottom row is each hour's mean.",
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
			hint: "The last 24 h. The line breaks while the burner is off.",
			hint_no_flame: "The last 24 h as the boiler reports them. Without the flame signal, when the burner was off and the mean are not known.",
			not_mapped: "The boiler's modulation signal is not mapped. Pick it in the plugin's settings: Boiler signals, Modulation.",
			loading: "Loading the history…",
			no_history: "Nothing recorded in the last 24 h.",
			error: "The history could not be read: {message}",
			aria: "Burner modulation over the last 24 h: highest {highest}, mean while burning {mean}."
		},
		cards: {
			status: "Boiler: status",
			status_detail: "Smart Boiler's status with its reasons, the Control switch and the tiles.",
			schematic: "Boiler: schematic",
			schematic_detail: "The heating installation drawn from Smart Boiler's settings, with the circuits taking heat now.",
			curve: "Boiler: heating curve",
			curve_detail: "The heating curve with where Smart Boiler is now and its last 7 days; an administrator can preview and save a change.",
			timeline: "Boiler: last 24 h",
			timeline_detail: "The last 24 hours from the recorder — the water, flow, return and burns — with a scrubber and play.",
			modulation: "Boiler: burner modulation",
			modulation_detail: "The burner's modulation now, the day's highest and its mean while burning, with the last 24 hours from the recorder."
		},
		vt_thresholds: {
			title: "VT thresholds",
			devices: "Devices on",
			power: "Power",
			hint: "Versatile Thermostat starts the boiler when one of these is reached. With a device threshold of 1, a single valve held slightly open at its setpoint keeps the boiler running.",
			none: "Pick VT's two thresholds in the plugin's settings, under Control behaviour, to see and change them here.",
			settings: "Open the plugin's settings",
			missing: "not found",
			new_value: "New value for {name}",
			set: "Set",
			failed: "Not changed: {message}"
		}
	},
	pl: {
		panel: {
			title: "Kocioł",
			loading: "Wczytywanie…",
			not_running: "Smart Boiler nie działa. Sprawdź jego wpis w Ustawienia → Urządzenia i usługi.",
			error: "Strona nie mogła odczytać danych Smart Boiler: {message}"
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
			experimental: "(eksperymentalne)",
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
			water: "Woda — prośba wtyczki",
			water_confirmed: "kocioł potwierdził",
			water_waiting: "czeka na potwierdzenie kotła",
			water_none: "teraz bez prośby",
			flow: "Zasilanie",
			flow_detail: "woda wychodząca z kotła",
			return: "Powrót",
			return_detail: "woda wracająca",
			return_condensing: "poniżej 55 °C — kocioł kondensuje",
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
			rooms_link: "Pokoje w Versatile Thermostat"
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
			seen_value: "około {value} K",
			seen_detail: "widziane przy ostatnich ładowaniach ({count}) — w przybliżeniu: odczyt może mieć minutę",
			seen_none: "widać od {count} ładowań",
			disabled: "Ciepła woda jest wyłączona w kotle lub w bramce: kocioł jej nie grzeje.",
			not_taken: "Twoje włączanie wody mówi „{state}”, a kocioł tego nie pokazuje: polecenie nie zostało przyjęte.",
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
			change_elsewhere: "Zmienia się ją w integracji samej bramki.",
			admin_only: "Zmienić może tylko administrator.",
			enable: "Włączanie ciepłej wody",
			on: "Włącz",
			off: "Wyłącz",
			heat_now: "Grzej wodę teraz",
			heat_now_hint: "uruchamia Twój {name}",
			heat_now_builtin_hint: "podnosi zadaną do {raised}, aż kocioł ruszy (najwyżej 3 minuty), potem przywraca {original}",
			heat_now_runs_left: "zostało {left} z {max} uruchomień w ciągu 24 godzin",
			heat_now_refusal: {
				no_tank: "Tylko dla kotła z zasobnikiem ciepłej wody.",
				no_control: "Potrzebna jest Twoja encja, która zmienia zadaną.",
				busy: "Trwa uruchomienie.",
				limit: "Działało {max} razy w ciągu ostatnich 24 godzin: na razie nie więcej. Bramka zapisuje zadaną w swojej pamięci przy każdym zapisie.",
				control_unavailable: "Twoja encja zadanej jest niedostępna albo nie wiadomo, jaki ma zakres lub jednostkę.",
				setpoint_unknown: "Nie wiadomo teraz, jaką zadaną potwierdza kocioł.",
				temperature_unknown: "Nie wiadomo teraz, jaką temperaturę ma zasobnik.",
				charge_unknown: "Nie wiadomo, czy kocioł grzeje teraz wodę.",
				enabled_unknown: "Nie wiadomo, czy ciepła woda jest włączona.",
				hot_water_off: "Ciepła woda jest wyłączona.",
				not_confirmed: "Kocioł nie potwierdził jeszcze ostatniej zmiany zadanej.",
				charging: "Kocioł już grzeje wodę.",
				tank_warm: "Woda w zasobniku ma już zadaną temperaturę.",
				no_room: "Maksimum Twojej encji nie pozwala podnieść zadanej wystarczająco.",
				not_saved: "Nie udało się zapisać zadanej do przywrócenia, więc nic nie podniesiono."
			},
			heat_now_state: {
				raising: "Grzej wodę teraz: podnoszę zadaną…",
				waiting: "Grzej wodę teraz: czekam, aż kocioł zacznie ładować zasobnik (najwyżej 3 minuty).",
				started: "Grzej wodę teraz: ładowanie ruszyło. Za chwilę zadana wróci do {value}.",
				returning: "Grzej wodę teraz: przywracam zadaną {value}…",
				retrying: "Grzej wodę teraz: przywrócenie zadanej {value} jeszcze się nie udało. Wtyczka próbuje co minutę.",
				done_started: "Grzej wodę teraz o {time}: ładowanie ruszyło, a zadana wróciła do {value}.",
				done_no_charge: "Grzej wodę teraz o {time}: ładowanie nie ruszyło w ciągu 3 minut. Zadana wróciła do {value}.",
				done_not_taken: "Grzej wodę teraz o {time}: kocioł nie przyjął podniesionej zadanej, więc ładowanie nie ruszyło. Zadana wróciła do {value}.",
				done_left: "Grzej wodę teraz o {time}: zadaną zmieniono w międzyczasie, więc została tak, jak ją ustawiono.",
				done_recovered: "Grzej wodę teraz o {time}: dokończono uruchomienie przerwane restartem. Zadana wróciła do {value}."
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
			hot_water: "c.w.u.",
			cold_water: "zimna",
			tank_hot_water: "Ciepła woda (c.w.u.)",
			tank_cold_water: "Zimna woda",
			direct: "prosto z kotła",
			fixed_valve: "zawór termostatyczny {value} °C",
			other: "inna automatyka",
			other_need: "inna automatyka · potrzeba {value} °C",
			boiler_mixed: "mieszany przez kocioł",
			takes_heat: "bierze ciepło",
			no_heat: "nie bierze ciepła",
			legend_hot: "gorąca woda",
			legend_mixed: "zmieszana",
			legend_return: "powrót",
			legend_idle: "stoi",
			legend_moving: "białe kreski — woda płynie · zielone — pompa lub zawór pracuje",
			aria: "Instalacja: {status}. Ciepło biorą obiegi: {circuits}.",
			nobody: "żaden"
		},
		curve: {
			title: "Krzywa grzewcza",
			preview: "Podgląd zmian",
			preview_close: "Zamknij podgląd",
			where: "Gdzie jesteśmy",
			where_detail: "na zewnątrz, jak odczytuje krzywa → woda",
			where_none: "Woda nie jest jeszcze ustalona.",
			no_curve: "Sterowanie nie ustawia tu wody, więc nie ma krzywej.",
			legend_now: "gdzie jesteśmy",
			legend_days: "ostatnie 7 dni",
			legend_saved: "zapisana",
			legend_draft: "robocza",
			axis: "Temperatura na zewnątrz (°C), zimniej w prawo — w górę: woda (°C)",
			highest: "najwyższa {value}",
			lowest: "najniższa {value}",
			design_point: "Woda przy największym mrozie",
			limits: "Najniższa / najwyższa woda",
			correction: "Korekta komfortu",
			correction_on: "włączona, do {value} K",
			correction_off: "wyłączona",
			preview_hint: "Każda zmiana jest rysowana na wykresie przed zapisem: przerywana linia to zapisana krzywa, ciągła to nowa. Możesz też przeciągnąć niebieski punkt przy największym mrozie albo użyć strzałek, aby zmienić nachylenie.",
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
			save_body: "Ustawienia wtyczki zapiszą je z własnymi sprawdzeniami i przeładują się raz; sterowanie pójdzie dalej z nowymi wartościami.",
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
				slope: "O ile cieplejsza jest woda na każdy stopień chłodniej na zewnątrz. Obraca krzywą wokół jej punktu przy 20 °C na zewnątrz, więc najbardziej zmienia wodę w mrozy. Za strome marnuje gaz i każe palnikowi taktować; za płaskie zostawia pokoje zimne w mrozy.",
				shift: "Przesuwa całą krzywą w górę albo w dół o tyle samo przy każdej temperaturze na zewnątrz. Podnieś, gdy pokojom brakuje ciepła w łagodne dni; obniż, gdy się przegrzewają. W górę marnuje gaz; w dół zostawia pokoje zimne.",
				ramp_k_per_min: "Jak szybko może się zmieniać nastawa wody, w K na minutę. Wolniej oszczędza kocioł i pokoje mniej się przegrzewają; za wolno i pokoje późno się nagrzewają. Nie przesuwa krzywej.",
				decision_interval_min: "Jak często wtyczka od nowa ustala temperaturę wody, w minutach. Krócej: szybciej za pogodą, ale woda częściej się zmienia; dłużej: spokojniej. Włączanie grzania i tak idzie od razu za kotłem centralnym VT. Nie przesuwa krzywej."
			}
		},
		timeline: {
			title: "Ostatnie 24 h",
			hint: "Przewiń albo odtwórz dobę: kafelki, schemat, krzywa i modulacja pokażą tamtą chwilę.",
			hint_alone: "Przewiń albo odtwórz dobę: wykres, stany kotła i legenda pokażą tamtą chwilę.",
			play: "Odtwórz dobę",
			pause: "Zatrzymaj",
			now: "Teraz",
			slider: "Chwila doby",
			legend_requested: "prośba wtyczki",
			legend_flow: "zasilanie",
			legend_return: "powrót",
			legend_dhw: "ciepła woda",
			legend_dhw_setpoint: "zadana ciepłej wody",
			lane_demand: "VT woła o ciepło",
			lane_flame: "płomień",
			lane_ch: "ogrzewanie",
			lane_dhw: "ciepła woda",
			lane_on: "wł.",
			lane_off: "wył.",
			loading: "Wczytywanie historii…",
			no_history: "Brak historii: recorder nie zapisuje tych encji.",
			error: "Nie udało się odczytać historii: {message}"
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
			burner_hours: "Godziny palnika",
			burner_hours_detail: "ogrzewanie, ostatnie 24 h",
			condensing_share: "Kondensacja",
			condensing_share_detail: "czasu palenia ogrzewania z powrotem poniżej 55 °C",
			timeline: "Palenia — ostatnie 24 h",
			heat: "ogrzewanie",
			dhw: "ciepła woda",
			unknown: "nieznany rodzaj",
			burn: "{from}–{to} · {minutes} min · {kind}",
			summary: "{count} paleń w ostatnich 24 h: ogrzewanie {heat}, ciepła woda {dhw}, nieznany rodzaj {unknown}.",
			lengths: "Jak długo trwały palenia ogrzewania",
			lengths_hint: "Palenia z ostatnich 24 h według długości. Krótkie palenia zużywają kocioł i gaz.",
			short: "{count} krótkich (poniżej {value} min)",
			minutes: "minuty",
			count: "{label} min: {count}",
			as_of: "Tak, jak widzi je analiza monitora z {time}.",
			none: "Brak paleń w ostatnich 24 h.",
			no_analysis: "Monitor nie przeanalizował jeszcze paleń.",
			error: "Nie udało się odczytać paleń: {message}"
		},
		use: {
			gas_per_degree_day: "Gaz na stopniodzień",
			gas_per_degree_day_detail: "ostatnie 7 dni — z licznika gazu albo oszacowane",
			degree_days: "Stopniodni",
			degree_days_detail: "ostatnie 7 dni, od progu grzania",
			weeks: "Gaz na stopniodzień — 12 tygodni",
			weeks_hint: "Ile gazu dom potrzebuje na każdy stopień chłodu. Pogoda się wyrównuje, więc tygodnie da się porównać. Niżej = lepiej.",
			week: "Tydzień od {date}: {value}",
			week_none: "Tydzień od {date}: {why}",
			week_band: "Tydzień od {date}: {value} (prawdopodobnie {low}–{high}, z rozrzutu dni tego domu)",
			why: {
				no_week: "jeszcze nieznane — podsumowania dni przybywają dzień po dniu",
				days: "jeszcze nieznane — potrzeba 7 pełnych dni danych",
				gas: "nieznane — w któryś dzień brakuje gazu: nie ma odczytu licznika ani oszacowania z modulacji",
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
			settings: "Ustawienia",
			other: "Reszta",
			normal: "w granicach zwykłej zmienności dzień do dnia",
			not_judged: "nie oceniono",
			no_report: "Jeszcze bez raportu: potrzebuje dwóch dni danych.",
			error: "Nie udało się odczytać zużycia: {message}"
		},
		checks: {
			history: "Historia",
			not_known: "Nieznany",
			since: "Obserwacja od {date}",
			left_out: "Pominięte dni: {count} — wtedy wtyczka sterowała kotłem",
			verdict_hint: "Czy warto włączyć sterowanie — z dni, w których wtyczka tylko obserwowała kocioł. Powody poniżej mówią dlaczego.",
			days: "{value} dni",
			against: "{value} (granica {limit})",
			under_3_min: "poniżej 3 min: {value}",
			sizing: "Kocioł a dom",
			sizing_min: "najniższa moc {value} kW",
			sizing_max: "najwyższa moc {value} kW",
			sizing_load: "dom potrzebuje około {value} kW przy {outdoor} °C (obciążenie projektowe)",
			kind_problem: "problem",
			kind_missing: "nie oceniono",
			kind_data: "potrzeba jeszcze danych",
			kind_fine: "w porządku",
			alarms: "Alarmy",
			alarms_count: "aktywne: {active} z {all}",
			no_alarm: "Żaden alarm ani ostrzeżenie nie jest aktywne.",
			clear: "W porządku: {count}",
			alarms_hint: "Wybierz jeden, by zobaczyć jego historię. Alarmy obserwacji tylko informują: nigdy nie zmieniają sterowania.",
			severity_alarm: "Alarm",
			severity_warning: "Ostrzeżenie",
			severity_unknown: "Nieznany",
			severity_clear: "W porządku",
			signals: "Sygnały",
			link_on: "Łącze z kotłem działa",
			link_off: "Łącze z kotłem utracone",
			signal_ok: "Działa",
			signal_stale: "Długo bez odczytu",
			signal_unavailable: "Niedostępny",
			signal_not_mapped: "Nieprzypisany",
			no_signal: "Żaden sygnał nie jest przypisany.",
			not_mapped: "Nieprzypisane: {names}",
			building: "Budynek",
			building_hint: "Co wtyczka wie o domu. Wartość wpisana przez Ciebie zawsze wygrywa; zmierzoną wtyczka dopasowuje z obserwowanych dni.",
			entered: "wpisana {value}",
			measured: "zmierzona {value}, pewność {confidence} %",
			measured_range: "zmierzona {value} (prawdopodobnie {from}–{to}), pewność {confidence} %",
			not_measured: "jeszcze niezmierzona",
			mismatch: "Wpisana i zmierzona się różnią",
			admin_only: "Tylko administrator może zapomnieć zmierzoną wartość.",
			reset_body: "Zmierzona wartość zostanie zapomniana i dopasowana od nowa z dni, które zaczną się po tej chwili. Wartość wpisana przez Ciebie zostaje i wygrywa jak dotąd. Sterowanie i ustawienia się nie zmieniają.",
			reset: "Zapomnij",
			cancel: "Anuluj",
			reset_failed: "Nie udało się zapomnieć wartości: {message}",
			lowest_water_hint: "Wtyczka nigdy jej nie ustawia: to wartość do rozważenia jako najniższa temperatura wody krzywej, w ustawieniach."
		},
		journal: {
			title: "Dziennik",
			window: "Pokazany czas",
			days_1: "24 h",
			days_3: "3 dni",
			days_7: "7 dni",
			days_14: "14 dni",
			hint: "Co wtyczka zdecydowała i dlaczego. Przeciągnij po pasach, by przybliżyć. Trzyma {days} dni, najwyżej {max} wpisów.",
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
			took_over: "Sterowanie trzyma kocioł",
			handed_back: "Sterowanie oddało kocioł",
			raised_alarm: "Alarm",
			raised_warning: "Ostrzeżenie",
			cleared: "Ustąpił",
			settings: "Zapisano ustawienia",
			settings_page: "Zapisano ustawienia z tej strony",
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
			section_curve: "Krzywa grzewcza"
		},
		analyses: {
			signature: "Sygnatura energetyczna",
			observing: "Tylko obserwacja",
			control: "Pod sterowaniem",
			not_fitted: "Poza linią (ciepło albo bez gazu na grzanie)",
			signature_hint: "Gaz na grzanie każdego dnia wobec średniej temperatury zewnętrznej. Zimniejsze dni biorą więcej; linia mówi, o ile więcej na każdy stopień. Dni pod sterowaniem są rysowane osobno, więc oba zestawy da się porównać przy tej samej pogodzie.",
			no_days: "Jeszcze żadnego dnia: podsumowania przybywają dzień po dniu, gdy znany jest gaz i temperatura zewnętrzna.",
			y_unit: "W górę: gaz na grzanie na dzień ({unit}). W poprzek: średnia temperatura zewnętrzna dnia.",
			y_estimated: "W górę: gaz na grzanie na dzień, oszacowany z modulacji w jednostce danych gazu kotła. W poprzek: średnia temperatura zewnętrzna dnia.",
			day: "{date}: {outdoor} °C, {gas} — {group}",
			line: "o {slope} więcej na każdy stopień chłodniej; bez gazu na grzanie od {balance} °C w górę (dni: {days}, R² {r2})",
			no_line_too_few_days: "jeszcze bez linii — potrzeba co najmniej {days} dni grzania",
			no_line_too_little_spread: "jeszcze bez linii — temperatury zewnętrzne dni muszą się rozkładać na co najmniej {spread} K",
			no_line_not_heating: "bez linii — zimniejsze dni nie brały więcej gazu",
			no_line_too_scattered: "bez linii — dni są zbyt rozrzucone",
			compare_less: "Przy {outdoor} °C: tylko obserwacja {observing} na dzień, pod sterowaniem {control} — o {percent} % mniej (prawdopodobnie o {from}–{to} % mniej).",
			compare_more: "Przy {outdoor} °C: tylko obserwacja {observing} na dzień, pod sterowaniem {control} — o {percent} % więcej (prawdopodobnie o {from}–{to} % więcej).",
			compare_none: "Przy {outdoor} °C: tylko obserwacja {observing} na dzień, pod sterowaniem {control}. Różnicy nie widać: dni rozrzucone są bardziej, niż obie linie są od siebie oddalone.",
			signature_summary: "Dni: {count}. Tylko obserwacja: {observing}. Pod sterowaniem: {control}.",
			starts: "Starty palnika według godzin",
			starts_hint: "Starty grzania w każdej godzinie ostatnich 4 tygodni, ciemniej = więcej. Wiele godzin z rzędu ze startami to taktowanie kotła; dolny wiersz to średnia każdej godziny.",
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
			hint: "Ostatnie 24 h. Linia urywa się, gdy palnik nie pali.",
			hint_no_flame: "Ostatnie 24 h tak, jak podaje je kocioł. Bez sygnału płomienia nie wiadomo, kiedy palnik nie palił, ani jaka jest średnia.",
			not_mapped: "Sygnał modulacji kotła nie jest przypisany. Wybierz go w ustawieniach wtyczki: Sygnały kotła, Modulacja.",
			loading: "Wczytuję historię…",
			no_history: "Nic nie zapisano w ostatnich 24 h.",
			error: "Nie udało się odczytać historii: {message}",
			aria: "Modulacja palnika w ostatnich 24 h: najwyższa {highest}, średnia przy paleniu {mean}."
		},
		cards: {
			status: "Kocioł: stan",
			status_detail: "Stan Smart Boilera z przyczynami, przełącznik sterowania i kafelki.",
			schematic: "Kocioł: schemat",
			schematic_detail: "Instalacja grzewcza narysowana z ustawień Smart Boilera, z obiegami, które teraz biorą ciepło.",
			curve: "Kocioł: krzywa grzewcza",
			curve_detail: "Krzywa grzewcza z tym, gdzie Smart Boiler jest teraz, i jego ostatnimi 7 dniami; administrator może podejrzeć i zapisać zmianę.",
			timeline: "Kocioł: ostatnie 24 h",
			timeline_detail: "Ostatnie 24 godziny z recordera — woda, zasilanie, powrót i palenia — z suwakiem i odtwarzaniem.",
			modulation: "Kocioł: modulacja palnika",
			modulation_detail: "Modulacja palnika teraz, najwyższa w dobie i średnia przy paleniu, z ostatnimi 24 godzinami z recordera."
		},
		vt_thresholds: {
			title: "Progi VT",
			devices: "Włączone urządzenia",
			power: "Moc",
			hint: "Versatile Thermostat włącza kocioł, gdy któryś z nich zostanie osiągnięty. Przy progu urządzeń 1 jeden zawór lekko uchylony przy nastawie podtrzymuje pracę kotła.",
			none: "Wybierz dwa progi VT w ustawieniach wtyczki, w Zachowaniu sterowania, by widzieć je i zmieniać tutaj.",
			settings: "Otwórz ustawienia wtyczki",
			missing: "nie znaleziono",
			new_value: "Nowa wartość: {name}",
			set: "Ustaw",
			failed: "Nie zmieniono: {message}"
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
// src/refetch.ts
function Be(e) {
	return e?.code === "not_running";
}
async function Ve(e, t) {
	let n = Math.max(1, Math.floor(t.withinMs / t.everyMs));
	for (let r = 1; r <= n; r += 1) {
		await t.wait(t.everyMs);
		try {
			return {
				kind: "ready",
				value: await e()
			};
		} catch (e) {
			if (!Be(e)) return {
				kind: "error",
				error: e
			};
		}
	}
	return { kind: "not_running" };
}
// src/time.ts
var He = 6e4, Ue = 1440;
function M(e) {
	return e?.locale?.time_zone === "server" ? e.config?.time_zone : void 0;
}
function We(e) {
	return e?.config?.time_zone;
}
function Ge(e) {
	let t = We(e);
	return t ? (M(e) ?? new Intl.DateTimeFormat().resolvedOptions().timeZone) !== t : !1;
}
var Ke = /* @__PURE__ */ new Map();
function qe(e) {
	let t = e ?? "", n = Ke.get(t);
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
		Ke.set(t, n);
	}
	return n;
}
function N(e, t) {
	let n = Object.fromEntries(qe(t).formatToParts(e).map((e) => [e.type, e.value]));
	return {
		date: `${n.year}-${n.month}-${n.day}`,
		day: Number(n.day),
		hour: Number(n.hour),
		minute: Number(n.minute)
	};
}
function Je(e, t) {
	return N(e, t).hour;
}
function Ye(e, t) {
	return N(e, t).day;
}
function Xe(e, t) {
	let { hour: n, minute: r } = N(e, t);
	return `${String(n).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
function Ze(e, t) {
	let n = N(e, t), r = Math.floor(e / He) * He + (Ue - n.hour * 60 - n.minute) * He, i = N(r, t), a = i.hour * 60 + i.minute;
	return a !== 0 && (r += (a > Ue / 2 ? Ue - a : -a) * He), N(r, t).date === n.date && (r += 60 * He), r;
}
// src/analyses.ts
function Qe(e) {
	let { change_low: t, change_high: n } = e;
	return !e.shown || t == null || n == null ? null : e.change <= 0 ? [Math.abs(n), Math.abs(t)] : [t, n];
}
function $e(e, t, n = 5) {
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
function et(e) {
	let t = e.days.map((e) => e.outdoor), n = e.days.map((e) => e.gas);
	for (let r of [e.observing, e.control]) r.line && (t.push(r.line.low, r.line.high), n.push(r.line.intercept + r.line.slope * r.line.low));
	if (!t.length) return {
		x: [-10, 20],
		y: [0, 10]
	};
	let r = $e(Math.min(...t) - 1, Math.max(...t) + 1), i = $e(0, Math.max(...n, .1));
	return {
		x: [r.low, r.high],
		y: [0, i.high]
	};
}
function tt(e, t, n = 5) {
	let { step: r } = $e(e, t, n), i = [];
	for (let n = Math.ceil(e / r - 1e-9) * r; n <= t + 1e-9; n += r) i.push(Math.round(n * 1e6) / 1e6 || 0);
	return i;
}
function nt(e, t, n) {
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
function rt(e) {
	let t = e.filter((e) => e.hours[0] != null);
	return Array.from({ length: 24 }, (e, n) => t.length ? t.reduce((e, t) => e + (t.hours[n] ?? 0), 0) / t.length : null);
}
function it(e, t) {
	return e <= 0 || t <= 0 ? 0 : Math.min(5, Math.max(1, Math.ceil(e / t * 5)));
}
// src/format.ts
var at = /* @__PURE__ */ new Set([
	"unknown",
	"unavailable",
	"none",
	""
]);
function P(e) {
	if (e == null || at.has(e)) return null;
	let t = Number(e);
	return Number.isFinite(t) ? t : null;
}
function F(e, t, n = 1) {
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
function I(e, t) {
	return e == null ? "—" : `${F(e, t, 1)} °C`;
}
// src/timeline.ts
var ot = 36e5, st = 24 * ot;
function ct(e) {
	let t = [
		"control_state",
		"control_setpoint",
		"demand_count",
		"boiler_called",
		"control"
	].map((t) => e.entities[t]).filter((e) => !!e), n = e.hot_water_controls ?? {}, r = [n.dhw_setpoint_control, n.dhw_enable_control].filter((e) => !!e);
	return [.../* @__PURE__ */ new Set([
		...Object.values(e.signals),
		...t,
		...e.weather ? [e.weather] : [],
		...e.heat_demand ? [e.heat_demand] : [],
		...r
	])];
}
function lt(e, t) {
	let n = e.signals, r = e.hot_water_controls?.dhw_setpoint_control, i = n.dhw_setpoint ? L(t[n.dhw_setpoint]) : r?.startsWith("water_heater.") || r?.startsWith("climate.") ? L(t[r], "temperature") : [];
	return {
		temperature: n.dhw_temperature ? L(t[n.dhw_temperature]) : [],
		setpoint: i
	};
}
function ut(e, t, n, r, i) {
	let a = [
		["demand", e.heat_demand ?? e.entities.boiler_called],
		["flame", e.signals.flame],
		["ch", e.signals.ch_active],
		["dhw", e.signals.dhw_active]
	], o = [];
	for (let [e, s] of a) {
		if (!s) continue;
		let a = t[s], c = pt(a, i)?.state;
		o.push({
			key: e,
			stretches: gt(a, n, r, (e) => e === "on"),
			on: c === "on" || c !== "off" && null
		});
	}
	return o;
}
function dt(e) {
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
function ft(e, t, n, r) {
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
function pt(e, t) {
	if (!e?.length || e[0].t > t) return;
	let n = 0, r = e.length - 1;
	for (; n < r;) {
		let i = n + r + 1 >> 1;
		e[i].t <= t ? n = i : r = i - 1;
	}
	return e[n];
}
function mt(e, t, n) {
	let r = { ...n };
	for (let [i, a] of Object.entries(e)) {
		if (!a.length) continue;
		let e = pt(a, t), o = new Date(e?.t ?? t).toISOString();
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
function L(e, t) {
	return (e ?? []).map((e) => {
		let n = t ? e.attributes[t] : e.state, r = typeof n == "number" ? n : P(typeof n == "string" ? n : null);
		return [e.t, Number.isFinite(r) ? r : null];
	});
}
function R(e) {
	return e.some(([, e]) => e != null);
}
function ht(e, t) {
	let n = null;
	for (let [r, i] of e) {
		if (r > t) break;
		n = i;
	}
	return n;
}
function gt(e, t, n, r) {
	let i = [], a = null, o = e ?? [], s = pt(o, t);
	s && r(s.state) && (a = t);
	for (let e of o) e.t <= t || e.t > n || (r(e.state) && a == null && (a = e.t), !r(e.state) && a != null && (i.push([a, e.t]), a = null));
	return a != null && i.push([a, n]), i;
}
function _t(e, t, n, r, i, a, o) {
	let s = (e) => (Math.min(n, Math.max(t, e)) - t) / (n - t) * a, c = (e) => (i - e) / (i - r) * o, l = "", u = !1;
	for (let r = 0; r < e.length; r++) {
		let [i, a] = e[r], o = r + 1 < e.length ? e[r + 1][0] : n;
		o <= t || i >= n || (a == null ? u = !1 : (l += `${u ? "L" : "M"}${s(Math.max(i, t)).toFixed(1)} ${c(a).toFixed(1)}L${s(o).toFixed(1)} ${c(a).toFixed(1)}`, u = !0));
	}
	return l;
}
function vt(e) {
	let t = e.flat().flatMap(([, e]) => e == null ? [] : [e]);
	if (!t.length) return [20, 60];
	let n = Math.floor((Math.min(...t) - 2) / 10) * 10, r = Math.ceil((Math.max(...t) + 2) / 10) * 10;
	return r - n < 20 && (r = n + 20), [n, r];
}
function yt(e, t, n, r, i) {
	let a = [], o = Math.ceil(e / (n * ot)) * n * ot;
	for (let e = o; e <= t; e += n * ot) a.push({
		t: e,
		label: z(e, r, i)
	});
	return a;
}
function z(e, t, n) {
	try {
		return new Intl.DateTimeFormat(t, {
			hour: "2-digit",
			minute: "2-digit",
			timeZone: n
		}).format(e);
	} catch {
		return Xe(e, n);
	}
}
// src/journal.ts
var bt = 36e5, xt = 24 * bt, St = [
	1,
	3,
	7,
	14
], Ct = [
	"control",
	"call",
	"water",
	"alarm",
	"settings"
], wt = {
	started: "control",
	stopped: "control",
	took_over: "control",
	handed_back: "control",
	call_on: "call",
	call_off: "call",
	water: "water",
	circuit_need: "water",
	circuit_need_end: "water",
	alarm_on: "alarm",
	alarm_off: "alarm",
	settings: "settings"
};
function B(e) {
	return wt[e.kind] ?? "control";
}
var Tt = (e) => e.at * 1e3;
function Et(e, t, n, r, i) {
	let a = [], o = null;
	for (let s of e) {
		let e = Tt(s);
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
function Dt(e, t, n) {
	return Et(e, t, n, (e) => e.kind === "call_on", (e) => e.kind === "call_off");
}
function Ot(e, t, n) {
	return Et(e, t, n, (e) => e.kind === "took_over", (e) => e.kind === "handed_back");
}
function kt(e, t, n) {
	return [...new Set(e.filter((e) => e.kind === "alarm_on").map((e) => e.subject ?? ""))].flatMap((r) => {
		let i = [], a = null, o = "warning";
		for (let s of e) {
			let e = Tt(s);
			if (e > n) break;
			let c = s.subject === r;
			c && s.kind === "alarm_on" ? a == null ? (a = e, o = s.level ?? "alarm") : s.level !== "warning" && (o = "alarm") : a != null && (c && s.kind === "alarm_off" || s.kind === "stopped") && (e >= t && i.push({
				subject: r,
				level: o,
				span: {
					start: Math.max(a, t),
					end: e,
					open: !1
				}
			}), a = null);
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
function At(e, t, n) {
	let r = [], i = null;
	for (let a of e) {
		let e = Tt(a);
		if (e > n) break;
		let o = i;
		if (a.kind === "water" && typeof a.value == "number") o = a.value;
		else if (a.kind === "handed_back" || a.kind === "stopped" || a.kind === "started") o = null;
		else continue;
		e < t || (r.length || r.push([t, i]), r.push([e, o])), i = o;
	}
	return r.length || r.push([t, i]), r.push([n, i]), r;
}
function jt(e, t, n, r) {
	return e.filter((e) => Tt(e) >= t && Tt(e) <= n && r.has(B(e))).reverse();
}
function Mt(e, t, n, r = !1, i) {
	let a = t - e;
	if (a <= 1296e5) {
		let o = (a <= 432e5 ? 2 : r ? 6 : 3) * bt, s = [];
		for (let r = Math.ceil(e / o) * o; r <= t; r += o) s.push({
			t: r,
			label: z(r, n, i)
		});
		return s;
	}
	let o = a / xt, s = o > 8 ? r ? 4 : 2 : r && o > 4 ? 2 : 1, c = [], l = 0;
	for (let r = Ze(e, i); r <= t; r = Ze(r, i), l++) l % s || c.push({
		t: r,
		label: V(r, n, i)
	});
	return c;
}
function V(e, t, n) {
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
function Nt(e) {
	let t = e.flatMap(([, e]) => e == null ? [] : [e]);
	if (!t.length) return [20, 60];
	let n = Math.floor((Math.min(...t) - 1) / 5) * 5, r = Math.ceil((Math.max(...t) + 1) / 5) * 5;
	return r - n < 10 && (r = n + 10), [n, r];
}
// src/analyses-view.ts
var Pt = "vtherm-smart-boiler-analyses", Ft = 18e5, It = 28, H = 300, U = {
	left: 44,
	right: 20,
	top: 12,
	bottom: 30
}, Lt = class extends A {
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
		super(), this.answer = null, this.error = "", this.width = 640, this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchDays(), Ft);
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
			this.answer = await this.hass.callWS({ type: "vtherm_smart_boiler/days" }), this.error = "";
		} catch (e) {
			let t = e?.message;
			this.error = this.t("analyses.error", { message: typeof t == "string" ? t : String(e) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	gas(e, t) {
		return `${F(e, this.language, e < 10 ? 2 : 1)}${t ? ` ${t}` : ""}`;
	}
	dayText(e, t) {
		return this.t("analyses.day", {
			date: V(e.start * 1e3, this.language, We(this.hass)),
			outdoor: F(e.outdoor, this.language, 1),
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
				spread: F(t?.min_spread_k ?? 8, this.language, 0)
			});
		}
		return this.t("analyses.line", {
			slope: this.gas(-n.slope, t),
			balance: F(n.balance, this.language, 1),
			days: String(n.days),
			r2: F(n.r_squared, this.language, 2)
		});
	}
	plot(e, t) {
		let n = Math.max(260, this.width), { x: [r, i], y: [a, o] } = et(e), s = (e) => U.left + (e - r) / (i - r) * (n - U.left - U.right), c = (e) => H - U.bottom - (e - a) / (o - a) * (H - U.top - U.bottom), l = ["observing", "control"].flatMap((t) => {
			let n = e[t].line;
			if (!n) return [];
			let r = (e) => n.intercept + n.slope * e;
			return [E`<line class="fit ${t}" x1=${s(n.low)} y1=${c(r(n.low))} x2=${s(n.high)} y2=${c(r(n.high))}></line>`];
		}), u = (e) => E`<circle
        class="day ${e.controlled ? "control" : "observing"} ${e.fitted ? "" : "hollow"}"
        cx=${s(e.outdoor)}
        cy=${c(e.gas)}
        r="4.5"
        @mouseenter=${() => this.hovered = this.dayText(e, t)}
        @mouseleave=${() => this.hovered = ""}
      ><title>${this.dayText(e, t)}</title></circle>`;
		return T`<svg
      class="signature"
      width=${n}
      height=${H}
      viewBox="0 0 ${n} ${H}"
      role="img"
      aria-label=${this.t("analyses.signature_summary", {
			count: String(e.days.length),
			observing: this.fitText(e.observing, t),
			control: this.fitText(e.control, t)
		})}
    >
      ${tt(a, o).map((e) => E`<line class="grid" x1=${U.left} x2=${n - U.right} y1=${c(e)} y2=${c(e)}></line>
          <text class="tick" x=${U.left - 6} y=${c(e) + 4} text-anchor="end">${F(e, this.language, +(e < 1 && e > 0))}</text>`)}
      ${tt(r, i, n < 420 ? 4 : 6).map((e) => E`<line class="grid" x1=${s(e)} x2=${s(e)} y1=${U.top} y2=${H - U.bottom}></line>
          <text class="tick" x=${s(e)} y=${H - U.bottom + 16} text-anchor=${s(e) > n - U.right - 20 ? "end" : "middle"}>${F(e, this.language, 0)} °C</text>`)}
      ${l}
      ${e.days.filter((e) => !e.controlled).map(u)}
      ${e.days.filter((e) => e.controlled).map(u)}
    </svg>`;
	}
	signatureCard(e) {
		let t = e.signature, n = e.gas_unit ?? "", r = t?.comparison;
		return T`<section class="card">
      <div class="head">
        <h3>${this.t("analyses.signature")}</h3>
        <div class="legend">
          <span><i class="dot observing"></i>${this.t("analyses.observing")}</span>
          <span><i class="dot control"></i>${this.t("analyses.control")}</span>
          <span><i class="dot hollow"></i>${this.t("analyses.not_fitted")}</span>
        </div>
      </div>
      <p class="muted small">${this.t("analyses.signature_hint")}</p>
      ${!t || t.days.length === 0 ? T`<p class="muted">${this.t("analyses.no_days")}</p>` : T`<div class="plot">${this.plot(t, n)}</div>
            <p class="muted small axis-note">
              ${n ? this.t("analyses.y_unit", { unit: n }) : this.t("analyses.y_estimated")}
            </p>
            <p class="hover small" aria-live="polite">${this.hovered || "\xA0"}</p>
            <div class="fits">
              <p><i class="dot observing"></i><b>${this.t("analyses.observing")}:</b> ${this.fitText(t.observing, n)}</p>
              <p><i class="dot control"></i><b>${this.t("analyses.control")}:</b> ${this.fitText(t.control, n)}</p>
              ${r ? T`<p class="compare">${this.compareText(r, n)}</p>` : D}
            </div>`}
    </section>`;
	}
	compareText(e, t) {
		let n = {
			outdoor: F(e.outdoor, this.language, 1),
			observing: this.gas(e.observing, t),
			control: this.gas(e.control, t)
		}, r = Qe(e);
		if (!e.shown || !r) return this.t("analyses.compare_none", n);
		let i = (e) => F(e * 100, this.language, 0);
		return this.t(e.change <= 0 ? "analyses.compare_less" : "analyses.compare_more", {
			...n,
			percent: i(Math.abs(e.change)),
			from: i(r[0]),
			to: i(r[1])
		});
	}
	startsCard(e) {
		let t = We(this.hass), n = nt(e.days, It, t), r = rt(n), i = Math.max(1, ...n.flatMap((e) => e.hours.map((e) => e ?? 0))), a = this.language, o = (e) => String(e).padStart(2, "0");
		return T`<section class="card">
      <div class="head">
        <h3>${this.t("analyses.starts")}</h3>
        <div class="legend scale" aria-hidden="true">
          <span>0</span>${[
			1,
			2,
			3,
			4,
			5
		].map((e) => T`<i class="cell l${e}"></i>`)}<span>${i}</span>
          <span><i class="cell none"></i>${this.t("analyses.not_kept")}</span>
        </div>
      </div>
      <p class="muted small">${this.t("analyses.starts_hint")}</p>
      ${Ge(this.hass) && t ? T`<p class="muted small">${this.t("analyses.hours_zone", { zone: t })}</p>` : D}
      ${n.length === 0 ? T`<p class="muted">${this.t("analyses.no_days")}</p>` : T`<div class="calendar" role="table" aria-label=${this.t("analyses.starts")}>
            <div class="row head-row" role="row">
              <span class="day" role="columnheader"></span>
              ${Array.from({ length: 24 }, (e, t) => T`<span class="hour" role="columnheader">${t % 3 == 0 ? o(t) : ""}</span>`)}
              <span class="sum" role="columnheader">Σ</span>
            </div>
            ${n.map((e) => T`<div class="row" role="row">
                <span class="day" role="rowheader">${V(e.start * 1e3, a, t)}</span>
                ${e.hours.map((n, r) => {
			let s = n == null ? this.t("analyses.hour_not_kept", { date: V(e.start * 1e3, a, t) }) : this.t("analyses.hour", {
				date: V(e.start * 1e3, a, t),
				hour: o(r),
				count: String(n)
			});
			return T`<span
                    class="cell ${n == null ? "none" : `l${it(n, i)}`}"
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
			return T`<span class="bar" role="cell" title=${e == null ? "" : F(e, a, 1)}>
                  <i style="height: ${t.toFixed(1)}%"></i>
                </span>`;
		})}
              <span class="sum"></span>
            </div>
          </div>`}
    </section>`;
	}
	render() {
		if (!this.hass || !this.installation) return D;
		let e = this.answer;
		return this.error ? T`<p class="error card" role="alert">${this.error}</p>` : e ? T`${this.signatureCard(e)} ${this.startsCard(e)}` : D;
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
    @container (max-width: 600px) {
      .row {
        grid-template-columns: 48px repeat(24, minmax(0, 1fr)) 24px;
        gap: 1px;
      }
    }
    .day {
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
      overflow: hidden;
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
customElements.get("vtherm-smart-boiler-analyses") || customElements.define(Pt, Lt);
// src/burner.ts
var Rt = [
	0,
	5,
	10,
	15,
	20,
	30,
	45
];
function zt(e, t, n) {
	return e.filter((e) => e.end > t - n && e.start <= t).sort((e, t) => e.start - t.start);
}
function Bt(e) {
	let t = e?.attributes.under_3_min;
	return typeof t == "number" && Number.isFinite(t) ? t : null;
}
function Vt(e, t) {
	let n = [.../* @__PURE__ */ new Set([...Rt, t])].filter((e) => e >= 0).sort((e, t) => e - t), r = n.map((e, r) => ({
		from: e,
		to: r + 1 < n.length ? n[r + 1] : Infinity,
		count: 0,
		short: e < t
	}));
	for (let t of e) {
		if (t.kind !== "ch") continue;
		let e = (t.end - t.start) / 60, n = r.find((t) => e >= t.from && e < t.to);
		n && (n.count += 1);
	}
	return r;
}
function Ht(e) {
	return Math.max(1, Math.round((e.end - e.start) / 60));
}
// src/burner-view.ts
var Ut = "vtherm-smart-boiler-burner", Wt = 86400, Gt = 3e5, Kt = [
	["starts_per_hour", 1],
	["median_burn", 0],
	["short_burn_share", 0],
	["burner_hours", 1],
	["condensing_share", 0]
], qt = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 },
			hovered: { state: !0 }
		};
	}
	constructor() {
		super(), this.answer = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchBurns(), Gt);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	firstUpdated() {
		this.fetchBurns();
	}
	async fetchBurns() {
		if (this.hass) try {
			this.answer = await this.hass.callWS({ type: "vtherm_smart_boiler/burns" }), this.error = "";
		} catch (e) {
			let t = e?.message;
			this.error = this.t("burner.error", { message: typeof t == "string" ? t : String(e) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	tiles() {
		let e = this.hass, t = this.installation, n = this.language, r = F(t.short_burn_min, n, 0);
		return Kt.flatMap(([i, a]) => {
			let o = e.states[t.entities[i] ?? ""];
			if (!o) return [];
			let s = P(o.state), c = o.attributes.unit_of_measurement, l = s == null ? "—" : `${F(s, n, a)}${typeof c == "string" && c !== "/h" ? ` ${c}` : ""}`, u = i === "short_burn_share" ? Bt(o) : null;
			return [T`<div class="card tile">
          <div class="tile-label">${this.t(`burner.${i}`)}</div>
          <div class="tile-value">${l}</div>
          <div class="muted small">${this.t(`burner.${i}_detail`, { value: r })}</div>
          ${u == null ? D : T`<div class="muted small">${this.t("burner.under_3_min", { value: F(u, n, 0) })}</div>`}
        </div>`];
		});
	}
	burnText(e, t) {
		return this.t("burner.burn", {
			from: z(e.start * 1e3, t, M(this.hass)),
			to: z(e.end * 1e3, t, M(this.hass)),
			minutes: String(Ht(e)),
			kind: this.t(`burner.${e.kind === "ch" ? "heat" : e.kind}`)
		});
	}
	render() {
		if (!this.hass || !this.installation) return D;
		let e = this.language, t = this.answer, n = Date.now() / 1e3, r = n - Wt, i = t ? zt(t.burns, n, Wt) : [], a = Vt(i, this.installation.short_burn_min), o = Math.max(4, ...a.map((e) => e.count)), s = a.filter((e) => e.short).reduce((e, t) => e + t.count, 0), c = (e) => `${((Math.max(e, r) - r) / Wt * 100).toFixed(3)}%`, l = (e) => `${Math.max(.25, (e.end - Math.max(e.start, r)) / Wt * 100).toFixed(3)}%`, u = (e) => String(i.filter((t) => t.kind === e).length), d = (t, n) => n === Infinity ? `${F(t, e, 0)}+` : `${F(t, e, 0)}–${F(n, e, 0)}`;
		return T`
      <section class="tiles">${this.tiles()}</section>
      <section class="card">
        <div class="head">
          <h3>${this.t("burner.timeline")}</h3>
          <div class="legend">
            <span><i class="box ch"></i>${this.t("burner.heat")}</span>
            <span><i class="box dhw"></i>${this.t("burner.dhw")}</span>
            <span><i class="box unknown"></i>${this.t("burner.unknown")}</span>
          </div>
        </div>
        ${this.error ? T`<p class="error" role="alert">${this.error}</p>` : t ? t.at == null ? T`<p class="muted">${this.t("burner.no_analysis")}</p>` : T`
                  <div
                    class="strip"
                    role="img"
                    aria-label=${this.t("burner.summary", {
			count: String(i.length),
			heat: u("ch"),
			dhw: u("dhw"),
			unknown: u("unknown")
		})}
                  >
                    ${Array.from({ length: 5 }, (e, t) => T`<span class="hour" style="left: ${(t + 1) * 4 / 24 * 100}%"></span>`)}
                    ${i.map((t) => T`<span
                        class="burn ${t.kind}"
                        style="left: ${c(t.start)}; width: ${l(t)}"
                        @mouseenter=${() => this.hovered = this.burnText(t, e)}
                        @mouseleave=${() => this.hovered = ""}
                      ></span>`)}
                  </div>
                  <div class="xaxis" aria-hidden="true">
                    ${yt(r * 1e3, n * 1e3, this.offsetWidth < 560 ? 8 : 4, e, M(this.hass)).map((e) => T`<span style="left: ${c(e.t / 1e3)}">${e.label}</span>`)}
                  </div>
                  <p class="muted small hover" aria-live="polite">
                    ${this.hovered || (i.length ? this.t("burner.as_of", { time: z(t.at * 1e3, e, M(this.hass)) }) : this.t("burner.none"))}
                  </p>
                ` : D}
      </section>
      ${t?.at == null ? D : T`<section class="card">
            <div class="head">
              <h3>${this.t("burner.lengths")}</h3>
              ${s ? T`<span class="chip warn">${this.t("burner.short", {
			count: String(s),
			value: F(this.installation.short_burn_min, e, 0)
		})}</span>` : D}
            </div>
            <p class="muted small">${this.t("burner.lengths_hint")}</p>
            <div class="bars" role="img" aria-label=${a.map((e) => this.t("burner.count", {
			label: d(e.from, e.to),
			count: String(e.count)
		})).join("; ")}>
              ${a.map((e) => T`<div class="bar-cell">
                  <span class="bar-count">${e.count || ""}</span>
                  <span class="bar ${e.short ? "short" : ""}" style="height: ${(e.count / o * 100).toFixed(1)}%"></span>
                </div>`)}
            </div>
            <div class="bar-labels" aria-hidden="true">
              ${a.map((e) => T`<span>${d(e.from, e.to)}</span>`)}
            </div>
            <div class="muted small center">${this.t("burner.minutes")}</div>
          </section>`}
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
      transform: translateX(-50%);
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
  `;
	}
};
customElements.get("vtherm-smart-boiler-burner") || customElements.define(Ut, qt);
// src/live.ts
var Jt = "/config/integrations/integration/versatile_thermostat", Yt = 55;
function Xt(e, t) {
	return t ? e.states[t] : void 0;
}
function W(e, t) {
	return Xt(e, e.installation.signals[t]);
}
function G(e, t) {
	return Xt(e, e.installation.entities[t]);
}
function Zt(e) {
	let t = G(e, "demand_count")?.attributes.calling_circuits;
	return Array.isArray(t) ? t.filter((e) => typeof e == "string") : [];
}
function Qt(e) {
	return W(e, "flame")?.state === "on";
}
var $t = /* @__PURE__ */ new Set(["heating", "fallback"]);
function en(e, t) {
	if (t) return "burning";
	let n = G(e, "boiler_called");
	if (n && n.state !== "unavailable" && n.state !== "unknown") return n.state === "on" ? "called" : "off";
	let r = G(e, "control_state");
	return r && $t.has(r.state) ? "called" : "off";
}
function tn(e, t) {
	let n = t.attributes.reasons_text, r = typeof n == "string" ? n : "", i = t.attributes.reasons;
	if (!e.reasonText || !Array.isArray(i) || !i.length) return r;
	let a = i.map((t) => e.reasonText?.(String(t)) ?? "");
	return a.every(Boolean) ? a.join(", ") : r;
}
function nn(e) {
	let { t } = e, n = Qt(e), r = en(e, n), i = G(e, "control_state");
	if (i && i.state !== "unavailable") return {
		title: e.stateText(i),
		detail: tn(e, i),
		heat: r,
		code: i.state
	};
	let a = W(e, "flame") ? t(n ? "status.burner_on" : "status.burner_off") : t("status.monitoring_detail");
	return {
		title: t("status.monitoring"),
		detail: a,
		heat: r,
		code: "monitoring"
	};
}
function rn(e) {
	let t = e.installation.entities.control, n = Xt(e, t);
	return !t || !n ? null : {
		entityId: t,
		on: n.state === "on",
		available: n.state !== "unavailable"
	};
}
function an(e) {
	let { t, language: n, installation: r } = e, i = [], a = G(e, "control_setpoint");
	if (a) {
		let e = P(String(a.attributes.requested ?? "")), r = P(String(a.attributes.read_back ?? "")), o = e != null && r != null && Math.abs(e - r) < .5;
		i.push({
			key: "water",
			label: t("tiles.water"),
			value: I(e, n),
			detail: t(e == null ? "tiles.water_none" : o ? "tiles.water_confirmed" : "tiles.water_waiting")
		});
	}
	let o = W(e, "flow");
	o && i.push({
		key: "flow",
		label: t("tiles.flow"),
		value: I(P(o.state), n),
		detail: t("tiles.flow_detail")
	});
	let s = W(e, "return");
	if (s) {
		let e = P(s.state), a = r.boiler.condensing && e != null && e < Yt;
		i.push({
			key: "return",
			label: t("tiles.return"),
			value: I(e, n),
			detail: t(a ? "tiles.return_condensing" : "tiles.return_detail")
		});
	}
	let c = W(e, "outdoor"), l = Xt(e, r.weather), u = l ? P(String(l.attributes.temperature ?? "")) : null;
	if (c || u != null) {
		let e = c ? P(c.state) : null;
		i.push({
			key: "outdoor",
			label: t("tiles.outdoor"),
			value: I(e ?? u, n),
			detail: t(e == null ? "tiles.outdoor_weather" : "tiles.outdoor_sensor")
		});
	}
	let d = W(e, "flame");
	if (d) {
		let r = d.state === "on", a = P(W(e, "modulation")?.state), o = W(e, "dhw_active")?.state === "on";
		i.push({
			key: "flame",
			label: t("tiles.flame"),
			value: t(r ? "tiles.flame_on" : "tiles.flame_off"),
			detail: r && o ? t("tiles.flame_hot_water") : r && a != null ? t("tiles.flame_modulation", { value: F(a, n, 0) }) : ""
		});
	}
	let f = G(e, "demand_count"), p = r.vt_reload_needed === !0;
	if (f || p) {
		let e = on(r, f), a = p ? null : P(f?.state);
		i.push({
			key: "rooms",
			label: t("tiles.rooms"),
			value: F(a == null ? null : e?.length ?? a, n, 0),
			detail: p ? t("tiles.rooms_reload") : e?.length ? t("tiles.rooms_named", { names: e.join(", ") }) : t("tiles.rooms_detail"),
			link: {
				path: Jt,
				text: t("tiles.rooms_link")
			}
		});
	}
	return i;
}
function on(e, t) {
	let n = e.room_names, r = t?.attributes.calling_zones;
	if (!n || !Array.isArray(r)) return null;
	let i = r.filter((e) => typeof e == "string").map((e) => n[e] ?? e);
	return [...new Set(i)];
}
function sn(e) {
	return {
		status: nn(e),
		control: rn(e),
		tiles: an(e)
	};
}
// src/status.ts
var K = "vtherm_smart_boiler";
function q(e, t, n, r, i) {
	return e?.(`component.vtherm_smart_boiler.entity.${t}.${n}.${r}`) || i;
}
var cn = [
	"problem",
	"missing",
	"data",
	"fine"
], ln = {
	monitored_days: "days",
	heating_burns: "count",
	criteria_judged: "count",
	frequent_starts: "per_hour",
	few_starts: "per_hour",
	short_burns: "share",
	long_burns: "share",
	low_condensing: "share",
	good_condensing: "share",
	load_often_below_min_power: "share",
	load_rarely_below_min_power: "share"
};
function un(e) {
	let t = e?.attributes.reasons;
	if (!Array.isArray(t)) return [];
	let n = t.flatMap((e) => {
		if (typeof e != "object" || !e) return [];
		let t = e;
		return typeof t.code != "string" || !cn.includes(t.kind) ? [] : [{
			code: t.code,
			kind: t.kind,
			value: typeof t.value == "number" ? t.value : null,
			limit: typeof t.limit == "number" ? t.limit : null,
			...typeof t.changed_by_control == "boolean" ? { changed_by_control: t.changed_by_control } : {},
			...typeof t.detail == "string" ? { detail: t.detail } : {},
			...typeof t.very_short_share == "number" ? { very_short_share: t.very_short_share } : {}
		}];
	});
	return cn.flatMap((e) => n.filter((t) => t.kind === e));
}
function dn(e) {
	let t = e?.attributes.sizing;
	if (typeof t != "object" || !t) return null;
	let n = t, r = {
		minPower: J(n.min_power_kw),
		maxPower: J(n.max_power_kw),
		designLoad: J(n.design_load_kw),
		designOutdoor: J(n.design_outdoor)
	};
	return r.minPower == null && r.maxPower == null && r.designLoad == null ? null : r;
}
var fn = [
	"connection",
	"long_burn",
	"outdoor_sensor_problem"
], pn = [
	"alarm",
	"warning",
	"unknown",
	"clear"
];
function mn(e, t) {
	let n = t.state;
	return n === "unavailable" || n === "unknown" ? "unknown" : e === "connection" ? n === "off" ? "alarm" : "clear" : n === "on" ? t.attributes.level === "warning" || e === "long_burn" || e === "outdoor_sensor_problem" ? "warning" : "alarm" : "clear";
}
function hn(e, t) {
	return Object.keys(e).filter((e) => e.startsWith("alarm_") || fn.includes(e)).flatMap((n) => {
		let r = t[e[n]];
		if (!r) return [];
		let i = r.attributes, a = typeof i.reason == "string" ? i.reason : n === "outdoor_sensor_problem" && typeof i.status == "string" ? i.status : null;
		return [{
			key: n,
			entityId: r.entity_id,
			severity: mn(n, r),
			reason: a,
			limit: typeof i.limit == "number" ? i.limit : null
		}];
	}).sort((e, t) => pn.indexOf(e.severity) - pn.indexOf(t.severity) || e.key.localeCompare(t.key));
}
var gn = [
	"unavailable",
	"stale",
	"ok",
	"not_mapped"
];
function _n(e) {
	let t = e?.attributes.signals;
	if (typeof t != "object" || !t || Array.isArray(t)) return [];
	let n = Object.entries(t).flatMap(([e, t]) => gn.includes(t) ? [{
		signal: e,
		status: t
	}] : []);
	return gn.flatMap((e) => n.filter((t) => t.status === e));
}
var J = (e) => typeof e == "number" ? e : null;
function vn(e) {
	if (!e) return null;
	let t = e.attributes, n = t.measured_range;
	return {
		value: P(e.state),
		unit: typeof t.unit_of_measurement == "string" ? t.unit_of_measurement : "",
		source: typeof t.source == "string" ? t.source : null,
		confidence: J(t.confidence),
		entered: J(t.entered),
		measured: J(t.measured),
		measuredConfidence: J(t.measured_confidence),
		measuredRange: Array.isArray(n) && n.length === 2 && n.every((e) => typeof e == "number") ? [n[0], n[1]] : null,
		mismatch: t.mismatch === !0
	};
}
// src/curve.ts
function yn(e) {
	let t = [
		e.hard_max,
		e.circuit_max,
		e.boiler_max
	].filter((e) => typeof e == "number" && Number.isFinite(e)), n = Math.min(...t);
	return {
		lowest: Math.min(e.hard_min, n),
		highest: n
	};
}
function bn(e) {
	let { lowest: t, highest: n } = yn(e);
	return {
		outdoorFrom: Math.min(-20, Math.floor(e.design_outdoor / 5) * 5 - 5),
		outdoorTo: 20,
		waterFrom: Math.max(0, Math.floor(t / 5) * 5 - 5),
		waterTo: Math.ceil(Math.max(n, e.design_flow) / 5) * 5 + 5
	};
}
function xn(e, t, n) {
	return {
		x: (e.outdoorTo - t) / (e.outdoorTo - e.outdoorFrom),
		y: (e.waterTo - n) / (e.waterTo - e.waterFrom)
	};
}
function Sn(e, t, n, r) {
	return t.map(([t, i], a) => {
		let { x: o, y: s } = xn(e, t, i);
		return `${a ? "L" : "M"}${(o * n).toFixed(1)} ${(s * r).toFixed(1)}`;
	}).join("");
}
function Cn(e, t, n) {
	let r = [];
	for (let i = Math.ceil(e / n) * n; i <= t + 1e-9; i += n) r.push(Math.round(i * 10) / 10);
	return r;
}
function wn(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function Tn(e) {
	let t = e?.attributes ?? {}, n = wn(t.curve_outdoor), r = wn(t.target);
	return n == null || r == null ? null : {
		outdoor: n,
		water: r
	};
}
function En(e) {
	let t = [], n = -Infinity, r = {};
	for (let i of e) {
		if (i.a && (r = i.a), i.s !== "heating") continue;
		let e = wn(r.curve_outdoor), a = wn(r.target), o = Math.floor(i.lu / 3600);
		e != null && a != null && o !== n && (n = o, t.push([e, a]));
	}
	return t;
}
var Y = {
	min: .2,
	max: 4,
	step: .05
}, Dn = {
	min: -15,
	max: 15,
	step: .5
}, On = [
	"slope",
	"shift",
	"ramp_k_per_min",
	"decision_interval_min"
], kn = ["slope", "shift"], An = (e, t, n) => Math.min(n, Math.max(t, e));
function jn(e) {
	let t = e.page;
	return t ? On.filter((e) => e in t) : [...kn];
}
function Mn(e, t) {
	return e.page?.[t] || (t === "slope" ? {
		...Y,
		unit: null
	} : {
		...Dn,
		unit: "°C"
	});
}
function Nn(e, t) {
	let n = Math.max(0, -Math.floor(Math.log10(t.step)) + 1), r = Math.round((e - t.min) / t.step) * t.step + t.min;
	return An(Number(r.toFixed(n)), t.min, t.max);
}
function Pn(e, t) {
	let n = e[t];
	return typeof n == "number" && Number.isFinite(n) ? n : null;
}
function Fn(e) {
	let t = {
		slope: e.slope,
		shift: e.shift
	};
	for (let n of jn(e)) {
		let r = Pn(e, n);
		r != null && (t[n] = r);
	}
	return t;
}
function In(e, t) {
	let n = {};
	for (let r of jn(e)) {
		let i = t[r];
		i != null && i !== Pn(e, r) && (n[r] = i);
	}
	return n;
}
function Ln(e) {
	return An(Number((Math.round(e / Y.step) * Y.step).toFixed(2)), Y.min, Y.max);
}
function Rn(e, t) {
	return e.room + t.slope * (e.room - e.design_outdoor) + t.shift;
}
function zn(e, t, n, r) {
	return { slope: Ln((e.waterTo - An(t, 0, 1) * (e.waterTo - e.waterFrom) - r.shift - n.room) / (n.room - n.design_outdoor)) };
}
function Bn(e, t) {
	for (let n = 1; n < e.length; n++) {
		let [r, i] = e[n - 1], [a, o] = e[n];
		if (t >= r && t <= a) return a === r ? i : i + (o - i) * (t - r) / (a - r);
	}
	return null;
}
// src/curve-card.ts
var Vn = "vtherm-smart-boiler-curve", X = 1e3, Hn = 280, Un = 864e5, Wn = {
	slope: 2,
	shift: 1,
	ramp_k_per_min: 1,
	decision_interval_min: 0
}, Gn = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			saved: { state: !0 },
			draft: { state: !0 },
			draftAnswer: { state: !0 },
			past: { state: !0 },
			error: { state: !0 },
			confirmSave: { state: !0 },
			saving: { state: !0 },
			saveNote: { state: !0 },
			settingsTexts: { state: !0 }
		};
	}
	constructor() {
		super(), this.savedKey = void 0, this.historyAsked = !1, this.asking = !1, this.askAgain = !1, this.textsFor = "", this.saved = null, this.draft = null, this.draftAnswer = null, this.past = [], this.error = "", this.confirmSave = !1, this.saving = !1, this.saveNote = "", this.settingsTexts = null;
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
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
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("options", K).then((e) => this.settingsTexts = e, () => this.settingsTexts = null));
		let t = this.settings;
		if (!e || !t) return;
		let n = `${t.slope}:${t.shift}:${t.hard_min}:${t.hard_max}`;
		n !== this.savedKey && (this.savedKey = n, this.askSaved()), this.historyAsked || (this.historyAsked = !0, this.askHistory());
	}
	async curve(e) {
		let t = bn(this.settings);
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
			this.saved = e.points, this.error = "";
		} catch (e) {
			this.error = this.t("curve.loading_error", { message: Kn(e) });
		}
	}
	async askHistory() {
		let e = this.installation?.entities.control_state;
		if (!e || !this.hass) return;
		let t = /* @__PURE__ */ new Date();
		try {
			let n = await this.hass.callWS({
				type: "history/history_during_period",
				start_time: (/* @__PURE__ */ new Date(t.getTime() - 7 * Un)).toISOString(),
				end_time: t.toISOString(),
				entity_ids: [e],
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			});
			this.past = En(n[e] ?? []);
		} catch {
			this.past = [];
		}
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
				});
			} catch (e) {
				this.error = this.t("curve.loading_error", { message: Kn(e) });
			} finally {
				this.asking = !1, this.askAgain && (this.askAgain = !1, this.askDraft());
			}
		}
	}
	setDraft(e) {
		this.draft && (this.draft = {
			...this.draft,
			...e
		}, kn.some((t) => t in e) && this.askDraft());
	}
	togglePreview() {
		let e = this.settings;
		this.draft || !e ? (this.draft = null, this.draftAnswer = null) : (this.draft = Fn(e), this.askDraft());
	}
	onPointer(e, t) {
		let n = e.currentTarget;
		if (e.type === "pointerdown" && n.setPointerCapture(e.pointerId), !n.hasPointerCapture(e.pointerId)) return;
		if (e.type === "pointerup" || e.type === "pointercancel") {
			n.releasePointerCapture(e.pointerId);
			return;
		}
		let r = n.parentElement.getBoundingClientRect(), i = this.settings;
		i && this.draft && this.setDraft(zn(t, (e.clientY - r.top) / r.height, i, this.draft));
	}
	onKey(e) {
		let t = this.draft;
		if (!t) return;
		let n = {
			ArrowUp: Y.step,
			ArrowDown: -Y.step
		}[e.key];
		n && (e.preventDefault(), this.setDraft({ slope: Ln(t.slope + n) }));
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	canSave(e) {
		let t = this.draft;
		return !t || !this.isAdmin || this.saving || this.asking || this.draftAnswer == null || this.draftAnswer.problems.length ? !1 : Object.keys(In(e, t)).length > 0;
	}
	problemText(e) {
		let t = this.settingsTexts?.(`component.${K}.options.error.${e}`);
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
		if (e && t && n && this.hass) {
			this.saving = !0, this.saveNote = "";
			try {
				let e = await this.hass.callWS({
					type: "vtherm_smart_boiler/curve/save",
					...In(t, n)
				});
				e.saved ? (this.saveNote = this.t("curve.saved"), this.draft = null, this.draftAnswer = null, this.dispatchEvent(new CustomEvent("installation-changed", {
					bubbles: !0,
					composed: !0
				}))) : this.saveNote = this.t("curve.refused", { reason: this.reason(e.errors) });
			} catch (e) {
				this.saveNote = this.t("curve.refused", { reason: Kn(e) });
			} finally {
				this.saving = !1;
			}
		}
	}
	updated() {
		let e = this.renderRoot.querySelector("dialog");
		e && (this.confirmSave && !e.open && e.showModal(), !this.confirmSave && e.open && e.close());
	}
	valueText(e, t, n) {
		let r = Mn(e, t).unit;
		return `${F(n, this.language, Wn[t])}${r && n != null ? ` ${r}` : ""}`;
	}
	control(e, t, n) {
		let r = Mn(e, n), i = t[n] ?? Pn(e, n) ?? r.min, a = `help-${n}`;
		return T`<div class="param">
      <label class="field">
        <span>${this.t(`curve.param.${n}`)} <b>${this.valueText(e, n, i)}</b></span>
        <input
          type="range"
          min=${r.min}
          max=${r.max}
          step=${r.step}
          .value=${String(i)}
          aria-describedby=${a}
          @input=${(e) => this.setDraft({ [n]: Nn(Number(e.target.value), r) })}
        />
      </label>
      <p class="muted small" id=${a}>${this.t(`curve.help.${n}`)}</p>
    </div>`;
	}
	render() {
		let e = this.settings;
		if (!this.hass || !this.installation) return D;
		if (!e) return this.frame(T`<p class="muted">${this.t("curve.no_curve")}</p>`);
		let t = this.draft, n = bn(e), r = Tn(this.controlState()), i = this.language, a = (e) => I(e, i), o = t ? this.draftAnswer?.points ?? null : null, s = (e, t) => {
			let r = xn(n, e, t);
			return {
				left: `${(r.x * 100).toFixed(2)}%`,
				top: `${(r.y * 100).toFixed(2)}%`
			};
		}, c = Cn(n.waterFrom + 5, n.waterTo, 10).map((e) => `M0 ${(xn(n, 0, e).y * Hn).toFixed(1)}H${X}`).join(""), l = xn(n, 0, n.waterFrom).x * X, u = yn(e), d = [u.lowest, u.highest].map((e) => `M0 ${(xn(n, 0, e).y * Hn).toFixed(1)}H${X}`).join(""), f = r ? s(r.outdoor, r.water) : null, p = t ? s(e.design_outdoor, Rn(e, t)) : null, m = r?.outdoor ?? 0, h = this.saved ? Bn(this.saved, m) : null, g = o ? Bn(o, m) : null, _ = jn(e), v = _.filter((e) => !kn.includes(e)), y = t ? In(e, t) : {};
		return this.frame(T`
      <div class="where">
        <div class="muted small">${this.t("curve.where")}</div>
        ${r ? T`<div class="big">${a(r.outdoor)} → ${a(r.water)}</div>
              <div class="muted small">${this.t("curve.where_detail")}</div>` : T`<div class="muted">${this.t("curve.where_none")}</div>`}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${Cn(n.waterFrom + 5, n.waterTo, 10).map((e) => T`<span style="top: ${s(0, e).top}">${e}</span>`)}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${r ? `${this.t("curve.where")}: ${a(r.outdoor)} → ${a(r.water)}` : this.t("curve.title")}>
            <svg viewBox="0 0 ${X} ${Hn}" preserveAspectRatio="none" aria-hidden="true">
              ${E`
                <path class="grid" d=${c + `M${l.toFixed(1)} 0V${Hn}`}></path>
                <path class="limit" d=${d}></path>
                <path class=${t ? "saved" : "line"} d=${this.saved ? Sn(n, this.saved, X, Hn) : ""}></path>
                <path class="line" d=${o ? Sn(n, o, X, Hn) : ""}></path>
              `}
            </svg>
            ${this.past.map((e) => {
			let t = s(e[0], e[1]);
			return T`<span class="past" style="left: ${t.left}; top: ${t.top}"></span>`;
		})}
            <span class="limit-label" style="top: ${s(0, u.highest).top}"
              >${this.t("curve.highest", { value: a(u.highest) })}</span
            >
            <span class="limit-label" style="top: ${s(0, u.lowest).top}"
              >${this.t("curve.lowest", { value: a(u.lowest) })}</span
            >
            ${f ? T`<span class="now" style="left: ${f.left}; top: ${f.top}"></span>` : D}
            ${p && t ? T`<button
                  class="handle"
                  style="left: ${p.left}; top: ${p.top}"
                  aria-label=${this.t("curve.handle", {
			outdoor: a(e.design_outdoor),
			water: a(Rn(e, t))
		})}
                  @pointerdown=${(e) => this.onPointer(e, n)}
                  @pointermove=${(e) => this.onPointer(e, n)}
                  @pointerup=${(e) => this.onPointer(e, n)}
                  @pointercancel=${(e) => this.onPointer(e, n)}
                  @keydown=${(e) => this.onKey(e)}
                ></button>` : D}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${Cn(n.outdoorFrom, n.outdoorTo, 10).map((e) => T`<span style="left: ${s(e, n.waterFrom).left}">${F(e, i, 0)}</span>`)}
          </div>
          <div class="muted small center">${this.t("curve.axis")}</div>
        </div>
      </div>
      <div class="legend">
        <span><i class="dot now-dot"></i>${this.t("curve.legend_now")}</span>
        <span><i class="dot past-dot"></i>${this.t("curve.legend_days")}</span>
        ${t ? T`<span><i class="dash"></i>${this.t("curve.legend_saved")}</span>
              <span><i class="solid"></i>${this.t("curve.legend_draft")}</span>` : D}
      </div>
      ${t ? T`<div class="preview">
            <p class="muted small">${this.t("curve.preview_hint")}</p>
            ${_.filter((e) => kn.includes(e)).map((n) => this.control(e, t, n))}
            ${h != null && g != null ? T`<p>${this.t("curve.preview_effect", {
			outdoor: a(m),
			saved: a(h),
			draft: a(g)
		})}</p>` : D}
            ${(this.draftAnswer?.problems ?? []).map((e) => T`<p class="problem" role="alert">${this.problemText(e)}</p>`)}
            ${v.length ? T`<h4>${this.t("curve.pace")}</h4>
                  ${v.map((n) => this.control(e, t, n))}` : D}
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
              <button class="text" @click=${() => this.setDraft(Fn(e))}>
                ${this.t("curve.reset")}
              </button>
            </div>
            ${this.isAdmin ? D : T`<p class="muted small">${this.t("curve.admin_only")}</p>`}
            <p class="muted small">${this.t("curve.preview_note")}</p>
            <dialog aria-labelledby="save-title" @cancel=${() => this.confirmSave = !1}>
              <h2 id="save-title">${this.t("curve.save_title")}</h2>
              <dl>
                ${_.filter((e) => e in y).map((t) => T`<dt>${this.t(`curve.param.${t}`)}</dt>
                      <dd>
                        ${this.valueText(e, t, Pn(e, t))}
                        → ${this.valueText(e, t, y[t] ?? null)}
                      </dd>`)}
                ${kn.some((e) => e in y) ? T`<dt>${this.t("curve.save_point")}</dt>
                      <dd>${a(e.design_flow)} → ${a(Rn(e, t))}</dd>` : D}
              </dl>
              <p class="muted">${this.t("curve.save_body")}</p>
              <div class="actions end">
                <button class="text" @click=${() => this.save(!1)}>${this.t("control.cancel")}</button>
                <button class="primary" @click=${() => this.save(!0)}>${this.t("curve.save")}</button>
              </div>
            </dialog>
          </div>` : T`<dl>
            <dt>${this.t("curve.param.slope")}</dt>
            <dd>${this.valueText(e, "slope", e.slope)}</dd>
            <dt>${this.t("curve.param.shift")}</dt>
            <dd>${this.valueText(e, "shift", e.shift)}</dd>
            <dt>${this.t("curve.design_point")}</dt>
            <dd>${a(e.design_outdoor)} → ${a(e.design_flow)}</dd>
            <dt>${this.t("curve.limits")}</dt>
            <dd>${a(u.lowest)} / ${a(u.highest)}</dd>
            <dt>${this.t("curve.correction")}</dt>
            <dd>
              ${e.comfort_correction ? this.t("curve.correction_on", { value: F(e.correction_max_k, i, 0) }) : this.t("curve.correction_off")}
            </dd>
            ${v.map((t) => T`<dt>${this.t(`curve.param.${t}`)}</dt>
                <dd>${this.valueText(e, t, Pn(e, t))}</dd>`)}
          </dl>`}
      ${this.saveNote ? T`<p class="note" role="status">${this.saveNote}</p>` : D}
      ${this.error ? T`<p class="problem" role="alert">${this.error}</p>` : D}
      <a class="settings" href="/config/integrations/integration/vtherm_smart_boiler">${this.t("curve.open_settings")}</a>
    `);
	}
	frame(e) {
		let t = this.settings != null, n = this.draft ? this.t("curve.preview_close") : this.t("curve.preview");
		return T`<section class="card">
      <div class="head">
        <h3>${this.t("curve.title")}</h3>
        ${t ? T`<button class="outline" aria-pressed=${this.draft ? "true" : "false"} @click=${() => this.togglePreview()}>
              ${n}
            </button>` : D}
      </div>
      ${e}
    </section>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      --sb-curve: #2a78d6;
      --sb-now: #eb6834;
      --sb-past: #9c9a93;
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
    .chart {
      display: flex;
      gap: 6px;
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
function Kn(e) {
	let t = e?.message;
	return typeof t == "string" ? t : String(e);
}
customElements.get("vtherm-smart-boiler-curve") || customElements.define(Vn, Gn);
function qn(e) {
	if (e.boiler.dhw === "none") return !1;
	let t = e.signals, n = e.hot_water_controls ?? {};
	return !!(t.dhw_active || t.dhw_temperature || t.dhw_setpoint || t.dhw_enabled || n.dhw_setpoint_control);
}
function Z(e) {
	let t = typeof e == "number" ? e : typeof e == "string" ? P(e) : null;
	return t != null && Number.isFinite(t) ? t : null;
}
var Jn = 1, Yn = /* @__PURE__ */ new Set(["water_heater", "climate"]);
function Xn(e) {
	return Yn.has(e.split(".", 1)[0]);
}
function Zn(e) {
	if (!e || e.state === "unavailable") return null;
	let t = e.entity_id.split(".", 1)[0], n = e.attributes, r = typeof n.unit_of_measurement == "string" ? n.unit_of_measurement : "°C", i = null;
	if (t === "number" || t === "input_number") {
		let t = Z(n.min), r = Z(n.max);
		if (t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Z(n.step) ?? 1,
			value: P(e.state)
		};
	} else if (Xn(e.entity_id)) {
		let e = Z(n.supported_features) ?? 0, t = Z(n.min_temp), r = Z(n.max_temp);
		if (!(e & Jn) || t == null || r == null || t >= r) return null;
		i = {
			min: t,
			max: r,
			step: Z(n.target_temp_step) ?? .5,
			value: Z(n.temperature)
		};
	}
	return i ? {
		entityId: e.entity_id,
		domain: t,
		unit: r,
		...i
	} : null;
}
function Qn(e, t) {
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
function $n(e, t) {
	let n = e.signals.dhw_setpoint, r = e.hot_water_controls?.dhw_setpoint_control;
	if (n) return {
		value: P(t[n]?.state),
		confirmed: n !== r
	};
	if (!r) return {
		value: null,
		confirmed: !1
	};
	let i = t[r];
	return i ? {
		value: Xn(r) ? Z(i.attributes.temperature) : P(i.state),
		confirmed: !1
	} : {
		value: null,
		confirmed: !1
	};
}
function er(e, t, n, r) {
	return n != null && Math.abs(n - e) <= .5 ? null : r - t > 12e4 ? "not_confirmed" : "waiting";
}
var tr = /* @__PURE__ */ new Set([
	"on",
	"1",
	"true",
	"yes",
	"enabled",
	"enable"
]), nr = /* @__PURE__ */ new Set([
	"off",
	"0",
	"false",
	"no",
	"disabled",
	"disable"
]);
function rr(e) {
	if (!e) return null;
	let t = e.state.trim().toLowerCase();
	return tr.has(t) ? !0 : !nr.has(t) && null;
}
function ir(e) {
	return e?.state === "on" || e?.state !== "off" && null;
}
function ar(e, t, n) {
	let r = rr(e), i = ir(t);
	if (r == null || i == null || r === i || !e || !t) return !1;
	let a = Math.max(Date.parse(e.last_changed), Date.parse(t.last_changed));
	return Number.isFinite(a) && n - a > 6e4;
}
function or(e, t) {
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
function sr(e) {
	let t = e.hot_water_controls ?? {};
	return t.dhw_heat_now ? "script" : e.boiler.dhw === "storage" && t.dhw_setpoint_control ? "builtin" : null;
}
var cr = /* @__PURE__ */ new Set([
	"raising",
	"waiting",
	"started",
	"returning",
	"retrying"
]);
function lr(e) {
	return e != null && cr.has(e.phase);
}
function ur(e) {
	if (!e) return null;
	let t = e.run;
	if (cr.has(e.phase)) return {
		key: e.phase,
		value: t?.original ?? null,
		unit: t?.unit ?? null,
		at: null,
		alert: e.phase === "retrying"
	};
	let n = e.outcome;
	return e.phase !== "done" || !n ? null : {
		key: n.left ? "done_left" : n.recovered ? "done_recovered" : n.started ? "done_started" : n.raise_confirmed === !1 ? "done_not_taken" : "done_no_charge",
		value: n.original,
		unit: n.unit,
		at: n.at,
		alert: !1
	};
}
function dr(e) {
	let t = e.split(".", 1)[0];
	return t === "script" ? {
		domain: t,
		service: "turn_on",
		data: { entity_id: e }
	} : t === "button" ? {
		domain: t,
		service: "press",
		data: { entity_id: e }
	} : null;
}
function fr(e, t) {
	return e == null || t == null ? null : [e - Math.abs(t), e];
}
function pr(e) {
	return e.boiler.dhw === "storage" && e.boiler.dhw_priority !== !1;
}
function mr(e, t) {
	let n = Ze(e - 936e5, t);
	for (let r = Ze(n, t); r <= e; r = Ze(n, t)) n = r;
	return n;
}
function hr(e) {
	let t = Math.max(0, Math.round(e / 60));
	return {
		hours: Math.floor(t / 60),
		minutes: t % 60
	};
}
// src/hot-water-card.ts
var gr = "vtherm-smart-boiler-hot-water", _r = 3e5, vr = 5e3, yr = 6e4, br = class extends A {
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
			heatNow: { state: !0 },
			starting: { state: !0 }
		};
	}
	constructor() {
		super(), this.activeSeen = "", this.heatNowSeen = "", this.replay = !1, this.charges = null, this.asked = null, this.draft = "", this.error = "", this.tick = 0, this.heatNow = null, this.starting = !1;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => {
			this.tick += 1, this.tick * vr % _r === 0 && this.askCharges(), (lr(this.heatNow) || this.tick * vr % yr === 0) && this.askHeatNow();
		}, vr);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.timer !== void 0 && window.clearInterval(this.timer), this.timer = void 0;
	}
	willUpdate() {
		let e = this.installation?.signals.dhw_active, t = e ? this.hass?.states[e] : void 0, n = t ? `${t.state}@${t.last_changed}` : "none";
		this.hass && this.installation && n !== this.activeSeen && (this.activeSeen = n, this.askCharges());
		let r = this.heatNowSignature();
		this.hass && r !== this.heatNowSeen && (this.heatNowSeen = r, this.askHeatNow()), this.asked && this.installation && this.hass && this.wait() == null && (this.asked = null);
	}
	wait() {
		if (!this.asked || !this.installation || !this.hass) return null;
		let e = $n(this.installation, this.hass.states).value;
		return er(this.asked.value, this.asked.at, e, Date.now());
	}
	async askCharges() {
		let e = this.hass;
		if (e && this.installation?.signals.dhw_active) try {
			this.charges = await e.callWS({
				type: `${K}/hot_water`,
				since: mr(Date.now(), M(e)) / 1e3
			});
		} catch {
			this.charges = null;
		}
	}
	heatNowSignature() {
		let e = this.installation;
		if (!e || !this.hass || sr(e) !== "builtin") return "";
		let t = e.signals;
		return [
			t.dhw_active,
			t.dhw_temperature,
			t.dhw_setpoint,
			t.dhw_enabled,
			t.dhw_hysteresis,
			e.hot_water_controls?.dhw_setpoint_control
		].map((e) => {
			let t = e ? this.hass?.states[e] : void 0;
			return t ? `${t.state}:${String(t.attributes.temperature ?? "")}` : "-";
		}).join("|");
	}
	async askHeatNow() {
		let e = this.hass;
		if (e && this.installation && sr(this.installation) === "builtin") try {
			this.heatNow = await e.callWS({ type: `${K}/heat_now` });
		} catch {
			this.heatNow = null;
		}
	}
	async startHeatNow() {
		let e = this.hass;
		if (e && !this.starting) {
			this.starting = !0, this.error = "";
			try {
				let t = await e.callWS({ type: `${K}/heat_now/start` });
				this.heatNow = t, t.refused && (this.error = this.refusalText(t.refused, t));
			} catch (e) {
				let t = e?.message;
				this.error = this.t("failed", { message: typeof t == "string" ? t : String(e) });
			} finally {
				this.starting = !1;
			}
		}
	}
	refusalText(e, t) {
		return this.t(`heat_now_refusal.${e}`, { max: String(t.runs_max) });
	}
	setpointText(e, t) {
		return e == null ? "—" : `${F(e, this.language, +!Number.isInteger(e))} ${t ?? "°C"}`;
	}
	t(e, t) {
		return j(this.hass?.language, `hot_water.${e}`, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	duration(e) {
		let { hours: t, minutes: n } = hr(e);
		return t ? this.t("hours", {
			hours: String(t),
			minutes: String(n).padStart(2, "0")
		}) : this.t("minutes", { minutes: String(n) });
	}
	time(e) {
		return z(e * 1e3, this.language, M(this.hass));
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
			let t = e?.message;
			return this.error = this.t("failed", { message: typeof t == "string" ? t : String(e) }), !1;
		}
	}
	render() {
		let e = this.installation, t = this.states ?? this.hass?.states;
		if (!e || !t || !this.hass || !qn(e)) return D;
		let n = this.language, r = e.signals, i = e.hot_water_controls ?? {}, a = e.boiler.dhw === "storage", o = ir(r.dhw_active ? t[r.dhw_active] : void 0), s = r.dhw_temperature ? P(t[r.dhw_temperature]?.state) : null, c = $n(e, t), l = this.replay ? null : this.wait(), u = r.dhw_hysteresis ? P(t[r.dhw_hysteresis]?.state) : null, d = fr(c.value, u), f = ir(r.dhw_enabled ? t[r.dhw_enabled] : void 0), p = i.dhw_enable_control ? this.hass.states[i.dhw_enable_control] : void 0, m = !this.replay && ar(p, r.dhw_enabled ? this.hass.states[r.dhw_enabled] : void 0, Date.now());
		return T`<section class="card" aria-label=${this.t("title")}>
      <div class="head">
        <h3>${this.t("title")}</h3>
        ${o == null ? D : T`<span class="chip ${o ? "on" : ""}" role="status">${this.t(o ? "heating" : "idle")}</span>`}
      </div>
      <div class="facts">
        ${this.fact(this.t("now"), I(s, n), this.t(a ? "now_tank" : "now_combi"))}
        ${r.dhw_setpoint || i.dhw_setpoint_control ? this.fact(this.t("setpoint"), I(c.value, n), l ? this.t(l) : this.t(c.confirmed ? "confirmed" : "from_entity"), l === "not_confirmed") : D}
        ${this.bandFact(d, a, r.dhw_hysteresis)}
        ${r.dhw_active ? this.lastFact(a) : D}
        ${r.dhw_active ? this.todayFact(e, a) : D}
      </div>
      ${f === !1 ? T`<p class="warning" role="alert">${this.t("disabled")}</p>` : D}
      ${m && p ? T`<p class="warning" role="alert">
            ${this.t("not_taken", { state: this.hass.formatEntityState?.(p) ?? p.state })}
          </p>` : D}
      ${this.actions(e, i)}
      ${this.replay ? D : this.heatNowLine()}
      ${this.error ? T`<p class="warning" role="alert">${this.error}</p>` : D}
    </section>`;
	}
	fact(e, t, n, r = !1) {
		return T`<div class="fact">
      <div class="label">${e}</div>
      <div class="value">${t}</div>
      <div class="detail ${r ? "alert" : ""}">${n}</div>
    </div>`;
	}
	bandFact(e, t, n) {
		let r = this.language;
		if (n) return this.fact(this.t("band"), e ? this.t("band_value", {
			low: I(e[0], r),
			high: I(e[1], r)
		}) : "—", e ? this.t("band_detail", { low: I(e[0], r) }) : "");
		if (!t || !this.installation?.signals.dhw_active || !this.installation.signals.dhw_temperature) return D;
		let i = this.charges?.start_difference;
		return this.fact(this.t("seen"), i ? this.t("seen_value", { value: F(Math.round(i.kelvin * 2) / 2, r, 1) }) : "—", i ? this.t("seen_detail", { count: String(i.charges) }) : this.t("seen_none", { count: String(this.charges?.min_charges ?? 3) }));
	}
	lastFact(e) {
		let t = this.language, n = this.charges?.ongoing ?? null, r = this.charges?.last ?? null;
		if (n) {
			let r = this.t(e ? "ongoing_tank" : "ongoing_combi", {
				time: this.time(n.start),
				from: I(n.temperature_start, t)
			}), i = this.t(e ? "ongoing_tank_label" : "ongoing_combi_label");
			return this.fact(i, this.duration(Date.now() / 1e3 - n.start), r);
		}
		let i = this.t(e ? "last_tank" : "last_combi");
		if (!r || r.end == null) return this.fact(i, "—", "");
		let a = r.temperature_start == null && r.temperature_end == null ? "" : this.t("temperatures", {
			from: I(r.temperature_start, t),
			to: I(r.temperature_end, t)
		}), o = r.start_seen && r.end_seen ? this.duration(r.seconds) : "";
		return this.fact(i, this.time(r.start), [o, a].filter(Boolean).join(" · "));
	}
	todayFact(e, t) {
		let n = this.charges;
		if (!n) return this.fact(this.t("today"), "—", "");
		if (!n.count) return this.fact(this.t("today"), this.t("none"), "");
		let r = this.t(t ? "today_tank" : "today_combi", { count: String(n.count) });
		return this.fact(this.t("today"), this.duration(n.seconds), pr(e) ? `${r} — ${this.t("today_rooms")}` : r);
	}
	actions(e, t) {
		let n = this.hass, r = t.dhw_setpoint_control, i = r ? Zn(n.states[r]) : null, a = t.dhw_enable_control, o = t.dhw_heat_now, s = sr(e) === "builtin" && this.heatNow?.available === !0, c = !!e.signals.dhw_setpoint && !r;
		return !i && !a && !o && !s ? c ? T`<p class="muted small">${this.t("change_elsewhere")}</p>` : D : !this.isAdmin || this.replay ? this.replay ? D : T`<p class="muted small">${this.t("admin_only")}</p>` : T`<div class="actions">
      ${i ? this.setpointForm(i) : D}
      ${a ? this.enableControl(a) : D}
      ${o ? T`<div class="action">
            <button class="filled" @click=${() => this.call(dr(o))}>${this.t("heat_now")}</button>
            <span class="muted small">${this.t("heat_now_hint", { name: this.name(o) })}</span>
          </div>` : D}
      ${s && this.heatNow ? this.builtinHeatNow(this.heatNow) : D}
    </div>`;
	}
	builtinHeatNow(e) {
		let t = lr(e), n = !t && e.refusal ? this.refusalText(e.refusal, e) : "", r = e.plan, i = r ? this.t("heat_now_builtin_hint", {
			raised: this.setpointText(r.raised, r.unit),
			original: this.setpointText(r.original, r.unit)
		}) : "";
		return T`<div class="action">
      <button class="filled" ?disabled=${t || this.starting || e.refusal != null} @click=${() => this.startHeatNow()}>
        ${this.t("heat_now")}
      </button>
      ${n ? T`<span class="muted small">${n}</span>` : i ? T`<span class="muted small">${i}</span>` : D}
      <span class="muted small">
        ${this.t("heat_now_runs_left", {
			left: String(e.runs_left),
			max: String(e.runs_max)
		})}
      </span>
    </div>`;
	}
	heatNowLine() {
		if (!this.installation || sr(this.installation) !== "builtin") return D;
		let e = ur(this.heatNow);
		if (!e) return D;
		let t = this.t(`heat_now_state.${e.key}`, {
			value: this.setpointText(e.value, e.unit),
			time: e.at == null ? "" : this.time(e.at)
		});
		return T`<p class="${e.alert ? "warning" : "muted small"}" role="status">${t}</p>`;
	}
	setpointForm(e) {
		let t = this.language, n = (n) => `${F(n, t, +(e.step < 1))} ${e.unit}`;
		return T`<form class="action" @submit=${async (t) => {
			t.preventDefault();
			let n = Number(this.draft.replace(",", "."));
			if (!Number.isFinite(n)) return;
			let r = Qn(e, n), i = Number(r.data.value ?? r.data.temperature);
			await this.call(r) && (this.asked = {
				value: i,
				at: Date.now()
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
          <button class="filled" type="submit" ?disabled=${this.draft === "" || lr(this.heatNow)}>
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
		let t = this.hass.states[e], n = e.split(".", 1)[0], r = T`<span class="label">${this.t("enable")}</span>`;
		if (n === "select") {
			let n = Array.isArray(t?.attributes.options) ? t.attributes.options.map(String) : [];
			return T`<label class="action">
        ${r}
        <select
          .value=${t?.state ?? ""}
          ?disabled=${!n.length}
          @change=${(t) => this.call(or(e, { option: t.target.value }))}
        >
          ${n.map((e) => T`<option value=${e} ?selected=${e === t?.state}>${e}</option>`)}
        </select>
      </label>`;
		}
		let i = t?.state === "on", a = t?.state === "off";
		return T`<div class="action">
      ${r}
      <span class="pills" role="group" aria-label=${this.t("enable")}>
        <button class="pill ${i ? "on" : ""}" aria-pressed=${i ? "true" : "false"} @click=${() => this.call(or(e, { on: !0 }))}>
          ${this.t("on")}
        </button>
        <button class="pill ${a ? "on" : ""}" aria-pressed=${a ? "true" : "false"} @click=${() => this.call(or(e, { on: !1 }))}>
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
customElements.get("vtherm-smart-boiler-hot-water") || customElements.define(gr, br);
// src/modulation.ts
var xr = [
	0,
	20,
	40,
	60,
	80,
	100
];
function Sr(e, t) {
	let n = e.signals.modulation;
	if (!n) return { kind: "not_mapped" };
	let r = e.signals.flame;
	if (r && t[r]?.state === "off") return { kind: "off" };
	let i = P(t[n]?.state);
	return i == null ? { kind: "unknown" } : {
		kind: "value",
		value: i
	};
}
function Cr(e, t, n, r) {
	let i = L(t[e.signals.modulation ?? ""]), a = t[e.signals.flame ?? ""], o = !!a?.length, s = o ? wr(i, a.map((e) => [e.t, e.state])) : i;
	return {
		series: s,
		byFlame: o,
		off: o ? gt(a, n, r, (e) => e === "off") : [],
		highest: Er(s, n, r),
		mean: o ? Dr(s, n, r) : null
	};
}
function wr(e, t) {
	let n = [.../* @__PURE__ */ new Set([...e.map(([e]) => e), ...t.map(([e]) => e)])].sort((e, t) => e - t), r = [], i = -1, a = -1;
	for (let o of n) {
		for (; i + 1 < e.length && e[i + 1][0] <= o;) i++;
		for (; a + 1 < t.length && t[a + 1][0] <= o;) a++;
		let n = a >= 0 && t[a][1] === "on";
		r.push([o, n && i >= 0 ? e[i][1] : null]);
	}
	return r;
}
function Tr(e, t, n) {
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
function Er(e, t, n) {
	let r = null;
	for (let i of Tr(e, t, n)) (!r || i.value > r.value) && (r = {
		t: i.start,
		value: i.value
	});
	return r;
}
function Dr(e, t, n) {
	let r = 0, i = 0;
	for (let a of Tr(e, t, n)) r += a.value * (a.end - a.start), i += a.end - a.start;
	return i > 0 ? r / i : null;
}
function Or(e, t) {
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
function kr(e, t, n, r, i, a) {
	return [(Math.min(r, Math.max(n, e)) - n) / (r - n) * i, (100 - Math.min(100, Math.max(0, t))) / 100 * a];
}
function Ar(e, t, n, r, i) {
	let a = "", o = "", s = [], c = () => {
		if (s.length) {
			let e = s.map(([e, t]) => `${e.toFixed(1)} ${t.toFixed(1)}`);
			a += `M${e.join("L")}`, o += `M${s[0][0].toFixed(1)} ${i}L${e.join("L")}L${s[s.length - 1][0].toFixed(1)} ${i}Z`;
		}
		s = [];
	}, l = null;
	for (let a of Tr(e, t, n)) {
		l !== a.start && c();
		let [e, o] = kr(a.start, a.value, t, n, r, i), [u] = kr(a.end, a.value, t, n, r, i);
		s.push([e, o], [u, o]), l = a.end;
	}
	return c(), {
		line: a,
		area: o
	};
}
function jr(e, t, n) {
	return (Math.min(n, Math.max(t, e)) - t) / (n - t) * 100;
}
// src/modulation-card.ts
var Mr = "vtherm-smart-boiler-modulation", Nr = 1e3, Pr = 140, Fr = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			history: { attribute: !1 },
			from: { type: Number },
			to: { type: Number },
			at: { attribute: !1 },
			status: { attribute: !1 }
		};
	}
	constructor() {
		super(), this.history = null, this.from = 0, this.to = 0, this.at = null, this.status = "loading";
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	percent(e) {
		return e == null ? "—" : `${F(e, this.language, 0)} %`;
	}
	render() {
		let e = this.hass, t = this.installation;
		if (!e || !t) return D;
		let n = Sr(t, e.states);
		if (n.kind === "not_mapped") return T`<section class="card">
        <h3>${this.t("modulation.title")}</h3>
        <p class="muted">${this.t("modulation.not_mapped")}</p>
      </section>`;
		let r = this.status === "ready" && this.to > this.from ? Cr(t, this.history ?? {}, this.from, this.to) : null, i = n.kind === "off" ? T`<span class="big off">${this.t("modulation.off")}</span>` : T`<span class="big">${this.percent(n.kind === "value" ? n.value : null)}</span>`;
		return T`<section class="card">
      <h3>${this.t("modulation.title")}</h3>
      <div class="muted small">
        ${this.t(r && !r.byFlame ? "modulation.hint_no_flame" : "modulation.hint")}
      </div>
      <div class="figures">
        <div class="now">${i}</div>
        <dl>
          <div>
            <dt>${this.t("modulation.highest")}</dt>
            <dd>${this.percent(r?.highest?.value ?? null)}</dd>
          </div>
          <div>
            <dt>${this.t("modulation.mean")}</dt>
            <dd>${this.percent(r?.mean ?? null)}</dd>
          </div>
        </dl>
      </div>
      ${this.status === "loading" ? T`<p class="muted">${this.t("modulation.loading")}</p>` : this.status === "ready" ? r && this.history?.[t.signals.modulation]?.length ? this.chart(r) : T`<p class="muted">${this.t("modulation.no_history")}</p>` : T`<p class="error" role="alert">${this.t("modulation.error", { message: this.status })}</p>`}
    </section>`;
	}
	chart(e) {
		let { from: t, to: n } = this, r = this.language, i = M(this.hass), { line: a, area: o } = Ar(e.series, t, n, Nr, Pr), s = xr.map((e) => `M0 ${((100 - e) / 100 * Pr).toFixed(1)}H${Nr}`).join(""), c = (e) => `${jr(e, t, n).toFixed(3)}%`, l = (e) => `${(100 - Math.min(100, Math.max(0, e))).toFixed(2)}%`, u = (e) => {
			let r = jr(e, t, n);
			return r < 8 ? "start" : r > 92 ? "end" : "";
		}, d = e.highest, f = this.at == null ? null : Or(e, this.at);
		return T`
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${xr.map((e) => T`<span style="top: ${100 - e}%">${e} %</span>`)}
        </div>
        <div class="plot-wrap">
          <div
            class="plot"
            role="img"
            aria-label=${this.t("modulation.aria", {
			highest: this.percent(d?.value ?? null),
			mean: this.percent(e.mean)
		})}
          >
            <svg viewBox="0 0 ${Nr} ${Pr}" preserveAspectRatio="none" aria-hidden="true">
              ${E`
                <path class="grid" d=${s}></path>
                <path class="area" d=${o}></path>
                <path class="line" d=${a}></path>
              `}
            </svg>
            ${d ? T`<span class="dot" style="left: ${c(d.t)}; top: ${l(d.value)}"></span>
                  <span
                    class="mark ${d.value > 80 ? jr(d.t, t, n) > 85 ? "left" : "right" : u(d.t)}"
                    style="left: ${c(d.t)}; top: ${l(d.value)}"
                    >${this.percent(d.value)}</span
                  >` : D}
            ${this.at != null && f ? T`<span class="cursor" style="left: ${c(this.at)}"></span>
                  ${f.value == null ? D : T`<span class="dot now" style="left: ${c(this.at)}; top: ${l(f.value)}"></span>`}
                  <span class="moment ${u(this.at)}" style="left: ${c(this.at)}"
                    >${z(this.at, r, i)} ·
                    ${f.value == null ? f.off ? this.t("modulation.off") : "—" : this.percent(f.value)}</span
                  >` : D}
          </div>
          <div class="xaxis" aria-hidden="true">
            ${yt(t, n, this.offsetWidth < 560 ? 8 : 4, r, i).map((e) => T`<span class=${u(e.t)} style="left: ${c(e.t)}">${e.label}</span>`)}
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
      transform: translateX(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
    /* An hour at either edge stays inside the card. */
    .xaxis span.start {
      transform: none;
    }
    .xaxis span.end {
      transform: translateX(-100%);
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-modulation") || customElements.define(Mr, Fr);
// src/schematic.ts
var Q = {
	x: 0,
	y: 70,
	width: 1e3,
	height: 500
}, Ir = 440, Lr = 540, $ = 150, Rr = 470, zr = 345, Br = 416, Vr = 216, Hr = 396;
function Ur(e) {
	switch (e.type) {
		case "single_tank": return "tank";
		case "combi":
		case "combi_tank": return "instant";
		case "single": return "none";
	}
	return e.dhw === "storage" ? "tank" : e.dhw === "combi" ? "instant" : "none";
}
function Wr(e) {
	switch (e.control) {
		case "passive_fixed": return "fixed_valve";
		case "separate": return "other";
		case "through_boiler": return "boiler_mixed";
		default: return "direct";
	}
}
function Gr(e) {
	let t = e.zones.some((e) => e.emitter === "underfloor"), n = e.zones.some((e) => e.emitter !== "underfloor");
	return t && n ? ["radiator", "floor"] : t ? ["floor"] : ["radiator"];
}
function Kr(e) {
	let t = (t) => e.states[e.installation.signals[t] ?? ""];
	return t("dhw_active")?.state === "on" ? "dhw" : e.states[e.installation.entities.boiler_called ?? ""]?.state === "on" || t("flame")?.state === "on" ? "heat" : "idle";
}
function qr(e, t, n) {
	return `M${e - n} ${t}a${n} ${n} 0 1 0 ${2 * n} 0a${n} ${n} 0 1 0 ${-2 * n} 0`;
}
function Jr(e, t, n) {
	let r = 8.25;
	switch (n) {
		case "left": return `M${e - 11} ${t - r}L${e} ${t}L${e - 11} ${t + r}Z`;
		case "right": return `M${e + 11} ${t - r}L${e} ${t}L${e + 11} ${t + r}Z`;
		case "top": return `M${e - r} ${t - 11}L${e} ${t}L${e + r} ${t - 11}Z`;
		case "bottom": return `M${e - r} ${t + 11}L${e} ${t}L${e + r} ${t + 11}Z`;
	}
}
function Yr() {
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
		pumpOff: ""
	};
}
function Xr(e, t, n, r) {
	let i = 2 * n, a = Math.max(3, Math.round((i - 10) / 14.6) + 1), o = (i - 10) / (a - 1);
	for (let i = 0; i < a; i++) {
		let a = t - n + i * o;
		e[r ? "radOn" : "radOff"] += `M${a.toFixed(1)} 296h10v88h-10Z`, r && (e.flow += `M${(a + 5).toFixed(1)} 300V380`);
	}
}
function Zr(e, t, n, r, i, a) {
	let o = `M${r} 290V300H${t + n}V318H${t - n}V336H${t + n}V354H${t - n}V372H${i}V390`;
	a ? (e.floorOn += o, e.flow += o) : e.floorOff += o;
}
function Qr(e) {
	return Math.min(60, e / 2 - 8);
}
function $r(e, t, n, r) {
	let i = n - 25 - 13.75;
	return e === "direct" ? t.length > 1 ? Math.min(i, n - Qr(r) - .5) : Math.min(i, t[0] === "radiator" ? n - 41.5 : n - 42 - 3) : n - 68 - 3.5;
}
function ei(e, t, n) {
	let r = Yr(), i = (e, t, n) => {
		r[t] += e, n && (r.flow += e);
	}, a = t === "heat", o = Ur(e.boiler), s = o === "tank", c = t === "dhw" && s, l = Lr / Math.max(1, e.circuits.length), u = e.circuits.map((e, t) => {
		let r = Wr(e), i = Gr(e), o = Ir + l * (t + .5);
		return {
			id: e.id,
			name: e.name,
			kind: r,
			emitters: i,
			active: a && n.has(e.id),
			cx: o,
			left: $r(r, i, o, l),
			setting: e.fixed_temperature,
			need: e.needed
		};
	}), d = u.length ? u[u.length - 1].cx - 25 : 300, f = u.length ? u[u.length - 1].cx + 35 : 300;
	r.body += "M60 124a14 14 0 0 1 14-14h122a14 14 0 0 1 14 14v222a14 14 0 0 1-14 14h-122a14 14 0 0 1-14-14Z";
	let p = a || c;
	if (i(`M210 ${$}H300`, p ? "red" : "gray", p), i(`M300 ${$}H${d}`, a ? "red" : "gray", a), i(`M${f} ${Rr}H300`, a ? "blue" : "gray", a), i(`M300 ${Rr}H135V360`, p ? "blue" : "gray", p), s) {
		r.body += "M255 205a45 10 0 0 1 90 0V410a45 10 0 0 1-90 0Z", i("M300 161V228", c ? "red" : "gray", c);
		let e = "M300 228H272V243H328V258H272V273H328V288H272V303H328V318H272V333H328V348H300V412";
		c ? (r.coilOn += e, r.flow += e) : r.coilOff += e, i(`M300 412V${Rr}`, c ? "blue" : "gray", c), r.tapHot += `M${zr} ${Vr}H404`, r.arrRed += `M402 209L${Br} ${Vr}L402 223Z`, r.tapCold += `M${Br} ${Hr}H${zr}`, r.arrBlue += `M408 389L394 ${Hr}L408 403Z`, r[p ? "valveOn" : "valveOff"] += Jr(300, $, "left"), r[a ? "valveOn" : "valveOff"] += Jr(300, $, "right"), r[c ? "valveOn" : "valveOff"] += Jr(300, $, "bottom");
	} else o === "instant" && (i("M60 300H30", "red", t === "dhw"), r.arrRed += "M32 292L18 300L32 308Z", i("M16 330H50", "blue", t === "dhw"), r.arrBlue += "M48 322L62 330L48 338Z");
	for (let e of u) {
		let t = e.cx - 25, n = e.cx + 35, a = e.active, o = e.kind !== "direct";
		if (o) {
			i(`M${t} ${$}V194`, a ? "red" : "gray", a), i(`M${t} 216V290`, a ? "mix" : "gray", a);
			for (let e of [
				"top",
				"bottom",
				"left"
			]) r[a ? "valveOn" : "valveOff"] += Jr(t, 205, e);
			i(`M${n} 432H${e.cx - 68}V205H${t - 11}`, a ? "blue" : "gray", a);
		} else i(`M${t} ${$}V290`, a ? "red" : "gray", a);
		r.pumps += qr(t, 252, 13), r[a ? "pumpOn" : "pumpOff"] += `M${t - 7} 246L${t + 7} 246L${t} 260Z`;
		let s = a ? o ? "mix" : "red" : "gray";
		if (e.emitters.length > 1) {
			let t = Qr(l), o = (t - 4) / 2, c = e.cx - t + o, u = e.cx + t - o;
			i(`M${e.cx - t + 3} 290H${e.cx + t - 3}`, s, a), Xr(r, c, o, a), Zr(r, u, o, u - o, u + o, a), i(`M${e.cx - t + 3} 390H${Math.max(n, e.cx + t - 3)}`, a ? "blue" : "gray", a);
		} else e.emitters[0] === "radiator" ? (i(`M${t} 290H${e.cx + 38}`, s, a), Xr(r, e.cx + .5, 41.5, a), i(`M${e.cx - 38} 390H${n}`, a ? "blue" : "gray", a)) : Zr(r, e.cx, 42, t, n, a);
		i(`M${n} 390V${Rr}`, a ? "blue" : "gray", a);
	}
	return {
		paths: r,
		circuits: u,
		hotWater: o
	};
}
function ti(e) {
	let { installation: t, states: n, language: r, t: i } = e, a = Kr(e), o = t.circuits.length === 1 ? [t.circuits[0].id] : [], { paths: s, circuits: c, hotWater: l } = ei(t, a, /* @__PURE__ */ new Set([...Zt(e), ...o])), u = (e) => n[t.signals[e] ?? ""], d = u("flame")?.state === "on", f = [{
		kind: "inside",
		x: 135,
		y: 132,
		text: i("schematic.boiler"),
		minor: !0
	}], p = i(d ? a === "dhw" ? "schematic.burning_hot_water" : "schematic.burning_heating" : a === "heat" ? "schematic.pause" : "schematic.idle");
	f.push({
		kind: "inside",
		x: 135,
		y: 262,
		text: p,
		wrap: !0
	});
	let m = P(u("modulation")?.state);
	d && m != null && f.push({
		kind: "inside",
		x: 135,
		y: 298,
		minor: !0,
		text: i("tiles.flame_modulation", { value: F(m, r, 0) })
	});
	let h = u("flow");
	h && f.push({
		kind: "value",
		x: 252,
		y: 126,
		text: I(P(h.state), r)
	});
	let g = u("return");
	g && f.push({
		kind: "value",
		x: 220,
		y: 492,
		text: I(P(g.state), r)
	});
	let _ = u("pressure");
	if (_) {
		let e = P(_.state);
		f.push({
			kind: "value",
			x: 88,
			y: 390,
			text: e == null ? "—" : `${F(e, r, 1)} bar`
		});
	}
	let v = P(u("outdoor")?.state);
	if (v != null && f.push({
		kind: "value",
		x: 925,
		y: 108,
		text: I(v, r),
		caption: i("tiles.outdoor")
	}), l === "tank") {
		f.push({
			kind: "text",
			x: 376,
			y: 444,
			text: i("schematic.tank")
		});
		let e = Math.min(980, ...c.map((e) => e.left)), t = Math.max(60, e - 8 - 350);
		f.push({
			kind: "text",
			x: 350,
			y: 223,
			text: i("schematic.tank_hot_water"),
			pipe: "below",
			room: t
		}), f.push({
			kind: "text",
			x: 350,
			y: 389,
			text: i("schematic.tank_cold_water"),
			pipe: "above",
			room: t
		});
	} else l === "instant" && (f.push({
		kind: "text",
		x: 56,
		y: 282,
		text: i("schematic.hot_water"),
		end: !0,
		minor: !0
	}), f.push({
		kind: "text",
		x: 56,
		y: 348,
		text: i("schematic.cold_water"),
		end: !0,
		minor: !0
	}));
	for (let e of c) {
		f.push({
			kind: "text",
			x: e.cx,
			y: 500,
			text: e.name,
			minor: !0
		});
		let t = e.kind === "fixed_valve" && e.setting != null ? i("schematic.fixed_valve", { value: F(e.setting, r, 0) }) : e.kind === "other" && e.need != null ? i("schematic.other_need", { value: F(e.need, r, 0) }) : i(`schematic.${e.kind}`);
		f.push({
			kind: "text",
			x: e.cx,
			y: 520,
			text: t,
			minor: !0
		});
	}
	return {
		paths: s,
		circuits: c,
		hotWater: l,
		mode: a,
		labels: f,
		flame: d
	};
}
// src/schematic-card.ts
var ni = "vtherm-smart-boiler-schematic", ri = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";
function ii(e, t, n) {
	return `${((e - t) / n * 100).toFixed(2)}%`;
}
var ai = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 }
		};
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	inputs() {
		let e = this.hass;
		return !e || !this.installation ? null : {
			installation: this.installation,
			states: e.states,
			language: e.locale?.language ?? e.language,
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state
		};
	}
	render() {
		let e = this.inputs();
		if (!e) return D;
		let t = ti(e), { paths: n } = t, r = t.circuits.filter((e) => e.active).map((e) => e.name), i = t.labels[1]?.text ?? "", a = `${Q.x} ${Q.y} ${Q.width} ${Q.height}`;
		return T`
      <section class="card">
        <h3>${this.t("schematic.title")}</h3>
        <div
          class="drawing"
          role="img"
          aria-label=${this.t("schematic.aria", {
			status: i,
			circuits: r.length ? r.join(", ") : this.t("schematic.nobody")
		})}
        >
          <svg viewBox=${a} aria-hidden="true">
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
            ${E`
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
              <path class="flow" d=${n.flow}></path>
              <path class="arrow red" d=${n.arrRed}></path>
              <path class="arrow blue" d=${n.arrBlue}></path>
              <path class="valve off" d=${n.valveOff}></path>
              <path class="valve on" d=${n.valveOn}></path>
              <path class="pump" d=${n.pumps}></path>
              <path class="pump-mark off" d=${n.pumpOff}></path>
              <path class="pump-mark on" d=${n.pumpOn}></path>
            `}
          </svg>
          <svg
            class="flame ${t.flame ? "lit" : ""}"
            viewBox="0 0 24 24"
            aria-hidden="true"
            style="left: ${ii(135, Q.x, Q.width)}; top: ${ii(185, Q.y, Q.height)}"
          >
            <path d=${ri}></path>
          </svg>
          ${t.labels.map((e) => {
			let t = e.room == null ? "" : `; max-width: ${ii(e.room, 0, Q.width)}`, n = `left: ${ii(e.x, Q.x, Q.width)}; top: ${ii(e.y, Q.y, Q.height)}${t}`;
			return e.caption ? T`<span class="captioned" style=${n}
                  ><span class="text">${e.caption}</span><span class="${e.kind}">${e.text}</span></span
                >` : T`<span
                  class="${e.kind}${e.minor ? " minor" : ""}${e.end ? " end" : ""}${e.wrap ? " wrap" : ""}${e.pipe ? ` pipe ${e.pipe}` : ""}"
                  style=${n}
                  >${e.text}</span
                >`;
		})}
        </div>
        ${t.circuits.length ? T`<ul class="circuits">
              ${t.circuits.map((e) => T`<li class=${e.active ? "on" : ""}>
                  <span class="strong">${e.name}</span>
                  <span class=${e.active ? "takes" : "muted"}
                    >${e.active ? this.t("schematic.takes_heat") : this.t("schematic.no_heat")}</span
                  >
                </li>`)}
            </ul>` : D}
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
      container-type: inline-size;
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
      padding: 14px;
      box-sizing: border-box;
      min-width: 0;
    }
    h3 {
      margin: 0 0 6px;
      font-size: 16px;
      font-weight: 600;
    }
    .drawing {
      position: relative;
      width: 100%;
      aspect-ratio: 1000 / 500;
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
      width: 4%;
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
      font-size: clamp(8px, 1.55cqw, 12px);
    }
    .text.end {
      transform: translate(-100%, -50%);
    }
    /* The boiler's state wraps inside its body (150 of the drawing's 1000 wide) at any width. */
    .inside.wrap {
      font-size: clamp(7.5px, 1.55cqw, 12px); /* a long word still fits the boiler's body */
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
      font-size: clamp(9px, 1.7cqw, 13px);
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
    @container (max-width: 480px) {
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
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
      padding: 12px 2px 0;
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
customElements.get("vtherm-smart-boiler-schematic") || customElements.define(ni, ai);
// src/thresholds.ts
var oi = ["devices", "power"];
function si(e) {
	return typeof e == "number" && Number.isFinite(e) ? e : null;
}
function ci(e, t) {
	let n = e.vt_thresholds;
	return n ? oi.flatMap((e) => {
		let r = n[e];
		if (!r) return [];
		let i = t[r], a = i?.attributes ?? {};
		return [{
			key: e,
			entityId: r,
			found: i != null,
			value: P(i?.state),
			unit: typeof a.unit_of_measurement == "string" ? a.unit_of_measurement : "",
			min: si(a.min),
			max: si(a.max),
			step: si(a.step)
		}];
	}) : [];
}
function li(e, t) {
	let n = t.trim().replace(",", "."), r = Number(n);
	return n === "" || !Number.isFinite(r) || e.min != null && r < e.min || e.max != null && r > e.max ? null : r;
}
// src/thresholds-tile.ts
var ui = "vtherm-smart-boiler-vt-thresholds", di = "/config/integrations/integration/vtherm_smart_boiler", fi = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			typed: { state: !0 },
			busy: { state: !0 },
			note: { state: !0 }
		};
	}
	constructor() {
		super(), this.typed = {}, this.busy = !1, this.note = "";
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	shownValue(e) {
		if (!e.found) return this.t("vt_thresholds.missing");
		let t = +(e.step != null && e.step < 1);
		return `${F(e.value, this.language, t)}${e.unit ? ` ${e.unit}` : ""}`;
	}
	async set(e) {
		let t = li(e, this.typed[e.key] ?? "");
		if (t != null && this.hass) {
			this.busy = !0, this.note = "";
			try {
				await this.hass.callService("number", "set_value", {
					entity_id: e.entityId,
					value: t
				}), this.typed = {
					...this.typed,
					[e.key]: void 0
				};
			} catch (e) {
				let t = e?.message;
				this.note = this.t("vt_thresholds.failed", { message: typeof t == "string" ? t : String(e) });
			} finally {
				this.busy = !1;
			}
		}
	}
	open(e) {
		e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || (e.preventDefault(), window.history.pushState(null, "", di), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } })));
	}
	render() {
		let e = this.installation;
		if (!this.hass || !e || e.vt_thresholds == null) return D;
		let t = ci(e, this.hass.states);
		return T`<section class="card" aria-labelledby="vt-title">
      <div class="label" id="vt-title">${this.t("vt_thresholds.title")}</div>
      ${t.length ? T`<div class="rows">${t.map((e) => this.row(e))}</div>
            <p class="muted small">${this.t("vt_thresholds.hint")}</p>` : T`<p class="muted small">${this.t("vt_thresholds.none")}</p>`}
      ${this.note ? T`<p class="problem small" role="alert">${this.note}</p>` : D}
      ${this.isAdmin && !t.length ? T`<a class="small" href=${di} @click=${(e) => this.open(e)}
            >${this.t("vt_thresholds.settings")}</a
          >` : D}
    </section>`;
	}
	row(e) {
		let t = this.t(`vt_thresholds.${e.key}`), n = this.typed[e.key], r = n ?? (e.value == null ? "" : String(e.value)), i = n != null && li(e, n) != null && li(e, n) !== e.value;
		return T`<div class="row">
      <div>
        <div class="muted small">${t}</div>
        <div class="value">${this.shownValue(e)}</div>
      </div>
      ${this.isAdmin && e.found ? T`<div class="edit">
            <input
              type="number"
              inputmode="decimal"
              aria-label=${this.t("vt_thresholds.new_value", { name: t })}
              min=${e.min ?? D}
              max=${e.max ?? D}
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
            </button>
          </div>` : D}
    </div>`;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      grid-column: 1 / -1; /* a full row of the tiles: room for both values and their boxes */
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
      align-items: flex-end;
      flex-wrap: wrap;
      gap: 8px 14px;
    }
    .value {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .edit {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    input {
      width: 88px;
      min-height: 36px;
      box-sizing: border-box;
      padding: 0 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.24));
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      font: inherit;
    }
    input:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 1px;
    }
    button.set {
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
    }
    button.set:disabled {
      color: var(--disabled-text-color, #9e9e9e);
      cursor: default;
    }
    button.set:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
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
customElements.get("vtherm-smart-boiler-vt-thresholds") || customElements.define(ui, fi);
// src/timeline-card.ts
var pi = "vtherm-smart-boiler-timeline", mi = 1e3, hi = 170, gi = 720, _i = 100, vi = class extends A {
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
			playing: { state: !0 },
			speed: { state: !0 }
		};
	}
	constructor() {
		super(), this.history = null, this.from = 0, this.to = 0, this.at = null, this.status = "loading", this.alone = !1, this.playing = !1, this.speed = 1;
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.stop();
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	emit(e) {
		this.dispatchEvent(new CustomEvent("at-change", {
			detail: e,
			bubbles: !0,
			composed: !0
		}));
	}
	stepOf(e) {
		return e == null || this.to <= this.from ? gi : Math.round((e - this.from) / (this.to - this.from) * gi);
	}
	timeOf(e) {
		return e >= gi ? null : this.from + (this.to - this.from) * e / gi;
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
			e += this.speed, e >= gi ? (this.stop(), this.emit(null)) : this.emit(this.timeOf(e));
		}, _i);
	}
	render() {
		if (!this.installation || !this.hass) return D;
		let e = this.language, t = this.status === "loading" ? T`<p class="muted">${this.t("timeline.loading")}</p>` : this.status === "ready" ? this.chart(e) : T`<p class="error" role="alert">${this.t("timeline.error", { message: this.status })}</p>`;
		return T`<section class="card">
      <div class="head">
        <div>
          <h3>${this.t("timeline.title")}</h3>
          <div class="muted small">${this.t(this.alone ? "timeline.hint_alone" : "timeline.hint")}</div>
        </div>
        <div class="controls">
          <span class="time">${this.at == null ? "" : z(this.at, e, M(this.hass))}</span>
          <button
            class="play"
            aria-label=${this.playing ? this.t("timeline.pause") : this.t("timeline.play")}
            ?disabled=${this.status !== "ready"}
            @click=${() => this.togglePlay()}
          >
            ${this.playing ? T`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"></rect><rect x="14" y="5" width="4" height="14" rx="1"></rect></svg>` : T`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"></path></svg>`}
          </button>
          ${[1, 4].map((e) => T`<button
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
	chart(e) {
		let t = this.installation, n = this.history ?? {}, { from: r, to: i } = this, a = (e) => n[t.signals[e] ?? ""], o = (e) => n[t.entities[e] ?? ""], s = o("control_setpoint") ? L(o("control_setpoint"), "requested") : L(o("control_state"), "target"), c = L(a("flow")), l = L(a("return")), { temperature: u, setpoint: d } = lt(t, n);
		if (!R(s) && !R(c) && !R(l) && !R(u) && !a("flame")) return T`<p class="muted">${this.t("timeline.no_history")}</p>`;
		let [f, p] = vt([
			s,
			c,
			l,
			u,
			d
		]), m = (e) => _t(e, r, i, f, p, mi, hi), h = (e) => `${((e - r) / (i - r) * 100).toFixed(3)}%`, g = (e, t) => `${Math.max(.25, (t - e) / (i - r) * 100).toFixed(3)}%`, _ = [];
		for (let e = f; e <= p; e += 10) _.push(`M0 ${((p - e) / (p - f) * hi).toFixed(1)}H${mi}`);
		let v = h(this.at ?? i), y = this.at ?? i, b = (e) => ht(e, y), ee = ut(t, n, r, i, y);
		return T`
      <div class="legend">
        ${R(s) ? T`<span><i class="line dash"></i>${this.t("timeline.legend_requested")} ${I(b(s), e)}</span>` : D}
        ${R(c) ? T`<span><i class="line flow"></i>${this.t("timeline.legend_flow")} ${I(b(c), e)}</span>` : D}
        ${R(l) ? T`<span><i class="line ret"></i>${this.t("timeline.legend_return")} ${I(b(l), e)}</span>` : D}
        ${R(u) ? T`<span><i class="line dhw"></i>${this.t("timeline.legend_dhw")} ${I(b(u), e)}</span>` : D}
        ${R(d) ? T`<span><i class="line dhw dash"></i>${this.t("timeline.legend_dhw_setpoint")} ${I(b(d), e)}</span>` : D}
      </div>
      <div class="chart">
        <div class="yaxis" aria-hidden="true">
          ${Array.from({ length: (p - f) / 10 + 1 }, (e, t) => f + t * 10).map((e) => T`<span style="top: ${((p - e) / (p - f) * 100).toFixed(2)}%">${e}</span>`)}
        </div>
        <div class="plot-wrap">
          <div class="plot" role="img" aria-label=${this.t("timeline.title")}>
            <svg viewBox="0 0 ${mi} ${hi}" preserveAspectRatio="none" aria-hidden="true">
              ${E`
                <path class="grid" d=${_.join("")}></path>
                <path class="dhw-setpoint" d=${m(d)}></path>
                <path class="dhw" d=${m(u)}></path>
                <path class="ret" d=${m(l)}></path>
                <path class="flow" d=${m(c)}></path>
                <path class="requested" d=${m(s)}></path>
              `}
            </svg>
            <span class="cursor" style="left: ${v}"></span>
          </div>
          ${ee.map((e) => {
			let t = this.t(`timeline.lane_${e.key}`), n = e.on == null ? "—" : this.t(e.on ? "timeline.lane_on" : "timeline.lane_off");
			return T`<div class="lane ${e.key}">
              <div class="lane-name" aria-hidden="true">
                <span>${t}</span><span class="lane-now ${e.on ? "on" : ""}">${n}</span>
              </div>
              <div class="strip" role="img" aria-label=${`${t}: ${n}`}>
                ${e.stretches.map(([e, t]) => T`<span class="burn" style="left: ${h(e)}; width: ${g(e, t)}"></span>`)}
                <span class="cursor" style="left: ${v}"></span>
              </div>
            </div>`;
		})}
          <input
            class="scrub"
            type="range"
            min="0"
            max=${gi}
            step="1"
            .value=${String(this.stepOf(this.at))}
            aria-label=${this.t("timeline.slider")}
            aria-valuetext=${this.at == null ? this.t("timeline.now") : z(this.at, e, M(this.hass))}
            @input=${(e) => {
			this.stop(), this.emit(this.timeOf(Number(e.target.value)));
		}}
          />
          <div class="xaxis" aria-hidden="true">
            ${yt(r, i, this.offsetWidth < 560 ? 8 : 4, e, M(this.hass)).map((e) => T`<span style="left: ${h(e.t)}">${e.label}</span>`)}
          </div>
        </div>
      </div>
    `;
	}
	static {
		this.styles = o`
    :host {
      display: block;
      --sb-requested: #2a78d6;
      --sb-flow: #eb6834;
      --sb-return: #1baf7a;
      --sb-demand: #7f56d9;
      --sb-flame: #e34948;
      --sb-dhw: #c2449f; /* I14.20: hot water, its line, setpoint and lane */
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
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 16px;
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
    .error {
      color: var(--error-color, #db4437);
    }
    .controls {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .time {
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      min-width: 48px;
      text-align: right;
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
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
      margin-bottom: 8px;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .line {
      display: inline-block;
      width: 14px;
      border-top: 2px solid;
    }
    .line.dash {
      border-top-style: dashed;
      border-color: var(--sb-requested);
    }
    .line.flow {
      border-color: var(--sb-flow);
    }
    .line.ret {
      border-color: var(--sb-return);
    }
    .line.dhw {
      border-color: var(--sb-dhw);
    }
    .lane.demand {
      --sb-lane: var(--sb-demand);
    }
    .lane.flame {
      --sb-lane: var(--sb-flame);
    }
    .lane.ch {
      --sb-lane: var(--sb-requested);
    }
    .lane.dhw {
      --sb-lane: var(--sb-dhw);
    }
    .chart {
      display: flex;
      gap: 8px;
    }
    .yaxis {
      position: relative;
      width: 26px;
      flex: none;
      height: 170px;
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
      height: 170px;
    }
    .plot svg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .grid,
    .requested,
    .flow,
    .ret,
    .dhw,
    .dhw-setpoint {
      fill: none;
      vector-effect: non-scaling-stroke;
      stroke-linejoin: round;
    }
    .grid {
      stroke: var(--divider-color, rgba(0, 0, 0, 0.12));
      stroke-width: 1px;
    }
    .requested {
      stroke: var(--sb-requested);
      stroke-width: 2px;
      stroke-dasharray: 6 4;
    }
    .flow {
      stroke: var(--sb-flow);
      stroke-width: 2px;
    }
    .ret {
      stroke: var(--sb-return);
      stroke-width: 2px;
    }
    .dhw {
      stroke: var(--sb-dhw);
      stroke-width: 2px;
    }
    .dhw-setpoint {
      stroke: var(--sb-dhw);
      stroke-width: 2px;
      stroke-dasharray: 6 4;
    }
    .lane {
      margin-top: 6px;
    }
    .lane-name {
      display: flex;
      justify-content: space-between;
      gap: 8px;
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
      top: -4px;
      bottom: -4px;
      width: 2px;
      margin-left: -1px;
      background: var(--primary-text-color);
      border-radius: 1px;
      pointer-events: none;
    }
    .scrub {
      width: 100%;
      margin: 0;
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
      transform: translateX(-50%);
      font-size: 11px;
      color: var(--secondary-text-color);
      white-space: nowrap;
    }
  `;
	}
};
customElements.get("vtherm-smart-boiler-timeline") || customElements.define(pi, vi);
// src/overview.ts
var yi = "vtherm-smart-boiler-overview", bi = "/config/integrations/integration/vtherm_smart_boiler", xi = [
	"status",
	"schematic",
	"curve",
	"timeline",
	"modulation"
], Si = ["timeline", "modulation"], Ci = "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z", wi = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			parts: { attribute: !1 },
			history: { state: !0 },
			historyStatus: { state: !0 },
			at: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.textsFor = "", this.window = [0, 0], this.historyAsked = !1, this.parts = xi, this.history = null, this.historyStatus = "loading", this.at = null, this.texts = null;
	}
	willUpdate(e) {
		let t = this.hass;
		t?.loadBackendTranslation && this.textsFor !== t.language && (this.textsFor = t.language, t.loadBackendTranslation("entity", K).then((e) => this.texts = e, () => this.texts = null));
		let n = Si.some((e) => this.parts.includes(e));
		if (this.hass && this.installation && n && !this.historyAsked) this.historyAsked = !0, this.askHistory();
		else if (e.has("hass") && this.hass && this.installation && this.history) {
			let e = Date.now();
			this.window = [e - st, e], this.history = ft(this.history, this.hass.states, ct(this.installation), this.window[0]);
		}
	}
	async askHistory() {
		let e = this.hass, t = Date.now(), n = t - st;
		this.window = [n, t];
		try {
			let r = await e.callWS({
				type: "history/history_during_period",
				start_time: new Date(n).toISOString(),
				end_time: new Date(t).toISOString(),
				entity_ids: ct(this.installation),
				include_start_time_state: !0,
				significant_changes_only: !1,
				minimal_response: !1,
				no_attributes: !1
			});
			this.history = dt(r), this.historyStatus = "ready";
		} catch (e) {
			let t = e?.message;
			this.historyStatus = typeof t == "string" ? t : String(e);
		}
	}
	shown() {
		let e = this.hass;
		return !e || this.at == null || !this.history ? e : {
			...e,
			states: mt(this.history, this.at, e.states)
		};
	}
	moveTo(e) {
		this.at = e, e == null && Date.now() - this.window[1] > 3e5 && this.askHistory();
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	view() {
		let e = this.shown();
		return !e || !this.installation ? null : sn({
			installation: this.installation,
			states: e.states,
			language: e.locale?.language ?? e.language,
			t: (e, t) => this.t(e, t),
			stateText: (t) => e.formatEntityState?.(t) ?? t.state,
			reasonText: (e) => q(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, "")
		});
	}
	get isAdmin() {
		return this.hass?.user?.is_admin === !0;
	}
	open(e) {
		window.history.pushState(null, "", e), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
	}
	link(e) {
		return T`<a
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
		if (!e) return D;
		let { status: t, control: n, tiles: r } = e, i = this.at != null, a = n !== null && this.isAdmin && !i, o = this.shown(), s = n ? i ? this.t("control.replay_hint") : n.available ? this.isAdmin ? this.t("control.hint_settings") : this.t("control.admin_only") : this.t("control.unavailable") : "", c = (e) => this.parts.includes(e), l = c("schematic"), u = c("modulation"), d = c("curve"), f = l || u;
		return T`
      ${c("status") ? this.statusPart(t, n, r, i, a, s) : D}
      ${f || d ? T`<div class="row ${f && d ? "" : "single"}">
            ${f ? T`<div class="wide column">
                  ${l ? T`<vtherm-smart-boiler-schematic
                        .hass=${o}
                        .installation=${this.installation}
                      ></vtherm-smart-boiler-schematic>` : D}
                  ${u ? T`<vtherm-smart-boiler-modulation
                        .hass=${o}
                        .installation=${this.installation}
                        .history=${this.history}
                        .from=${this.window[0]}
                        .to=${this.window[1]}
                        .at=${this.at}
                        .status=${this.historyStatus}
                      ></vtherm-smart-boiler-modulation>` : D}
                </div>` : D}
            ${d ? T`<vtherm-smart-boiler-curve
                  class="side"
                  .hass=${o}
                  .installation=${this.installation}
                ></vtherm-smart-boiler-curve>` : D}
          </div>` : D}
      ${c("timeline") ? T`<vtherm-smart-boiler-timeline
            .hass=${this.hass}
            .installation=${this.installation}
            .history=${this.history}
            .from=${this.window[0]}
            .to=${this.window[1]}
            .at=${this.at}
            .status=${this.historyStatus}
            .alone=${this.parts.length === 1}
            @at-change=${(e) => this.moveTo(e.detail)}
          ></vtherm-smart-boiler-timeline>` : D}
    `;
	}
	statusPart(e, t, n, r, i, a) {
		return T`
      <section class="card hero">
        <div class="status">
          <div
            class="flame ${e.heat}"
            role="img"
            aria-label=${this.t(`status.heat_${e.heat}`)}
            title=${this.t(`status.heat_${e.heat}`)}
          >
            <svg viewBox="0 0 24 24"><path d=${Ci}></path></svg>
          </div>
          <div class="words">
            <div class="title-row">
              <h2>${e.title}</h2>
              ${r ? T`<span class="chip">${this.t("control.replay", { time: z(this.at, this.hass?.locale?.language ?? this.hass?.language ?? "en", M(this.hass)) })}</span>` : D}
            </div>
            ${e.detail ? T`<p>${e.detail}</p>` : D}
          </div>
        </div>
        ${t ? T`<div class="control">
              <div class="label">
                <div>${this.t("control.label")} <span class="muted">${this.t("control.experimental")}</span></div>
                <div class="muted small">${a}</div>
              </div>
              <span class="pill ${t.on ? "on" : ""}" role="status">
                ${t.on ? this.t("control.on") : this.t("control.off")}
              </span>
              ${i ? T`<button class="text" @click=${() => this.open(bi)}>
                    ${this.t("control.settings")}
                  </button>` : D}
            </div>` : D}
      </section>

      ${n.length ? T`<section class="tiles" aria-label=${this.t("panel.title")}>
            ${n.map((e) => T`<div class="card tile">
                <div class="tile-label">${e.label}</div>
                <div class="tile-value">${e.value}</div>
                <div class="muted small">${e.detail}</div>
                ${e.link && this.isAdmin ? this.link(e.link) : D}
              </div>`)}
            <vtherm-smart-boiler-vt-thresholds
              .hass=${this.hass}
              .installation=${this.installation}
            ></vtherm-smart-boiler-vt-thresholds>
          </section>` : D}
      ${this.installation && qn(this.installation) ? T`<vtherm-smart-boiler-hot-water
            .hass=${this.hass}
            .states=${this.shown()?.states}
            .installation=${this.installation}
            .replay=${r}
          ></vtherm-smart-boiler-hot-water>` : D}
    `;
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
    .wide {
      flex: 999 1 640px;
      min-width: 0;
    }
    /* The schematic with the modulation below it, beside the taller curve. */
    .column {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .row.single > * {
      flex: 1 1 100%;
    }
    .side {
      flex: 1 1 360px;
      min-width: 0;
    }
    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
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
customElements.get("vtherm-smart-boiler-overview") || customElements.define(yi, wi);
// src/cards.ts
var Ti = [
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
		size: 6,
		columns: 12
	},
	{
		part: "modulation",
		tag: "vtherm-smart-boiler-modulation-card",
		size: 6,
		columns: 6
	}
], Ei = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			load: { state: !0 }
		};
	}
	constructor() {
		super(), this.kind = Ti[0], this.requested = !1, this.load = { kind: "loading" };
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
		this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
	}
	async fetchInstallation() {
		if (this.hass) try {
			let e = await this.hass.callWS({ type: "vtherm_smart_boiler/installation" });
			this.load = {
				kind: "ready",
				installation: e
			};
		} catch (e) {
			let t = e?.code, n = e?.message;
			this.load = t === "not_running" ? { kind: "not_running" } : {
				kind: "error",
				message: typeof n == "string" ? n : String(e)
			};
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	render() {
		switch (this.load.kind) {
			case "loading": return T`<div class="card note">${this.t("panel.loading")}</div>`;
			case "not_running": return T`<div class="card note">${this.t("panel.not_running")}</div>`;
			case "error": return T`<div class="card note error" role="alert">${this.t("panel.error", { message: this.load.message })}</div>`;
			case "ready": return T`<vtherm-smart-boiler-overview
          .parts=${[this.kind.part]}
          .hass=${this.hass}
          .installation=${this.load.installation}
          @installation-changed=${() => window.setTimeout(() => void this.fetchInstallation(), 3e3)}
        ></vtherm-smart-boiler-overview>`;
		}
		return D;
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
  `;
	}
};
function Di(e) {
	for (let e of Ti) customElements.get(e.tag) || customElements.define(e.tag, class extends Ei {
		constructor(...t) {
			super(...t), this.kind = e;
		}
		static getStubConfig() {
			return {};
		}
	});
	let t = window;
	t.customCards = t.customCards ?? [];
	for (let n of Ti) {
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
Di(() => document.documentElement.lang || navigator.language);
// src/journal-view.ts
var Oi = "vtherm-smart-boiler-journal", ki = 6e4, Ai = 100, ji = 1e3, Mi = 64, Ni = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			installation: { attribute: !1 },
			texts: { attribute: !1 },
			answer: { state: !0 },
			error: { state: !0 },
			days: { state: !0 },
			zoom: { state: !0 },
			groups: { state: !0 },
			hovered: { state: !0 },
			selection: { state: !0 },
			limit: { state: !0 }
		};
	}
	constructor() {
		super(), this.now = Date.now(), this.texts = null, this.answer = null, this.error = "", this.days = 1, this.zoom = null, this.groups = new Set(Ct), this.hovered = "", this.selection = null, this.limit = Ai;
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchJournal(), ki);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.clearInterval(this.timer);
	}
	firstUpdated() {
		this.fetchJournal();
	}
	willUpdate() {
		this.toggleAttribute("dark", this.hass?.themes?.darkMode === !0);
	}
	async fetchJournal() {
		if (this.hass) try {
			this.answer = await this.hass.callWS({ type: "vtherm_smart_boiler/journal" }), this.now = Date.now(), this.error = "";
		} catch (e) {
			let t = e?.message;
			this.error = this.t("journal.error", { message: typeof t == "string" ? t : String(e) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	get range() {
		return this.zoom ?? [this.now - this.days * 864e5, this.now];
	}
	choose(e) {
		this.days = e, this.zoom = null, this.limit = Ai, this.now = Date.now();
	}
	toggle(e) {
		let t = new Set(this.groups);
		t.has(e) ? t.delete(e) : t.add(e), this.groups = t, this.limit = Ai;
	}
	reasons(e) {
		return (e ?? []).map((e) => q(this.texts, "sensor", "control_state", `state_attributes.reasons.state.${e}`, e)).join(", ");
	}
	alarmName(e) {
		let t = e ?? "", n = this.hass?.states[this.installation?.entities[t] ?? ""]?.attributes.friendly_name;
		return q(this.texts, "binary_sensor", t, "name", typeof n == "string" ? n : t);
	}
	water(e) {
		return e == null ? "—" : `${F(e, this.language, 1)} °C`;
	}
	entryText(e) {
		switch (e.kind) {
			case "call_off": {
				let t = e.reasons?.[0], n = t ? q(this.texts, "binary_sensor", "boiler_called", `state_attributes.call_reason.state.${t}`, t) : "";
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
			case "alarm_on": return {
				title: this.alarmName(e.subject),
				detail: this.t(e.level === "warning" ? "journal.raised_warning" : "journal.raised_alarm")
			};
			case "alarm_off": return {
				title: this.alarmName(e.subject),
				detail: this.t("journal.cleared")
			};
			case "settings": {
				let t = (e.reasons ?? []).map((e) => {
					let t = this.t(`journal.section_${e}`);
					return t === `journal.section_${e}` ? e : t;
				});
				return {
					title: this.t(e.subject === "page" ? "journal.settings_page" : "journal.settings"),
					detail: t.join(", ")
				};
			}
			default: return {
				title: this.t(`journal.${e.kind}`),
				detail: this.reasons(e.reasons)
			};
		}
	}
	when(e) {
		let t = e.at * 1e3, n = M(this.hass);
		return `${V(t, this.language, n)} ${z(t, this.language, n)}`;
	}
	share(e, [t, n]) {
		return (e - t) / (n - t) * 100;
	}
	spanStyle(e, t) {
		let n = this.share(e.start, t), r = Math.max(.2, this.share(e.end, t) - n);
		return `left: ${n.toFixed(3)}%; width: ${r.toFixed(3)}%`;
	}
	marker(e, t, n) {
		let { title: r, detail: i } = this.entryText(e);
		return T`<span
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
		r - n >= .02 && a - i >= 6e5 && (this.zoom = [i, a], this.limit = Ai);
	}
	lanes(e, t) {
		let [n, r] = t, i = e.filter((e) => e.at * 1e3 >= n && e.at * 1e3 <= r), a = Ot(e, n, r), o = Dt(e, n, r), s = kt(e, n, r), c = [...new Set(s.map((e) => e.subject))].sort(), l = Math.max(1, Math.min(4, c.length)), u = At(e, n, r), [d, f] = Nt(u), p = (e) => (e - n) / (r - n) * ji, m = (e) => 60 - (e - d) / (f - d) * 56, h = "", g = null;
		for (let [e, t] of u) t == null ? g = null : (h += g == null ? `M${p(e).toFixed(1)},${m(t).toFixed(1)}` : `H${p(e).toFixed(1)}V${m(t).toFixed(1)}`, g = t);
		let _ = this.offsetWidth > 0 && this.offsetWidth < 600, v = Mt(n, r, this.language, _, M(this.hass)), y = this.selection, b = i.filter((e) => this.groups.has(B(e)));
		return T`<div class="chart">
      <div class="labels" aria-hidden="true">
        <div class="label lane-control">${this.t("journal.lane_control")}</div>
        <div class="label lane-call">${this.t("journal.lane_call")}</div>
        <div class="label lane-water">
          ${this.t("journal.lane_water")}
          <span class="muted small">${F(d, this.language, 0)}–${F(f, this.language, 0)} °C</span>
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
        ${v.map((e) => T`<span class="grid" style="left: ${this.share(e.t, t).toFixed(3)}%"></span>`)}
        <div class="track lane-control">
          ${a.map((e) => T`<span class="span control ${e.open ? "open" : ""}" style=${this.spanStyle(e, t)}></span>`)}
          ${this.groups.has("control") ? i.filter((e) => B(e) === "control").map((e) => this.marker(e, t, e.kind)) : D}
        </div>
        <div class="track lane-call">
          ${o.map((e) => T`<span class="span call" style=${this.spanStyle(e, t)}></span>`)}
        </div>
        <div class="track lane-water">
          <svg viewBox="0 0 ${ji} ${Mi}" preserveAspectRatio="none" aria-hidden="true">
            ${h ? E`<path class="water" d=${h}></path>` : D}
          </svg>
          ${this.groups.has("water") ? i.filter((e) => e.kind === "circuit_need").map((e) => this.marker(e, t, "need")) : D}
        </div>
        <div class="track lane-alarm" style="height: ${l * 12 + 12}px">
          ${s.map(({ subject: e, level: n, span: r }) => {
			let i = Math.min(l - 1, c.indexOf(e));
			return T`<span
              class="span alarm ${n}"
              style="${this.spanStyle(r, t)}; top: ${6 + i * 12}px"
              title=${this.alarmName(e)}
            ></span>`;
		})}
        </div>
        <div class="track lane-settings">
          ${this.groups.has("settings") ? i.filter((e) => e.kind === "settings").map((e) => this.marker(e, t, "settings")) : D}
        </div>
        ${y ? T`<span
              class="selection"
              style="left: ${(Math.min(...y) * 100).toFixed(3)}%; width: ${(Math.abs(y[1] - y[0]) * 100).toFixed(3)}%"
            ></span>` : D}
      </div>
      <div></div>
      <div class="xaxis" aria-hidden="true">
        ${v.map((e) => T`<span class="tick" style="left: ${this.share(e.t, t).toFixed(3)}%">${e.label}</span>`)}
      </div>
    </div>`;
	}
	render() {
		if (!this.hass || !this.installation) return D;
		let e = this.answer, t = e?.entries ?? [], n = this.range, r = jt(t, n[0], n[1], this.groups), i = new Map(Ct.map((e) => [e, 0]));
		for (let e of t) {
			let t = e.at * 1e3;
			t >= n[0] && t <= n[1] && i.set(B(e), (i.get(B(e)) ?? 0) + 1);
		}
		let a = this.language, o = this.zoom ? this.t("journal.zoomed", {
			from: `${V(n[0], a, M(this.hass))} ${z(n[0], a, M(this.hass))}`,
			to: `${V(n[1], a, M(this.hass))} ${z(n[1], a, M(this.hass))}`
		}) : "";
		return T`
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.title")}</h3>
          <div class="windows" role="group" aria-label=${this.t("journal.window")}>
            ${St.map((e) => T`<button
                class="window ${this.days === e && !this.zoom ? "on" : ""}"
                aria-pressed=${this.days === e && !this.zoom ? "true" : "false"}
                @click=${() => this.choose(e)}
              >
                ${this.t(`journal.days_${e}`)}
              </button>`)}
          </div>
        </div>
        <p class="muted small">
          ${this.zoom ? T`${o} <button class="link" @click=${() => this.zoom = null}>${this.t("journal.unzoom")}</button>` : this.t("journal.hint", {
			days: String(e?.days ?? 14),
			max: F(e?.max ?? 2e3, a, 0)
		})}
        </p>
        ${this.error ? T`<p class="error" role="alert">${this.error}</p>` : e ? T`${this.lanes(t, n)}
                <p class="hover small" aria-live="polite">${this.hovered || "\xA0"}</p>` : D}
      </section>
      <section class="card">
        <div class="head">
          <h3>${this.t("journal.list")}</h3>
          <div class="filters" role="group" aria-label=${this.t("journal.filter")}>
            ${Ct.map((e) => T`<button
                class="chip ${e} ${this.groups.has(e) ? "on" : ""}"
                aria-pressed=${this.groups.has(e) ? "true" : "false"}
                @click=${() => this.toggle(e)}
              >
                <i class="dot ${e}"></i>${this.t(`journal.group_${e}`)}
                <span class="count">${i.get(e) ?? 0}</span>
              </button>`)}
          </div>
        </div>
        ${e ? r.length === 0 ? T`<p class="muted">${this.t("journal.empty")}</p>` : T`<ol class="list">
                ${r.slice(0, this.limit).map((e) => {
			let { title: t, detail: n } = this.entryText(e), r = B(e), i = e.kind === "alarm_on" ? e.level === "warning" ? "warning" : "alarm" : "";
			return T`<li class="item">
                    <time class="muted small" datetime=${(/* @__PURE__ */ new Date(e.at * 1e3)).toISOString()}>${this.when(e)}</time>
                    <i class="dot ${r} ${i} ${e.kind === "alarm_off" ? "cleared" : ""}" aria-hidden="true"></i>
                    <span class="what">
                      <span>${t}</span>
                      ${n ? T`<span class="muted small">${n}</span>` : D}
                    </span>
                  </li>`;
		})}
              </ol>
              ${r.length > this.limit ? T`<button class="more" @click=${() => this.limit += Ai}>
                    ${this.t("journal.more", { count: String(r.length - this.limit) })}
                  </button>` : D}` : D}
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
    .windows,
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    button {
      font: inherit;
      cursor: pointer;
    }
    .window,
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
    .window.on {
      background: var(--primary-color);
      border-color: var(--primary-color);
      color: var(--text-primary-color, #fff);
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
    .window:focus-visible,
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
      height: ${Mi}px;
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
    .marker.took_over {
      border: 2px solid var(--sb-good);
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
      transform: translateX(-50%);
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
  `;
	}
};
customElements.get("vtherm-smart-boiler-journal") || customElements.define(Oi, Ni);
// src/status-view.ts
var Pi = "vtherm-smart-boiler-status", Fi = [[
	"loss_coefficient",
	"reset_loss_coefficient",
	3
], [
	"heating_threshold",
	"reset_heating_threshold",
	1
]], Ii = {
	alarm: "!",
	warning: "!",
	unknown: "?",
	clear: "✓",
	ok: "✓",
	stale: "!",
	unavailable: "!",
	not_mapped: "–",
	problem: "!",
	missing: "?",
	data: "…",
	fine: "✓"
}, Li = class extends A {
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
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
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
		return q(this.texts, e, t, "name", typeof n == "string" ? n : t);
	}
	moreInfo(e) {
		e && this.dispatchEvent(new CustomEvent("hass-more-info", {
			detail: { entityId: e },
			bubbles: !0,
			composed: !0
		}));
	}
	number(e, t) {
		return F(e, this.language, t);
	}
	reasonValue(e) {
		let t = ln[e.code];
		if (!t || e.value == null) return "";
		let n = (e) => t === "share" ? `${this.number(e * 100, 0)} %` : t === "per_hour" ? `${this.number(e, 1)} /h` : t === "days" ? this.t("checks.days", { value: this.number(e, 1) }) : this.number(e, 0), r = n(e.value), i = e.limit == null ? r : this.t("checks.against", {
			value: r,
			limit: n(e.limit)
		});
		return e.very_short_share == null ? i : `${i} · ${this.t("checks.under_3_min", { value: `${this.number(e.very_short_share * 100, 0)} %` })}`;
	}
	reasonNote(e) {
		if (e.detail) return q(this.texts, "sensor", "verdict", `state_attributes.detail.state.${e.detail}`, "");
		if (e.changed_by_control == null) return "";
		let t = e.changed_by_control ? "true" : "false";
		return q(this.texts, "sensor", "verdict", `state_attributes.changed_by_control.state.${t}`, "");
	}
	verdictCard() {
		let e = this.entity("verdict");
		if (!e) return D;
		let t = e.state, n = [
			"worth_it",
			"not_worth_it",
			"not_enough_data"
		].includes(t), r = n ? q(this.texts, "sensor", "verdict", `state.${t}`, this.hass?.formatEntityState?.(e) ?? t) : this.t("checks.not_known"), i = un(e), a = e.attributes.monitoring_since, o = e.attributes.days_left_out, s = typeof a == "string" ? new Date(a) : null;
		return T`<section class="card">
      <div class="head">
        <h3>${this.nameOf("sensor", "verdict")}</h3>
        <button class="link" @click=${() => this.moreInfo(e.entity_id)}>${this.t("checks.history")}</button>
      </div>
      <div class="verdict ${n ? t : "none"}">${r}</div>
      <p class="muted small">
        ${s && !Number.isNaN(s.getTime()) ? this.t("checks.since", { date: s.toLocaleDateString(this.language, {
			day: "numeric",
			month: "long",
			year: "numeric",
			timeZone: M(this.hass)
		}) }) : D}
        ${typeof o == "number" && o > 0 ? T` · ${this.t("checks.left_out", { count: String(o) })}` : D}
      </p>
      <p class="muted small">${this.t("checks.verdict_hint")}</p>
      ${i.length ? T`<ul class="rows">
            ${i.map((e) => {
			let t = this.reasonValue(e), n = this.reasonNote(e);
			return T`<li class="row">
                <span class="mark ${e.kind}" aria-hidden="true">${Ii[e.kind]}</span>
                <span class="what">
                  <span>${q(this.texts, "sensor", "verdict", `state_attributes.reasons.state.${e.code}`, e.code)}</span>
                  ${t ? T`<span class="muted small value">${t}</span>` : D}
                  ${n ? T`<span class="muted small">${n}</span>` : D}
                </span>
                <span class="sr">${this.t(`checks.kind_${e.kind}`)}</span>
              </li>`;
		})}
          </ul>` : D}
      ${this.sizingLine(e)}
    </section>`;
	}
	sizingLine(e) {
		let t = dn(e);
		if (!t) return D;
		let n = [];
		return t.minPower != null && n.push(this.t("checks.sizing_min", { value: this.number(t.minPower, 1) })), t.maxPower != null && n.push(this.t("checks.sizing_max", { value: this.number(t.maxPower, 1) })), t.designLoad != null && t.designOutdoor != null && n.push(this.t("checks.sizing_load", {
			value: this.number(t.designLoad, 1),
			outdoor: this.number(t.designOutdoor, 0)
		})), T`<p class="muted small"><b>${this.t("checks.sizing")}:</b> ${n.join(" · ")}</p>`;
	}
	alarmReason(e) {
		if (!e.reason) return "";
		let t = e.key === "outdoor_sensor_problem" ? `state_attributes.status.state.${e.reason}` : `state_attributes.reason.state.${e.reason}`;
		return q(this.texts, "binary_sensor", e.key, t, "");
	}
	alarmRow(e) {
		let t = e.severity === "clear" ? "" : this.alarmReason(e), n = q(this.texts, "binary_sensor", e.key, "state_attributes.limit.name", ""), r = [t, e.limit != null && e.severity !== "clear" && n ? `${n}: ${this.number(e.limit, e.limit % 1 == 0 ? 0 : 1)}` : ""].filter(Boolean).join(" · ");
		return T`<li>
      <button class="row action" @click=${() => this.moreInfo(e.entityId)}>
        <span class="mark ${e.severity}" aria-hidden="true">${Ii[e.severity]}</span>
        <span class="what">
          <span>${this.nameOf("binary_sensor", e.key)}</span>
          ${r ? T`<span class="muted small">${r}</span>` : D}
        </span>
        <span class="chip ${e.severity}">${this.t(`checks.severity_${e.severity}`)}</span>
      </button>
    </li>`;
	}
	alarmsCard() {
		let e = hn(this.installation?.entities ?? {}, this.hass?.states ?? {}), t = e.filter((e) => e.severity !== "clear"), n = e.filter((e) => e.severity === "clear"), r = t.filter((e) => e.severity === "alarm" || e.severity === "warning").length;
		return T`<section class="card">
      <div class="head">
        <h3>${this.t("checks.alarms")}</h3>
        <span class="muted small">${this.t("checks.alarms_count", {
			active: String(r),
			all: String(e.length)
		})}</span>
      </div>
      ${r === 0 ? T`<p class="calm"><span class="mark clear" aria-hidden="true">✓</span>${this.t("checks.no_alarm")}</p>` : D}
      ${t.length ? T`<ul class="rows">${t.map((e) => this.alarmRow(e))}</ul>` : D}
      ${n.length ? T`<details>
            <summary>${this.t("checks.clear", { count: String(n.length) })}</summary>
            <ul class="rows">${n.map((e) => this.alarmRow(e))}</ul>
          </details>` : D}
      <p class="muted small">${this.t("checks.alarms_hint")}</p>
    </section>`;
	}
	signalsCard() {
		let e = this.entity("signal_problems");
		if (!e) return D;
		let t = _n(e), n = t.filter((e) => e.status !== "not_mapped"), r = t.filter((e) => e.status === "not_mapped"), i = (e) => q(this.texts, "binary_sensor", "connection", `state_attributes.problems.state.${e}`, e), a = this.entity("connection");
		return T`<section class="card">
      <div class="head">
        <h3>${this.t("checks.signals")}</h3>
        ${a ? T`<span class="chip ${a.state === "on" ? "ok" : a.state === "off" ? "unavailable" : "unknown"}">
              ${this.t(a.state === "on" ? "checks.link_on" : a.state === "off" ? "checks.link_off" : "checks.not_known")}
            </span>` : D}
      </div>
      ${n.length ? T`<ul class="rows">
            ${n.map((e) => T`<li>
                <button class="row action" @click=${() => this.moreInfo(this.installation?.signals[e.signal])}>
                  <span class="mark ${e.status}" aria-hidden="true">${Ii[e.status]}</span>
                  <span class="what"><span>${i(e.signal)}</span></span>
                  <span class="chip ${e.status}">${this.t(`checks.signal_${e.status}`)}</span>
                </button>
              </li>`)}
          </ul>` : T`<p class="muted">${this.t("checks.no_signal")}</p>`}
      ${r.length ? T`<p class="muted small">${this.t("checks.not_mapped", { names: r.map((e) => i(e.signal)).join(", ") })}</p>` : D}
    </section>`;
	}
	buildingRow([e, t, n]) {
		let r = this.entity(e), i = vn(r);
		if (!r || !i) return D;
		let a = i.unit ? ` ${i.unit}` : "", o = i.source ? q(this.texts, "sensor", e, `state_attributes.source.state.${i.source}`, i.source) : "", s = [];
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
		return T`<div class="building">
      <div class="head">
        <span class="label">${this.nameOf("sensor", e)}</span>
        ${o ? T`<span class="chip source">${o}</span>` : D}
      </div>
      <div class="big">${i.value == null ? "—" : `${this.number(i.value, n)}${a}`}</div>
      <p class="muted small">${s.join(" · ")}</p>
      ${i.mismatch ? T`<p class="small warn-text">
            <span class="mark warning" aria-hidden="true">!</span>${q(this.texts, "sensor", e, "state_attributes.mismatch.name", this.t("checks.mismatch"))}
          </p>` : D}
      ${c ? T`<button class="outline" ?disabled=${!l} @click=${() => this.ask(t)}>
            ${this.nameOf("button", t)}
          </button>` : D}
    </div>`;
	}
	buildingCard() {
		return T`<section class="card">
      <div class="head"><h3>${this.t("checks.building")}</h3></div>
      <p class="muted small">${this.t("checks.building_hint")}</p>
      <div class="buildings">${Fi.map((e) => this.buildingRow(e))}</div>
      ${this.isAdmin ? D : T`<p class="muted small">${this.t("checks.admin_only")}</p>`}
      ${this.error ? T`<p class="error" role="alert">${this.error}</p>` : D}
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
			let t = e?.message;
			this.error = this.t("checks.reset_failed", { message: typeof t == "string" ? t : String(e) });
		}
	}
	lowestWaterCard() {
		let e = "lowest_water_suggestion", t = this.entity(e);
		if (!t) return D;
		let n = t.attributes, r = P(t.state), i = (t, n) => typeof n == "string" ? q(this.texts, "sensor", e, `state_attributes.${t}.state.${n}`, n) : "", a = (t) => q(this.texts, "sensor", e, `state_attributes.${t}.name`, t), o = [], s = (e, t) => t && o.push(`${a(e)}: ${t}`);
		s("counted_burns", typeof n.counted_burns == "number" ? this.number(n.counted_burns, 0) : null), s("short_share", typeof n.short_share == "number" ? `${this.number(n.short_share, 0)} %` : null), s("reference", typeof n.reference == "number" ? `${this.number(n.reference, 1)} °C` : null), s("window_days", typeof n.window_days == "number" ? this.number(n.window_days, 0) : null), typeof n.source == "string" && s("source", i("source", n.source));
		let c = typeof n.estimate_from_power == "number" ? `${this.number(n.estimate_from_power, 0)} °C` : null, l = Array.isArray(n.missing) ? n.missing.filter((e) => typeof e == "string") : [];
		return T`<section class="card">
      <div class="head"><h3>${this.nameOf("sensor", e)}</h3></div>
      <div class="big">${r == null ? "—" : `${this.number(r, 0)} °C`}</div>
      ${typeof n.state == "string" ? T`<p>${i("state", n.state)}</p>` : D}
      ${o.length ? T`<p class="muted small">${o.join(" · ")}</p>` : D}
      ${c ? T`<p class="muted small">${a("estimate_from_power")}: ${c}</p>` : typeof n.estimate_gap == "string" ? T`<p class="muted small">${a("estimate_gap")} ${i("estimate_gap", n.estimate_gap)}</p>` : D}
      ${l.length ? T`<p class="muted small">${a("missing")}: ${l.map((e) => i("missing", e)).join(", ")}</p>` : D}
      <p class="muted small">${this.t("checks.lowest_water_hint")}</p>
    </section>`;
	}
	render() {
		if (!this.hass || !this.installation) return D;
		let e = this.confirming;
		return T`
      <div class="grid">
        ${this.verdictCard()} ${this.alarmsCard()} ${this.signalsCard()} ${this.buildingCard()}
        ${this.lowestWaterCard()}
      </div>
      ${e ? T`<dialog aria-labelledby="reset-title" @cancel=${() => this.confirming = ""}>
            <h2 id="reset-title">${this.nameOf("button", e)}</h2>
            <p>${this.t("checks.reset_body")}</p>
            <div class="actions">
              <button class="text" @click=${() => void this.decide(!1)}>${this.t("checks.cancel")}</button>
              <button class="primary" @click=${() => void this.decide(!0)}>${this.t("checks.reset")}</button>
            </div>
          </dialog>` : D}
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
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr));
      gap: 16px;
      align-items: start;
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
    .verdict.worth_it {
      color: var(--primary-color);
    }
    .big {
      font-size: 26px;
      font-weight: 600;
      line-height: 1.2;
      font-variant-numeric: tabular-nums;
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
customElements.get("vtherm-smart-boiler-status") || customElements.define(Pi, Li);
// src/use.ts
function Ri(e) {
	return e.per_degree_day != null && e.low != null && e.high != null ? [e.low, e.high] : null;
}
var zi = 7;
function Bi(e) {
	return e ? e.per_degree_day == null ? e.days < zi ? "days" : e.gas == null ? "gas" : e.degree_days == null ? "degree_days" : "mild" : null : "no_week";
}
function Vi(e) {
	return e ? e.degree_days == null ? e.days < zi ? "days" : "degree_days" : null : "no_week";
}
var Hi = [
	"weather",
	"dhw",
	"settings",
	"other"
];
function Ui(e) {
	let t = e.contributions ?? {}, n = Array.isArray(e.not_judged) ? e.not_judged : [], r = Hi.map((e) => {
		let n = t[e];
		return typeof n == "number" && Number.isFinite(n) ? n : null;
	}), i = Math.max(0, ...r.map((e) => Math.abs(e ?? 0)));
	return Hi.map((t, a) => {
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
function Wi(e) {
	let t = Math.max(0, ...e.map((e) => Ri(e)?.[1] ?? e.per_degree_day ?? 0));
	if (t <= 0) return 1;
	let n = t > 5 ? 2 : t > 1 ? 1 : .2;
	return Math.ceil(t * 1.1 / n) * n;
}
// src/use-view.ts
var Gi = "vtherm-smart-boiler-use";
function Ki(e) {
	return Math.abs(e) < 1 ? 2 : 1;
}
var qi = 18e5, Ji = class extends A {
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
		super(), this.weeks = null, this.error = "", this.hovered = "";
	}
	connectedCallback() {
		super.connectedCallback(), this.timer = window.setInterval(() => void this.fetchWeeks(), qi);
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
			this.weeks = e.weeks, this.error = "";
		} catch (e) {
			let t = e?.message;
			this.error = this.t("use.error", { message: typeof t == "string" ? t : String(e) });
		}
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	get language() {
		return this.hass?.locale?.language ?? this.hass?.language ?? "en";
	}
	entity(e) {
		return this.hass?.states[this.installation?.entities[e] ?? ""];
	}
	date(e) {
		try {
			return new Intl.DateTimeFormat(this.language, {
				day: "numeric",
				month: "short",
				timeZone: We(this.hass)
			}).format(e * 1e3);
		} catch {
			return (/* @__PURE__ */ new Date(e * 1e3)).toISOString().slice(0, 10);
		}
	}
	render() {
		if (!this.hass || !this.installation) return D;
		let e = this.language, t = this.weeks?.[this.weeks.length - 1], n = (t, n, r) => {
			let i = this.entity(t);
			if (!i) return D;
			let a = P(i.state), o = a == null && this.weeks && !this.error ? this.t(`use.why.${r ?? "other"}`) : "", s = i.attributes.unit_of_measurement;
			return T`<div class="card tile">
        <div class="tile-label">${this.t(`use.${t}`)}</div>
        <div class="tile-value">${a == null ? "—" : F(a, e, n)}${a != null && typeof s == "string" ? T` <span class="unit">${s}</span>` : D}</div>
        <div class="muted small">${o || this.t(`use.${t}_detail`)}</div>
      </div>`;
		}, r = this.entity("gas_per_degree_day"), i = typeof r?.attributes.unit_of_measurement == "string" ? r.attributes.unit_of_measurement : "", a = this.weeks ?? [], o = Wi(a), s = this.entity("change_report"), c = s?.attributes ?? {}, l = Ui(c), u = typeof c.previous == "number" ? c.previous : null, d = typeof c.current == "number" ? c.current : null, f = typeof c.unit == "string" ? c.unit : "", p = P(s?.state);
		return T`
      <section class="tiles">${n("gas_per_degree_day", 2, Bi(t))}${n("degree_days", 0, Vi(t))}</section>
      <div class="row">
        <section class="card wide">
          <h3>${this.t("use.weeks")}</h3>
          <p class="muted small">${this.t("use.weeks_hint")}</p>
          ${this.error ? T`<p class="error" role="alert">${this.error}</p>` : a.length ? a.some((e) => e.per_degree_day != null) ? T`
                  <div class="bars" role="img" aria-label=${a.map((e) => this.weekText(e, i)).join("; ")}>
                    ${a.map((t, n) => {
			let r = t.per_degree_day, s = r == null ? 0 : r / o * 100, c = Ri(t);
			return T`<div
                        class="bar-cell"
                        @mouseenter=${() => this.hovered = this.weekText(t, i)}
                        @mouseleave=${() => this.hovered = ""}
                      >
                        ${n === a.length - 1 && r != null ? T`<span class="bar-count">${F(r, e, 2)}</span>` : D}
                        <span class="bar ${n === a.length - 1 ? "now" : ""} ${r == null ? "none" : ""}" style="height: ${r == null ? 100 : s.toFixed(1)}%"></span>
                        ${c ? T`<span
                              class="band"
                              aria-hidden="true"
                              style="bottom: ${(c[0] / o * 100).toFixed(1)}%; height: ${((c[1] - c[0]) / o * 100).toFixed(1)}%"
                            ></span>` : D}
                      </div>`;
		})}
                  </div>
                  <div class="bar-labels" aria-hidden="true">
                    ${a.map((e, t) => T`<span>${t % 2 == a.length % 2 || t === a.length - 1 ? this.date(e.start) : ""}</span>`)}
                  </div>
                  <p class="muted small hover" aria-live="polite">${this.hovered || i}</p>
                ` : T`<p class="muted why">${this.t(`use.why.${Bi(t) ?? "other"}`)}</p>` : T`<p class="muted">${this.t("use.weeks_none")}</p>`}
        </section>
        <section class="card side">
          <h3>${this.t("use.change")}</h3>
          ${!s || u == null || d == null ? T`<p class="muted">${this.t("use.no_report")}</p>` : T`
                <p class="big">
                  ${this.t("use.total", {
			sign: d - u > 0 ? "+" : d - u < 0 ? "−" : "±",
			value: F(Math.abs(d - u), e, Ki(d - u)),
			unit: f,
			percent: p == null ? "—" : `${p > 0 ? "+" : ""}${F(p, e, 0)} %`
		})}
                </p>
                <p class="muted small">${this.t("use.change_hint")}</p>
                <div class="sides muted small"><span>← ${this.t("use.less")}</span><span>${this.t("use.more")} →</span></div>
                ${l.map((t) => T`<div class="cause">
                    <div class="cause-head">
                      <span>${this.t(`use.${t.cause}`)}
                        ${t.normal ? T`<span class="muted small"> · ${this.t("use.normal")}</span>` : D}
                        ${t.judged ? D : T`<span class="muted small"> · ${this.t("use.not_judged")}</span>`}</span>
                      <b>${t.amount == null ? "—" : `${t.amount > 0 ? "+" : t.amount < 0 ? "−" : "±"}${F(Math.abs(t.amount), e, Ki(t.amount))} ${f}`}</b>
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
              `}
        </section>
      </div>
    `;
	}
	weekText(e, t) {
		let n = this.date(e.start);
		if (e.per_degree_day == null) return this.t("use.week_none", {
			date: n,
			why: this.t(`use.why.${Bi(e) ?? "other"}`)
		});
		let r = `${F(e.per_degree_day, this.language, 2)} ${t}`.trim(), i = Ri(e);
		return i ? this.t("use.week_band", {
			date: n,
			value: r,
			low: F(i[0], this.language, 2),
			high: F(i[1], this.language, 2)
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
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: flex-start;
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
    .bar-count {
      text-align: center;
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
customElements.get("vtherm-smart-boiler-use") || customElements.define(Gi, Ji);
// src/panel.ts
var Yi = "vtherm-smart-boiler-panel", Xi = [
	"overview",
	"burner",
	"use",
	"analyses",
	"journal",
	"status"
];
function Zi(e) {
	let t = e.replace(/^#/, "");
	return Xi.includes(t) ? t : "overview";
}
var Qi = class extends A {
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { type: Boolean },
			panel: { attribute: !1 },
			load: { state: !0 },
			tab: { state: !0 },
			texts: { state: !0 }
		};
	}
	constructor() {
		super(), this.requested = !1, this.textsFor = "", this.narrow = !1, this.load = { kind: "loading" }, this.tab = Zi(location.hash), this.texts = null;
	}
	choose(e) {
		this.tab = e, history.replaceState(history.state, "", e === "overview" ? location.pathname : `#${e}`);
	}
	t(e, t) {
		return j(this.hass?.language, e, t);
	}
	willUpdate() {
		this.hass && !this.requested && (this.requested = !0, this.fetchInstallation());
		let e = this.hass;
		e?.loadBackendTranslation && this.textsFor !== e.language && (this.textsFor = e.language, e.loadBackendTranslation("entity", K).then((e) => this.texts = e, () => this.texts = null));
	}
	async fetchInstallation(e = !0) {
		if (this.hass) {
			e && (this.load = { kind: "loading" });
			try {
				let e = await this.hass.callWS({ type: "vtherm_smart_boiler/installation" });
				this.load = {
					kind: "ready",
					installation: e
				};
			} catch (e) {
				let t = e?.code, n = e?.message;
				this.load = t === "not_running" ? { kind: "not_running" } : {
					kind: "error",
					message: typeof n == "string" ? n : String(e)
				};
			}
		}
	}
	refetchSoon() {
		let e = this.hass;
		e && Ve(() => e.callWS({ type: "vtherm_smart_boiler/installation" }), {
			everyMs: 2e3,
			withinMs: 3e4,
			wait: (e) => new Promise((t) => window.setTimeout(t, e))
		}).then((e) => {
			if (e.kind === "ready") this.load = {
				kind: "ready",
				installation: e.value
			};
			else if (e.kind === "not_running") this.load = { kind: "not_running" };
			else {
				let t = e.error?.message;
				this.load = {
					kind: "error",
					message: typeof t == "string" ? t : String(e.error)
				};
			}
		});
	}
	body() {
		switch (this.load.kind) {
			case "loading": return T`<p class="note">${this.t("panel.loading")}</p>`;
			case "not_running": return T`<p class="note">${this.t("panel.not_running")}</p>`;
			case "error": return T`<p class="note error" role="alert">
          ${this.t("panel.error", { message: this.load.message })}
        </p>`;
			case "ready": return T`<vtherm-smart-boiler-overview
            ?hidden=${this.tab !== "overview"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            @installation-changed=${() => this.refetchSoon()}
          ></vtherm-smart-boiler-overview>
          <vtherm-smart-boiler-burner
            ?hidden=${this.tab !== "burner"}
            .hass=${this.hass}
            .installation=${this.load.installation}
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
		return T`
      <header class="toolbar">
        ${this.narrow ? T`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : D}
        <h1>${this.t("panel.title")}</h1>
      </header>
      <nav class="tabs" aria-label=${this.t("tabs.label")}>
        ${Xi.map((e) => T`<button
            class="tab ${this.tab === e ? "on" : ""}"
            aria-current=${this.tab === e ? "page" : "false"}
            @click=${() => this.choose(e)}
          >
            ${this.t(`tabs.${e}`)}
          </button>`)}
      </nav>
      <main>${this.body()}</main>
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
      color: var(--app-header-text-color, var(--text-primary-color));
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
      color: var(--app-header-text-color, var(--text-primary-color));
      opacity: 0.75;
      border-bottom: 2px solid transparent;
      cursor: pointer;
      white-space: nowrap;
    }
    .tab.on {
      opacity: 1;
      border-bottom-color: var(--app-header-text-color, var(--text-primary-color));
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
  `;
	}
};
customElements.get("vtherm-smart-boiler-panel") || customElements.define(Yi, Qi);
export { Yi as PANEL_TAG, Qi as SmartBoilerPanel };
