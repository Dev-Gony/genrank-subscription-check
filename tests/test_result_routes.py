"""v8.2 서버가 그리는 결과 주소 /r/<score>-<w>x<h> · 실행 기능 6가지 · /ics · /card.svg · ?mine= 재계산."""
import calendar
import html as html_lib
import re
from datetime import date, datetime, timedelta, timezone

from genrank.edition import next_billing_date

KST = timezone(timedelta(hours=9))
GENRANK_Q = "https://www.genrank.com/ko-kr/q/"


def _result(client, path="/r/2-1179x2556?k=abc123"):
    r = client.get(path)
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def test_result_route_renders_server_side(client):
    html = _result(client)
    assert "5판 중 2판 맞혔습니다." in html
    assert "이 화면이 영상에 쓰는 화소" in html
    assert "1,179×2,556" in html or "1179×2556" in html
    assert "829만" in html
    assert "19%" in html and "18.75%" in html  # 찍어도 4판 이상 = 19%
    assert "36%" in html  # 3,013,524 / 8,294,400 = 36%
    assert "GenRank.com API 응답 원문으로 계산한 결과" in html
    tv = _result(client, "/r/4-3840x2160")
    assert "8,294,400" in tv or "8,294,400" in tv.replace(" ", "")
    assert "4K 화소를 받을 수 있음" in tv
    assert "4K 화면 시험" in tv or "3840×2160" in tv


def test_result_invalid_params_404(client):
    for path in ("/r/6-100x100", "/r/2-0x100", "/r/2-100x0", "/r/2-99999x100", "/r/x-100x100"):
        assert client.get(path).status_code == 404, path


def test_result_empty_state(flask_app, client):
    store = flask_app.config["EDITION_STORE"]
    saved = store["fourk"]
    store["fourk"] = {"totals": {"responses": 0}, "services": []}
    try:
        html = client.get("/r/2-1179x2556").get_data(as_text=True)
    finally:
        store["fourk"] = saved
    assert "아직 이 화면의 측정 결과를 만들 수 없습니다" in html
    assert 'href="/facts/3"' in html


def test_meta_unique_on_result_pages(client):
    a = _result(client, "/r/2-1179x2556")
    b = _result(client, "/r/4-3840x2160")
    ta = re.search(r"<title>(.*?)</title>", a).group(1)
    tb = re.search(r"<title>(.*?)</title>", b).group(1)
    assert ta != tb
    da = re.search(r'<meta name="description" content="([^"]+)"', a).group(1)
    db = re.search(r'<meta name="description" content="([^"]+)"', b).group(1)
    assert da != db
    oa = re.search(r'<meta property="og:image" content="([^"]+)"', a).group(1)
    ob = re.search(r'<meta property="og:image" content="([^"]+)"', b).group(1)
    assert oa != ob
    assert oa.endswith("/r/2-1179x2556/card.svg") and ob.endswith("/r/4-3840x2160/card.svg")


# ---------------------------------------------------------------- 실행 기능 1 — 스탠다드로 낮추기
def test_feature1_lower_to_standard_official_urls_and_3_steps(client):
    html = _result(client)
    # 웃돈이 붙는 4곳(넷플릭스·디즈니+·웨이브·티빙)은 공식 변경 URL + 3단계 경로
    for key, url in [("netflix", "https://www.netflix.com/kr/youraccount"),
                     ("disney-plus", "https://www.disneyplus.com/ko-kr/account"),
                     ("wavve", "https://www.wavve.com/my/voucher"),
                     ("tving", "https://www.tving.com/my")]:
        assert f'data-lowpath="{key}"' in html, key
        assert f'href="{url}"' in html, url
    assert html.count("스탠다드로 낮추기") == 4
    # 3단계 경로 (서비스 카드마다 step 1·2·3)
    blocks = re.findall(r'<p class="steps">(.*?)</p>', html, re.S)
    assert len(blocks) >= 4
    paid_blocks = [b for b in blocks if b.count('class="step"') == 3]
    assert len(paid_blocks) == 4
    assert all("1" in b and "2" in b and "3" in b for b in paid_blocks)
    assert "스탠다드(1080p·2대) 선택 → 변경 확인" in html
    # 웃돈 0곳은 '4K 웃돈 없음' 표시
    assert html.count(" — 4K 웃돈 없음.") == 3


