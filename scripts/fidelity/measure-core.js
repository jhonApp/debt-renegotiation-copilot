(args) => {
  // In-page measuring function shared by measure-prototype.js and measure-product.js (injected by run.mjs).
  // Reads computed style and boxes of the elements named by the map rows; boxes are relative to the card.
  const { rows, side } = args;
  const px = (v) => {
    if (v === undefined || v === null) return null;
    if (v === "normal" || v === "auto" || v === "none" || v === "") return null;
    const n = parseFloat(v);
    return Number.isFinite(n) ? Math.round(n * 100) / 100 : null;
  };
  const px0 = (v) => (v === "normal" || v === "auto" || v === "none" ? 0 : px(v));
  const color = (v) => {
    const m = /rgba?\(([^)]+)\)/.exec(v || "");
    if (!m) return v || null;
    const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    const a = p.length > 3 ? p[3] : 1;
    return `${Math.round(p[0])},${Math.round(p[1])},${Math.round(p[2])},${Math.round(a * 1000) / 1000}`;
  };
  const visible = (e) => {
    const r = e.getBoundingClientRect();
    const cs = getComputedStyle(e);
    return r.width > 1.5 && r.height > 1.5 && cs.visibility !== "hidden" && cs.display !== "none";
  };
  const card = side === "prototype" ? document.querySelector('div[style*="48px 48px"]') : document.querySelector(".frame");
  const origin = card ? card.getBoundingClientRect() : { x: 0, y: 0 };
  const resolve = (s) => {
    let root = document;
    if (s.within) {
      root = document.querySelector(s.within);
      if (!root) return [];
    }
    let els = Array.from(root.querySelectorAll(s.css));
    if (s.text) {
      const re = new RegExp(s.text);
      els = els.filter((e) => re.test(e.textContent.replace(/\s+/g, " ").trim()));
      els = els.filter((e) => !els.some((o) => o !== e && e.contains(o)));
    }
    if (!s.hidden) els = els.filter(visible);
    if (s.sub) els = els.map((e) => e.querySelector(s.sub)).filter(Boolean);
    return els;
  };
  const radiusOf = (cs, rect) =>
    ["borderTopLeftRadius", "borderTopRightRadius", "borderBottomRightRadius", "borderBottomLeftRadius"].map((k) => {
      const v = cs[k];
      if (v && v.endsWith("%")) return Math.round(((parseFloat(v) / 100) * rect.width) * 100) / 100;
      return px0(v) ?? 0;
    });
  const cols = (v) => {
    if (!v || v === "none") return null;
    const list = v.split(/\s+/).map(parseFloat).filter(Number.isFinite);
    return list.length ? list : null;
  };
  const style = (el, pseudo, rect) => {
    const cs = getComputedStyle(el, pseudo || null);
    return {
      fontSize: px(cs.fontSize),
      fontWeight: Number(cs.fontWeight),
      fontStyle: cs.fontStyle,
      letterSpacing: px0(cs.letterSpacing),
      lineHeight: px(cs.lineHeight),
      textTransform: cs.textTransform,
      textAlign: cs.textAlign,
      color: color(cs.color),
      backgroundColor: color(cs.backgroundColor),
      backgroundImage: (cs.backgroundImage || "").replace(/\s+/g, ""),
      backgroundSize: cs.backgroundSize,
      fontFamily: (cs.fontFamily || "").split(",")[0].replace(/["']/g, "").trim(),
      marginTop: px0(cs.marginTop),
      marginBottom: px0(cs.marginBottom),
      marginLeft: px0(cs.marginLeft),
      paddingTop: px0(cs.paddingTop),
      paddingRight: px0(cs.paddingRight),
      paddingBottom: px0(cs.paddingBottom),
      paddingLeft: px0(cs.paddingLeft),
      borderTopWidth: px0(cs.borderTopWidth),
      borderBottomWidth: px0(cs.borderBottomWidth),
      borderTopColor: color(cs.borderTopColor),
      borderBottomColor: color(cs.borderBottomColor),
      borderRightColor: color(cs.borderRightColor),
      borderRadius: radiusOf(cs, rect),
      display: cs.display,
      flexDirection: cs.flexDirection,
      flexWrap: cs.flexWrap,
      flexGrow: Number(cs.flexGrow),
      alignItems: cs.alignItems,
      alignSelf: cs.alignSelf,
      justifyContent: cs.justifyContent,
      columnGap: px0(cs.columnGap),
      rowGap: px0(cs.rowGap),
      gridTemplateColumns: cols(cs.gridTemplateColumns),
      minWidth: px(cs.minWidth),
      maxWidth: px(cs.maxWidth),
      opacity: Number(cs.opacity),
      resize: cs.resize,
      appearance: cs.appearance,
      accentColor: color(cs.accentColor),
      boxSizing: cs.boxSizing,
      animationName: cs.animationName,
      animationDuration: cs.animationDuration,
      animationTimingFunction: cs.animationTimingFunction,
      _w: px(cs.width),
      _h: px(cs.height),
    };
  };
  const out = {};
  for (const row of rows) {
    const s = side === "prototype" ? row.p : row.w;
    if (!s) continue;
    const els = resolve(s);
    if (row.countOnly) {
      out[row.id] = { found: true, count: els.length };
      continue;
    }
    const idx = s.nth ?? 0;
    const el = els[idx];
    if (!el) {
      out[row.id] = { found: false, count: els.length };
      continue;
    }
    const rect = el.getBoundingClientRect();
    const cs = style(el, s.pseudo, rect);
    const next = el.nextElementSibling;
    const rotated = getComputedStyle(el).transform !== "none"; // a spinning box would change its bounding rect
    const w = s.pseudo ? cs._w : rotated ? el.offsetWidth : Math.round(rect.width * 100) / 100;
    const h = s.pseudo ? cs._h : rotated ? el.offsetHeight : Math.round(rect.height * 100) / 100;
    out[row.id] = {
      found: true,
      count: els.length,
      x: Math.round((rect.x - origin.x) * 100) / 100,
      y: Math.round((rect.y - origin.y) * 100) / 100,
      width: w,
      height: h,
      gapNext: next ? Math.round((next.getBoundingClientRect().top - rect.bottom) * 100) / 100 : null,
      cs,
    };
  }
  // text that a person can see (clipped screen-reader text and hidden nodes are skipped)
  const byParent = new Map();
  const orange = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const n = walker.currentNode;
    const el = n.parentElement;
    if (!el || !n.textContent.trim() || el.closest("script,style,.debug-footer,footer")) continue;
    if (!visible(el)) continue;
    byParent.set(el, (byParent.get(el) ?? "") + n.textContent);
  }
  const texts = [];
  for (const [el, raw] of byParent) {
    const t = raw.replace(/\s+/g, " ").trim();
    if (!t) continue;
    texts.push(t);
    if (color(getComputedStyle(el).color) === "255,106,19,1") orange.push(t.slice(0, 40));
  }
  return {
    rows: out,
    text: texts.join("\n"),
    orangeText: orange,
    docW: document.documentElement.scrollWidth,
    winW: window.innerWidth,
  };
}
