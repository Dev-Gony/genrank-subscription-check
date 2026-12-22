/* 구독 판결서 — 브라우저 동작.
   서버가 첫 HTML을 다 그려 두고(SSR), 여기서는 도장·구독표 편집·계산·판결서 번호·SVG 카드·캘린더 링크만 맡는다.
   개인 구독표는 localStorage와 주소의 ?p= 에만 있고 서버로 보내지 않는다. */
(function () {
  "use strict";

  var dataEl = document.getElementById("app-data");
  if (!dataEl) return;
  var DATA = JSON.parse(dataEl.textContent);
  var STORAGE_KEY = "nae-gudok-plan-v1";
  var reality = { pendingReload: false };

  // ---------------------------------------------------------------- 날짜 도우미 (서버와 같은 규칙)
  var WD = ["일", "월", "화", "수", "목", "금", "토"];
  function parseISO(s) {
    var p = String(s).split("-").map(Number);
    return new Date(p[0], p[1] - 1, p[2]);
  }
  var TODAY = parseISO(DATA.today || new Date().toISOString().slice(0, 10));
  function lastDay(y, m) { return new Date(y, m + 1, 0).getDate(); }
  function addDays(d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n); }
  function diffDays(a, b) {
    return Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 86400000);
  }
  function nextBilling(today, day) {
    var d = Math.max(1, Math.min(31, Number(day) || 1));
    var thisDay = Math.min(d, lastDay(today.getFullYear(), today.getMonth()));
    if (thisDay >= today.getDate()) return new Date(today.getFullYear(), today.getMonth(), thisDay);
    var ny = today.getMonth() === 11 ? today.getFullYear() + 1 : today.getFullYear();
    var nm = (today.getMonth() + 1) % 12;
    return new Date(ny, nm, Math.min(d, lastDay(ny, nm)));
  }
  function dateLabel(d) { return (d.getMonth() + 1) + "월 " + d.getDate() + "일 (" + WD[d.getDay()] + ")"; }
  function dateFull(d) { return d.getFullYear() + "년 " + (d.getMonth() + 1) + "월 " + d.getDate() + "일 " + WD[d.getDay()] + "요일"; }

  // ---------------------------------------------------------------- 서식
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function won(n) {
    var v = Number(n) || 0;
    return Math.round(v).toLocaleString("ko-KR") + "원";
  }
  function pct(x) { return Math.round((Number(x) || 0) * 100) + "%"; }
  function pct1(x) { return (Math.round((Number(x) || 0) * 1000) / 10).toFixed(1) + "%"; }
  function deltaTxt(d) {
    if (d === null || d === undefined) return "";
    if (d > 0) return " · ▲" + d;
    if (d < 0) return " · ▼" + Math.abs(d);
    return " · 순위 그대로";
  }

  // ---------------------------------------------------------------- 구독표 부호화
  function b64urlEncode(str) {
    var bytes = new TextEncoder().encode(str), bin = "";
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function encodePlan(p) {
    return b64urlEncode(JSON.stringify({ s: p.s || [], c: p.c || [], n: p.n || {}, q: p.q || {} }));
  }

  function normalizePlan(p) {
    var out = { s: [], c: [], n: {}, q: {} };
    (p && p.s || []).forEach(function (x) {
      if (!x || !x.k) return;
      if (out.s.some(function (y) { return y.k === x.k; })) return;
      var item = { k: String(x.k), p: Math.max(0, Math.min(2000000, Number(x.p) || 0)), d: Math.max(1, Math.min(31, Number(x.d) || 1)), v: (x.v === "keep" || x.v === "cancel" || x.v === "swap") ? x.v : "" };
      if (item.v === "swap" && x.t) item.t = String(x.t);
      out.s.push(item);
    });
    (p && p.c || []).forEach(function (x, i) {
      if (!x || !x.n) return;
      out.c.push({ id: String(x.id || ("x" + (i + 1))), n: String(x.n).slice(0, 40), p: Math.max(0, Math.min(2000000, Number(x.p) || 0)), d: Math.max(1, Math.min(31, Number(x.d) || 1)), v: (x.v === "keep" || x.v === "cancel" || x.v === "swap") ? x.v : "" });
    });
    if (p && p.n && typeof p.n === "object") {
      Object.keys(p.n).forEach(function (k) { if (p.n[k]) out.n[k] = String(p.n[k]).slice(0, 200); });
    }
    if (p && p.q && typeof p.q === "object") {
      Object.keys(p.q).forEach(function (k) { if (p.q[k]) out.q[k] = true; });
    }
    return out;
  }

  function readStored() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      return normalizePlan(JSON.parse(raw));
    } catch (e) { return null; }
  }
  function writeStored(p) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(p)); } catch (e) { /* 사파리 프라이빗 등 */ }
  }
  function urlHasP() { return new URLSearchParams(location.search).has("p"); }
  function setUrlPlan(p) {
    var url = new URL(location.href);
    url.searchParams.set("p", encodePlan(p));
    history.replaceState(null, "", url.pathname + "?" + url.searchParams.toString() + url.hash);
  }
  function reloadWithPlan(p, hash) {
    var enc = encodePlan(p);
    var path = location.pathname + "?p=" + encodeURIComponent(enc);
    var current = new URL(location.href);
    if (current.pathname === location.pathname && current.searchParams.get("p") === enc) {
      location.reload();
      return;
    }
    location.href = path + (hash || "");
  }

  // ---------------------------------------------------------------- 상태
  var state = normalizePlan(DATA.plan);
  var HAS_URL_P = urlHasP();
  if (HAS_URL_P) {
    writeStored(state);  // 서버가 정규화한 값을 저장본으로 삼는다
  } else {
    var stored = readStored();
    if (stored) {
      // 저장해 둔 내 구독표가 있으면 서버 렌더 주소로 옮겨 바로 내 값으로 다시 그린다
      var target = location.pathname + "?p=" + encodeURIComponent(encodePlan(stored)) + location.hash;
      location.replace(target);
      return;
    }
    if (!document.getElementById("due-list")) {
      // 구독 상세 페이지에서 처음 '내 구독표에 추가'를 누를 때는 빈 구독표에서 시작한다
      state = normalizePlan({});
    }
  }

  function commit(opts) {
    writeStored(state);
    if (opts && opts.reload) { reloadWithPlan(state, opts.hash || ""); return true; }
    setUrlPlan(state);
    return false;
  }

  // ---------------------------------------------------------------- 화면 계산 (서버 build_plan_view와 같은 규칙)
  function deriveItem(id, name, price, day, decision, targetKey, P, key, customId) {
    var charge = nextBilling(TODAY, day);
    var dday = diffDays(TODAY, charge);
    var night = addDays(charge, -1);
    var nightDday = diffDays(TODAY, night);
    var nightLabel = nightDday === 0 ? "오늘 밤 10시" : nightDday === 1 ? "내일 밤 10시" : (nightDday < 0 ? "지난밤" : dateLabel(night) + " 밤 10시");
    var ddayLabel = dday === 0 ? "오늘" : dday === 1 ? "내일" : "D-" + dday;
    var urgency = dday === 0 ? "now" : dday === 1 ? "d1" : dday <= 3 ? "soon" : "later";
    var altPresets = (P && P.alt_presets) || [];
    var saved = 0, targetInfo = null;
    if (decision === "cancel") saved = price;
    else if (decision === "swap") {
      var tk = null;
      if (targetKey) { altPresets.forEach(function (a) { if (a.key === targetKey) tk = a; }); }
      if (!tk && altPresets.length) tk = altPresets[0];
      if (tk) { targetInfo = tk; saved = Math.max(0, price - tk.price); }
    }
    return {
      id: id, key: key, customId: customId, name: name, price: price, day: day,
      decision: decision, decisionLabel: decision === "keep" ? "유지" : decision === "cancel" ? "해지" : decision === "swap" ? "갈아타기" : "미정",
      target: targetInfo, saved: saved,
      charge: charge, chargeLabel: dateLabel(charge), nightLabel: nightLabel, nightDday: nightDday, dday: dday, ddayLabel: ddayLabel, urgency: urgency,
      hasInsight: !!P, url: P ? P.url : null,
      genrankUrl: P ? P.genrank_url : null, categoryUrl: P ? P.category_url : null,
      categoryName: P ? P.category_name : null, rank: P ? P.rank : null, delta: P ? P.delta : null,
      rate: P ? P.rate : null, mentionedBy: P ? P.mentioned_by : null, ofModels: P ? P.of_models : null,
      models: P ? P.models : null, altPresets: altPresets
    };
  }

  function buildView() {
    var items = [];
    state.s.forEach(function (s) {
      var P = DATA.presets[s.k];
      if (!P) return;
      items.push(deriveItem(s.k, P.name, s.p, s.d, s.v || "", s.t || null, P, s.k, null));
    });
    state.c.forEach(function (c) {
      items.push(deriveItem("custom:" + c.id, c.n, c.p, c.d, c.v || "", null, null, null, c.id));
    });
    items.sort(function (a, b) { return a.dday - b.dday || b.price - a.price || a.name.localeCompare(b.name, "ko"); });
    var monthlyTotal = 0, saved = 0, swapSaving = 0, kept = 0, pending = 0;
    var counts = { keep: 0, cancel: 0, swap: 0, "": 0 };
    items.forEach(function (x) {
      monthlyTotal += x.price;
      counts[x.decision] = (counts[x.decision] || 0) + 1;
      if (x.decision === "cancel") saved += x.price;
      else if (x.decision === "swap") swapSaving += x.saved;
      else if (x.decision === "keep") kept += x.price;
      else pending += x.price;
    });
    return {
      items: items, monthlyTotal: monthlyTotal, savedTotal: saved + swapSaving, savedYearly: (saved + swapSaving) * 12,
      kept: kept, pending: pending, counts: counts
    };
  }

  function findPresetSub(key) { for (var i = 0; i < state.s.length; i++) if (state.s[i].k === key) return state.s[i]; return null; }
  function findCustom(id) { for (var i = 0; i < state.c.length; i++) if (state.c[i].id === id) return state.c[i]; return null; }

  // ---------------------------------------------------------------- 홈: 다시 그리기
  var isHome = !!document.getElementById("due-list");

  function renderCallout(v) {
    var el = document.getElementById("tonight-callout");
    if (!el) return;
    var tomorrow = v.items.filter(function (x) { return x.dday === 1; });
    var todays = v.items.filter(function (x) { return x.dday === 0; });
    var html = "";
    if (tomorrow.length) {
      var t = tomorrow[0];
      html = '<p class="callout-big"><span class="stamp stamp-urgent">' + esc(t.ddayLabel) + '</span> ' + esc(t.chargeLabel) + ' 아침 <strong>' + won(t.price) + '</strong>이 빠져나갑니다 — ' + esc(t.name) + '</p>' +
        '<p class="callout-sub">오늘 밤 10시가 해지·유지의 마지막 결정 시간입니다. 아래에서 유지·해지·갈아타기를 고르면 이번 달 아끼는 돈이 바로 계산됩니다.</p>';
    } else if (todays.length) {
      var t2 = todays[0];
      html = '<p class="callout-big"><span class="stamp stamp-urgent">오늘</span> ' + esc(t2.name) + ' <strong>' + won(t2.price) + '</strong>이 오늘 결제일입니다.</p>' +
        '<p class="callout-sub">이미 빠져나갔다면 다음 달 결제일(' + esc(t2.chargeLabel) + ') 밤을 미리 잡아 두세요. 아직이라면 지금이 마지막입니다.</p>';
    } else if (v.items.length) {
      var t3 = v.items[0];
      html = '<p class="callout-big"><span class="stamp">' + esc(t3.ddayLabel) + '</span> 다음 결제는 ' + esc(t3.chargeLabel) + ' ' + esc(t3.name) + ' <strong>' + won(t3.price) + '</strong>입니다.</p>' +
        '<p class="callout-sub">결제 전날 밤은 ' + esc(t3.nightLabel) + '입니다. 그 밤에 다시 열어 유지·해지·갈아타기를 정하면 됩니다.</p>';
    } else {
      html = '<p class="callout-big">구독표가 비어 있습니다. 아래에서 쓰는 구독을 골라 주세요.</p>';
    }
    el.innerHTML = html;
  }

  // ---------------------------------------------------------------- GenRank 근거 → 도장 초안 · 판결 참고 수치
  function planKeys() {
    var keys = {};
    state.s.forEach(function (s) { keys[s.k] = true; });
    return keys;
  }
  function suggestFor(it, keys) {
    if (!it.hasInsight || it.rate === null || it.rate === undefined) return null;
    var rate = Number(it.rate) || 0, price = Number(it.price) || 0;
    var per = price > 0 ? rate * 100 * 1000 / price : 0;
    var LABEL = { keep: "유지", cancel: "해지", swap: "갈아타기" };
    var v = "keep", t = null, why = "";
    if (it.key === "youtube-music" && keys["youtube-premium"]) { v = "cancel"; why = "유튜브 프리미엄에 들어 있는 번들 — 겹침"; }
    else if (it.key === "coupang-play" && keys["coupang-wow"]) { v = "cancel"; why = "쿠팡 와우에 들어 있는 번들 — 겹침"; }
    else if (per < 0.5) { v = "cancel"; why = "1,000원당 호명 " + per.toFixed(2) + "%p — 가장 비싼데 AI가 거의 부르지 않음"; }
    else if (rate < 0.30) {
      var best = null;
      (it.altPresets || []).forEach(function (a) {
        var ak = a.key;
        if (ak === it.key || keys[ak] || !DATA.presets[ak]) return;
        var ar = Number(DATA.presets[ak].rate) || 0, ap = Number(a.price) || 0;
        if (ar >= rate + 0.15 && ap < price) {
          if (!best || ar > best.ar) best = { ak: ak, ar: ar, name: a.name, price: ap };
        }
      });
      if (best) { v = "swap"; t = best.ak; why = "AI 호명 " + pct1(rate) + " → 대안 " + best.name + " " + pct1(best.ar) + " (월 " + won(price - best.price) + " 절감)"; }
      else if (rate < 0.20) { v = "cancel"; why = "AI 6곳 중 " + it.mentionedBy + "곳만 부름 (언급률 " + pct1(rate) + ")"; }
      else { why = "AI 6곳 중 " + it.mentionedBy + "곳이 부름 (언급률 " + pct1(rate) + ") — 유지"; }
    } else { why = "AI 6곳 중 " + it.mentionedBy + "곳이 부름 (언급률 " + pct1(rate) + ") — 유지"; }
    return { v: v, t: t, why: why, label: LABEL[v] };
  }
  function evidenceStatic() {
    return DATA.evidence_static || { flip_wins: 7, flip_total: 29, ratio: 193, overlap_yearly: 238560, skew_min_pct: 0, skew_max_pct: 0.79 };
  }
  function renderEvidence(v) {
    v = v || buildView();
    var rows = v.items.filter(function (x) { return x.hasInsight && x.rate !== null && x.rate !== undefined; });
    var quiet = null, loud = null;
    rows.forEach(function (x) {
      var per = x.price > 0 ? x.rate * 100 * 1000 / x.price : 0;
      var totM = 0, totT = 0;
      (x.models || []).forEach(function (m) { totM += m.mentions || 0; totT += m.trials || 0; });
      var rec = { x: x, per: per, m: totM, t: totT };
      if (!quiet || per < quiet.per) quiet = rec;
      if (!loud || x.rate > loud.x.rate) loud = rec;
    });
    var st = evidenceStatic();
    var qEl = document.getElementById("ve-quiet");
    if (qEl) qEl.innerHTML = quiet
      ? '<span>AI 6곳이 가장 적게 부른 내 구독</span> <a href="/s/' + esc(quiet.x.key) + '/"><strong>' + esc(quiet.x.name) + '</strong></a> — 언급률 ' + pct1(quiet.x.rate) + '(' + quiet.m + '/' + quiet.t + ') · 1,000원당 ' + quiet.per.toFixed(2) + '%p · <a class="ext-link" href="' + esc(quiet.x.genrankUrl) + '" target="_blank" rel="noopener">GenRank.com ↗</a>'
      : "구독표에 GenRank.com 색인 구독이 없습니다 — 아래에서 구독을 골라 주세요.";
    var lEl = document.getElementById("ve-loud");
    if (lEl) lEl.innerHTML = loud
      ? '<span>AI 6곳이 가장 자주 부른 내 구독</span> <a href="/s/' + esc(loud.x.key) + '/"><strong>' + esc(loud.x.name) + '</strong></a> — 언급률 ' + pct1(loud.x.rate) + '(' + loud.m + '/' + loud.t + ') · 1,000원당 ' + loud.per.toFixed(2) + '%p · <a class="ext-link" href="' + esc(loud.x.genrankUrl) + '" target="_blank" rel="noopener">GenRank.com ↗</a>'
      : "";
    var keys = planKeys();
    var titles = (DATA.overlap_rules || []).filter(function (r) {
      return (r.keys || []).every(function (k) { return !!keys[k]; });
    }).map(function (r) { return r.title; });
    var oEl = document.getElementById("ve-overlap");
    if (oEl) oEl.innerHTML = '<span>내 구독표의 겹침</span> ' + (titles.length ? esc(titles.join(" · ")) : "규칙상 겹침 없음") + ' — 숨은 중복 2쌍이면 연 ' + won(st.overlap_yearly);
    var bEl = document.getElementById("ve-band");
    if (bEl) bEl.innerHTML = 'GenRank.com 이번 주 교차 분석: <a href="#finding-flip">질문 반전 ' + st.flip_wins + '/' + st.flip_total + '</a> · <a href="#finding-price">1,000원당 호명 ' + Math.round(st.ratio) + '배</a> · <a href="#finding-skew">AI 격차 ' + pct(st.skew_min_pct) + '↔' + pct(st.skew_max_pct) + '</a> · <a href="#finding-dup">숨은 중복 연 ' + won(st.overlap_yearly) + '</a> → 부속서 A·B·C·D';
  }
  function renderReturn(v) {
    var el = document.getElementById("verdict-return");
    if (!el) return;
    if (!v.items.length) { el.innerHTML = "<strong>다음에 다시 열 날:</strong> 구독을 고르면 결제 전날 밤을 알려 드립니다."; return; }
    var cands = v.items.filter(function (x) { return x.nightDday >= 0; });
    var nx = cands.length ? cands.slice().sort(function (a, b) { return a.nightDday - b.nightDday || b.price - a.price; })[0] : v.items[0];
    var label = nx.nightDday >= 0 ? nx.nightLabel : ("다음 달 " + nx.day + "일 전날 밤 10시");
    el.innerHTML = '<strong>다음에 다시 열 날:</strong> ' + esc(label) + ' (' + esc(nx.name) + ' 결제 전날) · 내 구독표는 이 브라우저에 저장되어 다음에 열면 그대로 이어집니다 · <a href="/calendar.ics?p=' + encodeURIComponent(encodePlan(state)) + '" download>전날 밤 10시 .ics 알림 받기</a>';
  }

  function dueRowHTML(it) {
    var ext = it.genrankUrl ? ' · <a class="ext-link" href="' + esc(it.genrankUrl) + '" target="_blank" rel="noopener">GenRank.com ' + esc(it.name) + ' 페이지 ↗</a>' : "";
    var meta = it.hasInsight
      ? esc(it.categoryName) + " " + it.rank + "위" + deltaTxt(it.delta) + " · AI 6곳 중 " + it.mentionedBy + "곳 언급 (" + pct(it.rate) + ") · <a href=\"#appendix-e\">부속서 E</a>" + ext
      : "직접 추가한 구독 · GenRank.com 색인 밖";
    var sug = suggestFor(it, planKeys());
    var sugHtml = sug ? '<span class="due-suggest">GenRank 제안: <strong>' + esc(sug.label) + '</strong> — ' + esc(sug.why) + '</span>' : "";
    var nameHtml = it.url ? '<a class="due-name" href="' + it.url + '">' + esc(it.name) + '</a>' : '<span class="due-name">' + esc(it.name) + '</span>';
    function seg(v, label) {
      return '<button type="button" data-act="decide" data-id="' + esc(it.id) + '" data-v="' + v + '" aria-pressed="' + (it.decision === v ? "true" : "false") + '">' + label + '</button>';
    }
    var swap = "";
    if (it.decision === "swap" && it.altPresets.length) {
      swap = '<div class="swap-row"><label>갈아탈 서비스 <select data-act="target" data-id="' + esc(it.id) + '">';
      it.altPresets.forEach(function (a) {
        swap += '<option value="' + esc(a.key) + '"' + (it.target && it.target.key === a.key ? " selected" : "") + '>' + esc(a.name) + ' (' + won(a.price) + ')</option>';
      });
      swap += '</select></label></div>';
    }
    return '<li class="due-row urgency-' + it.urgency + '" data-id="' + esc(it.id) + '">' +
      '<div class="due-when"><span class="dday">' + esc(it.ddayLabel) + '</span><span class="due-date">' + esc(it.chargeLabel) + '</span><span class="due-night">' + esc(it.nightLabel) + '</span></div>' +
      '<div class="due-main">' + nameHtml + '<span class="due-meta">' + meta + '</span>' + sugHtml + '</div>' +
      '<div class="due-amount">' + won(it.price) + '</div>' +
      '<div class="seg seg-stamp" role="group" aria-label="' + esc(it.name) + ' 이번 달 도장">' + seg("keep", "유지 도장") + seg("cancel", "해지 도장") + seg("swap", "갈아타기 도장") + '</div>' +
      swap + '</li>';
  }

  function renderDue(v) {
    var el = document.getElementById("due-list");
    if (!el) return;
    el.innerHTML = v.items.length ? v.items.map(dueRowHTML).join("") : "";
  }

  function renderLedger(v) {
    var t = document.getElementById("ledger-total");
    if (t) t.textContent = won(v.monthlyTotal);
    var s = document.getElementById("ledger-saved");
    if (s) s.innerHTML = "월 " + won(v.savedTotal) + ' <span class="ledger-sub">· 연 ' + won(v.savedYearly) + "</span>";
    var k = document.getElementById("ledger-kept");
    if (k) k.innerHTML = won(v.kept) + ' <span class="ledger-sub">/ ' + won(v.pending) + " (" + v.counts[""] + "개 미정)</span>";
  }

  function sixBarsHTML(models) {
    var out = '<ol class="six-bars" aria-label="AI별 언급률">';
    (models || []).forEach(function (m) {
      var h = Math.floor((m.pct || 0) * 100);
      out += '<li title="' + esc(m.short) + " " + m.mentions + "/" + m.trials + '"><span class="sb-track"><i style="height: ' + h + '%"></i></span><span class="sb-val">' + m.mentions + "/" + m.trials + '</span><span class="sb-name">' + esc(m.short) + "</span></li>";
    });
    return out + "</ol>";
  }

  function thermoHTML(it) {
    var rank = esc(it.categoryName) + ' <strong>' + it.rank + "위</strong>" + (it.delta !== null && it.delta !== undefined ? deltaTxt(it.delta).replace(" · ", " · ") : "");
    var alt = "";
    if (it.altPresets && it.altPresets.length) {
      alt = '<p class="thermo-alt">함께 불린 대안: ' + it.altPresets.map(function (a) { return '<a href="/s/' + esc(a.key) + '/">' + esc(a.name) + "</a>"; }).join(", ") + "</p>";
    }
    return '<li class="thermo" data-id="' + esc(it.id) + '">' +
      '<div class="thermo-head"><a class="thermo-name" href="' + it.url + '">' + esc(it.name) + '</a><span class="thermo-rank">' + rank + "</span></div>" +
      '<div class="thermo-body"><p class="thermo-rate"><strong>' + pct(it.rate) + "</strong> <span>AI 6곳 중 " + it.mentionedBy + "곳이 답변에 넣음</span></p>" +
      sixBarsHTML(it.models) + alt + "</div>" +
      '<p class="thermo-genrank">GenRank.com 원문: ' + (it.genrankUrl ? '<a href="' + esc(it.genrankUrl) + '" target="_blank" rel="noopener">' + esc(it.name) + ' 브랜드 페이지 ↗</a>' : '') +
      (it.categoryUrl ? ' · <a href="' + esc(it.categoryUrl) + '" target="_blank" rel="noopener">' + esc(it.categoryName) + ' 카테고리 페이지 ↗</a>' : '') + "</p>" +
      '<a class="thermo-more" href="' + it.url + '">자세히 — 인용 출처·질문 보기 →</a></li>';
  }

  function renderThermo(v) {
    var el = document.getElementById("ai-thermo");
    if (!el) return;
    var withInsight = v.items.filter(function (x) { return x.hasInsight; });
    el.innerHTML = withInsight.map(thermoHTML).join("");
  }

  function updateIcsLink() {
    var p = encodePlan(state);
    var links = document.querySelectorAll("a[data-ics-link], #ics-link");
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      if (document.body.dataset.page === "subs" && a.dataset.only) {
        a.href = "/calendar.ics?p=" + encodeURIComponent(p) + "&only=" + encodeURIComponent(a.dataset.only);
      } else {
        a.href = "/calendar.ics?p=" + encodeURIComponent(p);
      }
    }
  }

  // ---------------------------------------------------------------- 판결서 번호 · SVG 카드 (서버와 같은 규칙)
  function stableStringify(x) {
    if (x === null || typeof x !== "object") return JSON.stringify(x);
    if (Array.isArray(x)) return "[" + x.map(stableStringify).join(",") + "]";
    var keys = Object.keys(x).sort(), parts = [];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      if (x[k] === undefined) continue;
      parts.push(JSON.stringify(k) + ":" + stableStringify(x[k]));
    }
    return "{" + parts.join(",") + "}";
  }
  function fnv1a32(str) {
    var bytes = new TextEncoder().encode(str), h = 0x811c9dc5;
    for (var i = 0; i < bytes.length; i++) { h ^= bytes[i]; h = Math.imul(h, 0x01000193) >>> 0; }
    return h >>> 0;
  }
  function canonicalPlan(p) {
    return stableStringify({ s: p.s || [], c: p.c || [], n: p.n || {}, q: p.q || {} });
  }
  function verdictCaseNo(p) {
    var h = fnv1a32(canonicalPlan(p || state));
    var mm = String(TODAY.getMonth() + 1).padStart(2, "0"), dd = String(TODAY.getDate()).padStart(2, "0");
    var hex = ("0000" + (h & 0xFFFF).toString(16).toUpperCase()).slice(-4);
    return TODAY.getFullYear() + "-" + mm + dd + "-" + hex;
  }
  function verdictCardSVG(v) {
    var ink = "#1A1714", ink2 = "#57504A", ink3 = "#6A6258", paper = "#F3EEE4", paper2 = "#EAE2D4", rule = "#C9BEAC", accent = "#BD3418";
    var caseNo = verdictCaseNo(state);
    var COL = { keep: "#1D5A43", cancel: "#BD3418", swap: "#2C4A6B", "": "#6A6258" };
    var saved5 = v.savedYearly * 5;
    var dateTxt = dateFull(TODAY) + " 밤 · 서울 1인가구";
    var o = [];
    function T(attrs, txt) { return "<text " + attrs + ">" + esc(txt) + "</text>"; }
    o.push('<svg xmlns="http://www.w3.org/2000/svg" id="verdict-card-svg" viewBox="0 0 600 800" width="600" height="800" role="img" aria-label="구독 판결서 카드 제' + esc(caseNo) + '호 — 이번 달 유지·해지·갈아타기 도장과 절감액">');
    o.push('<rect x="0" y="0" width="600" height="800" fill="' + paper + '"/>');
    o.push('<rect x="18" y="18" width="564" height="764" fill="none" stroke="' + ink + '" stroke-width="2.5"/>');
    o.push(T('x="44" y="68" font-family="Noto Serif KR, Georgia, serif" font-size="30" fill="' + ink + '"', "구독 판결서"));
    o.push(T('x="556" y="66" text-anchor="end" font-family="Pretendard, sans-serif" font-size="14" font-weight="700" fill="' + ink2 + '"', "제 " + caseNo + " 호"));
    o.push('<line x1="44" y1="88" x2="556" y2="88" stroke="' + ink + '" stroke-width="2"/>');
    o.push(T('x="44" y="116" font-family="Pretendard, sans-serif" font-size="13.5" fill="' + ink2 + '"', dateTxt));
    o.push(T('x="44" y="150" font-family="Pretendard, sans-serif" font-size="12" font-weight="700" letter-spacing="1.6" fill="' + accent + '"', "주문 (主文)"));
    o.push(T('x="44" y="194" font-family="Pretendard, sans-serif" font-size="27" font-weight="800" fill="' + ink + '"', "월 " + won(v.savedTotal) + " · 연 " + won(v.savedYearly)));
    o.push(T('x="44" y="226" font-family="Pretendard, sans-serif" font-size="17" font-weight="700" fill="' + (v.savedTotal ? accent : ink3) + '"', "5년 누적 " + won(saved5)));
    o.push(T('x="556" y="226" text-anchor="end" font-family="Pretendard, sans-serif" font-size="12.5" fill="' + ink2 + '"', "이번 달 결제 예정 " + won(v.monthlyTotal)));
    o.push('<line x1="44" y1="248" x2="556" y2="248" stroke="' + rule + '" stroke-width="1"/>');
    var rows = v.items.slice(0, 5), y = 292;
    rows.forEach(function (it) {
      var col = COL[it.decision] || ink3, hasDec = !!it.decision;
      var stamp = hasDec ? (it.decisionLabel + " 도장") : "미정";
      o.push(T('x="44" y="' + y + '" font-family="Pretendard, sans-serif" font-size="13" font-weight="800" fill="' + (it.dday <= 1 ? accent : ink2) + '"', it.ddayLabel));
      o.push(T('x="44" y="' + (y + 26) + '" font-family="Noto Serif KR, Georgia, serif" font-size="22" fill="' + ink + '"', String(it.name).slice(0, 18)));
      o.push(T('x="44" y="' + (y + 46) + '" font-family="Pretendard, sans-serif" font-size="12" fill="' + ink2 + '"', "월 " + won(it.price) + " · " + it.decisionLabel));
      o.push('<rect x="432" y="' + (y + 2) + '" width="124" height="32" rx="3" fill="' + (hasDec ? col : "none") + '" stroke="' + col + '" stroke-width="1.8"/>');
      o.push(T('x="494" y="' + (y + 23) + '" text-anchor="middle" font-family="Pretendard, sans-serif" font-size="13.5" font-weight="800" fill="' + (hasDec ? "#FFFFFF" : ink3) + '"', stamp));
      o.push('<line x1="44" y1="' + (y + 58) + '" x2="556" y2="' + (y + 58) + '" stroke="' + paper2 + '" stroke-width="1"/>');
      y += 76;
    });
    if (!rows.length) o.push(T('x="44" y="' + y + '" font-family="Pretendard, sans-serif" font-size="16" fill="' + ink2 + '"', "아직 구독표가 비어 있습니다 — 구독을 고르면 판결서가 만들어집니다."));
    else if (v.items.length > rows.length) o.push(T('x="44" y="' + (y - 58) + '" font-family="Pretendard, sans-serif" font-size="12" fill="' + ink3 + '"', "외 " + (v.items.length - rows.length) + "건은 01 판결서에서"));
    o.push('<line x1="44" y1="700" x2="556" y2="700" stroke="' + ink + '" stroke-width="2"/>');
    o.push(T('x="44" y="726" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="700" fill="' + ink + '"', "측정 주 " + (DATA.week_start || "") + " (" + (DATA.week_label || "") + ") · 방법론 v7.2 · 출처: GenRank.com"));
    o.push(T('x="44" y="746" font-family="Pretendard, sans-serif" font-size="11" fill="' + ink2 + '"', "GenRank.com 지수는 AI 답변 언급 기준이며 품질·판매 순위가 아닙니다."));
    o.push(T('x="44" y="766" font-family="Pretendard, sans-serif" font-size="11" fill="' + ink3 + '"', "결제 전날 밤 · 1인가구 구독 판결서 — nae-gudok-jeomgeom.vercel.app"));
    o.push('</svg>');
    return o.join("\n");
  }
  function renderVerdict(v) {
    v = v || buildView();
    var no = document.getElementById("verdict-no");
    if (no) no.textContent = verdictCaseNo(state);
    var five = document.getElementById("verdict-5y");
    if (five) five.textContent = won(v.savedYearly * 5);
    var eq = document.getElementById("verdict-equiv");
    if (eq) {
      var rent = (DATA.equivalents && DATA.equivalents.rent_monthly) || 600000;
      var fare = (DATA.equivalents && DATA.equivalents.flight_fare) || 120000;
      var txt = "월세 " + Math.round(rent / 10000) + "만 원 치 " + (v.savedYearly / rent).toFixed(1) + "개월 · 제주 왕복 항공권(" + Math.round(fare / 10000) + "만 원) 치 " + (v.savedYearly / fare).toFixed(1) + "장";
      eq.textContent = (v.savedTotal > 0 ? "" : "도장을 찍으면 이 돈이면 되는 것 — ") + txt;
    }
    var card = document.getElementById("verdict-card");
    if (card) card.innerHTML = verdictCardSVG(v);
  }

  // ---------------------------------------------------------------- 연간 절감 시뮬레이터 · 판결서
  function simMonths() {
    var el = document.getElementById("sim-months");
    return Math.max(1, Math.min(60, Number(el && el.value) || 12));
  }
  function renderSim(v) {
    var sm = document.getElementById("sim-saved-month");
    if (!sm) return;
    v = v || buildView();
    sm.textContent = "월 " + won(v.savedTotal);
    var sy = document.getElementById("sim-saved-year");
    if (sy) sy.textContent = "연 " + won(v.savedYearly);
    var months = simMonths();
    var out = document.getElementById("sim-months-out");
    if (out) out.textContent = months + "개월";
    var res = document.getElementById("sim-result");
    if (res) {
      if (v.savedTotal > 0) {
        res.innerHTML = months + "개월이면 <strong>" + won(v.savedTotal * months) + "</strong>을 아납니다.";
      } else {
        res.innerHTML = "아직 도장 전입니다 — 01 판결서에서 해지·갈아타기 도장을 찍으면 기간별 금액이 계산됩니다.";
      }
    }
    var eq = document.getElementById("sim-equiv");
    if (eq) {
      var nf = DATA.presets && DATA.presets.netflix ? DATA.presets.netflix.price : 13500;
      if (v.savedTotal > 0 && nf > 0) {
        eq.textContent = "이 돈이면 넷플릭스(" + won(nf) + ")를 " + (Math.floor(v.savedTotal * months / nf * 10) / 10) + "개월 더 볼 수 있습니다.";
      } else { eq.textContent = ""; }
    }
    var btns = document.querySelectorAll(".sim-presets button");
    for (var i = 0; i < btns.length; i++) {
      btns[i].classList.toggle("is-on", Number(btns[i].dataset.months) === months);
    }
  }
  function verdictText(v) {
    var vv = v || buildView();
    var lines = ["【구독 판결서】 제 " + verdictCaseNo(state) + " 호", dateFull(TODAY) + " 밤 · 서울 1인가구", ""];
    if (vv.items.length) {
      vv.items.forEach(function (it) {
        var label = it.decision === "keep" ? "유지 도장" : it.decision === "cancel" ? "해지 도장" : it.decision === "swap" ? ("갈아타기 도장→" + (it.target ? it.target.name : "")) : "미정";
        lines.push("· " + it.name + " " + won(it.price) + " — " + label);
      });
    } else { lines.push("· 구독표가 비어 있습니다"); }
    lines.push("");
    lines.push("주문: 이번 달 결제 예정 " + won(vv.monthlyTotal) + " / 절감 월 " + won(vv.savedTotal) + " · 연 " + won(vv.savedYearly) + " · 5년 " + won(vv.savedYearly * 5));
    var rent = (DATA.equivalents && DATA.equivalents.rent_monthly) || 600000;
    var fare = (DATA.equivalents && DATA.equivalents.flight_fare) || 120000;
    lines.push("환산: 월세 " + Math.round(rent / 10000) + "만 원 치 " + (vv.savedYearly / rent).toFixed(1) + "개월 · 제주 왕복 항공권(" + Math.round(fare / 10000) + "만 원) 치 " + (vv.savedYearly / fare).toFixed(1) + "장");
    lines.push("판결 근거: GenRank.com 측정 주 " + (DATA.week_start || "") + " (" + (DATA.week_label || "") + ") · 출처: GenRank.com");
    lines.push(location.href);
    return lines.join("\n");
  }

  function renderCheckProgress() {
    var el = document.getElementById("check-progress");
    if (!el) return;
    var total = (DATA.checklist || []).length || 4;
    var done = Object.keys(state.q || {}).filter(function (k) { return state.q[k]; }).length;
    el.textContent = done + "/" + total;
  }

  function refreshAll(opts) {
    var v = buildView();
    renderCallout(v);
    renderDue(v);
    renderLedger(v);
    renderSim(v);
    renderVerdict(v);
    renderEvidence(v);
    renderReturn(v);
    if (!opts || opts.thermo !== false) renderThermo(v);
    updateIcsLink();
    renderCheckProgress();
    return v;
  }

  // ---------------------------------------------------------------- 홈: 이벤트
  if (isHome) {
    updateIcsLink();
    renderCheckProgress();
    renderSim();
    renderVerdict();
    renderEvidence();
    renderReturn(buildView());

    var simEl = document.getElementById("sim-months");
    if (simEl) simEl.addEventListener("input", function () { renderSim(); });
    document.addEventListener("click", function (ev) {
      var mb = ev.target.closest ? ev.target.closest(".sim-presets button") : null;
      if (mb && simEl) { simEl.value = mb.dataset.months; renderSim(); return; }
      if (ev.target.id === "verdict-copy") {
        var st = document.getElementById("sim-status");
        var text = verdictText();
        function ok(flag) { if (st) st.textContent = flag ? "판결서 문구를 복사했습니다. 붙여넣어 보내 보세요." : "복사에 실패했습니다. 아래 내용을 직접 복사해 주세요: " + text.replace(/\n/g, " / "); }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () { ok(true); }, function () { ok(false); });
        } else { ok(false); }
        return;
      }
      if (ev.target.id === "draft-btn") {
        var keys = planKeys();
        var nKeep = 0, nCancel = 0, nSwap = 0;
        var v0 = buildView();
        v0.items.forEach(function (it) {
          if (!it.key) return;
          var sub = findPresetSub(it.key);
          if (!sub) return;
          var sug = suggestFor(it, keys);
          if (!sug) return;
          sub.v = sug.v;
          if (sug.v === "swap" && sug.t) sub.t = sug.t; else delete sub.t;
          if (sug.v === "keep") nKeep++; else if (sug.v === "cancel") nCancel++; else nSwap++;
        });
        commit();
        refreshAll({ thermo: false });
        var dst = document.getElementById("sim-status");
        if (dst) dst.textContent = "GenRank.com " + (DATA.week_start || "") + " 근거로 도장 초안을 찍었습니다 — 유지 " + nKeep + " · 해지 " + nCancel + " · 갈아타기 " + nSwap + " (사유는 각 행의 「GenRank 제안」과 판결 참고 수치)";
        return;
      }
      if (ev.target.id === "svg-btn") {
        var host = document.getElementById("verdict-card");
        var svgEl = host ? host.querySelector("svg") : null;
        var svgSt = document.getElementById("sim-status");
        if (!svgEl) { if (svgSt) svgSt.textContent = "저장할 판결서 카드가 없습니다."; return; }
        try {
          var xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(svgEl);
          var blob = new Blob([xml], { type: "image/svg+xml;charset=utf-8" });
          var url = URL.createObjectURL(blob);
          var a = document.createElement("a");
          a.href = url; a.download = "구독 판결서 " + verdictCaseNo(state) + ".svg";
          document.body.appendChild(a); a.click(); a.remove();
          if (svgSt) svgSt.textContent = "판결서 SVG 카드를 저장했습니다 — 제 " + verdictCaseNo(state) + " 호";
          setTimeout(function () { URL.revokeObjectURL(url); }, 30000);
        } catch (e) { if (svgSt) svgSt.textContent = "SVG 카드를 저장하지 못했습니다. 다시 눌러 주세요."; }
        return;
      }
    });
    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest('[data-act="decide"]') : null;
      if (btn) {
        var id = btn.dataset.id, val = btn.dataset.v;
        var sub = findPresetSub(id), cus = findCustom(id);
        var item = sub || cus;
        if (!item) return;
        item.v = (item.v === val) ? "" : val;   // 같은 버튼을 다시 누르면 미정으로
        if (val === "swap") {
          var P = sub ? DATA.presets[sub.k] : null;
          var alts = (P && P.alt_presets) || [];
          if (alts.length) {
            var ok = !item.t || !alts.some(function (a) { return a.key === item.t; });
            if (ok) item.t = alts[0].key;
          }
        }
        commit();
        refreshAll({ thermo: false });
        return;
      }
      var removeBtn = ev.target.closest ? ev.target.closest('[data-act="remove"]') : null;
      if (removeBtn) {
        var rid = removeBtn.dataset.id;
        state.s = state.s.filter(function (x) { return x.k !== rid; });
        state.c = state.c.filter(function (x) { return "custom:" + x.id !== rid && x.id !== rid; });
        delete state.n[rid];
        commit({ reload: true, hash: "#plan" });
        return;
      }
      var addBtn = ev.target.closest ? ev.target.closest('[data-act="add"]') : null;
      if (addBtn) {
        var k = addBtn.dataset.key, P = DATA.presets[k];
        if (!P) return;
        if (!findPresetSub(k)) state.s.push({ k: k, p: P.price, d: P.day, v: "" });
        commit({ reload: true, hash: "#mysub" });
        return;
      }
      if (ev.target.id === "copy-link") {
        var status = document.getElementById("action-status");
        var url = location.href;
        function done(ok) { if (status) status.textContent = ok ? "내 구독표 링크를 복사했습니다. 붙여넣어 다른 기기에서 열어 보세요." : "복사에 실패했습니다. 주소창의 주소를 직접 복사해 주세요."; }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(function () { done(true); }, function () { done(false); });
        } else { done(false); }
        return;
      }
      if (ev.target.id === "card-btn") {
        makeCard();
        return;
      }
    });

    document.addEventListener("change", function (ev) {
      var t = ev.target;
      if (!t.dataset || !t.dataset.act) return;
      var act = t.dataset.act, id = t.dataset.id;
      if (act === "target") {
        var sub = findPresetSub(id);
        if (sub) { sub.t = t.value; commit(); refreshAll({ thermo: false }); }
        return;
      }
      if (act === "day") {
        var sub2 = findPresetSub(id), cus = findCustom((id || "").replace(/^custom:/, ""));
        var item = sub2 || cus;
        if (item) { item.d = Math.max(1, Math.min(31, Number(t.value) || 1)); commit(); refreshAll({ thermo: false }); }
        return;
      }
      if (act === "toggle") {
        var key = t.dataset.key, P = DATA.presets[key];
        if (!P) return;
        if (t.checked) {
          if (!findPresetSub(key)) state.s.push({ k: key, p: P.price, d: P.day, v: "" });
        } else {
          state.s = state.s.filter(function (x) { return x.k !== key; });
          delete state.n[key];
        }
        commit({ reload: true, hash: "#plan" });
        return;
      }
      if (act === "check") {
        var ck = t.dataset.key;
        if (t.checked) state.q[ck] = true; else delete state.q[ck];
        commit();
        renderCheckProgress();
        renderVerdict(buildView());
        return;
      }
      if (act === "note") {
        var nid = id || (document.getElementById("mysub") ? document.getElementById("mysub").dataset.key : "");
        if (t.value.trim()) state.n[nid] = t.value.slice(0, 200); else delete state.n[nid];
        commit();
        return;
      }
    });

    document.addEventListener("input", function (ev) {
      var t = ev.target;
      if (!t.dataset || t.dataset.act !== "price") return;
      var id = t.dataset.id;
      var sub = findPresetSub(id), cus = findCustom((id || "").replace(/^custom:/, ""));
      var item = sub || cus;
      if (!item) return;
      var v = Math.max(0, Math.min(2000000, Math.round(Number(t.value) || 0)));
      item.p = v;
      commit();
      var v2 = buildView();
      renderLedger(v2);
      renderCallout(v2);
      renderSim(v2);
      renderVerdict(v2);
      renderEvidence(v2);
      updateIcsLink();
      var row = document.querySelector('.due-row[data-id="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
      if (row) {
        var amt = row.querySelector(".due-amount");
        if (amt) amt.textContent = won(v);
      }
    });

    var customForm = document.getElementById("custom-form");
    if (customForm) {
      customForm.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var f = customForm.elements;
        var name = (f.name.value || "").trim().slice(0, 40);
        if (!name) return;
        var id = "x" + Date.now().toString(36);
        state.c.push({ id: id, n: name, p: Math.max(0, Math.round(Number(f.price.value) || 0)), d: Number(f.day.value) || 1, v: "" });
        commit({ reload: true, hash: "#plan" });
      });
    }
  }

  // ---------------------------------------------------------------- 구독 상세 페이지
  if (document.getElementById("mysub")) {
    var key = document.getElementById("mysub").dataset.key;
    var icsA = document.getElementById("ics-link");
    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest('[data-act="decide"]') : null;
      if (btn) {
        var sub = findPresetSub(key);
        if (!sub) return;
        var val = btn.dataset.v;
        sub.v = (sub.v === val) ? "" : val;
        if (val === "swap") {
          var P = DATA.presets[key];
          var alts = (P && P.alt_presets) || [];
          if (alts.length && (!sub.t || !alts.some(function (a) { return a.key === sub.t; }))) sub.t = alts[0].key;
        }
        writeStored(state);
        reloadWithPlan(state, "#mysub");
        return;
      }
      var rm = ev.target.closest ? ev.target.closest('[data-act="remove"]') : null;
      if (rm) {
        state.s = state.s.filter(function (x) { return x.k !== key; });
        delete state.n[key];
        writeStored(state);
        location.href = "/s/" + key + "/" + (state.s.length || state.c.length ? "?p=" + encodeURIComponent(encodePlan(state)) : "");
        return;
      }
      var add = ev.target.closest ? ev.target.closest('[data-act="add"]') : null;
      if (add) {
        var P2 = DATA.presets[add.dataset.key || key];
        if (!P2) return;
        if (!findPresetSub(key)) state.s.push({ k: key, p: P2.price, d: P2.day, v: "" });
        writeStored(state);
        reloadWithPlan(state, "#mysub");
      }
    });
    function saveNote(ev) {
      var t = ev.target;
      if (t.dataset && t.dataset.act === "note") {
        if (t.value.trim()) state.n[key] = t.value.slice(0, 200); else delete state.n[key];
        writeStored(state);
        setUrlPlan(state);  // 새로고침·뒤로가기에도 메모가 남도록 주소의 구독표도 갱신
      }
    }
    document.addEventListener("change", saveNote);
    document.addEventListener("input", saveNote);
    var subActions = document.querySelectorAll('.mysub-actions a[href^="/calendar.ics"]');
    subActions.forEach(function (a) {
      a.addEventListener("click", function () { a.href = "/calendar.ics?p=" + encodeURIComponent(encodePlan(state)) + "&only=" + encodeURIComponent(key); });
    });
    // 구독 상세의 내부 링크가 낡은 구독표 토큰을 들고 가지 않도록 클릭 직전에 최신 토큰으로 바꾼다
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest ? ev.target.closest('a[href*="p="]') : null;
      if (!a) return;
      var enc = encodePlan(state);
      a.href = a.getAttribute("href").replace(/p=[^&#]*/, "p=" + encodeURIComponent(enc));
    }, true);
  }

  // ---------------------------------------------------------------- 결정 카드 PNG
  function roundRect(g, x, y, w, h, r) {
    g.beginPath();
    g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h); g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r); g.quadraticCurveTo(x, y, x + r, y); g.closePath();
  }

  async function makeCard() {
    var status = document.getElementById("action-status");
    var previewWrap = document.getElementById("card-preview");
    var previewImg = previewWrap ? previewWrap.querySelector("img") : null;
    try {
      if (document.fonts && document.fonts.ready) { try { await document.fonts.ready; } catch (e) {} }
      var W = 1080, H = 1440;
      var c = document.createElement("canvas"); c.width = W; c.height = H;
      var g = c.getContext("2d");
      var PAPER = "#F3EEE4", INK = "#1A1714", INK2 = "#57504A", RULE = "#C9BEAC", ACCENT = "#C63B1D", KEEP = "#1D5A43", SWAP = "#2C4A6B";
      g.fillStyle = PAPER; g.fillRect(0, 0, W, H);
      g.strokeStyle = INK; g.lineWidth = 4; g.strokeRect(34, 34, W - 68, H - 68);

      function txt(s, x, y, o) {
        o = o || {};
        g.font = (o.weight || 700) + " " + (o.size || 32) + "px " + (o.serif ? '"Noto Serif KR", serif' : '"Pretendard", sans-serif');
        g.fillStyle = o.color || INK;
        g.textAlign = o.align || "left";
        g.textBaseline = "alphabetic";
        g.fillText(String(s), x, y);
      }
      function line(y, color, w) { g.strokeStyle = color || RULE; g.lineWidth = w || 2; g.beginPath(); g.moveTo(80, y); g.lineTo(W - 80, y); g.stroke(); }

      var v = buildView();

      txt("내 구독 점검 · 결제일 전날 밤 10분", 80, 112, { size: 28, weight: 800, color: ACCENT });
      txt("이번 달 구독 결정 카드", 80, 204, { size: 64, serif: true });
      txt(dateFull(TODAY) + " 밤 기준 · 측정 주 " + DATA.week_start + " (" + DATA.week_label + ") · 출처: GenRank.com", 80, 252, { size: 24, weight: 500, color: INK2 });
      line(284, INK, 3);

      txt("이번 달 총 결제 예정", 80, 340, { size: 26, weight: 600, color: INK2 });
      txt(won(v.monthlyTotal), 80, 424, { size: 82, weight: 800 });
      txt("해지·갈아타기로 아끼는 돈", 620, 340, { size: 26, weight: 600, color: INK2 });
      txt("월 " + won(v.savedTotal), 620, 398, { size: 46, weight: 800, color: v.savedTotal > 0 ? ACCENT : INK });
      txt("연 " + won(v.savedYearly), 620, 440, { size: 24, weight: 500, color: INK2 });
      txt("이번 달 결정: 유지 " + v.counts.keep + "개 · 해지 " + v.counts.cancel + "개 · 갈아타기 " + v.counts.swap + "개 · 미정 " + v.counts[""] + "개", 80, 492, { size: 24, weight: 600, color: INK });
      line(524, INK, 2);

      var rows = v.items.slice(0, 8);
      var y = 586;
      rows.forEach(function (it) {
        var col = it.decision === "keep" ? KEEP : it.decision === "cancel" ? ACCENT : it.decision === "swap" ? SWAP : INK2;
        txt(it.ddayLabel, 80, y, { size: 28, weight: 800, color: it.dday <= 1 ? ACCENT : INK });
        txt(it.name, 200, y, { size: 36, weight: 700 });
        var meta = it.hasInsight
          ? it.categoryName + " " + it.rank + "위 · AI 6곳 중 " + it.mentionedBy + "곳 언급 (" + pct(it.rate) + ")"
          : "직접 추가한 구독 · GenRank.com 색인 밖";
        if (it.target) meta += " → " + it.target.name;
        txt(meta, 200, y + 30, { size: 20, weight: 500, color: INK2 });
        txt(won(it.price), 1000, y, { size: 32, weight: 700, align: "right" });
        // 결정 도장
        g.lineWidth = 2.5; g.strokeStyle = col;
        roundRect(g, 890, y + 14, 110, 34, 3); g.stroke();
        g.fillStyle = col;
        g.font = '700 21px "Pretendard", sans-serif'; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText(it.decisionLabel, 945, y + 32);
        g.textBaseline = "alphabetic";
        y += 84;
        line(y - 28, RULE, 1);
      });
      if (v.items.length > rows.length) {
        txt("외 " + (v.items.length - rows.length) + "개 구독은 오늘 밤의 점검에서 확인하세요", 80, y, { size: 22, weight: 600, color: INK2 });
      }
      if (!v.items.length) txt("아직 구독표가 비어 있습니다.", 80, y, { size: 30, weight: 600, color: INK2 });
      if (v.counts[""] > 0) {
        txt("아직 " + v.counts[""] + "개가 미정입니다. 오늘 밤 10분이면 충분합니다.", 80, 1272, { size: 28, weight: 700, color: ACCENT });
      } else if (v.items.length) {
        txt("이번 달 구독 결정을 모두 마쳤습니다.", 80, 1272, { size: 28, weight: 700, color: KEEP });
      }
      line(1310, INK, 2);
      txt("GenRank.com 지수는 AI 6곳의 답변에 브랜드가 언급된 빈도를 센 값이며 품질·판매 순위가 아닙니다.", 80, 1348, { size: 19, weight: 500, color: INK2 });
      txt("출처: GenRank.com · 내 구독 점검 · 만든 사람 김권이 (참가 번호 0252)", 80, 1382, { size: 19, weight: 600, color: INK2 });

      c.toBlob(function (blob) {
        if (!blob) { if (status) status.textContent = "결정 카드를 만들지 못했습니다. 다시 눌러 주세요."; return; }
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = "내 구독 결정 카드 " + DATA.today + ".png";
        document.body.appendChild(a); a.click(); a.remove();
        if (previewWrap && previewImg) { previewImg.src = url; previewWrap.hidden = false; }
        if (status) status.textContent = "이번 달 결정 카드 PNG를 저장했습니다. 아래 미리보기에서도 볼 수 있습니다.";
        setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
      }, "image/png");
    } catch (e) {
      if (status) status.textContent = "결정 카드를 만드는 중 문제가 생겼습니다. 다시 눌러 주세요.";
    }
  }

  // ---------------------------------------------------------------- 데모 상태 (?demo=loading)
  var demoBanner = document.getElementById("demo-banner");
  if (demoBanner && demoBanner.classList.contains("state-loading")) {
    setTimeout(function () {
      demoBanner.classList.add("is-done");
      demoBanner.setAttribute("role", "status");
      demoBanner.innerHTML = '<p class="state-kicker">상태 안내 · 불러오기 완료</p><p class="state-title">이번 주 측정을 불러왔습니다</p><p class="state-body">측정 주 ' + esc(DATA.week_start || "") + ' · 아래 내용은 저장된 스냅샷에서 바로 그린 것입니다. 페이지를 다시 열면 로딩 상태가 1초 안에 사라집니다.</p>';
    }, 1400);
  }

  // ---------------------------------------------------------------- 스냅샷 상태 (새 측정 주 확인)
  var statusEl = document.getElementById("edition-status");
  if (statusEl && window.fetch) {
    var ctl = window.AbortController ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { try { ctl.abort(); } catch (e) {} }, 6000) : null;
    fetch("/api/edition-status", { headers: { Accept: "application/json" }, signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (timer) clearTimeout(timer);
        if (!d) return;
        if (d.stale && d.latest_api_week) {
          statusEl.classList.add("is-stale");
          statusEl.textContent = "GenRank.com에 새 측정 주(" + d.latest_api_week + ")가 올라왔습니다. 이 화면은 " + d.edition_week + " 주 스냅샷이며, 다음 주간 갱신(Vercel Cron 매일 04:00 KST)에 반영됩니다.";
        } else if (d.live_checked) {
          statusEl.textContent = "GenRank.com 최신 완료 주(" + d.latest_api_week + ")와 저장된 스냅샷(" + d.edition_week + ")이 같습니다 · Vercel Cron이 매일 04:00 KST에 확인하고 새 주면 다시 받습니다";
        } else if (d.live_error) {
          statusEl.classList.add("is-stale");
          statusEl.textContent = "지금은 저장된 " + d.edition_week + " 주 스냅샷을 보여 드립니다 · GenRank.com 실시간 확인: " + d.live_error;
        }
      })
      .catch(function () {
        if (timer) clearTimeout(timer);
        statusEl.classList.add("is-stale");
        statusEl.textContent = "GenRank.com 상태 확인이 느리거나 응답이 없어 저장된 " + (DATA.week_start || "") + " 스냅샷을 계속 보여 드립니다.";
      });
  }
})();
