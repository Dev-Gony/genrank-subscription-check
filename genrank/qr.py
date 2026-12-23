"""로컬 QR 코드 생성 (외부 서비스 호출 없음 · 순수 파이썬).

바이트 모드 · 오류 정정 L · 버전 1~5(최대 106바이트) — 공유 링크·TV 링크처럼 짧은 주소만 쓴다.
`qr_svg(text)` → SVG 문자열, `qr_matrix(text)` → 0/1 2차원 배열.
표준(ISO/IEC 18004)의 리드-솔로몬·마스크 배치를 그대로 구현했고 tests/test_v8.py 와
Playwright 실측에서 실제 디코더(zxing)로 읽히는지 확인한다.
"""
from __future__ import annotations

# 버전별 (크기, 데이터 코드워드, 오류정정 코드워드) — EC level L, 블록 1개
_VERSIONS = [
    (1, 19, 7),
    (2, 34, 10),
    (3, 55, 15),
    (4, 80, 20),
    (5, 108, 26),
]
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30]}

# GF(256) — QR 표준 다항식 0x11D
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(n: int) -> list[int]:
    poly = [1]
    for i in range(n):
        nxt = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        poly = nxt
    return poly


def _rs_encode(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = [0] * ec_len
    for d in data:
        factor = d ^ rem[0]
        rem = rem[1:] + [0]
        for i in range(ec_len):
            rem[i] ^= _gf_mul(gen[i + 1], factor)
    return rem


def _format_bits(ec_bits: int, mask: int) -> int:
    data = (ec_bits << 3) | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((0x537 if (rem >> 9) & 1 else 0))
    bits = ((data << 10) | (rem & 0x3FF)) ^ 0x5412
    return bits


def _choose_version(nbytes: int) -> tuple[int, int, int]:
    for v, data_cw, ec_cw in _VERSIONS:
        header_bits = 4 + (8 if v < 10 else 16)
        if nbytes * 8 + header_bits <= data_cw * 8:
            return v, data_cw, ec_cw
    raise ValueError("QR 코드로 담기엔 주소가 깁니다 (최대 106바이트)")


def _encode_data(payload: bytes, data_cw: int, version: int) -> list[int]:
    bits: list[int] = []

    def put(val: int, length: int) -> None:
        for i in range(length - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(0b0100, 4)                      # 바이트 모드
    put(len(payload), 8 if version < 10 else 16)
    for b in payload:
        put(b, 8)
    capacity = data_cw * 8
    put(0, min(4, capacity - len(bits)))   # 종료자
    while len(bits) % 8:
        bits.append(0)
    codewords = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        codewords.append(v)
    pad = [0xEC, 0x11]
    i = 0
    while len(codewords) < data_cw:
        codewords.append(pad[i % 2])
        i += 1
    return codewords


def _matrix_for(data_cw: list[int], ec_cw: list[int], version: int, mask: int) -> list[list[int]]:
    size = 17 + 4 * version
    ec = _rs_encode(data_cw, ec_cw)
    codewords = data_cw + ec
    bits: list[int] = []
    for cw in codewords:
        for i in range(7, -1, -1):
            bits.append((cw >> i) & 1)

    grid = [[0] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def set_fn(x: int, y: int, val: int) -> None:
        if 0 <= x < size and 0 <= y < size:
            grid[y][x] = val
            fixed[y][x] = True

    # 파인더 패턴 + 분리 흰 칸
    for cx, cy in ((0, 0), (size - 7, 0), (0, size - 7)):
        for dy in range(-1, 8):
            for dx in range(-1, 8):
                x, y = cx + dx, cy + dy
                if not (0 <= x < size and 0 <= y < size):
                    continue
                inside = 0 <= dx <= 6 and 0 <= dy <= 6
                edge = inside and (dx in (0, 6) or dy in (0, 6))
                core = inside and 2 <= dx <= 4 and 2 <= dy <= 4
                set_fn(x, y, 1 if (edge or core) else 0)
    # 타이밍 패턴
    for i in range(size):
        if not fixed[6][i]:
            set_fn(i, 6, 1 if i % 2 == 0 else 0)
        if not fixed[i][6]:
            set_fn(6, i, 1 if i % 2 == 0 else 0)
    # 정렬 패턴
    centers = _ALIGN.get(version, [])
    for cy in centers:
        for cx in centers:
            if (cx, cy) in ((6, 6), (6, size - 7), (size - 7, 6)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    dark = max(abs(dx), abs(dy)) != 1
                    set_fn(cx + dx, cy + dy, 1 if dark else 0)
    # 다크 모듈 + 포맷 자리 예약
    set_fn(8, size - 8, 1)
    for i in range(9):
        if i != 6:
            fixed[8][i] = True
            fixed[i][8] = True
    for i in range(8):
        fixed[8][size - 1 - i] = True
        fixed[size - 1 - i][8] = True

    # 데이터 비트 배치 (오른쪽 아래 → 위로 두 칸씩 지그재그, 6열 건너뜀)
    bi = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for c in (col, col - 1):
                if not fixed[row][c]:
                    bit = bits[bi] if bi < len(bits) else 0
                    bi += 1
                    mask_apply = _mask_bit(mask, c, row)
                    grid[row][c] = bit ^ (1 if mask_apply else 0)
        col -= 2
        upward = not upward

    # 포맷 정보 (EC level L = 01)
    fmt = _format_bits(0b01, mask)
    for i in range(15):
        b = (fmt >> i) & 1
        # 왼쪽 위 세로·가로
        if i < 6:
            grid[i][8] = b
        elif i == 6:
            grid[7][8] = b
        elif i == 7:
            grid[8][8] = b
        elif i == 8:
            grid[8][7] = b
        else:
            grid[8][14 - i] = b
    for i in range(15):
        b = (fmt >> i) & 1
        if i < 8:
            grid[8][size - 1 - i] = b
        else:
            grid[size - 15 + i][8] = b
    return grid


def _mask_bit(mask: int, x: int, y: int) -> bool:
    if mask == 0:
        return (x + y) % 2 == 0
    if mask == 1:
        return y % 2 == 0
    if mask == 2:
        return x % 3 == 0
    if mask == 3:
        return (x + y) % 3 == 0
    if mask == 4:
        return (x // 3 + y // 2) % 2 == 0
    if mask == 5:
        return (x * y) % 2 + (x * y) % 3 == 0
    if mask == 6:
        return ((x * y) % 2 + (x * y) % 3) % 2 == 0
    return ((x + y) % 2 + (x * y) % 3) % 2 == 0


def _penalty(grid: list[list[int]]) -> int:
    n = len(grid)
    score = 0
    # 규칙 1: 같은 색 5칸 이상
    for line in list(grid) + [list(col) for col in zip(*grid)]:
        run = 1
        for i in range(1, n):
            if line[i] == line[i - 1]:
                run += 1
            else:
                if run >= 5:
                    score += 3 + run - 5
                run = 1
        if run >= 5:
            score += 3 + run - 5
    # 규칙 2: 2×2 같은 색
    for y in range(n - 1):
        for x in range(n - 1):
            c = grid[y][x]
            if c == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1]:
                score += 3
    # 규칙 3: 10111010000 / 00001011101 패턴
    p1 = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    p2 = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for line in list(grid) + [list(col) for col in zip(*grid)]:
        for i in range(n - 10):
            seg = line[i:i + 11]
            if seg == p1 or seg == p2:
                score += 40
    # 규칙 4: 검은 칸 비율
    dark = sum(sum(r) for r in grid)
    pct = dark * 100 / (n * n)
    score += int(abs(pct - 50) // 5) * 10
    return score


def qr_matrix(text: str) -> list[list[int]]:
    payload = str(text).encode("utf-8")
    version, data_cw, ec_cw = _choose_version(len(payload))
    data = _encode_data(payload, data_cw, version)
    best, best_score = None, None
    for mask in range(8):
        g = _matrix_for(data, ec_cw, version, mask)
        sc = _penalty(g)
        if best_score is None or sc < best_score:
            best, best_score = g, sc
    return best


def qr_svg(text: str, module: int = 8, margin: int = 4, dark: str = "#1A1714", light: str = "#FFFFFF") -> str:
    """QR 코드 SVG (외부 서비스 없이 서버에서 바로 생성)."""
    g = qr_matrix(text)
    n = len(g)
    size = (n + margin * 2) * module
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
        f'role="img" aria-label="QR 코드: {text.replace("&", "&amp;").replace(chr(34), "&quot;").replace("<", "&lt;")}">',
        f'<rect width="{size}" height="{size}" fill="{light}"/>',
        f'<g fill="{dark}">',
    ]
    for y, row in enumerate(g):
        x = 0
        while x < n:
            if row[x]:
                x0 = x
                while x < n and row[x]:
                    x += 1
                parts.append(f'<rect x="{(x0 + margin) * module}" y="{(y + margin) * module}" '
                             f'width="{(x - x0) * module}" height="{module}"/>')
            else:
                x += 1
    parts.append("</g></svg>")
    return "".join(parts)
