/* 구독 번들 재조합 — 브라우저 동작(최소).
   계산·화면은 전부 서버가 첫 HTML로 그린다(SSR). 여기서는 체크를 바꾸면 폼을 바로 제출해
   서버가 다시 계산한 결과를 받는 것, GenRank.com 연결 상태(last_checked), 링크 복사만 맡는다. */
(function () {
  "use strict";

  // ---------------------------------------------------------------- 폼: 체크를 바꾸면 바로 다시 계산
  var form = document.getElementById("bundle-form");
  if (form) {
    var timer = null;
    var submitSoon = function () {
      if (timer) clearTimeout(timer);
      timer = setTimeout(function () {
        if (typeof form.requestSubmit === "function") form.requestSubmit();
        else form.submit();
      }, 250);
    };
    Array.prototype.forEach.call(form.querySelectorAll('input[type="checkbox"], select'), function (el) {
      el.addEventListener("change", submitSoon);
    });
    form.addEventListener("submit", function () { if (timer) clearTimeout(timer); });
  }

  // ---------------------------------------------------------------- 결과 링크 복사
  var copyBtn = document.getElementById("copy-link");
  var statusEl = document.getElementById("sim-status");
  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var url = location.href.split("#")[0];
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () {
          if (statusEl) statusEl.textContent = "이 결과 주소를 복사했습니다. 주소만 열면 같은 계산이 그대로 열립니다.";
        }, function () {
          if (statusEl) statusEl.textContent = "주소를 복사하지 못했습니다. 주소창의 주소를 복사해 주세요: " + url;
        });
      } else if (statusEl) {
        statusEl.textContent = "주소를 직접 복사해 주세요: " + url;
      }
    });
  }

  // ---------------------------------------------------------------- ?demo=loading
  var demoBanner = document.getElementById("demo-banner");
  if (demoBanner && demoBanner.classList.contains("state-loading")) {
    setTimeout(function () {
      demoBanner.classList.add("is-done");
      demoBanner.setAttribute("role", "status");
      demoBanner.innerHTML = '<p class="state-kicker">상태 안내 · 불러오기 완료</p><p class="state-title">이번 주 측정을 불러왔습니다</p><p class="state-body">측정 주 ' +
        String((window.__GENRANK_WEEK__ || "")).replace(/[<>&]/g, "") + ' · 아래 내용은 저장된 스냅샷에서 바로 그린 것입니다. 페이지를 다시 열면 로딩 상태가 1초 안에 사라집니다.</p>';
    }, 1400);
  }

  // ---------------------------------------------------------------- GenRank.com 연결 상태 (last_checked)
  var inline = document.getElementById("genrank-status");
  var footer = document.getElementById("edition-status");
  if (window.fetch && (inline || footer)) {
    var ctl = window.AbortController ? new AbortController() : null;
    var kill = ctl ? setTimeout(function () { try { ctl.abort(); } catch (e) {} }, 6000) : null;
    fetch("/api/edition-status", { headers: { Accept: "application/json" }, signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (kill) clearTimeout(kill);
        if (!d) return;
        var parts = [];
        parts.push("GenRank.com 최신 확인(last_checked): " + (d.last_checked || d.edition_generated_at || "—"));
        if (d.latest_api_week) parts.push("최신 완료 주 " + d.latest_api_week);
        parts.push("저장 스냅샷 " + d.edition_week + " 주");
        if (d.cron_last_checked) parts.push("Cron 마지막 확인 " + d.cron_last_checked);
        if (d.stale) parts.push("새 측정 주가 올라왔습니다 — 다음 주간 갱신(Vercel Cron 매일 04:00 KST)에 반영됩니다");
        if (d.live_error) parts.push("실시간 확인 오류: " + d.live_error + " — 저장 스냅샷으로 계속 계산합니다");
        if (inline) inline.textContent = parts.join(" · ");
        if (footer) {
          footer.classList.toggle("is-stale", !!d.stale || !!d.live_error);
          footer.textContent = parts.join(" · ") + " · Vercel Cron /api/cron/weekly-edition 매일 04:00 KST";
        }
      })
      .catch(function () {
        if (kill) clearTimeout(kill);
        if (footer) {
          footer.classList.add("is-stale");
          footer.textContent = "GenRank.com 상태 확인이 느리거나 응답이 없어 저장된 스냅샷으로 계속 보여 드립니다.";
        }
      });
  }
})();
