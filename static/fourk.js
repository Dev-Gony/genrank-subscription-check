/* 보이는 만큼만 — 다섯 판 (v8.2)
   첫 사진은 HTML <img>로 먼저 그려지고, 스크립트가 로드되면 캔버스로 향상한다(캔버스 = CSS 크기 × devicePixelRatio,
   4K 장면 3840×2160 또는 그 1080p 리샘플링을 1:1 가운데 크롭해 그린다. 해상도만 다르다). */
(function () {
  "use strict";
  var dataEl = document.getElementById("v8-data");
  if (!dataEl) return;
  var data;
  try { data = JSON.parse(dataEl.textContent); } catch (e) { return; }
  if (!data || !data.rounds || !data.rounds.length) return;

  var img = document.getElementById("v8-photo-img");
  var canvas = document.getElementById("v8-canvas");
  var roundEl = document.getElementById("v8-round");
  var sideEl = document.getElementById("v8-side");
  var guideEl = document.getElementById("v8-guide");
  var btnA = document.getElementById("v8-ans-a");
  var btnB = document.getElementById("v8-ans-b");
  var loadingEl = document.getElementById("v8-photo-loading");
  var liveEl = document.getElementById("live-status");
  var photo = document.getElementById("v8-photo");
  var ctx = canvas && canvas.getContext ? canvas.getContext("2d") : null;

  var rounds = data.rounds;
  var idx = 0;
  var score = 0;
  var busy = false;
  var shown = "A";           // 지금 그려진 쪽 (A 또는 B)
  var fourkSide = "A";       // 이번 판에서 4K인 쪽
  var cache = {};            // 경로 → HTMLImageElement
  var downscaleCache = {};   // 경로 → 1920×1080 OffscreenCanvas/캔버스

  function setSideLabel(s) { if (sideEl) sideEl.textContent = "지금: " + s; }
  function setRoundLabel(n) { if (roundEl) roundEl.textContent = n + "/" + rounds.length; }

  function loadImage(src) {
    if (cache[src]) return Promise.resolve(cache[src]);
    var p = new Promise(function (resolve, reject) {
      var im = new Image();
      im.decoding = "async";
      im.onload = function () { cache[src] = im; resolve(im); };
      im.onerror = function () { reject(new Error("scene load failed: " + src)); };
      im.src = src;
    });
    cache[src] = p;
    return p;
  }

  function getDownscaled(src, im) {
    if (downscaleCache[src]) return downscaleCache[src];
    var oc = document.createElement("canvas");
    oc.width = 1920; oc.height = 1080;
    var c = oc.getContext("2d");
    c.imageSmoothingEnabled = true;
    c.imageSmoothingQuality = "high";
    c.drawImage(im, 0, 0, 3840, 2160, 0, 0, 1920, 1080); // 4K 원본을 1080p로 리샘플링 (B)
    downscaleCache[src] = oc;
    return oc;
  }

  function draw(side, im) {
    if (!ctx) return;
    var dpr = window.devicePixelRatio || 1;
    var rect = photo ? photo.getBoundingClientRect() : { width: 390, height: 220 };
    var W = Math.max(1, Math.round(rect.width * dpr));
    var H = Math.max(1, Math.round(rect.height * dpr));
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.clearRect(0, 0, W, H);
    var srcW, srcH, source;
    if (side === "A") { // 4K 원본
      srcW = 3840; srcH = 2160; source = im;
    } else {            // 1080p 리샘플링
      srcW = 1920; srcH = 1080; source = getDownscaled(im.src, im);
    }
    if (W <= srcW && H <= srcH) {
      // 1:1 가운데 크롭 — 화면 1화소에 원본 1화소를 그대로 그린다
      var sx = Math.floor((srcW - W) / 2), sy = Math.floor((srcH - H) / 2);
      ctx.drawImage(source, sx, sy, W, H, 0, 0, W, H);
    } else {
      // 화면이 원본보다 큰 경우(예: 4K TV 3840×2160): 원본 전체를 화면에 맞춰 그린다
      ctx.drawImage(source, 0, 0, srcW, srcH, 0, 0, W, H);
    }
    shown = side;
    setSideLabel(side);
  }

  function showRound(i) {
    idx = i;
    var r = rounds[i];
    fourkSide = r.fourk === "B" ? "B" : "A";
    setRoundLabel(i + 1);
    if (img) {
      img.src = r.scene_file ? (data.sceneBase + r.scene_file) : img.src;
      img.alt = r.alt || img.alt;
    }
    var url = data.sceneBase + r.scene_file;
    if (loadingEl) loadingEl.hidden = false;
    loadImage(url).then(function (im) {
      if (loadingEl) loadingEl.hidden = true;
      if (photo) photo.setAttribute("data-scene", String(r.scene));
      draw("A", im); // 새 판은 A부터 — 꾹 누르면 B
    }).catch(function () {
      if (loadingEl) loadingEl.textContent = "장면을 불러오지 못했습니다 — 버튼은 그대로 쓸 수 있습니다";
    });
  }

  function peekB() {
    var r = rounds[idx];
    var url = data.sceneBase + r.scene_file;
    var p = cache[url];
    if (!p) return;
    if (p.then) { Promise.resolve(p).then(function (im) { draw("B", im); }); }
    else { draw("B", p); } // 캐시에 이미 불러온 Image가 들어 있다
  }
  function releaseB() {
    var r = rounds[idx];
    var url = data.sceneBase + r.scene_file;
    var p = cache[url];
    if (!p) return;
    if (p.then) { Promise.resolve(p).then(function (im) { draw("A", im); }); }
    else { draw("A", p); }
  }

  function finish() {
    var dpr = window.devicePixelRatio || 1;
    var w = Math.round((window.screen ? window.screen.width : window.innerWidth) * dpr);
    var h = Math.round((window.screen ? window.screen.height : window.innerHeight) * dpr);
    if (!w || !h) { w = Math.round(window.innerWidth * dpr); h = Math.round(window.innerHeight * dpr); }
    var q = data.seed ? ("?k=" + encodeURIComponent(data.seed)) : "";
    window.location.href = (data.resultBase || "/r") + "/" + score + "-" + w + "x" + h + q;
  }

  function answer(side) {
    if (busy) return;
    busy = true;
    var r = rounds[idx];
    if (side === r.fourk) score++;
    if (idx + 1 >= rounds.length) {
      window.setTimeout(finish, 180);
      return;
    }
    window.setTimeout(function () {
      busy = false;
      showRound(idx + 1);
    }, 140);
  }

  // ---- 캔버스 향상 (스크립트가 없으면 <img>와 alt가 그대로 보인다) ----
  if (canvas && ctx) {
    canvas.hidden = false;
    canvas.style.position = "absolute";
    canvas.style.inset = "0";
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    if (img) img.style.position = "absolute";
    if (img) img.style.inset = "0";

    // 꾹 누르면 B, 떼면 A
    canvas.addEventListener("pointerdown", function (ev) {
      ev.preventDefault();
      if (canvas.setPointerCapture) { try { canvas.setPointerCapture(ev.pointerId); } catch (e) {} }
      peekB();
    });
    ["pointerup", "pointercancel", "pointerleave"].forEach(function (t) {
      canvas.addEventListener(t, function () { releaseB(); });
    });
    canvas.addEventListener("contextmenu", function (ev) { ev.preventDefault(); });
    canvas.addEventListener("keydown", function (ev) {
      if (ev.key === " " || ev.key === "Spacebar") { ev.preventDefault(); peekB(); }
      if (ev.key === "a" || ev.key === "A") answer("A");
      if (ev.key === "b" || ev.key === "B") answer("B");
    });
    canvas.addEventListener("keyup", function (ev) {
      if (ev.key === " " || ev.key === "Spacebar") releaseB();
    });
  }

  if (btnA) btnA.addEventListener("click", function () { answer("A"); });
  if (btnB) btnB.addEventListener("click", function () { answer("B"); });
  window.addEventListener("resize", function () {
    var r = rounds[idx]; if (!r) return;
    var p = cache[data.sceneBase + r.scene_file];
    if (!p) return;
    if (p.then) { Promise.resolve(p).then(function (im) { draw(shown, im); }); }
    else { draw(shown, p); }
  });

  showRound(0);

  // ---- 최신 주 확인 (6초 넘으면 저장 스냅샷으로 계속) ----
  if (liveEl && window.fetch) {
    var ctl = window.AbortController ? new AbortController() : null;
    var timer = window.setTimeout(function () { if (ctl) ctl.abort(); }, 6000);
    fetch("/api/edition-status", { signal: ctl ? ctl.signal : undefined, headers: { "Accept": "application/json" } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("bad status")); })
      .then(function (d) {
        window.clearTimeout(timer);
        if (d && d.latest_api_week) {
          if (d.stale) {
            liveEl.textContent = "GenRank.com 최신 완료 주는 " + d.latest_api_week + " — 저장 스냅샷(" + d.edition_week + ")보다 새 주가 있습니다. /weekly/ 에서 다시 계산된 기록을 확인하세요.";
          } else {
            liveEl.textContent = "GenRank.com 최신 완료 주 " + d.latest_api_week + " 확인 · 저장 스냅샷과 같습니다(" + d.edition_week + "). 확인 " + (d.last_checked || "").slice(11, 16) + " KST";
          }
        } else {
          liveEl.textContent = "저장된 스냅샷(" + (d && d.edition_week ? d.edition_week : "최근") + ")으로 보여 드리고 있습니다 · GenRank.com 실시간 확인: " + ((d && d.live_error) || "응답 없음") + " · 6초 뒤 스냅샷으로 계속";
        }
      })
      .catch(function () {
        window.clearTimeout(timer);
        liveEl.textContent = "GenRank.com 응답이 오지 않아 저장된 스냅샷으로 계속 보여 드립니다(문제 5판·출처 링크는 그대로 동작).";
      });
  }
})();
