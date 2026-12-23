"""v8.2 디자인 규칙 — CSS·템플릿·사진 alt 를 테스트로 강제한다."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")
TEMPLATES = sorted((ROOT / "templates").glob("*.html"))

EMOJI = re.compile(
    "[" "\U0001F000-\U0001FAFF" "\u2600-\u27BF" "\u2B00-\u2BFF" "\uFE0F" "\u200D" "]"
)


def test_css_has_no_gradient_or_box_shadow():
    assert "gradient(" not in CSS
    assert "box-shadow" not in CSS
    lowered = CSS.lower()
    assert "linear-gradient" not in lowered and "radial-gradient" not in lowered


def test_css_layout_rules_present():
    assert "aspect-ratio: 16 / 9" in CSS
    assert "width: 100%" in CSS
    assert "min-height: 56px" in CSS
    assert "@media (max-width: 360px)" in CSS
    assert "@media (min-width: 720px)" in CSS
    assert "@media (min-width: 1024px)" in CSS
    assert "@media (orientation: landscape)" in CSS
    assert "object-fit: cover" in CSS


def test_css_font_sizes_not_too_small():
    sizes = [float(x) for x in re.findall(r"font-size:\s*([0-9.]+)px", CSS)]
    assert sizes, "px 글자 크기 규칙이 있어야 한다"
    assert min(sizes) >= 11, min(sizes)


def test_templates_have_no_emoji():
    for t in TEMPLATES:
        text = t.read_text(encoding="utf-8")
        hits = EMOJI.findall(text)
        assert not hits, (t.name, hits[:5])
    assert not EMOJI.findall(CSS)


def test_home_template_ssr_img_and_canvas():
    home = (ROOT / "templates" / "home_v8.html").read_text(encoding="utf-8")
    m = re.search(r'<img id="v8-photo-img"[^>]*>', home)
    assert m
    tag = m.group(0)
    assert 'width="1280"' in tag and 'height="720"' in tag and "alt=" in tag
    # 이미지가 캔버스보다 먼저(SSR) 온다 — JS가 로드되면 캔버스로 향상
    assert home.index("v8-photo-img") < home.index("v8-canvas")
    assert "fourk.js" in home


def test_templates_use_real_links_and_forms():
    result = (ROOT / "templates" / "result_v8.html").read_text(encoding="utf-8")
    assert "<form" in result and 'method="get"' in result
    assert "sms_href" in result
    assert "ics/" in result
    assert "card_svg_url" in result
    assert "qr_url" in result
    assert "change_url" in result
    # 모든 서비스 카드 <li>에 GenRank 질문 링크
    assert "s.genrank_url" in result


def test_no_legacy_bundle_templates():
    names = {t.name for t in TEMPLATES}
    for gone in ("cards.html", "card.html", "home.html", "home_v7.html", "sub.html", "cat.html", "_findings.html"):
        assert gone not in names, gone
    for need in ("home_v8.html", "result_v8.html", "fact.html", "how.html", "weekly.html", "service.html", "services.html"):
        assert need in names, need
