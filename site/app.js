(() => {
  "use strict";
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
  const wait = (ms) => new Promise((r) => setTimeout(r, reduce ? 0 : ms));
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---------- nav: floating pill, solid bar once you scroll ---------- */
  const nav = $("#nav");
  const onScroll = () => nav.classList.toggle("solid", scrollY > 40);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ---------- product pictures, drawn like the demo's (made-up products) ---------- */
  function shade(hex, f) {
    const h = hex.replace("#", "");
    return "#" + [0, 2, 4].map((i) => Math.min(255, Math.round(parseInt(h.slice(i, i + 2), 16) * f)).toString(16).padStart(2, "0")).join("");
  }
  const D = "#1E1E22", L = "#F7F6F2", MINT = "#45D98E";
  function art(kind, c) {
    let g = "";
    const shadow = '<ellipse cx="100" cy="113" rx="62" ry="6" fill="#0000001a"/>';
    if (kind === "ups") {
      g = `<rect x="72" y="10" width="56" height="100" rx="9" fill="${c}"/><rect x="80" y="20" width="40" height="18" rx="3" fill="${D}"/>` +
        `<text x="100" y="32" font-size="7.5" fill="${MINT}" text-anchor="middle" font-family="ui-monospace,monospace">230V 65%</text>` +
        `<circle cx="100" cy="56" r="7" fill="${L}"/><circle cx="100" cy="56" r="3" fill="${c}"/>` +
        [0, 1, 2, 3, 4].map((i) => `<path d="M82 ${76 + i * 4.5}h36" stroke="${shade(c, .72)}" stroke-width="2" stroke-linecap="round"/>`).join("");
    } else if (kind === "switch") {
      g = `<rect x="18" y="46" width="164" height="46" rx="7" fill="${c}"/><rect x="18" y="46" width="164" height="11" rx="7" fill="${shade(c, 1.18)}"/>` +
        [...Array(8)].map((_, i) => `<rect x="${28 + i * 19}" y="64" width="14" height="11" rx="1.5" fill="${D}"/><circle cx="${35 + i * 19}" cy="83" r="1.7" fill="${i % 3 === 2 ? "#555" : MINT}"/>`).join("");
    } else if (kind === "hub") {
      g = `<path d="M154 73C172 73 178 58 170 34" stroke="${D}" stroke-width="3.5" fill="none" stroke-linecap="round"/>` +
        `<rect x="36" y="58" width="118" height="30" rx="9" fill="${c}" stroke="#C9C2B4"/>` +
        [...Array(7)].map((_, i) => `<rect x="${46 + i * 14.5}" y="66" width="9" height="7" rx="1" fill="${D}"/><circle cx="${50.5 + i * 14.5}" cy="80" r="1.3" fill="#5BA8FF"/>`).join("");
    } else if (kind === "ssd") {
      g = `<rect x="16" y="54" width="168" height="30" rx="3" fill="#1F3A2E"/>` +
        [26, 60, 94].map((x) => `<rect x="${x}" y="59" width="28" height="20" rx="2" fill="${D}"/>`).join("") +
        `<rect x="126" y="57" width="46" height="24" rx="2.5" fill="${c}"/><text x="149" y="73" font-size="10" font-weight="700" fill="${L}" text-anchor="middle" font-family="ui-sans-serif,system-ui,sans-serif">1TB</text>` +
        [...Array(9)].map((_, i) => `<rect x="174" y="${57 + i * 2.7}" width="10" height="1.4" fill="#D9B24C"/>`).join("") +
        `<circle cx="20" cy="69" r="3.2" fill="${L}"/>`;
    } else if (kind === "cable") {
      g = `<path d="M30 50C48 112 84 112 100 64S152 14 170 50" stroke="${c}" stroke-width="9" fill="none" stroke-linecap="round"/>` +
        [30, 170].map((x) => `<rect x="${x - 10}" y="22" width="20" height="28" rx="3.5" fill="${shade(c, .75)}"/><rect x="${x - 6}" y="12" width="12" height="11" fill="#D7D4CC"/>`).join("");
    } else if (kind === "stand") {
      g = `<polygon points="48,106 152,106 140,58 60,58" fill="${shade(c, .88)}"/><polygon points="54,58 146,58 158,46 42,46" fill="${c}"/>` +
        [...Array(6)].map((_, i) => `<rect x="${71 + i * 11}" y="63" width="5" height="36" rx="2.5" fill="${L}"/>`).join("");
    } else if (kind === "fan") {
      g = `<rect x="26" y="52" width="148" height="46" rx="9" fill="${c}"/>` +
        [70, 130].map((x) => `<circle cx="${x}" cy="75" r="17" fill="${D}"/><circle cx="${x}" cy="75" r="11" fill="none" stroke="${shade(c, 1.35)}" stroke-width="2" stroke-dasharray="5 3"/><circle cx="${x}" cy="75" r="4" fill="${shade(c, 1.35)}"/>`).join("");
    } else if (kind === "monitor") {
      g = `<rect x="38" y="10" width="124" height="78" rx="5" fill="${D}"/><rect x="43" y="15" width="114" height="68" rx="2" fill="${c}"/>` +
        `<path d="M43 60l30-20 24 14 22-12 38 22v19H43z" fill="${shade(c, .8)}"/><rect x="95" y="88" width="10" height="15" fill="#55555C"/><rect x="74" y="101" width="52" height="6" rx="3" fill="#55555C"/>`;
    } else if (kind === "dock") {
      g = `<path d="M50 74C30 74 26 56 34 38" stroke="${D}" stroke-width="3.5" fill="none" stroke-linecap="round"/><rect x="50" y="60" width="104" height="28" rx="9" fill="${c}"/>` +
        [62, 80, 98].map((x) => `<rect x="${x}" y="70" width="12" height="7" rx="1.5" fill="${L}"/>`).join("") +
        `<rect x="118" y="69" width="8" height="9" rx="1" fill="${L}"/><rect x="132" y="70" width="12" height="7" rx="3.5" fill="${L}"/>`;
    }
    return `<svg viewBox="0 0 200 125" aria-hidden="true">${shadow}${g}</svg>`;
  }

  const STORE = { "Kirana Digital": "#7A3B57", "Metro Bazaar": "#9A4A2E", "ByteKart": "#2F5D8A", "Gadget Haat": "#3B5A6E", "Volt & Co": "#3F6B3A" };
  const av = (s) => `<span class="av" style="background:${STORE[s] || "#555"}">${esc(s[0])}</span>`;

  /* ---------- hero: the card is the product ---------- */
  const HERO = [
    { kind: "ups", c: "#2B2D33", brand: "Tessel · Power", name: "Tessel Guard 650VA Line-Interactive UPS", short: "Tessel Guard 650VA",
      label: "Tessel Guard. The one that keeps the lights on.", ask: "Find a quiet UPS that can tell my server to shut down.",
      offers: [["Kirana Digital", 3499, [3999, 3999, 3799, 3799, 3499]], ["ByteKart", 3650, [3799, 3799, 3650]], ["Gadget Haat", 3799]] },
    { kind: "switch", c: "#3A6FD8", brand: "Lumen · Networking", name: "Lumen GS-108 8-Port Gigabit Switch", short: "Lumen GS-108",
      label: "Lumen GS-108. Gigabit, and no fan.", ask: "Wire the laptop, the NAS and the TV box. Gigabit, no fan.",
      offers: [["ByteKart", 2149, [2499, 2349, 2349, 2149]], ["Metro Bazaar", 2299, [2399, 2299]], ["Volt & Co", null]] },
    { kind: "hub", c: "#E9E6DF", brand: "Quillo · Accessories", name: "Quillo 7-Port Powered USB 3.0 Hub", short: "Quillo 7-Port Hub",
      label: "Quillo hub. A switch for every port.", ask: "Something to keep three backup drives powered.",
      offers: [["ByteKart", 1899, [1999, 1899]], ["Kirana Digital", 1999, [2199, 2199, 1999]]] },
    { kind: "ssd", c: "#2F6B4F", brand: "Northcore · Storage", name: "Northcore NV2 1TB NVMe SSD (PCIe 4.0)", short: "Northcore NV2 1TB",
      label: "Northcore NV2. Room for every photo.", ask: "A 1 TB drive for the laptop's second slot, under ₹7,000.",
      offers: [["Metro Bazaar", 5999, [6499, 6499, 5999]], ["ByteKart", 6249, [6599, 6249]]] },
    { kind: "cable", c: "#FFB02E", brand: "Linkwell · Networking", name: "Cat6 Flat Ethernet Cable 3 m (Pack of 2)", short: "Linkwell Cat6 3 m",
      label: "Linkwell Cat6. The cheap one, in marigold.", ask: "Two short network cables. Nothing fancy.",
      offers: [["Metro Bazaar", 399, [449, 399]], ["Gadget Haat", 449]] },
  ];
  const H = {
    stage: $("#stage"), card: $("#card3d"), flip: $("#flip"), shelf: $("#pc-shelf"), brand: $("#pc-brand"), name: $("#pc-name"),
    price: $("#pc-price"), at: $("#pc-at"), save: $("#pc-save"), offers: $("#pc-offers"), foot: $("#pc-foot"),
    bname: $("#pb-name"), chart: $("#pb-chart"), changes: $("#pb-changes"), legend: $("#pb-legend"), low: $("#pb-low"),
    status: $("#status"), swatches: $("#swatches"), swname: $("#swname"), bubble: $("#bubble"),
  };
  let cur = 0, offers = [], drops = 0;
  const SERIES = ["#FFB02E", "#5BA8FF", "#B9B4A9"];

  function sorted() { return offers.filter((o) => o.p != null).sort((a, b) => a.p - b.p); }
  function setStatus(text, good) {
    H.status.classList.toggle("good", !!good);
    H.status.lastElementChild.textContent = text;
  }
  function renderOffers(dropped) {
    const s = sorted(), best = s[0];
    H.offers.innerHTML = offers.map((o) => {
      const cls = o.p == null ? "out" : o === best ? "best" : "";
      return `<li class="${cls}${o === dropped ? " dropped" : ""}">${av(o.s)}${esc(o.s)}<b>${o.p == null ? "out of stock" : inr(o.p)}</b></li>`;
    }).join("");
    H.price.textContent = inr(best.p);
    H.at.textContent = "at " + best.s;
    H.save.textContent = s[1] ? `${inr(s[1].p - best.p)} less than ${s[1].s}` : "Only store with it in stock";
    renderChart();
  }
  function renderChart() {
    const all = offers.filter((o) => o.p != null);
    const vals = all.flatMap((o) => o.h);
    const lo = Math.min(...vals), hi = Math.max(...vals), pad = Math.max(60, (hi - lo) * .18);
    const y0 = lo - pad, y1 = hi + pad;
    const X = (t) => 34 + t * 276, Y = (v) => 14 + (1 - (v - y0) / (y1 - y0)) * 126;
    const short = (v) => "₹" + (v >= 1000 ? (v / 1000).toFixed(1) + "K" : Math.round(v));
    let out = "";
    for (const k of [0, .5, 1]) {
      const v = y0 + (y1 - y0) * (1 - k);
      out += `<line x1="34" x2="310" y1="${14 + k * 126}" y2="${14 + k * 126}" stroke="#2A2720" stroke-dasharray="2 4"/><text x="0" y="${17 + k * 126}">${short(v)}</text>`;
    }
    out += `<text x="34" y="164">2 weeks ago</text><text x="310" y="164" text-anchor="end">now</text>`;
    all.forEach((o, i) => {
      const n = o.h.length, col = SERIES[i % SERIES.length];
      const start = n === 1 ? 1 - .12 : 0;
      let d = "";
      o.h.forEach((v, k) => {
        const t = n === 1 ? start : k / (n - 1);
        const x = X(t), y = Y(v);
        if (!k) d += `M${x} ${y}`;
        else { const px = X((k - 1) / (n - 1) + (1 / (n - 1)) * .55); d += `H${px.toFixed(1)}V${y.toFixed(1)}H${x.toFixed(1)}`; }
      });
      if (n === 1) d += `H${X(1)}`;
      out += `<path d="${d}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/><circle cx="${X(1)}" cy="${Y(o.h[n - 1])}" r="3.4" fill="${col}"/>`;
    });
    H.chart.innerHTML = out;
    H.legend.innerHTML = all.map((o, i) => `<li><i style="background:${SERIES[i % SERIES.length]}"></i>${esc(o.s)}</li>`).join("");
    const lowest = all.reduce((m, o) => { const v = Math.min(...o.h); return v < m.v ? { v, s: o.s } : m; }, { v: Infinity, s: "" });
    H.low.textContent = `Lowest in 2 weeks: ${inr(lowest.v)} at ${lowest.s}`;
    const ch = all.filter((o) => o.h.length > 1).map((o) => ({ s: o.s, d: o.h[o.h.length - 1] - o.h[o.h.length - 2] })).filter((x) => x.d);
    H.changes.innerHTML = (ch.length ? ch : [{ s: "No changes yet", d: 0 }]).slice(0, 3)
      .map((x) => `<li class="${x.d > 0 ? "up" : ""}">${esc(x.s)}<span>${x.d ? (x.d < 0 ? "↓ " : "↑ ") + inr(Math.abs(x.d)) : ""}</span></li>`).join("");
  }
  function choose(i, quiet) {
    cur = i; drops = 0;
    const p = HERO[i];
    offers = p.offers.map(([s, v, h]) => ({ s, p: v, h: v == null ? [] : (h ? [...h] : [v]) }));
    const swap = () => {
      H.shelf.innerHTML = art(p.kind, p.c) + '<span class="flag" id="flag"></span>';
      H.brand.textContent = p.brand; H.name.textContent = p.name; H.bname.textContent = p.short;
      renderOffers();
      H.foot.textContent = `Added by Claude Code · ${offers.filter((o) => o.p != null).length} stores · checked 2 h ago`;
      H.shelf.classList.remove("swap");
    };
    if (quiet || reduce) swap();
    else { H.shelf.classList.add("swap"); setTimeout(swap, 220); }
    H.swname.textContent = p.label;
    H.bubble.classList.add("swap");
    setTimeout(() => { H.bubble.textContent = p.ask; H.bubble.classList.remove("swap"); }, quiet ? 0 : 220);
    setStatus(`Cheapest at ${sorted()[0].s}`);
    $$("button", H.swatches).forEach((b, k) => { b.setAttribute("aria-checked", String(k === i)); b.tabIndex = k === i ? 0 : -1; });
  }
  H.swatches.innerHTML = HERO.map((p, i) => `<button role="radio" aria-checked="false" aria-label="${esc(p.short)}" style="--c:${p.c}" data-i="${i}"></button>`).join("");
  $$("button", H.swatches).forEach((b, i) => {
    b.addEventListener("click", () => choose(i));
    b.addEventListener("keydown", (e) => {
      const n = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
      if (!n) return;
      e.preventDefault();
      const j = (i + n + HERO.length) % HERO.length;
      choose(j); $$("button", H.swatches)[j].focus();
    });
  });
  choose(0, true);

  // a price somewhere drops, now and then: the card keeps up on its own
  let heroVisible = true;
  new IntersectionObserver(([e]) => { heroVisible = e.isIntersecting; }).observe(H.stage);
  if (!reduce) {
    setInterval(() => {
      if (!heroVisible || document.hidden || flipped) return;
      if (drops >= 3) { choose((cur + 1) % HERO.length); return; }
      const live = offers.filter((o) => o.p != null);
      const o = live[(Math.random() * live.length) | 0];
      const by = Math.max(50, Math.round(o.p * (.03 + Math.random() * .04) / 50) * 50);
      o.p = Math.max(99, o.p - by); o.h.push(o.p); drops++;
      renderOffers(o);
      const flag = $("#flag");
      if (flag) { flag.textContent = `↓ ${inr(by)} at ${o.s}`; flag.classList.add("show"); setTimeout(() => flag.classList.remove("show"), 2600); }
      setStatus(`Price dropped ${inr(by)} at ${o.s}`, true);
      setTimeout(() => { if (!flipped) setStatus(`Cheapest at ${sorted()[0].s}`); }, 2800);
    }, 5200);
  }

  // follows the pointer; drag (or tap, or Enter) to turn it round
  let flipped = false, turn = 0, drag = null;
  function setTurn(deg, dragging) {
    H.flip.classList.toggle("drag", !!dragging);
    H.flip.style.setProperty("--turn", deg + "deg");
  }
  function settle() {
    const k = Math.round(turn / 180);
    turn = k * 180;
    flipped = Math.abs(k) % 2 === 1;
    setTurn(turn);
    $(".pc.front").setAttribute("aria-hidden", String(flipped));
    $(".pc.back").setAttribute("aria-hidden", String(!flipped));
    setStatus(flipped ? "Price history · every store" : `Cheapest at ${sorted()[0].s}`);
  }
  H.card.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    drag = { x: e.clientX, base: turn, moved: false };
    H.card.setPointerCapture(e.pointerId);
  });
  H.card.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x;
    if (Math.abs(dx) > 6) drag.moved = true;
    if (drag.moved) { turn = drag.base + dx * .6; setTurn(turn, true); }
  });
  const end = () => {
    if (!drag) return;
    if (!drag.moved) turn += 180;
    drag = null; settle();
  };
  H.card.addEventListener("pointerup", end);
  H.card.addEventListener("pointercancel", end);
  H.card.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); turn += 180; settle(); } });
  if (!reduce && matchMedia("(hover: hover)").matches) {
    const hero = $(".hero");
    hero.addEventListener("pointermove", (e) => {
      if (drag) return;
      const r = H.card.getBoundingClientRect();
      const x = (e.clientX - (r.left + r.width / 2)) / innerWidth, y = (e.clientY - (r.top + r.height / 2)) / innerHeight;
      H.flip.style.setProperty("--ry", (x * 22).toFixed(2) + "deg");
      H.flip.style.setProperty("--rx", (-y * 14).toFixed(2) + "deg");
    });
    hero.addEventListener("pointerleave", () => { H.flip.style.removeProperty("--ry"); H.flip.style.removeProperty("--rx"); });
  }

  /* ---------- try it: three modes, sample asks you can tap ---------- */
  const body = $("#demo-body"), samples = $("#samples");
  let token = 0;
  const live = (t) => t === token;
  const P = {
    switch: { kind: "switch", c: "#3A6FD8", brand: "Lumen · Networking", name: "Lumen GS-108 8-Port Gigabit Switch", offers: [["ByteKart", 2149], ["Metro Bazaar", 2299]], note: "Switch: fanless 8-port, ByteKart is ₹150 under Metro Bazaar." },
    ups: { kind: "ups", c: "#7A2E2E", brand: "Kavach · Power", name: "Kavach 600VA Offline UPS", offers: [["Kirana Digital", 2749], ["Metro Bazaar", 2599]], note: "UPS: 600VA covers a laptop and the router for about 25 minutes." },
    hub: { kind: "hub", c: "#E9E6DF", brand: "Quillo · Accessories", name: "Quillo 7-Port Powered USB 3.0 Hub", offers: [["Kirana Digital", 1999], ["ByteKart", 1899], ["Gadget Haat", 2049]], note: "Hub: powered, a switch per port, three stores have it." },
    stand: { kind: "stand", c: "#B9BDC4", brand: "Airway · Cooling", name: "Airway Vented Aluminium Laptop Stand", offers: [["Volt & Co", 1449], ["Gadget Haat", 1299]], note: "Stand: open back, six heights. Gadget Haat is cheapest." },
    fan: { kind: "fan", c: "#3B3F48", brand: "Brisa · Cooling", name: "Brisa Twin 120 mm Cooling Pad", offers: [["Gadget Haat", 1599], ["ByteKart", 1699]], note: "Fan pad: 21 dB, only if the stand isn't enough." },
    ssd: { kind: "ssd", c: "#2F6B4F", brand: "Northcore · Storage", name: "Northcore NV2 1TB NVMe SSD", offers: [["Metro Bazaar", 5999], ["ByteKart", 6249]], note: "SSD: PCIe 4.0, 5-year warranty, fits the second slot." },
    dock: { kind: "dock", c: "#3A3C42", brand: "Globe · Accessories", name: "Globe 8-in-1 USB-C Dock, 100 W", offers: [["ByteKart", 4299], ["Volt & Co", 4499], ["Kirana Digital", 4199]], note: "Dock: one cable, 100 W pass-through, HDMI 4K60." },
    monitor: { kind: "monitor", c: "#3E6E9E", brand: "Vista · Displays", name: "Vista 27Q 27-inch QHD IPS Monitor", offers: [["Kirana Digital", 18999], ["ByteKart", 19499]], note: "Monitor: USB-C 65 W, so the dock is optional." },
    lamp: { kind: "monitor", c: "#2B2D33" },
  };
  const ASKS = [
    { label: "I'm turning my laptop into a home server. Find useful accessories, two stores each.", coll: "Home Server", sub: "Turning my old laptop into an always-on home server.", budget: 25000, base: [4, 11046], items: ["switch", "ups", "hub"], plan: "Plan: networking, power and storage, two stores or more each." },
    { label: "Cooling for a laptop that runs lid-closed all day.", coll: "Home Server", sub: "Turning my old laptop into an always-on home server.", budget: 25000, base: [7, 17843], items: ["stand", "fan", "ssd"], plan: "Plan: a vented stand first, a fan pad as the backup, and the SSD you asked about last week." },
    { label: "A USB-C dock for the desk that can drive a 27-inch monitor.", coll: "Desk Setup", sub: "One cable from the laptop to everything.", budget: 40000, base: [2, 7698], items: ["dock", "monitor"], plan: "Plan: docks with 100 W pass-through, and a monitor that charges over USB-C." },
  ];
  const LINKS = [
    { url: "bytekart.example/p/tessel-guard-650", store: "ByteKart", price: 3650, new: true },
    { url: "kiranadigital.example/tessel-650", store: "Kirana Digital", price: 3499 },
    { url: "gadgethaat.example/tessel650va", store: "Gadget Haat", price: 3799 },
  ];
  const CMPS = [
    { label: "Tessel Guard or Kavach: which UPS for the server?",
      a: { kind: "ups", c: "#2B2D33", name: "Tessel Guard 650VA Line-Interactive UPS", price: 3499, store: "Kirana Digital" },
      b: { kind: "ups", c: "#7A2E2E", name: "Kavach 600VA Offline UPS", price: 2599, store: "Metro Bazaar" },
      rows: [["Backup at 60 W", "≈ 18 min", "≈ 12 min", 0], ["USB shutdown", "Yes", "No", 0], ["Warranty", "2 years", "1 year", 0]],
      verdict: "Get the Tessel Guard. Its USB port tells the server to shut down before the battery runs out, and it lasts longer. The Kavach saves ₹900 but has no shutdown signal: fine for a router only." },
    { label: "1 TB or 2 TB for the photo library?",
      a: { kind: "ssd", c: "#2F6B4F", name: "Northcore NV2 1TB NVMe SSD", price: 5999, store: "Metro Bazaar" },
      b: { kind: "ssd", c: "#2B4F8A", name: "Northcore NV2 2TB NVMe SSD", price: 10999, store: "Metro Bazaar" },
      rows: [["Price per TB", "₹5,999", "₹5,500", 1], ["Endurance", "600 TBW", "1,200 TBW", 1], ["Warranty", "5 years", "5 years", -1]],
      verdict: "Get the 2 TB if the library is past 600 GB: it costs less per terabyte and lasts twice as long. Otherwise the 1 TB, and add the second drive later." },
  ];
  const MODES = {
    ask: { kicker: "Asks, with an agent", title: "Write it once. Come back to cards.", copy: "An agent on one of your machines takes the ask, searches the stores and adds a card per product, cheapest store first.", fine: "Played in your browser with made-up stores. The real runner starts Claude Code or Codex with web search and SmartShop's tools, nothing else.", list: ASKS.map((a) => a.label), run: runAsk },
    link: { kicker: "Paste a link", title: "Any store page. One card.", copy: "SmartShop reads the page's own product data. A second store's link for the same product adds a line, not a new card.", fine: "Store pages are read on your server. Private and local addresses are refused, even after redirects.", list: LINKS.map((l) => l.url), run: runLink },
    compare: { kicker: "Compare", title: "Side by side. Then a verdict.", copy: "Specs lined up by name, the cheapest marked, and a short verdict from a model on your own server.", fine: "Up to six products. The verdict uses Ollama on your server when you have it.", list: CMPS.map((c) => c.label), run: runCompare },
  };
  let mode = "ask";
  function setMode(m, autorun) {
    mode = m;
    const M = MODES[m];
    $$(".modes button").forEach((b) => { const on = b.dataset.mode === m; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; });
    $("#side-kicker").textContent = M.kicker; $("#side-title").textContent = M.title; $("#side-copy").textContent = M.copy; $("#side-fine").textContent = M.fine;
    samples.innerHTML = M.list.map((t, i) => `<button type="button" data-i="${i}">${esc(t)}</button>`).join("");
    $$("button", samples).forEach((b) => b.addEventListener("click", () => run(+b.dataset.i)));
    linkState = null;
    if (autorun) run(0);
  }
  function run(i) {
    $$("button", samples).forEach((b, k) => b.classList.toggle("on", k === i));
    const t = ++token;
    MODES[mode].run(i, t);
  }
  $$(".modes button").forEach((b, i, all) => {
    b.addEventListener("click", () => setMode(b.dataset.mode, true));
    b.addEventListener("keydown", (e) => {
      const n = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!n) return;
      const j = (i + n + all.length) % all.length;
      all[j].focus(); setMode(all[j].dataset.mode, true);
    });
  });

  function miniCard(p, upto) {
    const offs = p.offers.slice(0, upto);
    const best = offs.length ? offs.reduce((m, o) => (o[1] < m[1] ? o : m)) : null;
    const s = [...offs].sort((a, b) => a[1] - b[1]);
    const done = upto >= p.offers.length;
    return `<div class="sh">${art(p.kind, p.c)}</div><div class="bd"><div class="br">${esc(p.brand)}</div><div class="nm">${esc(p.name)}</div>` +
      `<div class="pr">${best && done ? `<b>${inr(best[1])}</b>at ${esc(best[0])}` : "<b>—</b>reading store pages…"}</div>` +
      `<div class="sv">${done && s[1] ? `${inr(s[1][1] - s[0][1])} less than ${esc(s[1][0])}` : ""}</div>` +
      `<ul>${offs.map((o) => `<li class="${done && o === best ? "best" : ""}">${av(o[0])}${esc(o[0])}<b>${inr(o[1])}</b></li>`).join("")}</ul></div>`;
  }
  function clock(n) { const m = 21 * 60 + 14 + n; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; }

  async function runAsk(i, t) {
    const A = ASKS[i];
    let [items, basket] = A.base, n = 0;
    body.innerHTML = `<div class="d-head"><div><h4>${esc(A.coll)}</h4><p>${esc(A.sub)}</p></div><div class="d-tot"><span><b id="dt-items">${items}</b>items</span><span><b id="dt-basket">${inr(basket)}</b>basket</span><span><b>${inr(A.budget)}</b>budget</span></div></div>` +
      `<div class="d-bar"><i id="dt-bar" style="width:${(basket / A.budget * 100).toFixed(1)}%"></i></div>` +
      `<div class="d-ask"><b>${esc(A.label)}</b><p class="d-meta"><span class="d-state wait" id="dt-state">Waiting</span>${esc(A.coll)} · for any agent · just now</p><ol class="d-notes" id="dt-notes"></ol></div>` +
      `<div class="d-grid" id="dt-grid">${A.items.map(() => '<div class="mc ghost">next card</div>').join("")}${A.items.length < 3 ? '<div class="mc ghost">…</div>' : ""}</div>`;
    const note = (s) => { const li = document.createElement("li"); li.innerHTML = `<time>${clock(n++)}</time>${esc(s)}`; $("#dt-notes").appendChild(li); while ($("#dt-notes").children.length > 3) $("#dt-notes").firstElementChild.remove(); };
    await wait(700); if (!live(t)) return;
    const st = $("#dt-state"); st.className = "d-state"; st.textContent = "Working";
    note("Picked up by Claude Code on my-pc."); await wait(800); if (!live(t)) return;
    note(A.plan);
    const cells = $$("#dt-grid .mc");
    for (let k = 0; k < A.items.length; k++) {
      const p = P[A.items[k]];
      await wait(900); if (!live(t)) return;
      const el = cells[k]; el.className = "mc fresh";
      for (let u = 0; u <= p.offers.length; u++) { el.innerHTML = miniCard(p, u); await wait(480); if (!live(t)) return; }
      const best = Math.min(...p.offers.map((o) => o[1]));
      const from = basket; items += 1; basket += best;
      $("#dt-items").textContent = items; countTo($("#dt-basket"), from, basket);
      $("#dt-bar").style.width = Math.min(100, basket / A.budget * 100).toFixed(1) + "%";
      note(p.note);
      await wait(500); el.classList.remove("fresh");
    }
    await wait(700); if (!live(t)) return;
    st.className = "d-state done"; st.textContent = "Done";
    note(`Added ${A.items.length} cards to ${A.coll}.`);
  }

  let linkState = null;
  async function typeInto(el, text, t) {
    for (let k = 1; k <= text.length; k++) {
      el.innerHTML = `${esc(text.slice(0, k))}<span class="caret"></span>`;
      await wait(26); if (!live(t)) return false;
    }
    return true;
  }
  async function runLink(i, t) {
    const L = LINKS[i];
    if (!linkState || i === 0) linkState = { offers: [] };
    const has = linkState.offers.length > 0;
    body.innerHTML = `<div class="d-link"><div class="d-input" id="dl-in"><span class="ph">Paste a store's link…</span></div><span class="d-btn">Add</span></div>` +
      `<p class="d-msg" id="dl-msg">&nbsp;</p><div class="d-big"><div class="mc" id="dl-card">${has ? "" : ""}</div><div id="dl-side"></div></div>`;
    const card = $("#dl-card"), side = $("#dl-side"), msg = $("#dl-msg");
    const prod = { kind: "ups", c: "#2B2D33", brand: "Tessel · Power", name: "Tessel Guard 650VA Line-Interactive UPS" };
    const draw = (fresh) => {
      const p = { ...prod, offers: linkState.offers };
      card.className = "mc" + (fresh ? " fresh" : "");
      card.innerHTML = linkState.offers.length ? miniCard(p, p.offers.length) : '<div class="sh"></div><div class="bd"><div class="nm" style="color:#5F5B53">No card yet</div></div>';
    };
    draw(false);
    await wait(300); if (!live(t)) return;
    if (!(await typeInto($("#dl-in"), "https://" + L.url, t))) return;
    msg.className = "d-msg"; msg.textContent = "Reading the store page…";
    await wait(900); if (!live(t)) return;
    side.innerHTML = `<div class="d-why"><b>Read from the page</b>Product data (JSON-LD): name, brand, ${inr(L.price)}, in stock, one picture.</div>`;
    await wait(700); if (!live(t)) return;
    const same = linkState.offers.length > 0;
    if (!linkState.offers.some((o) => o[0] === L.store)) linkState.offers.push([L.store, L.price]);
    draw(true);
    msg.className = "d-msg good";
    msg.textContent = same ? `Same product, so ${L.store} is a new line on the card, not a new card.` : "New card: Tessel Guard 650VA Line-Interactive UPS.";
    if (same) side.insertAdjacentHTML("beforeend", `<div class="d-why"><b>Matched by name and brand</b>${linkState.offers.length} stores on one card now, cheapest first.</div>`);
    $("#dl-in").innerHTML = '<span class="ph">Paste another store\'s link…</span>';
    await wait(900); if (!live(t)) return;
    card.classList.remove("fresh");
    const next = $$("button", samples)[i + 1];
    if (next) next.focus({ preventScroll: true });
  }

  async function runCompare(i, t) {
    const C = CMPS[i];
    const cheaper = C.a.price <= C.b.price ? 0 : 1;
    let html = `<div class="d-cmp"><div class="k top"></div>` +
      [C.a, C.b].map((x) => `<div class="pic top"><div class="sh">${art(x.kind, x.c)}</div><b>${esc(x.name)}</b></div>`).join("") +
      `<div class="k">Best price</div>` + [C.a, C.b].map((x, k) => `<div class="${k === cheaper ? "win-c hl" : ""}">${inr(x.price)}<br><small style="color:#8C877D">at ${esc(x.store)}</small></div>`).join("");
    for (const [k, a, b, w] of C.rows) html += `<div class="k">${esc(k)}</div><div class="${w === 0 ? "win-c" : ""}">${esc(a)}</div><div class="${w === 1 ? "win-c" : ""}">${esc(b)}</div>`;
    html += `</div><div class="d-verdict"><b>Verdict</b><p id="dc-v"></p><small id="dc-by">&nbsp;</small></div>`;
    body.innerHTML = html;
    await wait(700); if (!live(t)) return;
    const v = $("#dc-v");
    $("#dc-by").textContent = "Writing… qwen2.5 on your server";
    const words = C.verdict.split(" ");
    for (let k = 1; k <= words.length; k++) { v.textContent = words.slice(0, k).join(" "); await wait(55); if (!live(t)) return; }
    $("#dc-by").textContent = "qwen2.5 on your server · just now";
  }

  function countTo(el, from, to, ms = 500) {
    if (reduce) { el.textContent = inr(to); return; }
    const t0 = performance.now();
    const step = (now) => { const k = Math.min(1, (now - t0) / ms); el.textContent = inr(from + (to - from) * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  setMode("ask", false);
  body.innerHTML = '<p class="d-msg" style="padding:6px 2px">Tap an ask on the right, or wait a second.</p>';
  let started = false;
  new IntersectionObserver(([e]) => { if (e.isIntersecting && !started) { started = true; run(0); } }, { threshold: .35 }).observe(body);

  /* ---------- look around: round screen swatches ---------- */
  const SCREENS = [
    ["Home.", "Asks, collections and what dropped today."],
    ["Collection.", "Where the basket adds up against the budget."],
    ["Product.", "Every store, the price history and why the agent picked it."],
    ["Compare.", "Two to six side by side, with a verdict."],
    ["Asks.", "What the agents are working on, and what's waiting."],
  ];
  const dots = $$("#dots button"), looks = $$(".look-shots img");
  function look(i, focus) {
    dots.forEach((d, k) => { d.setAttribute("aria-selected", String(k === i)); d.tabIndex = k === i ? 0 : -1; });
    looks.forEach((im, k) => im.classList.toggle("on", k === i));
    $("#dot-name").textContent = SCREENS[i][0]; $("#dot-copy").textContent = SCREENS[i][1];
    if (focus) dots[i].focus();
  }
  dots.forEach((d, i) => {
    d.addEventListener("click", () => look(i));
    d.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") look((i + 1) % dots.length, true);
      if (e.key === "ArrowLeft") look((i - 1 + dots.length) % dots.length, true);
    });
  });
  look(0);
  const lc = $("#look-card"), lf = $(".look-frame");
  if (!reduce && matchMedia("(hover: hover)").matches) {
    lc.addEventListener("pointermove", (e) => {
      const r = lc.getBoundingClientRect();
      lf.style.setProperty("--ly", (((e.clientX - r.left) / r.width - .5) * 8).toFixed(2) + "deg");
      lf.style.setProperty("--lx", ((.5 - (e.clientY - r.top) / r.height) * 6).toFixed(2) + "deg");
    });
    lc.addEventListener("pointerleave", () => { lf.style.removeProperty("--ly"); lf.style.removeProperty("--lx"); });
  }

  /* ---------- store-page gallery ---------- */
  const gm = $("#g-main");
  $$("#g-thumbs button").forEach((b, i, all) => b.addEventListener("click", () => {
    all.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    gm.classList.add("fade");
    setTimeout(() => { gm.src = b.dataset.src; gm.alt = b.dataset.alt; gm.classList.remove("fade"); }, reduce ? 0 : 180);
  }));

  /* ---------- copy buttons (Clipboard API, textarea fallback for plain HTTP) ---------- */
  for (const b of $$(".copy")) {
    b.addEventListener("click", async () => {
      const text = b.previousElementSibling.textContent;
      try { await navigator.clipboard.writeText(text); }
      catch {
        const ta = document.createElement("textarea");
        ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
      }
      b.textContent = "Copied"; b.classList.add("ok");
      setTimeout(() => { b.textContent = "Copy"; b.classList.remove("ok"); }, 1400);
    });
  }

  /* ---------- reveal on scroll ---------- */
  if (!reduce) {
    const els = $$(".head, .feat, .steps3 li, .facts > div, .look-copy, .look-card, .fan, .buy > *, .steps li, .faq details, .final h2, .demo");
    const ro = new IntersectionObserver((es) => {
      for (const e of es) if (e.isIntersecting) { e.target.classList.add("seen"); ro.unobserve(e.target); }
    }, { threshold: .1 });
    els.forEach((el, i) => { el.classList.add("rv"); el.style.transitionDelay = (i % 3) * 70 + "ms"; ro.observe(el); });
  }
})();
