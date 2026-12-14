(() => {
  "use strict";
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");

  /* ---------- hero canvas: a wall of price tags that lean toward the pointer ---------- */
  const cv = $("#tags");
  if (cv) {
    const ctx = cv.getContext("2d");
    let W = 0, H = 0, dpr = 1, tags = [], raf = 0, visible = true;
    const mouse = { x: -9999, y: -9999 };
    const PRICES = [399, 449, 899, 999, 1299, 1499, 1899, 2049, 2599, 3499, 4199, 5999, 749, 1149, 2299];

    function build() {
      dpr = Math.min(devicePixelRatio || 1, 2);
      W = cv.clientWidth; H = cv.clientHeight;
      cv.width = W * dpr; cv.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      tags = [];
      const gx = 92, gy = 70;
      for (let y = 30; y < H + gy; y += gy) {
        for (let x = 20 + ((y / gy) % 2) * gx / 2; x < W + gx; x += gx) {
          tags.push({
            x: x + (Math.random() - .5) * 26, y: y + (Math.random() - .5) * 18,
            a: (Math.random() - .5) * .5, s: 0, p: PRICES[(Math.random() * PRICES.length) | 0],
            drop: 0, swing: Math.random() * 6.28,
          });
        }
      }
    }

    function tag(t, now) {
      const dx = mouse.x - t.x, dy = mouse.y - t.y;
      const d = Math.hypot(dx, dy);
      const near = Math.max(0, 1 - d / 190);
      t.s += (near - t.s) * .12;
      const lean = near ? Math.atan2(dy, dx) * .18 : 0;
      const ang = t.a + lean + Math.sin(now / 1400 + t.swing) * .04;
      const k = 1 + t.s * .35;
      ctx.save();
      ctx.translate(t.x, t.y);
      ctx.rotate(ang);
      ctx.scale(k, k);
      // tag body: notched end with a hole, like a shop tag
      ctx.beginPath();
      ctx.moveTo(-26, -10); ctx.lineTo(16, -10); ctx.lineTo(26, 0); ctx.lineTo(16, 10); ctx.lineTo(-26, 10); ctx.closePath();
      const dropping = t.drop > 0;
      if (t.s > .02 || dropping) {
        ctx.fillStyle = dropping ? `rgba(69,217,142,${.16 + .5 * t.drop})` : `rgba(255,176,46,${.08 + t.s * .8})`;
        ctx.fill();
      }
      ctx.strokeStyle = dropping ? `rgba(69,217,142,${.4 + .5 * t.drop})` : `rgba(255,176,46,${.12 + t.s * .7})`;
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.beginPath(); ctx.arc(15, 0, 2.2, 0, 6.29);
      ctx.strokeStyle = `rgba(255,176,46,${.18 + t.s * .6})`; ctx.stroke();
      ctx.fillStyle = t.s > .45 ? `rgba(30,20,3,${t.s})` : dropping ? `rgba(220,255,235,${.5 + .5 * t.drop})` : `rgba(242,239,233,${.14 + t.s * .5})`;
      ctx.font = "600 9px ui-monospace, Menlo, monospace";
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("₹" + t.p.toLocaleString("en-IN"), -5, .5);
      ctx.restore();
      if (dropping) t.drop = Math.max(0, t.drop - .012);
    }

    let lastDrop = 0;
    function frame(now) {
      raf = 0;
      if (!visible) return;
      ctx.clearRect(0, 0, W, H);
      if (now - lastDrop > 650 && tags.length) {           // somewhere, a price drops
        lastDrop = now;
        const t = tags[(Math.random() * tags.length) | 0];
        t.p = Math.max(99, Math.round(t.p * (.82 + Math.random() * .1) / 10) * 10 - 1);
        t.drop = 1;
      }
      for (const t of tags) tag(t, now);
      if (!reduce) raf = requestAnimationFrame(frame);
    }
    const start = () => { if (!raf && visible) raf = requestAnimationFrame(frame); };

    build();
    if (reduce) { frame(0); } else { start(); }
    addEventListener("resize", () => { build(); if (reduce) frame(0); });
    const hero = cv.parentElement;
    hero.addEventListener("pointermove", (e) => { const r = cv.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; });
    hero.addEventListener("pointerleave", () => { mouse.x = mouse.y = -9999; });
    new IntersectionObserver(([e]) => { visible = e.isIntersecting && !document.hidden; if (!reduce) start(); }).observe(hero);
    document.addEventListener("visibilitychange", () => { visible = !document.hidden; if (!reduce) start(); });
  }

  /* ---------- headline: the word rolls like a price display ---------- */
  const roll = $("#roll");
  if (roll && !reduce) {
    const words = ["store", "price", "link", "seller"];
    let i = 0;
    setInterval(() => {
      if (document.hidden) return;
      const cur = $(".roll-word", roll);
      i = (i + 1) % words.length;
      const nxt = document.createElement("span");
      nxt.className = "roll-word in";
      nxt.textContent = words[i];
      cur.classList.add("out");
      setTimeout(() => {
        cur.remove(); roll.appendChild(nxt);
        requestAnimationFrame(() => requestAnimationFrame(() => nxt.classList.remove("in")));
      }, 300);
    }, 2400);
  }

  /* ---------- the live mock: an agent builds cards, store by store ---------- */
  const SVG = {
    hub: '<svg viewBox="0 0 120 70"><ellipse cx="60" cy="60" rx="44" ry="5" fill="#00000012"/><rect x="18" y="26" width="84" height="22" rx="7" fill="#E7E2D8" stroke="#C9C2B4"/><g fill="#2A2824">' +
      [0, 1, 2, 3, 4, 5, 6].map((k) => `<rect x="${25 + k * 10.5}" y="33" width="7" height="5" rx="1"/>`).join("") +
      '</g><g fill="#45D98E">' + [0, 1, 2, 3, 4, 5, 6].map((k) => `<circle cx="${28.5 + k * 10.5}" cy="43" r="1"/>`).join("") +
      '</g><path d="M102 37c10 0 12-10 8-22" stroke="#2A2824" stroke-width="2.4" fill="none"/></svg>',
    ups: '<svg viewBox="0 0 120 70"><ellipse cx="60" cy="64" rx="26" ry="4" fill="#00000012"/><rect x="40" y="6" width="40" height="56" rx="6" fill="#7A2420"/><rect x="47" y="13" width="26" height="12" rx="2" fill="#1B1210"/><text x="60" y="21.5" font-size="6" fill="#45D98E" text-anchor="middle" font-family="monospace">230V 65%</text><circle cx="60" cy="38" r="5" fill="#F2F0EB"/><circle cx="60" cy="38" r="2" fill="#7A2420"/><g stroke="#5C1A17">' +
      [0, 1, 2, 3, 4].map((k) => `<path d="M46 ${48 + k * 2.6}h28"/>`).join("") + "</g></svg>",
    stand: '<svg viewBox="0 0 120 70"><ellipse cx="60" cy="62" rx="40" ry="5" fill="#00000012"/><path d="M22 18h76l-8 8v30H30V26z" fill="#AFAFAF"/><path d="M22 18h76l-8 8H30z" fill="#C8C8C8"/><g fill="#F2F0EB">' +
      [0, 1, 2, 3, 4, 5, 6].map((k) => `<rect x="${38 + k * 6.6}" y="30" width="3.6" height="22" rx="1.8"/>`).join("") + "</g></svg>",
  };
  const COLORS = { "Kirana Digital": "#7A3B57", "Metro Bazaar": "#6B3A4E", "ByteKart": "#2F5D8A", "Gadget Haat": "#3B5A6E", "Volt & Co": "#3F6B3A" };
  const PRODUCTS = [
    { brand: "QUILLO · ACCESSORIES", name: "Quillo 7-Port Powered USB 3.0 Hub", svg: "hub",
      offers: [["Kirana Digital", 1999], ["ByteKart", 1899], ["Gadget Haat", 2049]],
      note: "Hubs: two powered 7-port models in stock; Quillo has the better adapter." },
    { brand: "KAVACH · POWER", name: "Kavach 600VA Offline UPS", svg: "ups",
      offers: [["Kirana Digital", 2749], ["Metro Bazaar", 2599]],
      note: "UPS: 600VA is enough for a laptop plus the router for about 25 minutes." },
    { brand: "AIRWAY · COOLING", name: "Airway Vented Aluminium Laptop Stand", svg: "stand",
      offers: [["Volt & Co", 1449], ["Gadget Haat", 1299], ["ByteKart", 1349]],
      note: "Cooling: a vented stand beats a fan pad for 24/7, no noise." },
  ];

  const m = {
    items: $("#m-items"), basket: $("#m-basket"), budget: $("#m-budget"), state: $("#m-state"), notes: $("#m-notes"),
    card: $("#m-card"), shelf: $("#m-shelf"), brand: $("#m-brand"), name: $("#m-name"), price: $("#m-price"),
    at: $("#m-at"), saving: $("#m-saving"), offers: $("#m-offers"), agent: $("#m-agent"), call: $("#m-call"),
  };
  const BUDGET = 25000, START = { items: 4, basket: 11046 };
  let clock = 16 * 60 + 26;

  function note(text) {
    const li = document.createElement("li");
    const t = document.createElement("time");
    t.textContent = `${String(Math.floor(clock / 60)).padStart(2, "0")}:${String(clock % 60).padStart(2, "0")}`;
    clock += 1;
    li.append(t, text);
    m.notes.appendChild(li);
    while (m.notes.children.length > 4) m.notes.firstElementChild.remove();
  }
  function toast(text) { m.call.textContent = text; m.agent.classList.add("show"); }
  function countTo(el, from, to, ms = 500) {
    if (reduce) { el.textContent = inr(to); return; }
    const t0 = performance.now();
    const step = (now) => { const k = Math.min(1, (now - t0) / ms); el.textContent = inr(from + (to - from) * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  function setTotals(items, basket, animateFrom) {
    m.items.textContent = items;
    if (animateFrom != null) countTo(m.basket, animateFrom, basket); else m.basket.textContent = inr(basket);
    m.budget.style.width = Math.min(100, basket / BUDGET * 100).toFixed(1) + "%";
  }
  function offerRow(store, price) {
    const li = document.createElement("li");
    const av = document.createElement("span");
    av.className = "av"; av.style.background = COLORS[store] || "#555"; av.textContent = store[0];
    const b = document.createElement("b"); b.textContent = inr(price);
    li.append(av, store, b);
    return li;
  }
  function showFinal(p) {
    m.shelf.innerHTML = SVG[p.svg]; m.brand.textContent = p.brand; m.name.textContent = p.name;
    m.offers.replaceChildren(...p.offers.map(([s, v]) => offerRow(s, v)));
    const sorted = [...p.offers].sort((a, b) => a[1] - b[1]);
    const i = p.offers.findIndex((o) => o === sorted[0]);
    m.offers.children[i].classList.add("best");
    m.price.textContent = inr(sorted[0][1]); m.at.textContent = "at " + sorted[0][0];
    m.saving.textContent = `${inr(sorted[1][1] - sorted[0][1])} less than ${sorted[1][0]}`;
  }

  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let running = false, mockVisible = true;
  async function whenVisible() { while (!mockVisible || document.hidden) await wait(400); }

  async function loop() {
    if (running) return; running = true;
    for (;;) {
      clock = 16 * 60 + 26;
      m.notes.replaceChildren();
      m.state.className = "state"; m.state.lastChild.textContent = "Working";
      setTotals(START.items, START.basket);
      note("Picked up by Claude Code on my-pc.");
      await wait(900);
      note("Plan: hub, UPS and cooling, two or more stores each.");
      let items = START.items, basket = START.basket;
      for (const p of PRODUCTS) {
        await whenVisible();
        await wait(1100);
        toast(`smartshop.add_product(ask_id=7, name="${p.name}", offers=${p.offers.length})`);
        m.card.classList.add("fresh");
        m.shelf.innerHTML = SVG[p.svg];
        m.brand.textContent = p.brand; m.name.textContent = p.name;
        m.price.textContent = "—"; m.at.textContent = "reading store pages…"; m.saving.innerHTML = "&nbsp;";
        m.offers.replaceChildren();
        for (const [s, v] of p.offers) {
          await wait(620);
          m.offers.appendChild(offerRow(s, v));
        }
        await wait(500);
        const sorted = [...p.offers].sort((a, b) => a[1] - b[1]);
        [...m.offers.children][p.offers.findIndex((o) => o === sorted[0])].classList.add("best");
        countTo(m.price, sorted[sorted.length - 1][1], sorted[0][1], 450);
        m.at.textContent = "at " + sorted[0][0];
        m.saving.textContent = `${inr(sorted[1][1] - sorted[0][1])} less than ${sorted[1][0]}`;
        const before = basket;
        items += 1; basket += sorted[0][1];
        setTotals(items, basket, before);
        m.agent.classList.remove("show");
        note(p.note);
        await wait(1500);
        m.card.classList.remove("fresh");
      }
      await wait(600);
      toast("smartshop.finish_ask(ask_id=7, summary=…)");
      await wait(900);
      m.agent.classList.remove("show");
      m.state.className = "state done"; m.state.lastChild.textContent = "Done";
      note("Added 3 cards. Best value: the Kavach UPS at Metro Bazaar.");
      await wait(4200);
    }
  }

  if (m.card) {
    if (reduce) {
      setTotals(START.items + 3, START.basket + 1899 + 2599 + 1299);
      note("Picked up by Claude Code on my-pc.");
      note("Hubs: two powered 7-port models in stock; Quillo has the better adapter.");
      m.state.className = "state done"; m.state.lastChild.textContent = "Done";
      showFinal(PRODUCTS[0]);
    } else {
      new IntersectionObserver(([e]) => { mockVisible = e.isIntersecting; if (mockVisible) loop(); }).observe(m.card);
    }
    const mock = $("#mock");
    if (!reduce && matchMedia("(hover: hover) and (min-width: 961px)").matches) {
      mock.addEventListener("pointermove", (e) => {
        const r = mock.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
        mock.style.setProperty("--ry", (x * 8).toFixed(2) + "deg");
        mock.style.setProperty("--rx", (-y * 6).toFixed(2) + "deg");
      });
      mock.addEventListener("pointerleave", () => { mock.style.removeProperty("--ry"); mock.style.removeProperty("--rx"); });
    }
  }

  /* ---------- count-up stats ---------- */
  const counters = $$("[data-count]");
  const io = new IntersectionObserver((es) => {
    for (const e of es) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      const el = e.target, to = +el.dataset.count, suf = el.dataset.suffix || "";
      if (reduce || to === 0) { el.textContent = to + suf; continue; }
      const t0 = performance.now();
      const step = (now) => { const k = Math.min(1, (now - t0) / 600); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))) + suf; if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    }
  }, { threshold: .6 });
  counters.forEach((c) => io.observe(c));

  /* ---------- feature cards: tilt + spotlight ---------- */
  if (!reduce && matchMedia("(hover: hover)").matches) {
    for (const c of $$(".card")) {
      c.addEventListener("pointermove", (e) => {
        const r = c.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
        c.style.setProperty("--mx", x * 100 + "%"); c.style.setProperty("--my", y * 100 + "%");
        c.style.setProperty("--cy", ((x - .5) * 6).toFixed(2) + "deg"); c.style.setProperty("--cx", ((.5 - y) * 6).toFixed(2) + "deg");
      });
      c.addEventListener("pointerleave", () => { c.style.setProperty("--cx", "0deg"); c.style.setProperty("--cy", "0deg"); });
    }
  }

  /* ---------- screenshot tabs ---------- */
  const tabs = $$('.tabs [role="tab"]');
  const shots = $$(".shot-frame img");
  function pick(i, focus) {
    tabs.forEach((t, k) => { t.setAttribute("aria-selected", String(k === i)); t.tabIndex = k === i ? 0 : -1; });
    shots.forEach((s, k) => s.classList.toggle("on", k === i));
    if (focus) tabs[i].focus();
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => pick(i));
    t.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") pick((i + 1) % tabs.length, true);
      if (e.key === "ArrowLeft") pick((i - 1 + tabs.length) % tabs.length, true);
    });
  });
  if (tabs.length) pick(0);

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
    const els = $$(".section > *, .stat, .facts > div, .steps li");
    const ro = new IntersectionObserver((es) => {
      for (const e of es) if (e.isIntersecting) { e.target.classList.add("seen"); ro.unobserve(e.target); }
    }, { threshold: .12 });
    els.forEach((el, i) => { el.classList.add("reveal"); el.style.transitionDelay = (i % 3) * 60 + "ms"; ro.observe(el); });
  }
})();
