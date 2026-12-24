/* v7 「다녀왔습니다」 — 숙제 카드 넘기기 · 내 구독 저장/복원 · 한 줄 공유 복사 · 상태 확인 */
(function () {
  "use strict";
  var KEY = "danyeowassseumnida-v7";

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  /* ---------------------------------------------------------- 숙제 카드 덱 */
  var dataEl = document.getElementById("deck-data");
  if (dataEl) {
    var cards = [];
    try { cards = JSON.parse(dataEl.textContent || "[]"); } catch (e) { cards = []; }
    var i = 0;
    var deck = document.getElementById("deck");
    var no = document.getElementById("deck-no");
    var quote = document.getElementById("deck-quote");
    var quoteText = document.getElementById("deck-quote-text");
    var quoteModel = document.getElementById("deck-quote-model");
    var quoteLink = document.getElementById("deck-quote-link");
    var said = document.getElementById("deck-said");
    var stamp = document.getElementById("deck-stamp");
    var note = document.getElementById("deck-note");
    var srcLink = document.getElementById("deck-src-link");
    var grLink = document.getElementById("deck-gr-link");
    var localLink = document.getElementById("deck-local-link");
    var detail = document.getElementById("deck-detail");
    var metaTag = deck ? $(".v7-tag", deck) : null;
    var metaModel = deck ? $(".v7-model", deck) : null;
    var metaQ = deck ? $(".v7-q", deck) : null;
    var srcDT = deck ? $(".v7-src div dd", deck) : null;

    function renderCard(idx) {
      if (!cards.length) return;
      var c = cards[((idx % cards.length) + cards.length) % cards.length];
      i = idx;
      if (no) no.textContent = "숙제 " + (i + 1) + " / " + cards.length;
      if (quoteText) quoteText.textContent = "“" + c.quote + "”";
      else if (quote) quote.textContent = "“" + c.quote + "”";
      if (quoteModel) quoteModel.textContent = c.model_short || "";
      if (quoteLink) quoteLink.href = c.genrank_url || "#";
      if (said) {
        said.innerHTML = "";
        if (c.verdict_class === "diff") {
          said.appendChild(document.createTextNode("AI는 "));
          var s = document.createElement("strong"); s.textContent = c.said_label || ""; said.appendChild(s);
          said.appendChild(document.createTextNode("이라고 했습니다 → 공식 " + (c.actual_label || "") + " " + (c.actual_text || "")));
        } else if (c.verdict_class === "ok") {
          said.appendChild(document.createTextNode("AI는 "));
          var s2 = document.createElement("strong"); s2.textContent = c.said_label || ""; said.appendChild(s2);
          said.appendChild(document.createTextNode("이라고 했습니다 → 공식 " + (c.actual_label || "") + " " + (c.actual_text || "")));
        } else {
          said.appendChild(document.createTextNode("AI는 ‘직접 확인’을 넘겼습니다 → 공식 "));
          var s3 = document.createElement("strong"); s3.textContent = c.actual_text || "요금표"; said.appendChild(s3);
          said.appendChild(document.createTextNode(" 확인"));
        }
      }
      if (stamp) {
        stamp.className = "v7-stamp v7-stamp-" + (c.verdict_class || "req");
        stamp.innerHTML = "";
        var h = document.createElement("span"); h.className = "v7-stamp-head"; h.textContent = c.stamp_headline || "";
        var d = document.createElement("span"); d.className = "v7-stamp-detail"; d.textContent = c.stamp_detail || "";
        stamp.appendChild(h); stamp.appendChild(d);
      }
      if (note) note.textContent = c.note || "";
      var todo = document.getElementById("deck-todo");
      if (todo) {
        todo.innerHTML = "";
        var strong = document.createElement("strong");
        strong.textContent = "지금 할 일: ";
        todo.appendChild(strong);
        if (c.cancel_path) {
          todo.appendChild(document.createTextNode((c.service_name || "") + " " + (c.cancel_where || "") + " 해지 경로 — " + c.cancel_path + " (약 " + (c.cancel_clicks || 4) + "클릭). " + (c.cancel_trap || "") + " "));
        }
        var a = document.createElement("a");
        a.href = (c.source && c.source.url) || "#";
        a.target = "_blank"; a.rel = "noopener";
        a.id = "deck-trip-link";
        a.setAttribute("data-trip-link", "");
        a.setAttribute("data-card-id", c.id || "");
        a.textContent = "직접 다녀와 보기 →";
        todo.appendChild(a);
      }
      var tripGo = document.getElementById("deck-trip-go");
      if (tripGo) {
        tripGo.href = (c.source && c.source.url) || "#";
        tripGo.setAttribute("data-card-id", c.id || "");
      }
      /* v7.3 — 카드를 넘기면 그 카드의 실측 기록 줄·돌아옴 블록·AI에게 돌려줄 문장도 같이 바뀐다 */
      var tripEl = document.getElementById("deck-trip");
      var tripLine = document.getElementById("deck-trip-line");
      var tripNoteEl = document.getElementById("deck-trip-note");
      if (tripEl && tripLine) {
        if (c.trip_line) {
          tripLine.textContent = c.trip_line;
          tripEl.style.display = "";
          if (tripNoteEl) tripNoteEl.textContent = c.trip_note ? "다녀와 보니: " + c.trip_note : "";
        } else {
          tripEl.style.display = "none";
        }
      }
      var tripSeconds = parseInt(c.trip_seconds, 10) || 0;
      var retBox = document.getElementById("trip-return");
      if (retBox) {
        retBox.setAttribute("data-card-id", c.id || "");
        retBox.setAttribute("data-measured-seconds", String(tripSeconds));
        retBox.removeAttribute("data-elapsed-seconds");
        retBox.classList.remove("is-returned");
      }
      var retLine = document.getElementById("trip-return-line");
      if (retLine) {
        retLine.textContent = "견본: " + Math.floor(tripSeconds / 60) + "분 " + (tripSeconds % 60) + "초 만에 다녀옴";
      }
      var aiInput = document.getElementById("ai-sentence");
      if (aiInput && typeof c.ai_sentence === "string") {
        if (aiInput.tagName === "INPUT" || aiInput.tagName === "TEXTAREA") aiInput.value = c.ai_sentence;
        else aiInput.textContent = c.ai_sentence;
      }
      var aiBox = document.getElementById("ai-return");
      if (aiBox) aiBox.style.display = c.ai_sentence ? "" : "none";
      if (srcLink && c.source) { srcLink.textContent = (c.source.name || "공식 출처") + " ↗"; srcLink.href = c.source.url || "#"; }
      if (grLink) grLink.href = c.genrank_url || "#";
      if (localLink) localLink.href = c.local_url || "#";
      if (detail) detail.href = c.card_url || "#";
      if (metaTag) metaTag.textContent = c.request_kind || (c.verdict_class === "diff" ? "다른 가격" : (c.verdict_class === "ok" ? "맞음" : "확인 요청"));
      if (metaModel) metaModel.textContent = c.model_short || "";
      if (metaQ) metaQ.textContent = "“" + (c.question || "") + "”";
      if (deck) deck.className = "v7-card v7-card-" + (c.verdict_class || "req");
      if (window.history && window.history.replaceState) {
        try { window.history.replaceState(null, "", "/?card=" + encodeURIComponent(c.id) + "#top"); } catch (e) {}
      }
    }

    var nextBtn = document.getElementById("next-card");
    if (nextBtn) nextBtn.addEventListener("click", function () { renderCard(i + 1); });
    if (cards.length > 1) {
      document.addEventListener("keydown", function (ev) {
        if (ev.key === "ArrowRight") renderCard(i + 1);
        if (ev.key === "ArrowLeft") renderCard(i - 1);
      });
    }
  }

  /* ---------------------------------------------------------- 내 구독 저장 */
  function checkedNeeds() {
    return $all('input[name="need"]:checked').map(function (x) { return x.value; });
  }
  function syncChips() {
    $all('.chip input[data-need]').forEach(function (cb) {
      var label = cb.closest(".chip");
      if (label) label.classList.toggle("is-on", cb.checked);
    });
  }
  $all('.chip input[data-need]').forEach(function (cb) { cb.addEventListener("change", syncChips); });
  syncChips();

  function saveSelection() {
    var needs = checkedNeeds();
    var dayEl = document.getElementById("day-select");
    var day = dayEl ? parseInt(dayEl.value, 10) || 25 : 25;
    var payload = { needs: needs, day: day, saved_at: new Date().toISOString() };
    try { localStorage.setItem(KEY, JSON.stringify(payload)); } catch (e) {}
    var when = new Date().toLocaleString("ko-KR", { month: "long", day: "numeric", hour: "2-digit", minute: "2-digit" });
    var msg = needs.length
      ? "이 브라우저에 저장됨 · 구독 " + needs.length + "개 · " + when + " — 다음에 열면 그대로 복원됩니다."
      : "고른 구독이 없어 빈 목록으로 저장했습니다. 구독을 고르고 다시 저장해 주세요.";
    ["save-status", "mine-save-status"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.textContent = msg;
    });
    return payload;
  }
  ["save-needs", "save-mine"].forEach(function (id) {
    var b = document.getElementById(id);
    if (b) b.addEventListener("click", saveSelection);
  });

  /* 저장해 둔 선택이 있으면, 주소에 선택이 없는 첫 방문에서 자동 복원 */
  (function restore() {
    var q = window.location.search || "";
    if (/[?&](go|need|card)=/.test(q)) return;
    var raw = null;
    try { raw = localStorage.getItem(KEY); } catch (e) { raw = null; }
    if (!raw) return;
    try {
      var saved = JSON.parse(raw);
      if (saved && saved.needs && saved.needs.length) {
        var parts = ["go=1"].concat(saved.needs.map(function (n) { return "need=" + encodeURIComponent(n); }));
        if (saved.day) parts.push("day=" + encodeURIComponent(saved.day));
        window.location.replace("/?" + parts.join("&") + "#mine");
      }
    } catch (e) {}
  })();

  /* ---------------------------------------------------------- 한 줄 공유 복사 */
  $all("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var src = $(btn.getAttribute("data-copy"));
      var text = src ? (src.textContent || "").trim() : "";
      var status = document.getElementById("copy-status");
      function done(ok) {
        if (status) status.textContent = ok ? "복사됨 — 붙여넣기만 하면 됩니다." : "복사가 막혔어요. 문장을 길게 눌러 직접 복사해 주세요.";
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
      } else {
        try {
          var ta = document.createElement("textarea");
          ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
          document.body.appendChild(ta); ta.select();
          done(document.execCommand("copy"));
          document.body.removeChild(ta);
        } catch (e) { done(false); }
      }
    });
  });

  /* ---------------------------------------------------------- 상태 확인 (느린 응답 안내 포함) */
  var statusEl = document.getElementById("edition-status");
  var liveEl = document.getElementById("live-status");
  function setLive(text) {
    if (liveEl) liveEl.textContent = text;
    if (statusEl) statusEl.textContent = text;
  }
  if ((statusEl || liveEl) && window.fetch) {
    var ctrl = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () {
      if (ctrl) ctrl.abort();
      setLive("응답이 늦어 저장된 스냅샷을 보여 드리고 있습니다. 잠시 뒤 다시 확인해 주세요.");
    }, 5000);
    fetch("/api/edition-status", ctrl ? { signal: ctrl.signal, cache: "no-store" } : { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        clearTimeout(timer);
        var base = "저장된 스냅샷: " + d.edition_week + " 주";
        if (d.live_error) setLive(base + " · " + d.live_error + " (스냅샷으로 계속 동작)");
        else if (d.latest_api_week) setLive(base + " · GenRank.com 최신 주 " + d.latest_api_week + " 확인 · 숙제 카드 " + (d.homework ? d.homework.cards : "—") + "장");
        else setLive(base + " · 스냅샷으로 동작 중");
      })
      .catch(function () {
        clearTimeout(timer);
        setLive("상태를 확인하지 못했어요 — 저장된 스냅샷으로 계속 보여 드립니다.");
      });
  }
})();
