/* v7.3 「다녀오기 시계」 — 직접 다녀와 보기 링크를 누른 시각을 재서 돌아왔을 때 찍고,
   같은/다른/못 찾음 판정과 다녀온 기록을 이 휴대폰(localStorage)에만 쌓는다. 서버로 보내지 않는다. */
(function () {
  "use strict";
  var SESSION_KEY = "danyeowassseumnida-v7-trip";   /* 지금 나가 있는 한 번의 방문 {card_id, started_at} */
  var STORE_KEY = "danyeowassseumnida-v7-trips";    /* 이 휴대폰에 쌓인 기록 [{card_id, verdict, seconds, at}] */
  var VERDICT_LABEL = { same: "같은 값이었어요", different: "다른 값이었어요", missing: "못 찾았어요" };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function dur(sec) {
    sec = Math.max(0, Math.round(Number(sec) || 0));
    return Math.floor(sec / 60) + "분 " + (sec % 60) + "초";
  }
  function readStore() {
    try {
      var a = JSON.parse(localStorage.getItem(STORE_KEY) || "[]");
      return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
  }
  function writeStore(a) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(a)); } catch (e) {}
  }
  function readSession() {
    try { return JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null"); } catch (e) { return null; }
  }
  function writeSession(v) {
    try { sessionStorage.setItem(SESSION_KEY, JSON.stringify(v)); } catch (e) {}
  }
  function clearSession() {
    try { sessionStorage.removeItem(SESSION_KEY); } catch (e) {}
  }

  function currentCardId() {
    var box = $("#trip-return");
    if (box && box.getAttribute("data-card-id")) return box.getAttribute("data-card-id");
    var deck = $("#deck");
    if (deck && deck.getAttribute("data-card-id")) return deck.getAttribute("data-card-id");
    var card = $("#card");
    return (card && card.getAttribute("data-card-id")) || "";
  }
  function measuredSeconds() {
    var box = $("#trip-return");
    return box ? (parseInt(box.getAttribute("data-measured-seconds") || "0", 10) || 0) : 0;
  }

  /* 카드 아래 줄: "내가 다녀온 숙제 N건 · M분 (이 휴대폰에만 저장)" */
  function renderCount() {
    var el = $("#trip-count");
    if (!el) return;
    var rows = readStore();
    var total = 0;
    for (var i = 0; i < rows.length; i++) total += parseInt(rows[i].seconds, 10) || 0;
    el.textContent = "내가 다녀온 숙제 " + rows.length + "건 · " + Math.round(total / 60) + "분 (이 휴대폰에만 저장)";
  }

  /* 「직접 다녀와 보기 →」를 누르면 card_id와 시각(Date.now)을 sessionStorage에 둔다 */
  document.addEventListener("click", function (ev) {
    var t = ev.target;
    var a = t && t.closest ? t.closest("a[data-trip-link]") : null;
    if (!a) return;
    writeSession({ card_id: a.getAttribute("data-card-id") || currentCardId(), started_at: Date.now() });
  }, true);

  /* 돌아옴 감지 — visibilitychange · pageshow */
  function checkReturn() {
    if (document.visibilityState && document.visibilityState !== "visible") return;
    var s = readSession();
    if (!s || !s.started_at) return;
    var elapsed = Math.max(0, Math.round((Date.now() - s.started_at) / 1000));
    if (elapsed < 1) return;
    var line = $("#trip-return-line");
    if (line) {
      line.textContent = dur(elapsed) + " 만에 다녀오셨습니다. 우리는 " + dur(measuredSeconds()) +
        "가 걸렸고, AI는 이 일을 한 문장으로 넘겼습니다.";
    }
    var box = $("#trip-return");
    if (box) {
      box.setAttribute("data-elapsed-seconds", String(elapsed));
      box.classList.add("is-returned");
    }
    var status = $("#trip-verdict-status");
    if (status) status.textContent = "다녀온 시간이 찍혔습니다 — 본 값이 어땠는지 아래에서 골라 주세요.";
    clearSession();
  }
  document.addEventListener("visibilitychange", checkReturn);
  window.addEventListener("pageshow", checkReturn);

  /* 같은 값이었어요 / 다른 값이었어요 / 못 찾았어요 → localStorage 누적 + 카드 아래 줄 갱신 */
  function answer(verdict) {
    var box = $("#trip-return");
    var elapsed = box ? (parseInt(box.getAttribute("data-elapsed-seconds") || "0", 10) || 0) : 0;
    var cid = (box && box.getAttribute("data-card-id")) || currentCardId();
    var rows = readStore();
    rows.push({
      card_id: cid, verdict: verdict, seconds: elapsed || measuredSeconds(),
      at: new Date().toISOString()
    });
    writeStore(rows);
    renderCount();
    var status = $("#trip-verdict-status");
    if (status) {
      status.textContent = "‘" + (VERDICT_LABEL[verdict] || verdict) + "’로 이 휴대폰에 저장했습니다. 기록은 서버로 보내지 않습니다.";
    }
  }
  Array.prototype.forEach.call(document.querySelectorAll("[data-trip-verdict]"), function (btn) {
    btn.addEventListener("click", function () { answer(btn.getAttribute("data-trip-verdict")); });
  });

  /* 「문장 복사」 — navigator.clipboard → 막히면 선택 폴백 */
  function copyText(text, onDone) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { onDone(true); }, function () { onDone(fallbackCopy(text)); });
    } else {
      onDone(fallbackCopy(text));
    }
  }
  function fallbackCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, text.length);
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }
  var aiBtn = $("#copy-ai-sentence");
  if (aiBtn) {
    aiBtn.addEventListener("click", function () {
      var src = $(aiBtn.getAttribute("data-copy-ai") || "#ai-sentence");
      var text = src ? (src.value || src.textContent || "").trim() : "";
      var status = $("#ai-copy-status");
      copyText(text, function (ok) {
        if (status) status.textContent = ok
          ? "복사됨 — AI에게 붙여넣고 ‘이 값으로 다시 추천해 줘’라고 보내면 됩니다."
          : "복사가 막혔어요. 문장을 길게 눌러 직접 복사해 주세요.";
      });
    });
  }

  renderCount();
  checkReturn();
})();