# ---------------------------------------------------------------- 실행 기능 2 — /ics
def test_feature2_ics_link_and_calendar_response(client):
    html = _result(client)
    assert 'href="/ics/netflix?day=25"' in html
    r = client.get("/ics/netflix?day=25")
    assert r.status_code == 200
    assert r.mimetype == "text/calendar"
    assert "charset=utf-8" in r.headers["Content-Type"].lower()
    assert "attachment" in r.headers.get("Content-Disposition", "")
    body = r.get_data(as_text=True)
    assert body.startswith("BEGIN:VCALENDAR") and "END:VCALENDAR" in body
    assert "BEGIN:VEVENT" in body and "DTSTART;TZID=Asia/Seoul:" in body
    assert "T220000" in body  # 결제 전날 밤 10시
    assert "RRULE:FREQ=MONTHLY;BYMONTHDAY=" in body
    unfolded = body.replace("\r\n ", "").replace("\\,", ",")
    assert "넷플릭스" in unfolded
    assert "3,500원 아낍니다" in unfolded  # 월 3,500원 아낌
    assert "스탠다드" in unfolded
    assert "확인일 2026-12-23" in unfolded
    # 줄 길이 RFC 5545 (75옥텟 이하)
    for line in body.split("\r\n"):
        assert len(line.encode("utf-8")) <= 75, line
    # 날짜: 오늘 기준 다음 결제일 전날 22:00 KST
    today = datetime.now(KST).date()
    day = 25
    charge = next_billing_date(today, day)
    night = charge - timedelta(days=1)
    if night < today:
        nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        charge = next_billing_date(nxt, day)
        night = charge - timedelta(days=1)
    assert f"DTSTART;TZID=Asia/Seoul:{night.strftime('%Y%m%d')}T220000" in body


def test_ics_service_by_korean_name_and_unknown(client):
    r = client.get("/ics/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4?day=25")  # 넷플릭스
    assert r.status_code == 200 and r.mimetype == "text/calendar"
    r2 = client.get("/ics/tving?day=5")
    assert r2.status_code == 200
    body = r2.get_data(as_text=True)
    assert "BYMONTHDAY=5" in body
    assert "티빙" in body
    assert client.get("/ics/no-such-service").status_code == 404
    # day 범위 밖은 1~31로 다듬는다
    r3 = client.get("/ics/netflix?day=99")
    assert r3.status_code == 200 and "BYMONTHDAY=" in r3.get_data(as_text=True)
    r4 = client.get("/ics/netflix")
    assert r4.status_code == 200


# ---------------------------------------------------------------- 실행 기능 3 — sms:
def test_feature3_sms_link(client):
    html = _result(client)
    m = re.search(r'href="(sms:\?[^"]+)"', html)
    assert m, "sms: 링크가 없습니다"
    decoded = html_lib.unescape(m.group(1))
    assert decoded.startswith("sms:?&body=")
    from urllib.parse import unquote
    body = unquote(decoded[len("sms:?&body="):])
    assert "나는 5판 중 2판 맞혔습니다" in body
    assert "1179×2556" in body
    assert "https://" in body or "http://" in body
    assert "가족에게 보내기" in html


# ---------------------------------------------------------------- 실행 기능 4 — card.svg
def test_feature4_card_svg(client):
    html = _result(client)
    assert 'href="/r/2-1179x2556/card.svg"' in html
    r = client.get("/r/2-1179x2556/card.svg")
    assert r.status_code == 200
    assert r.mimetype == "image/svg+xml"
    svg = r.get_data(as_text=True)
    assert svg.startswith("<svg") and "viewBox=\"0 0 1200 630\"" in svg
    assert "5판 중 2판 맞혔습니다" in svg
    assert "1179×2556 화면 = 3,013,524 화소" in svg
    assert "출처: GenRank.com" in svg
    r2 = client.get("/r/4-3840x2160/card.svg")
    assert r2.status_code == 200 and "3840×2160 화면" in r2.get_data(as_text=True)
    assert client.get("/r/9-100x100/card.svg").status_code == 404


# ---------------------------------------------------------------- 실행 기능 5 — TV QR
def test_feature5_tv_qr(client):
    html = _result(client)
    m = re.search(r'<img id="r-qr-img" src="(/qr\.svg\?data=[^"]+)"', html)
    assert m, "QR 이미지가 없습니다"
    src = html_lib.unescape(m.group(1))
    r = client.get(src)
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    assert "<svg" in r.get_data(as_text=True)
    # QR이 담은 주소 = 같은 문제를 이어 풀 TV 링크 + 주소 글자
    assert "dev=tv" in html and "k=abc123" in html
    assert "TV에서 이어 풀기" in html
    assert 'width="200" height="200"' in html
    assert "http://localhost/?k=abc123&amp;dev=tv" in html or "http://localhost/?k=abc123&dev=tv" in html


