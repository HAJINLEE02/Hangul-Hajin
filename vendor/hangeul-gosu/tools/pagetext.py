# -*- coding: utf-8 -*-
"""렌더러가 만든 쪽 그림(svg)에서 쪽별 정보를 읽는다. autofit.py와 toc.py가 함께 쓴다.
머리말·쪽 번호처럼 본문 영역 밖에 있는 글은 빼고 읽는다(머리말의 낱말을 제목으로 잘못 찾지 않게)."""
import os, re, glob, zipfile
import svgtext
PX = 3.7795      # 1mm = 3.7795px(96dpi)
U = 283.465      # 1mm = 283.465 hwpunit
CAPTION_BIAS = 1.5   # 표 캡션 하나마다 렌더러가 한글보다 더 잡는 높이(mm). 한글 2022에서 1.5~1.7mm로 쟀다(refs/calibration.md)
NOTE_EXTRA = 1.0 # 각주가 있는 쪽에서 더 비워 두는 높이(mm). 한글 2022에서 각주 구분선의 자리가 렌더러와 0.5mm쯤 달라 여유를 둔다


def body_area(hwpx):
    """쪽 설정에서 본문 영역의 위·아래·왼쪽(mm)과 각주 구분선 위 간격(mm)을 읽는다."""
    s = zipfile.ZipFile(hwpx).read('Contents/section0.xml').decode('utf8')
    h = int(re.search(r'<hp:pagePr[^>]*height="(\d+)"', s).group(1))
    m = re.search(r'<hp:margin[^>]*/>', s).group(0)
    g = lambda k: int(re.search(k + r'="(\d+)"', m).group(1))
    a = re.search(r'<hp:footNotePr.*?aboveLine="(\d+)"', s, re.S)
    return (g('top') + g('header')) / U, (h - g('bottom') - g('footer')) / U, g('left') / U, (int(a.group(1)) / U if a else 3.0)


def page_infos(hwpx, d):
    """쪽마다 dict를 돌려준다.
    bottom: 내용이 끝나는 높이(mm, 본문 위에서부터)   text: 본문 글(빈칸 없음)   top: 본문 맨 위 50mm 안의 글
    note: 각주가 있으면 (각주 구분선 위 내용 높이, 채울 수 있는 높이), 없으면 None"""
    top, bot, left, above = body_area(hwpx)
    T, B, LEFT = top * PX, bot * PX, left * PX
    res = []
    for f in sorted(glob.glob(os.path.join(glob.escape(d), 'r*.svg'))):
        s = open(f, encoding='utf8').read(); body = s[s.find('</defs>'):]
        sep = None      # 각주 구분선: 왼쪽 여백에서 시작하는 40~61mm 가로선 가운데 가장 아래 것(그 아래에 글이 있어야 한다)
        for m in re.finditer(r'<line[^>]* x1="([0-9.]+)" y1="([0-9.]+)" x2="([0-9.]+)" y2="([0-9.]+)"', body):
            x1, y1, x2, y2 = (float(v) for v in m.groups())
            if abs(y1 - y2) < 0.1 and abs(x1 - LEFT) < 2 and 150 < x2 - x1 < 232 and T + (B - T) * 0.3 < y1 < B:
                sep = max(sep or 0, y1)
        ch = [(y, c) for _x, y, _fs, c in svgtext.chars(s) if T - 1 <= y <= B + 2]
        if sep and not any(y > sep for y, _ in ch): sep = None
        bott = bott_a = 0
        for y, _ in ch:
            if y < B: bott = max(bott, y + 2)
            if sep and y < sep - 1: bott_a = max(bott_a, y + 2)
        ends = []      # 글자 말고 그려진 것들의 아래 끝: 칸 바탕·그림, 표 선(글 아래에 빈 자리가 있는 칸은 선이 글보다 아래에 있다), 도형
        for m in re.finditer(r'<(?:rect|image)[^>]* y="([0-9.]+)"[^>]* height="([0-9.]+)"', body):
            if T <= float(m.group(1)): ends.append(float(m.group(1)) + float(m.group(2)))
        for m in re.finditer(r'<line[^>]* x1="([0-9.]+)" y1="([0-9.]+)" x2="([0-9.]+)" y2="([0-9.]+)"', body):
            if T <= min(float(m.group(2)), float(m.group(4))): ends.append(max(float(m.group(2)), float(m.group(4))))
        for m in re.finditer(r'<path[^>]* d="([^"]+)"', body):
            ys = [float(v) for v in re.findall(r'[ML]\s*[0-9.\-]+[ ,]([0-9.\-]+)', m.group(1))]
            if ys and T <= min(ys): ends.append(max(ys))
        for m in re.finditer(r'<(?:ellipse|circle)[^>]* cy="([0-9.]+)"[^>]* r[y]?="([0-9.]+)"', body):
            if T <= float(m.group(1)): ends.append(float(m.group(1)) + float(m.group(2)))
        for e in ends:
            if e <= B + 1: bott = max(bott, e)
            if sep and e < sep - 1: bott_a = max(bott_a, e)
        res.append({'bottom': round((bott - T) / PX, 1),
                    'text': re.sub(r'\s', '', ''.join(c for _y, c in ch)),
                    'top': re.sub(r'\s', '', ''.join(c for y, c in ch if y <= T + 50 * PX)),
                    'note': (round((bott_a - T) / PX, 1), round((sep - T) / PX - above - NOTE_EXTRA, 1)) if sep else None})
    return res, round(bot - top, 1)


