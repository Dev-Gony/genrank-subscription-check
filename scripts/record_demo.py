#!/usr/bin/env python3
"""시연 영상 제작 — 배포된 사이트를 Playwright로 실제 조작해 녹화하고,
edge-tts 한국어 내레이션 + 타이틀/엔드 카드 + 하단 캡션을 ffmpeg로 합친다.

  LD_LIBRARY_PATH=/workspace/.libs/root/usr/lib/x86_64-linux-gnu python3 scripts/record_demo.py
출력: ../video/nae_gudok_demo.mp4 (1280×720, H.264/AAC)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from make_og import base as og_base, font  # noqa: E402

BASE = "https://nae-gudok-jeomgeom.vercel.app"
VDIR = ROOT.parent / "video"
RAW = VDIR / "raw"
SEG = VDIR / "seg"
EDGE = "/workspace/.local/bin/edge-tts"
VOICE = "ko-KR-SunHiNeural"

CURSOR_JS = """
(() => {
  if (window.__demoCursor) return; window.__demoCursor = true;
  const add = () => {
    const c = document.createElement('div');
    c.style.cssText = 'position:fixed;left:-100px;top:-100px;width:24px;height:24px;border-radius:50%;border:3px solid #C63B1D;background:rgba(198,59,27,.22);pointer-events:none;z-index:2147483647;transform:translate(-12px,-12px);box-shadow:0 0 0 2px rgba(243,238,228,.7)';
    document.body.appendChild(c);
    document.addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    document.addEventListener('mousedown', e => { c.style.width = '34px'; c.style.height = '34px'; c.style.transform = 'translate(-17px,-17px)'; }, true);
    document.addEventListener('mouseup', e => { c.style.width = '24px'; c.style.height = '24px'; c.style.transform = 'translate(-12px,-12px)'; }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();
"""

SEGMENTS = [
    {"id": "00_title", "kind": "card",
     "narration": "매달 카드 결제일 전날 밤. 내일 빠져나갈 구독료, 오늘 밤 십 분 안에 정리합니다. 내 구독 점검."},
    {"id": "01_home", "kind": "screen", "caption": "01 · 오늘 밤의 결제 예고 — 내일 빠져나갈 금액부터",
     "narration": "이천이십육 년 십이 월 이십일 일, 월요일 밤입니다. 내일 아침, 넷플릭스에서 만 삼천오백 원이 빠져나갑니다. 젠랭크 닷컴의 이번 주 측정으로 내 구독을 오늘 밤 점검합니다. 측정 주는 이천이십육 년 쉰두 번째 주, 십이 월 이십 일 측정입니다."},
    {"id": "02_decide", "kind": "screen", "caption": "02 · 유지·해지·갈아타기 — 아끼는 돈이 바로 계산",
     "narration": "넷플릭스를 해지로 고르면, 해지로 아끼는 돈이 월 만 삼천오백 원, 연 백육십이천 원으로 바로 계산됩니다. 유튜브 프리미엄은 갈아타기를 골라, 에이아이가 함께 부른 유튜브 뮤직으로 바꾸면 차액까지 더해집니다."},
    {"id": "03_plan", "kind": "screen", "caption": "03 · 내 구독표 — 결제일·요금을 고치면 D-day가 바뀐다",
     "narration": "내 구독표에서 결제일과 요금을 내 카드 명세서에 맞게 고치면, 디데이와 결제 전날 밤이 바로 바뀝니다. 스포티파이를 추가하면 유튜브 프리미엄과 겹친다고 경고하고, 음악 스트리밍이 세 개나 겹친다고 알려 줍니다."},
    {"id": "04_ai", "kind": "screen", "caption": "04 · AI 6곳의 호명 — 언급 횟수·순위 변화·대안·인용 출처",
     "narration": "이번 주 에이아이 여섯 곳이 내 구독을 어떻게 불렀을까요? 넷플릭스는 최근 네 주 동안 백예순여덟 번 중 백서른한 번, 여섯 곳 모두가 답변에 넣었습니다. 상세 화면에서 에이아이별 언급 횟수와 최근 네 주 순위, 함께 불린 대신 부를 서비스, 실제로 받은 질문과 인용 출처를 봅니다. 젠랭크 닷컴의 순위는 에이아이 답변 언급 기준이고, 품질 순위가 아닙니다."},
    {"id": "05_export", "kind": "screen", "caption": "05 · 체크리스트·결정 카드 PNG·결제일 캘린더(.ics)",
     "narration": "결제 전 십 분 체크리스트를 확인하고, 이번 달 결정 카드 피엔지엔지를 저장합니다. 결제일 전날 밤 열 시를 캘린더에 박아 두면, 다음 달에는 이 알림이 먼저 깨워 줍니다."},
    {"id": "06_question", "kind": "screen", "caption": "06 · 질문 페이지 — AI 6곳의 실제 답변과 인용 출처",
     "narration": "질문 페이지에서는 에이아이 여섯 곳이 실제로 받은 질문에 어떻게 답했는지, 어떤 서비스를 일 순위로 불렀는지 원문과 함께 볼 수 있습니다. 모든 데이터에는 출처 젠랭크 닷컴과 측정 주가 붙습니다."},
    {"id": "07_end", "kind": "card",
     "narration": "내 구독 점검. 결제일 전날 밤 십 분. 지금 열어 보세요."},
]


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def audio_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)]).stdout
    return float(json.loads(out)["format"]["duration"])


def make_title_cards() -> None:
    # 타이틀 카드
    img = og_base("젠랭크 공모전 2027 · 개발 트랙 · 참가 번호 0252",
                  "내 구독 점검 —\n결제일 전날 밤 10분",
                  "내일 빠져나갈 구독료, 오늘 밤 10분 안에 정리합니다.\nGenRank.com API v2 주간 측정 · 측정 주 2026-12-20 (2026-52주)",
                  "시연 영상 · AI TTS 내레이션")
    img.save(VDIR / "card_title.png")

    # 엔드 카드
    img = Image.new("RGB", (1280, 720), (243, 238, 228))
    d = ImageDraw.Draw(img)
    d.rectangle([30, 30, 1250, 690], outline=(26, 23, 20), width=3)
    d.text((80, 90), "내 구독 점검", font=font("/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf", 84), fill=(26, 23, 20))
    d.text((84, 200), "결제일 전날 밤 10분", font=font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 40), fill=(198, 59, 29))
    d.line([80, 280, 1200, 280], fill=(26, 23, 20), width=3)
    d.text((80, 320), "nae-gudok-jeomgeom.vercel.app", font=font("/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf", 54), fill=(26, 23, 20))
    d.text((80, 412), "GitHub  github.com/Dev-Gony/genrank-subscription-check", font=font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 30), fill=(87, 80, 74))
    d.text((80, 466), "내 구독표 · AI 6곳 언급률 · 대신 부르는 서비스 · 결제일 캘린더(.ics) · 결정 카드 PNG",
           font=font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 28), fill=(87, 80, 74))
    d.line([80, 574, 1200, 574], fill=(201, 190, 172), width=2)
    d.text((80, 598), "출처: GenRank.com  ·  측정 주 2026-12-20 (2026-52주)  ·  방법론 v7.2",
           font=font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 28), fill=(26, 23, 20))
    d.text((80, 640), "GenRank.com 공모전 2027 개발 트랙 출품작 · 만든 사람 김권이 (참가 번호 0252) · 구현·영상 제작에 AI 비서 Pickle(Claude)과 AI TTS 사용",
           font=font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 19), fill=(126, 118, 108))
    img.save(VDIR / "card_end.png")


def make_lower_third(text: str, out_path: Path) -> None:
    img = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf", 27)
    tw = int(d.textlength(text, font=f))
    x, y = 40, 720 - 68
    d.rectangle([x, y, x + tw + 36, y + 48], fill=(26, 23, 20, 235))
    d.text((x + 18, y + 8), text, font=f, fill=(243, 238, 228, 255))
    img.save(out_path)


def gen_audio() -> dict[str, float]:
    dur = {}
    for s in SEGMENTS:
        p = VDIR / f"{s['id']}.mp3"
        run([EDGE, "--voice", VOICE, "--rate=+4%", "--text", s["narration"], "--write-media", str(p)])
        dur[s["id"]] = audio_duration(p)
    return dur


class Clock:
    def __init__(self, dur: float):
        self.t0 = time.time()
        self.dur = dur

    def at(self, frac: float) -> None:
        target = self.t0 + self.dur * frac
        now = time.time()
        if target > now:
            time.sleep(target - now)

    def finish(self, extra: float = 0.5) -> None:
        target = self.t0 + self.dur + extra
        now = time.time()
        if target > now:
            time.sleep(target - now)


def smooth_scroll(page, selector: str, wait: float = 1.3) -> None:
    page.evaluate("(sel) => { const el = document.querySelector(sel); if (el) el.scrollIntoView({behavior:'smooth', block:'start'}); }", selector)
    page.wait_for_timeout(int(wait * 1000))


def record_segments(durations: dict[str, float]) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    info = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--lang=ko-KR"])

        def new_page(name: str):
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=str(RAW),
                                      record_video_size={"width": 1280, "height": 720}, locale="ko-KR")
            page = ctx.new_page()
            page.add_init_script(CURSOR_JS)
            return ctx, page

        def close_ctx(ctx, page, name: str) -> None:
            page.close()
            ctx.close()
            vid = page.video.path()
            target = RAW / f"{name}.webm"
            if Path(vid) != target:
                shutil.move(vid, target)
            info[name] = str(target)

        # 01 홈
        ctx, page = new_page("01_home")
        c = Clock(durations["01_home"])
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_timeout(600)
        c.at(0.16)
        page.mouse.move(640, 300)
        page.mouse.wheel(0, 260)
        page.wait_for_timeout(700)
        smooth_scroll(page, "#tonight")
        c.at(0.46)
        page.mouse.move(360, 360); page.wait_for_timeout(500)
        page.mouse.move(520, 450); page.wait_for_timeout(700)
        c.at(0.70)
        smooth_scroll(page, "#ledger", 1.2)
        c.finish(0.4)
        close_ctx(ctx, page, "01_home")

        # 02 결정
        ctx, page = new_page("02_decide")
        c = Clock(durations["02_decide"])
        page.goto(BASE + "/", wait_until="networkidle")
        smooth_scroll(page, "#tonight", 1.0)
        c.at(0.12)
        page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').click()
        page.wait_for_timeout(900)
        c.at(0.40)
        page.locator('#due-list .due-row[data-id="youtube-premium"] button[data-v="swap"]').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.locator('#due-list .due-row[data-id="youtube-premium"] button[data-v="swap"]').click()
        page.wait_for_timeout(900)
        c.at(0.62)
        page.locator('#due-list .due-row[data-id="youtube-premium"] select[data-act="target"]').select_option("youtube-music")
        page.wait_for_timeout(500)
        c.at(0.76)
        smooth_scroll(page, "#ledger", 1.2)
        page.mouse.move(330, 520); page.wait_for_timeout(600); page.mouse.move(430, 540)
        plan_url = page.url
        c.finish(0.4)
        close_ctx(ctx, page, "02_decide")

        # 03 내 구독표
        ctx, page = new_page("03_plan")
        c = Clock(durations["03_plan"])
        page.goto(plan_url, wait_until="networkidle")
        smooth_scroll(page, "#plan", 1.1)
        c.at(0.14)
        page.locator('#plan-editor select[data-id="chatgpt-plus"]').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.locator('#plan-editor select[data-id="chatgpt-plus"]').select_option("21")
        page.wait_for_timeout(900)
        c.at(0.40)
        page.locator("#picker summary").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.locator("#picker summary").click()
        page.wait_for_timeout(700)
        pick = page.locator('#picker input[data-key="spotify"]')
        pick.scroll_into_view_if_needed(); page.wait_for_timeout(300)
        c.at(0.56)
        with page.expect_navigation(wait_until="networkidle"):
            pick.check()
        page.wait_for_timeout(600)
        c.at(0.70)
        page.locator("#overlaps").scroll_into_view_if_needed()
        page.wait_for_timeout(900)
        page.mouse.move(400, 420); page.wait_for_timeout(700); page.mouse.move(560, 500)
        plan_url3 = page.url
        c.finish(0.4)
        close_ctx(ctx, page, "03_plan")

        # 04 AI 호명 + 상세
        ctx, page = new_page("04_ai")
        c = Clock(durations["04_ai"])
        page.goto(plan_url3, wait_until="networkidle")
        smooth_scroll(page, "#ai", 1.2)
        c.at(0.14)
        page.locator('#ai-thermo .thermo[data-id="netflix"] .six-bars').scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.mouse.move(700, 380); page.wait_for_timeout(600); page.mouse.move(900, 380); page.wait_for_timeout(900)
        c.at(0.32)
        page.locator('#ai-thermo .thermo[data-id="netflix"] a.thermo-name').click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)
        c.at(0.44)
        smooth_scroll(page, "#ai-detail", 1.2)
        page.mouse.move(420, 420); page.wait_for_timeout(800); page.mouse.move(560, 520)
        c.at(0.58)
        smooth_scroll(page, "#rank-trend", 1.1)
        c.at(0.68)
        smooth_scroll(page, "#alternatives", 1.2)
        page.mouse.move(520, 420); page.wait_for_timeout(700)
        c.at(0.82)
        smooth_scroll(page, "#questions", 1.2)
        c.at(0.90)
        smooth_scroll(page, "#sources", 1.0)
        token = page.evaluate("() => new URL(location.href).searchParams.get('p')")
        c.finish(0.4)
        close_ctx(ctx, page, "04_ai")

        # 05 체크리스트·카드·캘린더
        ctx, page = new_page("05_export")
        c = Clock(durations["05_export"])
        page.goto(BASE + "/?p=" + token + "#checklist", wait_until="networkidle")
        page.wait_for_timeout(700)
        c.at(0.12)
        chk = page.locator('#checklist-list input[data-key="statement"]')
        chk.scroll_into_view_if_needed(); page.wait_for_timeout(300)
        chk.check(); page.wait_for_timeout(700)
        c.at(0.32)
        page.locator('#checklist-list input[data-key="calendar"]').check()
        page.wait_for_timeout(500)
        page.locator("#card-btn").scroll_into_view_if_needed(); page.wait_for_timeout(300)
        c.at(0.48)
        page.locator("#card-btn").click()
        page.wait_for_selector("#card-preview:not([hidden])", timeout=8000)
        page.wait_for_timeout(900)
        c.at(0.64)
        smooth_scroll(page, "#card-preview", 1.1)
        page.mouse.move(380, 430); page.wait_for_timeout(700)
        c.at(0.80)
        page.locator("#ics-link").scroll_into_view_if_needed(); page.wait_for_timeout(500)
        page.mouse.move(300, 430); page.wait_for_timeout(800)
        page.locator("#ics-link").hover(); page.wait_for_timeout(600)
        c.finish(0.4)
        close_ctx(ctx, page, "05_export")

        # 06 질문 페이지
        ctx, page = new_page("06_question")
        c = Clock(durations["06_question"])
        page.goto(BASE + "/q/video-streaming-apps-ko/", wait_until="networkidle")
        page.wait_for_timeout(600)
        c.at(0.14)
        page.mouse.wheel(0, 220); page.wait_for_timeout(700)
        smooth_scroll(page, "#answers", 1.2)
        c.at(0.38)
        page.mouse.move(480, 420); page.wait_for_timeout(700); page.mouse.move(620, 540); page.wait_for_timeout(800)
        c.at(0.60)
        page.mouse.wheel(0, 520); page.wait_for_timeout(1200)
        c.at(0.76)
        page.mouse.wheel(0, 520); page.wait_for_timeout(1200)
        c.at(0.88)
        page.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior:'smooth'})")
        page.wait_for_timeout(1200)
        c.finish(0.4)
        close_ctx(ctx, page, "06_question")

        browser.close()
    return info


def build_video(durations: dict[str, float], raw: dict) -> Path:
    SEG.mkdir(parents=True, exist_ok=True)
    parts = []
    for s in SEGMENTS:
        sid = s["id"]
        audio = VDIR / f"{sid}.mp3"
        out = SEG / f"{sid}.mp4"
        if s["kind"] == "card":
            card = VDIR / ("card_title.png" if sid.startswith("00") else "card_end.png")
            run(["ffmpeg", "-y", "-loop", "1", "-i", str(card), "-i", str(audio),
                 "-filter_complex", "[0:v]scale=1280:720,fps=30,format=yuv420p[v]",
                 "-map", "[v]", "-map", "1:a", "-shortest", "-tune", "stillimage",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(out)])
        else:
            lower = SEG / f"{sid}_lower.png"
            make_lower_third(s["caption"], lower)
            run(["ffmpeg", "-y", "-i", raw[sid], "-i", str(audio), "-i", str(lower),
                 "-filter_complex",
                 "[0:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=30,format=yuv420p[base];"
                 "[base][2:v]overlay=0:0[v0];[v0]tpad=stop_mode=clone:stop_duration=40[v]",
                 "-map", "[v]", "-map", "1:a", "-shortest",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(out)])
        parts.append(out)
    lst = SEG / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    final = VDIR / "nae_gudok_demo.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(final)])
    return final


def main() -> None:
    VDIR.mkdir(parents=True, exist_ok=True)
    make_title_cards()
    print("1) 내레이션 생성 (edge-tts)…")
    durations = gen_audio()
    print("   ", {k: round(v, 1) for k, v in durations.items()}, "총", round(sum(durations.values()), 1), "초")
    print("2) 화면 녹화 (Playwright)…")
    raw = record_segments(durations)
    print("3) 합성 (ffmpeg)…")
    final = build_video(durations, raw)
    dur = audio_duration(final)
    print(f"완성: {final} ({dur:.1f}초, {final.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
