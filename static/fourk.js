/* 「보이는 만큼만」 v8 — 문제 사진 1장 + 버튼 2개, 꾹 누르기(B 전환), 5판 뒤 결과 화면.
   같은 장면을 4K(3840×2160)와 1080p(1920×1080)로 각각 리샘플링한 뒤
   이 화면의 화소(모양 크기 × devicePixelRatio)에 1:1로 캔버스에 그린다. */
(function () {
  "use strict";

  var FOURK_PX = 3840 * 2160;      /* 8,294,400 */
  var STORE_KEY = "bokm-v8";
  var SLOTS = { phone: "이 폰", laptop: "노트북", tv: "거실 TV" };

  var dataEl = document.getElementById("v8-data");
  if (!dataEl) return;
  var DATA;
  try { DATA = JSON.parse(dataEl.textContent || "{}"); } catch (e) { return; }

  function $(id) { return document.getElementById(id); }
  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  var canvas = $("v8-canvas");
  var game = $("game");
  var result = $("result");
  var roundEl = $("v8-round");
  var sideEl = $("v8-side");
  var loadingEl = $("v8-photo-loading");

  /* ---------------------------------------------------------- 상태 */
  var rounds = DATA.rounds || [];
  var seed = DATA.seed || "";
  var state = { idx: 0, answers: [], done: false, side: "A", sticky: null, holdFrom: 0, holding: false };

  /* ---------------------------------------------------------- 내 화면 성적표 (localStorage + URL) */
  function loadStore() {
    var s = { scores: { phone: null, laptop: null, tv: null }, plays: 0, total: 0, best: 0 };
    try {
      var raw = localStorage.getItem(STORE_KEY);
      if (raw) {
        var p = JSON.parse(raw);
        if (p && p.scores) {
          ["phone", "laptop", "tv"].forEach(function (k) { if (typeof p.scores[k] === "number") s.scores[k] = p.scores[k]; });
        }
        if (typeof p.plays === "number") s.plays = p.plays;
        if (typeof p.total === "number") s.total = p.total;
        if (typeof p.best === "number") s.best = p.best;
      }
    } catch (e) {}
    return s;
  }
  function saveStore(s) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(s)); } catch (e) {}
  }
  function urlScores() {
    var out = {};
    try {
      var q = new URLSearchParams(window.location.search);
      ["phone", "laptop", "tv"].forEach(function (k) {
        var v = q.get(k);
        if (v !== null && /^[0-5]$/.test(v)) out[k] = parseInt(v, 10);
      });
    } catch (e) {}
    return out;
  }
  function currentSlot() {
    var dev = (DATA.dev || "").toLowerCase();
    if (dev === "phone" || dev === "laptop" || dev === "tv") return dev;
    try {
      if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches && window.innerWidth <= 600) return "phone";
    } catch (e) {}
    return window.innerWidth <= 600 ? "phone" : "laptop";
  }
  function renderScorecard() {
    var s = loadStore();
    var u = urlScores();
    /* 주소의 s=성적 · dev=화면 → 그 화면 칸에 기록 (예: TV에서 ?dev=phone&s=4 로 열면 '이 폰 4') */
    if (typeof DATA.score === "number" && DATA.dev && SLOTS[DATA.dev]) {
      var cur = typeof s.scores[DATA.dev] === "number" ? s.scores[DATA.dev] : 0;
      s.scores[DATA.dev] = Math.max(cur, DATA.score);
    }
    ["phone", "laptop", "tv"].forEach(function (k) {
      if (typeof u[k] === "number") s.scores[k] = Math.max(typeof s.scores[k] === "number" ? s.scores[k] : 0, u[k]);
      var el = $("v8-sc-" + k);
      if (el) el.textContent = typeof s.scores[k] === "number" ? String(s.scores[k]) : "—";
    });
  }
  function renderCumulative() {
    var el = $("v8-my-cumulative");
    if (!el) return;
    var s = loadStore();
    if (!s.plays) {
      el.textContent = "내 누적 기록: 아직 이 브라우저에 없음 — 5판을 풀면 이 기기에 쌓입니다.";
      return;
    }
    var avg = (s.total / s.plays).toFixed(1);
    el.textContent = "내 누적 기록: 푼 판 " + s.plays + "판 · 최고 " + s.best + "/5 · 평균 " + avg + "판 (이 브라우저 localStorage, 서버 전송 없음)";
  }

  /* ---------------------------------------------------------- 화면 화소 실측 */
  function dpr() { return window.devicePixelRatio || 1; }
  function screenPixels() {
    var d = dpr();
    var w = Math.round((screen.width || window.innerWidth) * d);
    var h = Math.round((screen.height || window.innerHeight) * d);
    return { w: w, h: h, px: w * h, d: d };
  }
  function man(px) { return Math.round(px / 10000).toLocaleString("ko-KR"); }
  function verdictText(px) {
    if (!px) return "화소 계산 전";
    if (px >= FOURK_PX) {
      return man(px) + "만 화소 ≥ 4K 829만 — 4K 화소를 받을 수 있음 (화면 크기·거리에 따라 차이는 다름)";
    }
    return man(px) + "만 화소 < 4K 829만 — 4K 화소의 " + Math.round(px / FOURK_PX * 100) + "%만 씀";
  }
  function renderPixels() {
    var sp = screenPixels();
    var el = $("v8-screen-px"); if (el) el.textContent = man(sp.px) + "만 ";
    var ew = $("v8-screen-w"); if (ew) ew.textContent = String(screen.width || window.innerWidth);
    var eh = $("v8-screen-h"); if (eh) eh.textContent = String(screen.height || window.innerHeight);
    var ed = $("v8-dpr"); if (ed) ed.textContent = String(Math.round(sp.d * 100) / 100);
    var er = $("v8-screen-raw"); if (er) er.textContent = sp.w + " × " + sp.h;
    var hdr = $("v8-hdr");
    if (hdr) {
      var supporter = false;
      try { supporter = !!(window.matchMedia && window.matchMedia("(dynamic-range: high)").matches); } catch (e) {}
      hdr.textContent = supporter ? "지원" : "미지원";
    }
    var pctEl = $("v8-pct");
    if (pctEl) pctEl.textContent = Math.round(sp.px / FOURK_PX * 100) + "%";
    var cp = $("v8-canvas-px"), cwh = $("v8-canvas-wh");
    if (canvas) {
      var rect = canvas.getBoundingClientRect();
      var cpx = canvas.width * canvas.height;
      if (cp) cp.textContent = man(cpx) + "만 ";
      if (cwh) cwh.textContent = canvas.width + " × " + canvas.height + " px (CSS " + Math.round(rect.width) + "×" + Math.round(rect.height) + " × dpr " + Math.round(dpr() * 100) / 100 + ")";
    }
    qsa("[data-verdict]").forEach(function (v) { v.textContent = verdictText(sp.px); });
  }

  /* ---------------------------------------------------------- 장면 그리기 */
  var imgCache = {};   /* file → {img, fhd} */
  var sceneToken = 0;

  function loadImage(url) {
    return new Promise(function (resolve, reject) {
      var im = new Image();
      im.onload = function () { resolve(im); };
      im.onerror = function () { reject(new Error("scene load failed")); };
      im.src = url;
    });
  }

  function getScene(file) {
    var url = "/static/scenes/" + file;
    if (imgCache[file]) return imgCache[file].promise;
    var entry = {};
    entry.promise = loadImage(url).then(function (im) {
      /* 4K 원본을 실제로 1080p(1920×1080)로 리샘플링한다 */
      var fhd = document.createElement("canvas");
      fhd.width = 1920; fhd.height = 1080;
      var fx = fhd.getContext("2d");
      fx.imageSmoothingEnabled = true;
      fx.imageSmoothingQuality = "high";
      fx.drawImage(im, 0, 0, 1920, 1080);
      entry.img = im; entry.fhd = fhd;
      return entry;
    });
    imgCache[file] = entry;
    return entry.promise;
  }

  function fitCanvas() {
    if (!canvas) return null;
    var rect = canvas.getBoundingClientRect();
    var d = dpr();
    var w = Math.max(1, Math.round(rect.width * d));
    var h = Math.max(1, Math.round(rect.height * d));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    return { w: w, h: h };
  }

  function drawSide(side) {
    if (!canvas) return;
    var r = rounds[state.idx];
    if (!r) return;
    var entry = imgCache[r.scene_file];
    if (!entry || !entry.img) return;
    var isFourK = (r.fourk === side);
    var src = isFourK ? entry.img : entry.fhd;
    var sw = src.width || 3840, sh = src.height || 2160;
    var size = fitCanvas();
    var ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    /* 컨테이너 비율(390×220)에 맞춰 가운데를 잘라낸다 — 확대·축소 왜곡 없음 */
    var targetAspect = size.w / size.h;
    var cw = sw, ch = sw / targetAspect;
    if (ch > sh) { ch = sh; cw = sh * targetAspect; }
    var sx = (sw - cw) / 2, sy = (sh - ch) / 2;
    ctx.drawImage(src, sx, sy, cw, ch, 0, 0, size.w, size.h);
    canvas.setAttribute("data-side", side);
    canvas.setAttribute("data-fourk", isFourK ? "1" : "0");
    if (sideEl) sideEl.textContent = "지금: " + side;
  }

  function showSide(side) {
    state.side = side;
    drawSide(side);
  }

  function showRound(i) {
    state.idx = i;
    state.side = "A";
    state.sticky = null;
    var r = rounds[i];
    if (!r) return;
    if (roundEl) roundEl.textContent = (i + 1) + "/5";
    if (sideEl) sideEl.textContent = "지금: A";
    if (loadingEl) loadingEl.hidden = false;
    showSide("A");
    var token = ++sceneToken;
    getScene(r.scene_file).then(function () {
      if (token !== sceneToken) return;
      if (loadingEl) loadingEl.hidden = true;
      showSide(state.side);
      /* 다음 판 장면을 미리 받아 둔다 */
      var nx = rounds[i + 1];
      if (nx) { try { getScene(nx.scene_file); } catch (e) {} }
    }).catch(function () {
      if (token !== sceneToken) return;
      if (loadingEl) { loadingEl.hidden = false; loadingEl.textContent = "장면을 불러오지 못했어요 — 잠시 뒤 다시 열어 주세요."; }
    });
  }

  /* ---------------------------------------------------------- 꾹 누르기 / 토글 */
  function startHold() {
    if (state.done) return;
    state.holding = true;
    state.holdFrom = Date.now();
    showSide("B");
  }
  function endHold() {
    if (!state.holding) return;
    state.holding = false;
    var quick = Date.now() - state.holdFrom < 260;
    if (quick) {
      /* 짧은 탭·클릭 = A↔B 고정 토글 (마우스·키보드 보조) */
      var cur = state.sticky || "A";
      state.sticky = cur === "A" ? "B" : "A";
      showSide(state.sticky);
    } else {
      showSide(state.sticky || "A");
    }
  }

  if (canvas) {
    canvas.addEventListener("pointerdown", function (ev) { if (ev.button && ev.button !== 0) return; try { canvas.setPointerCapture(ev.pointerId); } catch (e) {} startHold(); });
    canvas.addEventListener("pointerup", function () { endHold(); });
    canvas.addEventListener("pointercancel", function () { state.holding = false; showSide(state.sticky || "A"); });
    canvas.addEventListener("contextmenu", function (ev) { ev.preventDefault(); });
    canvas.addEventListener("keydown", function (ev) {
      if (ev.key === " " || ev.key === "Enter") { ev.preventDefault(); if (!state.holding) startHold(); }
    });
    canvas.addEventListener("keyup", function (ev) {
      if (ev.key === " " || ev.key === "Enter") { ev.preventDefault(); endHold(); }
    });
  }

  /* ---------------------------------------------------------- 답 고르기 → 5판 뒤 결과 */
  function answer(choice) {
    if (state.done) return;
    var r = rounds[state.idx];
    if (!r) return;
    state.answers.push({ round: state.idx + 1, choice: choice, fourk: r.fourk, ok: choice === r.fourk });
    if (state.idx + 1 >= rounds.length) { finish(); return; }
    showRound(state.idx + 1);
  }
  ["a", "b"].forEach(function (k) {
    var btn = $("v8-ans-" + k);
    if (btn) btn.addEventListener("click", function () { answer(k.toUpperCase()); });
  });

  function scoreNow() {
    return state.answers.filter(function (a) { return a.ok; }).length;
  }

  function buildUrls(x) {
    var slot = currentSlot();
    var base = window.location.origin + "/?k=" + encodeURIComponent(seed) + "&s=" + x + "&dev=" + slot;
    return { share: base, tv: base };
  }

  function fillResult(x) {
    var sEl = $("v8-score"); if (sEl) sEl.textContent = String(x);
    var u = buildUrls(x);
    var line = "나는 5판 중 " + x + "판 맞혔습니다. 너는? " + u.share;
    var sl = $("v8-share-line"); if (sl) sl.textContent = line;
    var qurl = $("v8-qr-url"); if (qurl) qurl.textContent = u.tv;
    var qimg = $("v8-qr-img");
    if (qimg) qimg.src = "/qr.svg?d=" + encodeURIComponent(u.tv);
    renderPixels();
    renderScorecard();
    renderCumulative();
  }

  function finish() {
    state.done = true;
    var x = scoreNow();
    var slot = currentSlot();
    var store = loadStore();
    if (typeof store.scores[slot] !== "number" || x > store.scores[slot]) store.scores[slot] = x;
    store.plays = (store.plays || 0) + 1;
    store.total = (store.total || 0) + x;
    store.best = Math.max(store.best || 0, x);
    saveStore(store);
    fillResult(x);
    if (game) game.hidden = true;
    if (result) result.hidden = false;
    try {
      history.replaceState(null, "", "/?k=" + encodeURIComponent(seed) + "&s=" + x + "&dev=" + slot + "#result");
    } catch (e) {}
    window.scrollTo(0, 0);
  }

  function showResultFromParam(x) {
    state.done = true;
    fillResult(x);
    if (game) game.hidden = true;
    if (result) result.hidden = false;
  }

  /* ---------------------------------------------------------- 결과 화면 버튼 */
  function togglePanel(btn, panel) {
    if (!btn || !panel) return;
    var open = panel.hidden;
    panel.hidden = !open;
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  var lowBtn = $("v8-lowpath-btn"), lowPanel = $("v8-lowpath-panel");
  if (lowBtn) lowBtn.addEventListener("click", function () { togglePanel(lowBtn, lowPanel); });
  var qrBtn = $("v8-qr-btn"), qrPanel = $("v8-qr-panel");
  if (qrBtn) qrBtn.addEventListener("click", function () { togglePanel(qrBtn, qrPanel); });

  var shareBtn = $("v8-share-btn");
  if (shareBtn) shareBtn.addEventListener("click", function () {
    var line = ($("v8-share-line") || {}).textContent || "";
    var status = $("v8-action-status");
    function done(ok) {
      if (status) status.textContent = ok ? "복사됨 — 붙여넣기만 하면 됩니다." : "복사가 막혔어요. 아래 문장을 길게 눌러 직접 복사해 주세요.";
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(line.trim()).then(function () { done(true); }, function () { done(false); });
    } else {
      try {
        var ta = document.createElement("textarea");
        ta.value = line; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select();
        done(document.execCommand("copy"));
        document.body.removeChild(ta);
      } catch (e) { done(false); }
    }
  });

  var againBtn = $("v8-again-btn");
  if (againBtn) againBtn.addEventListener("click", function () {
    state.done = false; state.answers = []; state.idx = 0;
    /* 다시 풀 때는 이 기기 칸에 기록한다 (다른 화면에서 넘어온 dev= 는 무시) */
    DATA.dev = null;
    if (result) result.hidden = true;
    if (game) game.hidden = false;
    showRound(0);
    window.scrollTo(0, 0);
  });

  window.addEventListener("resize", function () {
    if (!state.done) showSide(state.side);
    else renderPixels();
  });

  /* ---------------------------------------------------------- 내가 쓰는 서비스 선택 (4K 웃돈 합계·절약액·.ics) */
  var mineForm = $("v8-mine");
  function mineChips() { return qsa("#v8-mine input[type=checkbox]"); }
  function mineUpdate(persist) {
    var chips = mineChips();
    if (!chips.length) return;
    var sel = chips.filter(function (c) { return c.checked; });
    chips.forEach(function (c) {
      var l = c.closest ? c.closest(".v8-chip") : null;
      if (l) l.classList.toggle("is-on", c.checked);
    });
    var sum = sel.reduce(function (a, c) { return a + (parseInt(c.getAttribute("data-diff"), 10) || 0); }, 0);
    var names = sel.map(function (c) { return c.value; });
    var el = $("v8-mine-sum");
    if (el) {
      if (!sel.length) {
        el.textContent = "아직 고른 서비스가 없습니다 — 위에서 쓰는 서비스를 고르면 4K 웃돈 월 합계·스탠다드로 낼 때 절약액·결제 전날 .ics 구독 목록이 바뀝니다.";
      } else {
        el.textContent = "고른 " + sel.length + "곳(" + names.join(" · ") + "): 4K 웃돈 월 합계 " + sum.toLocaleString("ko-KR") +
          "원 → 스탠다드로 낮추면 월 " + sum.toLocaleString("ko-KR") + "원 절약. 결제 전날 알림 .ics에 고른 구독이 담깁니다.";
      }
    }
    var keys = sel.map(function (c) {
      var hit = (DATA.services || []).filter(function (x) { return x.name === c.value; })[0];
      return hit ? hit.key : null;
    }).filter(Boolean);
    var ics = "/homework.ics?day=25" + keys.map(function (k) { return "&need=" + encodeURIComponent(k); }).join("");
    ["v8-ics-link", "v8-ics-mine"].forEach(function (id) { var a = $(id); if (a) a.href = ics; });
    if (persist) {
      try { localStorage.setItem("bokm-v8-mine", JSON.stringify(names)); } catch (e) {}
      try {
        var u = new URL(window.location.href);
        if (names.length) u.searchParams.set("mine", names.join(",")); else u.searchParams.delete("mine");
        history.replaceState(null, "", u.pathname + u.search + u.hash);
      } catch (e) {}
    }
  }
  if (mineForm) {
    mineChips().forEach(function (c) { c.addEventListener("change", function () { mineUpdate(true); }); });
    if (!/[?&]mine=/.test(window.location.search || "")) {
      try {
        var savedMine = JSON.parse(localStorage.getItem("bokm-v8-mine") || "[]");
        if (savedMine && savedMine.length) {
          mineChips().forEach(function (c) { if (savedMine.indexOf(c.value) >= 0) c.checked = true; });
        }
      } catch (e) {}
    }
    mineUpdate(false);
  }

  /* ---------------------------------------------------------- 상태 확인 (느린 응답 안내 포함) */
  var statusEl = $("live-status");
  if (statusEl && window.fetch) {
    var ctrl = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () {
      if (ctrl) ctrl.abort();
      statusEl.textContent = "응답이 늦어 저장된 스냅샷을 보여 드리고 있습니다. 잠시 뒤 다시 확인해 주세요.";
    }, 5000);
    fetch("/api/edition-status", ctrl ? { signal: ctrl.signal, cache: "no-store" } : { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        clearTimeout(timer);
        var base = "저장된 스냅샷: " + d.edition_week + " 주";
        if (d.live_error) statusEl.textContent = base + " · " + d.live_error + " (스냅샷으로 계속 동작)";
        else if (d.fourk) statusEl.textContent = base + " · GenRank.com 최신 주 " + (d.latest_api_week || d.edition_week) + " 확인 · 4K 언급 " + d.fourk.hits + "/" + d.fourk.responses + "편";
        else statusEl.textContent = base + " · 스냅샷으로 동작 중";
      })
      .catch(function () {
        clearTimeout(timer);
        statusEl.textContent = "상태를 확인하지 못했어요 — 저장된 스냅샷으로 계속 보여 드립니다.";
      });
  }

  /* ---------------------------------------------------------- 시작 */
  renderScorecard();
  renderCumulative();
  if (typeof DATA.score === "number") {
    showResultFromParam(DATA.score);
  } else if (rounds.length) {
    showRound(0);
  }
})();