def walk(texts, titles, start):
    """제목을 차례대로 쪽에서 찾는다(한 쪽 안에서도 앞에서 찾은 자리 뒤부터). 돌려주는 값: 제목별 쪽(0부터, 못 찾으면 None), 못 찾은 제목."""
    res, miss, p, pos = [], [], start, 0
    for t in titles:
        q, at = p, pos
        while q < len(texts):
            k = texts[q].find(t, at)
            if k < 0 and q == p and at:      # 같은 쪽 안에서는 글 순서가 그림 순서와 다를 수 있다(도형으로 그린 장 제목 등)
                k = texts[q].find(t)
            if k >= 0:
                p, pos = q, k + len(t); res.append(q); break
            q += 1; at = 0
        else:
            res.append(None); miss.append(t)
    return res, miss


def rows(svg, area=None):
    """쪽의 줄들(위에서 아래로, 빈칸 없음). area=(위, 아래)(mm)를 주면 본문 영역의 글만 본다(머리말에 장 제목이 들 수 있다)."""
    got, (top, bot) = {}, area or (0, 1e6)
    for x, y, _fs, c in svgtext.chars(svg):
        if top * PX - 1 <= y <= bot * PX + 2: got.setdefault(round(y), []).append((x, c))
    return [re.sub(r'\s', '', ''.join(c for _, c in sorted(got[y], key=lambda i: i[0]))) for y in sorted(got)]


def lone_titles(hwpx, d):
    """쪽의 맨 끝 줄이 「다음 문단과 함께」로 묶은 제목인 곳 [(쪽, 글)]. 한글은 그 줄을 다음 쪽으로 넘기지만 이 렌더러는 그 자리에 둔다."""
    from lxml import etree
    HP, z = '{http://www.hancom.co.kr/hwpml/2011/paragraph}', zipfile.ZipFile(hwpx)
    glued = {m.group(1) for m in re.finditer(r'<hh:paraPr id="(\d+)".*?</hh:paraPr>', z.read('Contents/header.xml').decode('utf8'), re.S) if 'keepWithNext="1"' in m.group()}
    said = lambda p: ' '.join(''.join(' '.join(t.itertext()) for t in p.iter(HP + 't')).split())      # 묶음 빈칸(nbSpace)은 빈칸으로
    titles = {re.sub(r'\s', '', said(p)): said(p) for p in etree.fromstring(z.read('Contents/section0.xml')).findall(HP + 'p') if p.get('paraPrIDRef') in glued}
    (top, bot), got = body_area(hwpx)[:2], []
    for i, (f, info) in enumerate(zip(sorted(glob.glob(os.path.join(glob.escape(d), 'r*.svg'))), page_infos(hwpx, d)[0][:-1])):
        s = open(f, encoding='utf8').read(); lines = rows(s, (top, bot))
        low = max((y for _x, y, _fs, _c in svgtext.chars(s) if top * PX - 1 <= y <= bot * PX + 2), default=0)
        name = next((said_ for t, said_ in titles.items() if lines and len(lines[-1]) > 1 and t.endswith(lines[-1])), '')
        if name and info['bottom'] - (low / PX - top) < 5: got.append((i + 1, name))      # 그 아래에 그림이 있으면 홀로 남은 것이 아니다
    return got


def place(texts, lines, heads, start):
    """제목마다 놓인 쪽(0부터, 못 찾으면 None)과 못 찾은 제목. 줄 전체가 제목과 같은 곳을 먼저 찾는다: 본문 속의 같은 낱말(「결과」)을 제목으로 보지 않게.
    그런 줄이 없으면(두 줄로 나뉜 제목, 도형 속 제목) 글에서 찾는다."""
    res, miss, p, at, last = [], [], start, 0, (start, 0)      # last: 글에서 찾을 때 앞 제목이 끝난 자리(쪽, 글자)
    for _, num, title in heads:
        t, n = re.sub(r'\s', '', title), re.sub(r'\s', '', str(num))
        forms = {t, n + t, f'{n}.{t}', f'{n}){t}'}
        hit = next(((q, i) for q in range(p, len(lines)) for i, s in enumerate(lines[q]) if s in forms and (q > p or i >= at)), None)
        if hit:
            p, at = hit[0], hit[1] + 1
            k = texts[p].find(t, last[1] if last[0] == p else 0); last = (p, k + len(t)) if k >= 0 else (p, last[1] if last[0] == p else 0)
            # 쪽 끝에 혼자 남은 제목은 한글에서 다음 쪽으로 넘어간다(「다음 문단과 함께」). rhwp는 이 설정을 따르지 않는다
            if p + 1 < len(lines) and all(re.fullmatch(r'-?\d+-?', s) for s in lines[p][at:]): p, at = p + 1, 0
        else:
            k, q = next(((k, q) for q in range(p, len(texts)) for k in [texts[q].find(t, last[1] if last[0] == q else 0)] if k >= 0), (0, None))
            if q is None: res.append(None); miss.append(title); continue
            if q > p: p, at = q, 0
            last = (q, k + len(t))
        res.append(p)
    return res, miss


def toc_span(texts, heads):
    """차례가 차지한 쪽 (처음, 끝)(0부터). 차례를 찾지 못하면 None."""
    titles = [re.sub(r'\s', '', h[2]) for h in heads]
    if not titles: return None
    first, _ = walk(texts, titles[:1], 0)
    if first[0] is None: return None
    inside, _ = walk(texts, titles, first[0])
    return first[0], max(x for x in inside if x is not None)