# ---------------------------------------------------------------- 실행 기능 6 — 내가 내는 4K 요금제
def test_feature6_mine_form_and_server_recalculation(client):
    html = _result(client)
    fm = re.search(r'<form class="mine" id="mine-form" method="get" action="/r/2-1179x2556"', html)
    assert fm, "?mine= GET 폼이 없습니다"
    assert html.count('name="mine"') == 7
    for key in ("netflix", "disney-plus", "coupang-play", "wavve", "apple-tv", "tving", "youtube-premium"):
        assert f'name="mine" value="{key}"' in html
    assert "아직 고른 서비스가 없습니다" in html

    # 서버 재계산: 넷플릭스 3,500 + 디즈니+ 5,000 = 8,500/월 → 102,000/년
    r = client.get("/r/2-1179x2556?k=abc123&mine=netflix,disney")
    assert r.status_code == 200
    h2 = r.get_data(as_text=True)
    assert "고른 2곳(넷플릭스 · 디즈니+)" in h2
    assert "<strong>8,500원</strong>" in h2
    assert "<strong>102,000원</strong>" in h2
    assert 'value="netflix" data-diff="3500" checked' in h2
    assert 'value="disney-plus" data-diff="5000" checked' in h2
    assert "checked" not in re.search(r'name="mine" value="tving"[^>]*', h2).group(0)

    # 반복 파라미터(&mine=netflix&mine=tving)도 받는다: 3,500 + 3,500 = 7,000 → 84,000
    h3 = client.get("/r/2-1179x2556?k=abc123&mine=netflix&mine=tving").get_data(as_text=True)
    assert "<strong>7,000원</strong>" in h3 and "<strong>84,000원</strong>" in h3
    # 한글 이름도 받는다
    h4 = client.get("/r/2-1179x2556?k=abc123&mine=웨이브").get_data(as_text=True)
    assert "<strong>3,000원</strong>" in h4 and "<strong>36,000원</strong>" in h4
    # 모르는 값은 무시
    h5 = client.get("/r/2-1179x2556?k=abc123&mine=nope").get_data(as_text=True)
    assert "아직 고른 서비스가 없습니다" in h5


# ---------------------------------------------------------------- 서비스 카드 · GenRank 링크
def test_service_cards_each_have_genrank_link(client):
    html = _result(client)
    blocks = re.findall(r'<li class="svc"[^>]*>(.*?)</li>', html, re.S)
    assert len(blocks) == 7
    for b in blocks:
        urls = re.findall(r'href="(https://www\.genrank\.com/ko-kr/q/[^"]+)"', b)
        assert urls, b[:200]
        assert all(u.startswith(GENRANK_Q) for u in urls)
    # 모든 <li>에 GenRank 링크가 있어야 한다 (결과 페이지 규칙)
    all_li = re.findall(r"<li\b[^>]*>(.*?)</li>", html, re.S)
    assert all_li and all(GENRANK_Q in li for li in all_li)


def test_result_page_has_official_links_and_facts_link(client):
    html = _result(client)
    assert "https://help.netflix.com/ko/node/23927" in html
    assert "https://help.disneyplus.com/ko/article/disneyplus-data-usage" in html
    assert "https://www.wavve.com/customer/faq" in html
    assert "https://www.coupangplay.com/faq" in html
    assert "https://support.apple.com/ko-kr/119599" in html
    assert "https://www.tving.com/help/notice/145043" in html
    assert "https://support.google.com/youtube/answer/91449" in html
    assert 'href="/facts/3"' in html
    assert 'href="/weekly/"' in html and 'href="/how/"' in html and 'href="/s/"' in html
    # 다시 풀기 — 같은 시드 / 새 문제
    assert 'href="/?k=abc123#game"' in html
    assert 'href="/#game"' in html


def test_result_themes_and_weekly_block(client):
    html = _result(client)
    # 이번 주 새로 4K: 애플 TV+ · 웨이브 · 티빙 / 빠짐: 넷플릭스 · 쿠팡플레이
    assert "애플 TV+ · 웨이브 · 티빙" in html
    assert "넷플릭스 · 쿠팡플레이" in html
    assert "주간 변화" in html
    assert html.count("<tr") >= 9
