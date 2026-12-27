"""hwpx 양식의 칸을 채우고 서명을 넣는 엔진. 채우기의 입구는 hwpx_form.py다(값 파일의 뜻은 guide/values.md).

사용:
  hangul.py inspect 양식 [--full]        표·칸 좌표와 칸 안 문단을 한 줄씩 본다(--full: 자르지 않음)
  hangul.py sign 입력.hwpx 결과.hwpx 서명.png [--anchor "(인)"] [--near "신청인"] [--nth 2] [--after] [--height-mm 8]

sign: anchor 글 바로 앞에 서명 그림(PNG)을 글자처럼 넣는다(--after면 바로 뒤). 비율을 지킨다.
anchor가 문서에 여러 곳이면 넣지 않고 자리 목록을 보인다. --near(같은 문단의 글)나 --nth(목록의 번호)로 고른다.

안전장치: 입력과 출력이 같거나 이미 있는 파일이면 멈춘다. 임시 파일에 다 쓴 뒤 바꿔 넣는다.
그림·체크박스·누름틀이 든 칸의 overwrite는 멈춘다(지워지거나 깨지므로).

이름표 찾기: 공백을 무시하고 칸 글이 같으면 찾는다("학번 / 재적학기"와 "학번 /재적학기"는 같다). 앞부분만 같으면 멈추고 알린다.

칸에 넣는 규칙:
- 값은 줄바꿈으로 문단을 나눈다. 칸의 빈 문단을 앞에서부터 하나씩 채우고, 모자라면 문단을 더 만든다.
  남는 빈 문단과 글이 있는 문단(확인란 등)은 그대로 둔다.
- "overwrite": true 는 칸의 문단을 모두 지우고 쓴다. 지운 안내문을 표준 오류로 찍는다(제출 요건이 들었을 수 있다). 안내문(색 글씨·기울임)만 든 본문 칸에 쓴다.
  확인란·서명란처럼 남겨야 할 글이 같은 칸에 있으면 쓰지 않는다.
- 본문 칸 찾기: inspect에서 「본문 칸 후보. 앞 제목: …」으로 표시된 1×1 표가 그 제목의 본문 칸이다.
  「틀 표」로 표시된 칸은 양식 전체를 감싼 칸이다. 채우지 않는다(그 안의 제목 줄 등은 replace로 바꾼다).
- 양식의 예시 글 모양(기울임, 검정이 아닌 색)은 넣지 않는다. 같은 글꼴·크기의 검은 보통 글씨 사본을 만들어 쓴다.
- 가운데 맞춤 칸에 여러 줄이나 긴 글(40자 초과)을 넣으면 왼쪽 맞춤 사본을 쓰고, 칸의 세로 맞춤을 위로 바꾼다.
- 줄 배치 캐시(linesegarray)는 고친 칸과 그 바깥 틀의 것만 지운다(kit.settle). 한글이 다시 계산한다.
- 새 글자·문단 모양은 목록 맨 끝에 붙인다(가운데 끼우면 한글이 뒤 번호를 밀려 읽는다).
"""
import copy, json, os, re, sys, zipfile
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, my_info

HP = 'http://www.hancom.co.kr/hwpml/2011/paragraph'
HH = 'http://www.hancom.co.kr/hwpml/2011/head'
P, RUN, T, TBL, TC = (f'{{{HP}}}{n}' for n in ('p', 'run', 't', 'tbl', 'tc'))
norm = lambda s: re.sub(r'\s+', '', s or '')


def t_text(t):
    """<hp:t> 하나의 글. 안에 든 탭·줄 바꿈·묶음 빈칸은 하나마다 빈칸 한 자로 읽는다(엔진 B와 같게 세야 inspect가 보인 글을 replace_once가 찾는다)."""
    return (t.text or '') + ''.join(' ' + (c.tail or '') for c in t)


def ptext(p):
    """문단의 글(안에 든 표의 글은 빼고)."""
    return ''.join(t_text(t) for r in p.findall(RUN) for t in r.findall(T))


PAGE = ('header', 'footer', 'pageNum', 'pageNumCtrl', 'pageHiding', 'newNum', 'colPr')      # 쪽에 딸린 것. 칸의 글과 상관없고, 글을 바꿔도 남긴다
KIND = {'pic': '그림', 'checkBtn': '체크박스', 'radioBtn': '라디오 단추', 'comboBox': '콤보 상자', 'edit': '입력 상자', 'btn': '단추', 'equation': '수식',
        'compose': '겹친 글자', 'fieldBegin': '누름틀', 'fieldEnd': '누름틀', 'footNote': '각주', 'endNote': '미주', 'bookmark': '책갈피'}


def objects(p):
    """문단에 든 개체의 이름. 이런 문단은 빈 문단으로 세지 않고 글을 덮어쓰지 않는다. 글·표·쪽 설정은 뺀다. 모르는 것은 도형으로 본다."""
    out = []
    for c in p.findall(RUN + '/*'):
        n = etree.QName(c).localname
        if n == 'ctrl':
            out += ['메모' if k.get('type') == 'MEMO' else KIND.get(etree.QName(k).localname, '개체') for k in c if etree.QName(k).localname not in PAGE]
        elif n not in ('t', 'tbl', 'secPr'): out.append(KIND.get(n, '도형'))
    return list(dict.fromkeys(out))


def has_pic(p):
    return bool(objects(p))


def aside(p):
    """본문이 아닌 곳(머리말·꼬리말·각주·미주·캡션)의 문단인가."""
    return any(etree.QName(a).localname in ('header', 'footer', 'footNote', 'endNote', 'caption') for a in p.iterancestors())


def cell_paras(tc):
    sub = tc.find(f'{{{HP}}}subList')
    return [] if sub is None else sub.findall(P)


def tables(sec):
    """문서 순서대로 [(번호, 표, [(열, 행, 열폭, 칸)])]. 번호는 표 안의 표도 함께 센다."""
    out = []
    for i, tbl in enumerate(sec.iter(TBL)):
        cells = []
        for tc in tbl.findall(f'{{{HP}}}tr/{TC}'):
            a, sp = tc.find(f'{{{HP}}}cellAddr'), tc.find(f'{{{HP}}}cellSpan')
            cells.append((int(a.get('colAddr')), int(a.get('rowAddr')), int(sp.get('colSpan')), tc))
        out.append((i, tbl, cells))
    return out


def cell_text(tc):
    return '\n'.join(ptext(p) for p in cell_paras(tc))


def find_cell(sec, item):
    tabs = tables(sec)
    if 'cell' in item:
        m = re.fullmatch(r'T(\d+):C(\d+):R(\d+)', item['cell'])
        if not m: raise SystemExit(f"좌표 모양이 틀림(T표:C열:R행): {item['cell']}")
        t, c, r = map(int, m.groups())
        for col, row, _, tc in tabs[t][2] if t < len(tabs) else []:
            if (col, row) == (c, r): return tc
        raise SystemExit(f"칸이 없음: {item['cell']}")
    want, hits, near = norm(item['label']), [], []
    for i, _, cells in tabs:
        for col, row, span, tc in cells:
            text = norm(cell_text(tc))
            if not text.startswith(want): continue
            right = [x for x in cells if x[1] == row and x[0] == col + span]
            if text == want: hits += [x[3] for x in right[:1]]
            else: near.append(f"{my_info.cut(cell_text(tc).strip(), 40)!r}(T{i}:C{col}:R{row})")
    n = item.get('nth')
    if not hits:
        raise SystemExit(f"이름 칸을 못 찾음: {item['label']}" + (f"\n  앞부분만 같은 칸: {', '.join(near[:6])}\n  맞는 칸이면 label에 그 칸의 글을 그대로 쓰거나, 채울 칸의 좌표를 cell로 준다" if near else ''))
    if len(hits) > 1 and not n: raise SystemExit(f"이름 칸이 {len(hits)}번 나옴. nth(몇 번째)를 준다: {item['label']}")
    if n and n > len(hits): raise SystemExit(f"이름 칸은 {len(hits)}번뿐인데 nth가 {n}임: {item['label']}")
    return hits[(n or 1) - 1]


def struck(char):
    """글자 모양에 취소선이 있는지. 빈칸에 이런 모양이 걸린 양식이 있다(그대로 채우면 값에 취소선이 그어진다)."""
    return any(s.get('shape', 'NONE') not in ('NONE', '3D') for s in char.findall(f'{{{HH}}}strikeout'))


class Styles:
    """header.xml의 글자·문단 모양. 필요한 사본을 목록 끝에 붙인다."""
    def __init__(self, head):
        self.cp = head.find(f'.//{{{HH}}}charProperties'); self.pp = head.find(f'.//{{{HH}}}paraProperties')
        self.cache = {}

    def _append(self, lst, src, edit, key):
        if key not in self.cache:
            new = copy.deepcopy(src); new.set('id', str(max(int(x.get('id')) for x in lst) + 1)); edit(new)
            lst.append(new); lst.set('itemCnt', str(len(lst))); self.cache[key] = new.get('id')
        return self.cache[key]

    def plain_char(self, cid):
        src = self.cp.find(f"{{{HH}}}charPr[@id='{cid}']")
        if src is None: return cid
        italic = src.find(f'{{{HH}}}italic')
        if italic is None and not struck(src) and src.get('textColor', '#000000').upper() == '#000000': return cid
        def edit(n):
            n.set('textColor', '#000000')
            for it in n.findall(f'{{{HH}}}italic'): n.remove(it)
            for it in n.findall(f'{{{HH}}}strikeout'): it.set('shape', 'NONE')
        return self._append(self.cp, src, edit, ('c', cid))

    def left_para(self, pid):
        src = self.pp.find(f"{{{HH}}}paraPr[@id='{pid}']")
        if src is None: return pid
        aligns = list(src.iter(f'{{{HH}}}align'))
        if not any(a.get('horizontal') == 'CENTER' for a in aligns): return pid
        def edit(n):
            for a in n.iter(f'{{{HH}}}align'): a.set('horizontal', 'LEFT')
        return self._append(self.pp, src, edit, ('p', pid))


def set_para(p, text, st, long):
    runs = p.findall(RUN)
    run = runs[0] if runs else etree.SubElement(p, RUN, charPrIDRef='0')
    for r in runs:                                    # 글만 지운다. 꼬리말 같은 쪽 설정은 남긴다
        for t in r.findall(T): r.remove(t)
        if r is not run and not len(r): p.remove(r)
    etree.SubElement(run, T).text = text
    run.set('charPrIDRef', st.plain_char(run.get('charPrIDRef')))
    if long: p.set('paraPrIDRef', st.left_para(p.get('paraPrIDRef')))


def fill_cell(tc, value, st, overwrite=False):
    paras, lines = cell_paras(tc), value.split('\n')
    long = len(lines) > 1 or len(value) > 40
    if not paras: raise SystemExit('문단이 없는 칸이라 채울 수 없음')
    if overwrite:                                     # 안내문만 든 본문 칸: 칸의 문단을 모두 지우고 첫 문단 자리에 쓴다
        if any(p.find(f'.//{TBL}') is not None for p in paras): raise SystemExit('안에 표가 든 칸은 overwrite할 수 없음')
        inside = sorted({n for p in paras for n in objects(p)})
        if inside: raise SystemExit(f"{'·'.join(inside)} 든 칸은 overwrite할 수 없음(지워지거나 깨진다): {my_info.cut(cell_text(tc), 30)!r}. 글만 바꾸려면 replace_once를 쓴다")
        gone = [ptext(p).strip() for p in paras if ptext(p).strip()]
        if gone: print('  덮어쓴 칸의 옛 글(안내문이면 제출 요건이 들었는지 읽는다): ' + ' / '.join(gone), file=sys.stderr)
        blanks = [paras[0]]
        for p in paras[1:]:
            for r in p.findall(RUN):                  # 쪽 설정(꼬리말 등)이 든 묶음은 첫 문단으로 옮긴다
                for t in r.findall(T): r.remove(t)
                if len(r): paras[0].append(r)
            p.getparent().remove(p)
    else:
        blanks = [p for p in paras if not ptext(p).strip() and p.find(f'.//{TBL}') is None and not has_pic(p)]
        if not blanks: raise SystemExit(f"빈 문단이 없는 칸(글: {my_info.cut(cell_text(tc), 30)!r}). replace를 쓰거나 overwrite를 준다")
    sub = tc.find(f'{{{HP}}}subList')
    if long and sub is not None: sub.set('vertAlign', 'TOP')   # 여러 줄 본문은 칸 위에서 시작한다(양식 칸은 흔히 세로 가운데)
    for p, line in zip(blanks, lines): set_para(p, line, st, long)
    last = blanks[min(len(lines), len(blanks)) - 1]
    for line in lines[len(blanks):]:
        new = copy.deepcopy(last)
        for r in new.findall(RUN):
            for c in list(r): r.remove(c)
        set_para(new, line, st, long)
        last.addnext(new); last = new


def apply(sec, head, spec):
    """칸, 체크, 입력 상자를 채운다. plain_after: 그 제목 아래 빈 문단의 예시 글 모양을 본문 모양으로 바꿔 둔다(다음에 채울 엔진이 모양을 물려받는다)."""
    st = Styles(head)
    for name in spec.get('plain_after', []):
        for p in sec.iter(P):
            if norm(ptext(p)) != norm(name): continue
            q = p.getnext()
            for _ in range(3):
                if q is None or q.tag != P or q.find(f'{RUN}/{TBL}') is not None: break
                if not ptext(q).strip() and not has_pic(q):
                    for r in q.findall(RUN): r.set('charPrIDRef', st.plain_char(r.get('charPrIDRef')))
                q = q.getnext()
    cells = [find_cell(sec, item) for item in spec.get('set', [])]      # 채우기 전에 자리를 모두 정한다(넣은 값이 다른 이름 칸과 같을 수 있다)
    for i, tc in enumerate(cells):
        if tc in cells[:i]: raise SystemExit(f"set: 두 항목이 같은 칸을 채움: {[x.get('cell') or x.get('label') for x, c in zip(spec['set'], cells) if c is tc]}")
    for item, tc in zip(spec.get('set', []), cells): fill_cell(tc, item['value'], st, item.get('overwrite', False))
    set_checks(sec, spec.get('check', []))
    set_fields(sec, spec.get('fields', []))


def pic_el(ref, w, h, k, base=2764990000):
    """글자처럼 취급하는 그림 요소. ref는 content.hpf의 item id, w·h는 HWPUNIT(1mm = 7200/25.4)."""
    return etree.fromstring(f"""<hp:pic xmlns:hp="{HP}" xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" id="{base + k}" zOrder="0" numberingType="PICTURE" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" href="" groupLevel="0" instid="{base + 5000 + k}" reverse="0"><hp:offset x="0" y="0"/><hp:orgSz width="{w}" height="{h}"/><hp:curSz width="{w}" height="{h}"/><hp:flip horizontal="0" vertical="0"/><hp:rotationInfo angle="0" centerX="{w // 2}" centerY="{h // 2}" rotateimage="1"/><hp:renderingInfo><hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/><hc:scaMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/><hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/></hp:renderingInfo><hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="{w}" y="0"/><hc:pt2 x="{w}" y="{h}"/><hc:pt3 x="0" y="{h}"/></hp:imgRect><hp:imgClip left="0" right="{w}" top="0" bottom="{h}"/><hp:inMargin left="0" right="0" top="0" bottom="0"/><hp:imgDim dimwidth="{w}" dimheight="{h}"/><hc:img binaryItemIDRef="{ref}" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/><hp:effects/><hp:sz width="{w}" widthRelTo="ABSOLUTE" height="{h}" heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/><hp:outMargin left="0" right="0" top="0" bottom="0"/></hp:pic>""")


def check_png(path):
    from PIL import Image
    try:
        with Image.open(path) as im: im.load()
    except Exception: raise SystemExit(f'그림 파일이 깨졌음: {path}')


def load_image(path):
    """사진 파일을 (바이트, 확장자, media-type, 가로 px, 세로 px)로 읽는다.
    PNG는 그대로 쓴다. 그 밖(JPEG, HEIC 등)은 눕은 사진을 세우고(EXIF 방향) 긴 변 1600px 이하 JPEG로 다시 만든다
    (휴대폰 사진을 그대로 넣으면 문서가 수십 MB가 되고, 한글은 EXIF 방향을 보지 않는다)."""
    import io, shutil, struct, subprocess, tempfile
    if not os.path.isfile(path): raise SystemExit(f'그림 파일이 없음: {path}')
    data = open(path, 'rb').read()
    from PIL import Image, ImageOps
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        check_png(path); w, h = struct.unpack('>II', data[16:24]); return data, 'png', 'image/png', w, h
    try: im = Image.open(io.BytesIO(data)); im.load()
    except Exception:                                   # HEIC 등 PIL이 못 여는 파일: 맥의 sips로 JPEG로 바꾼다
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'a.jpg')
            if shutil.which('sips'): subprocess.run(['sips', '-s', 'format', 'jpeg', path, '--out', out], capture_output=True)
            if not os.path.exists(out): raise SystemExit(f'그림을 열지 못함(JPEG·PNG로 바꿔서 준다): {path}')
            with Image.open(out) as j: im = j.copy(); im.getexif().update(j.getexif())
    im = ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600, 1600))
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=88)
    return buf.getvalue(), 'jpg', 'image/jpeg', im.width, im.height


def used_ids(z):
    """이미 쓴 그림 번호: content.hpf의 id와 BinData의 확장자 뺀 이름(같은 번호의 png와 jpg가 겹치지 않게)."""
    names = {os.path.splitext(n[8:])[0] for n in z.namelist() if n.startswith('BinData/')}
    return names | set(re.findall(r'\bid="([^"]+)"', z.read('Contents/content.hpf').decode() if 'Contents/content.hpf' in z.namelist() else ''))


def free_number(prefix, used):
    k = 1
    while f'{prefix}{k}' in used: k += 1
    used.add(f'{prefix}{k}')
    return k


def put_pictures(z, sec, items):
    """그림 칸에 사진을 넣는다. 칸의 첫 빈 문단에 글자처럼 넣는다. 빈 문단이 없으면 칸 끝에 문단을 하나 만든다(글 아래에 사진).
    "image"는 한 장, "images"는 여러 장을 한 줄에 나란히 넣는다. 칸 안쪽 폭에 맞추고 비율을 지킨다(여러 장이면 높이를 같게 맞춘다).
    칸 높이가 20mm 이상이고 칸에 글이 없으면 그 높이도 넘지 않게 줄인다. width_mm·height_mm로 한 장의 크기를 직접 정할 수 있다.
    돌려주는 값: (zip에 더할 {이름: 바이트}, content.hpf에 더할 item 글)."""
    mm = lambda v: round(float(v) * 7200 / 25.4)
    used, extra, manifest = used_ids(z), {}, ''
    for it in items:
        tc = find_cell(sec, it)
        paths = it.get('images') or [it['image']]
        paras = cell_paras(tc)
        if not paras: raise SystemExit(f"문단이 없는 칸: {it.get('cell') or it.get('label')}")
        blanks = [p for p in paras if not ptext(p).strip() and p.find(f'.//{TBL}') is None and not has_pic(p)]
        if blanks: p = blanks[0]
        else:                                           # 글 아래에 새 문단: 마지막 문단의 모양을 물려받고 내용은 비운다
            p = copy.deepcopy(paras[-1])
            for r in p.findall(RUN)[1:]: p.remove(r)
            for ch in list(p):
                if ch.tag != RUN: p.remove(ch)
            for ch in list(p.find(RUN) if p.find(RUN) is not None else []): ch.getparent().remove(ch)
            paras[-1].addnext(p)
        run = p.find(RUN)
        if run is None: run = etree.SubElement(p, RUN, charPrIDRef='0')
        for t in run.findall(T): run.remove(t)
        sz = tc.find(f'{{{HP}}}cellSz'); cw, ch_ = (int(sz.get('width')), int(sz.get('height'))) if sz is not None else (mm(80), 0)
        pad, gap = mm(3.6), mm(2)                       # ponytail: 칸 안 여백을 양쪽 1.8mm로 어림. 양식마다 다르면 width_mm로 정한다
        loaded = [load_image(x) for x in paths]
        inner = max(cw - pad - gap * (len(paths) - 1), mm(10) * len(paths))
        empty = not cell_text(tc).strip()
        top = mm(it['height_mm']) if it.get('height_mm') else (ch_ - pad if ch_ >= mm(20) and empty else 0)
        page = next(a for a in tc.iterancestors() if a.getparent() is None or a.getparent().tag == 'doc').find(f'.//{{{HP}}}pagePr')
        if page is not None and page.find(f'{{{HP}}}margin') is not None:      # 휴대폰 화면처럼 긴 그림이 쪽 밖으로 잘리지 않게 쪽 본문의 높이를 넘지 않는다
            edge = page.find(f'{{{HP}}}margin'); body = int(page.get('width' if page.get('landscape') == 'NARROWLY' else 'height')) - sum(int(edge.get(x) or 0) for x in ('top', 'bottom', 'header', 'footer')) - pad
            top = min(top or body, body)
        if it.get('width_mm'): sizes = [(mm(it['width_mm']), round(mm(it['width_mm']) * hp / wp)) for _, _, _, wp, hp in loaded]
        else:                                           # 한 줄의 높이를 같게 맞춘다(가로·세로 사진이 섞여도 줄이 가지런하다)
            h = round(inner / sum(wp / hp for _, _, _, wp, hp in loaded))
            sizes = [(round(h * wp / hp), h) for _, _, _, wp, hp in loaded]
        if top and max(h for _, h in sizes) > top:
            f = top / max(h for _, h in sizes); sizes = [(round(w * f), round(h * f)) for w, h in sizes]
        for n, ((data, ext, mime, wpx, hpx), (w, h)) in enumerate(zip(loaded, sizes)):
            k = free_number('photo', used)
            name = f'BinData/photo{k}.{ext}'; extra[name] = data
            manifest += f'<opf:item id="photo{k}" href="{name}" media-type="{mime}" isEmbeded="1"/>'
            if n: etree.SubElement(run, T).text = ' '
            run.append(pic_el(f'photo{k}', w, h, k, base=2764980000))
        etree.SubElement(run, T)
    return extra, manifest


CHK = f'{{{HP}}}checkBtn'
RADIO, EDIT, COMBO = (f'{{{HP}}}{n}' for n in ('radioBtn', 'edit', 'comboBox'))


def form_objects(sec, it, kinds, what):
    """양식 개체를 하나 찾는다. 찾는 법: name(inspect가 보인 이름), cell(좌표), label(이름표 오른쪽 칸), near(개체가 든 문단의 글)."""
    every = [c for k in kinds for c in sec.iter(k)]
    if 'name' in it: hits = [c for c in every if c.get('name') == it['name']]
    elif 'near' in it: hits = [c for q in sec.iter(P) if it['near'] in ptext(q) for k in kinds for c in q.findall(f'{RUN}/{k}')]
    elif 'cell' in it or 'label' in it: hits = [c for k in kinds for c in find_cell(sec, it).iter(k)]
    else: raise SystemExit(f'{what} 항목에 name·cell·label·near 가운데 하나가 있어야 함: {it}')
    if it.get('nth') and 'label' not in it: hits = hits[it['nth'] - 1:it['nth']]      # label의 nth는 find_cell이 이미 썼다
    if len(hits) != 1: raise SystemExit(f'{what}을(를) {len(hits)}개 찾음(하나여야 함): {it}')
    return hits[0]


def set_checks(sec, items):
    """한글 체크박스·라디오 단추(양식 개체)를 켜거나 끈다. "on": false면 끈다.
    라디오 단추를 켜면 같은 묶음(radioGroupName)의 다른 단추는 꺼진다."""
    for it in items:
        box = form_objects(sec, it, (CHK, RADIO), '체크박스·라디오 단추')
        on = it.get('on', True)
        if box.tag == RADIO and on:
            for other in sec.iter(RADIO):
                if other.get('radioGroupName', '') == box.get('radioGroupName', ''): other.set('value', 'UNCHECKED')
        box.set('value', 'CHECKED' if on else 'UNCHECKED')


def field_text(box):
    """입력 상자는 hp:text 자식, 콤보 상자는 selectedValue, 그 값이 비었으면 첫 hp:listItem의 value가 보이는 글이다(한글이 그렇게 저장한다)."""
    if box.tag == EDIT:
        t = box.find(f'{{{HP}}}text'); return '' if t is None else (t.text or '')
    item = box.find(f'{{{HP}}}listItem'); return box.get('selectedValue') or ('' if item is None else item.get('value', ''))


def set_fields(sec, items):
    """입력 상자·콤보 상자(양식 개체)에 글을 넣는다. items: [{"name": "Edit1", "value": "글"}]"""
    for it in items:
        box = form_objects(sec, it, (EDIT, COMBO), '입력 상자·콤보 상자')
        child = f'{{{HP}}}text' if box.tag == EDIT else f'{{{HP}}}listItem'
        el = box.find(child)
        if el is None:                                  # 글자 모양(formCharPr) 바로 뒤가 제자리다
            el = etree.Element(child); fc = box.find(f'{{{HP}}}formCharPr')
            box.insert(0 if fc is None else list(box).index(fc) + 1, el)
            if box.tag == COMBO: el.set('displayText', '')
        value = str(it['value'])
        if box.tag == EDIT: el.text = value if box.get('multiLine') == '1' else value.replace('\n', ' ')
        else:
            items = box.findall(child); el = next((x for x in items if x.get('value') == value), el if len(items) < 2 else etree.Element(child, displayText=value if items[0].get('displayText') else '', value=value))
            if len(items) > 1 and el is not items[0]: box.insert(list(box).index(items[0]), el)
            if el.get('value') != value: el.set('value', value); el.attrib.update({'displayText': value} if el.get('displayText') else {})
            if box.get('selectedValue'): box.set('selectedValue', value)


def split_t(t, off):
    """<hp:t> 하나를 글자 off 자리에서 둘로 나눈다. 뒤쪽 <hp:t>를 돌려준다(묶음 빈칸·탭도 제자리에 남는다)."""
    rest, text, kids = etree.Element(T), t.text or '', list(t)
    if off <= len(text): t.text, rest.text, move = text[:off], text[off:], kids
    else:
        off, move = off - len(text), []
        for i, c in enumerate(kids):
            off -= 1; tail = c.tail or ''
            if off <= len(tail): c.tail, rest.text, move = tail[:off], tail[off:], kids[i + 1:]; break
            off -= len(tail)
    for c in move: rest.append(c)
    return rest


MARKED = r'\(\s*(?:서\s*명|인|날\s*인|서\s*명\s*또\s*는\s*인)\s*\)'          # 「(인)」, 「(서명)」 같은 서명 표시

MY_NAME = re.compile(r'\{\{내:\S*성명')


def loose(s):
    """빈칸을 무시하고 찾는 식. 양식은 「신  청  인」처럼 띄어 쓴다."""
    return r'\s*'.join(map(re.escape, re.sub(r'\s', '', s)))


def trim_png(png):
    """서명 그림의 빈 가장자리(투명하거나 흰 곳)를 잘라 낸다. 여백까지 높이로 치면 서명이 작아지고 줄이 벌어진다."""
    import io
    from PIL import Image, ImageChops
    im = Image.open(io.BytesIO(png)); a = im.convert('RGBA').getchannel('A')
    ink = a if a.getextrema()[0] < 250 else ImageChops.invert(im.convert('L'))
    box = ink.point(lambda v: 255 if v > 30 else 0).getbbox()
    if not box or (box[2] - box[0]) * (box[3] - box[1]) > 0.95 * im.width * im.height: return png
    out = io.BytesIO(); im.crop((max(0, box[0] - 2), max(0, box[1] - 2), min(im.width, box[2] + 2), min(im.height, box[3] + 2))).save(out, 'PNG'); return out.getvalue()


def sign_spots(doc, anchor, near):
    """서명할 수 있는 자리 [(문단, anchor의 처음, 끝)]. 빈칸은 무시하고 찾는다. near를 주면 같은 문단에서 near 뒤에 처음 나오는 anchor만 본다.
    둘 사이에 다른 서명 표시가 있거나, 앞의 글에 다른 사람의 역할이 있으면 남의 자리로 보고 뺀다. 머리말·꼬리말·각주도 뺀다(모든 쪽에 서명이 찍힌다)."""
    out = []
    for p in doc.iter(P):
        if aside(p): continue
        t = ptext(p)
        if near:
            for m in re.finditer(loose(near), t):
                j = re.compile(loose(anchor)).search(t, m.end())
                if j and (p, *j.span()) not in out and not re.search(MARKED, t[m.end():j.start()]) and not role(t[:m.start()] + '\t' + t[m.end():j.start()]): out.append((p, *j.span()))
        else: out += [(p, *m.span()) for m in re.finditer(loose(anchor), t)]
    return out


def role(before, strict=False):
    """서명 자리 앞의 글에 다른 사람의 역할(지도교수, 신청인의 부)이 있으면 그 글. 앞 서명 표시나 앞 문장까지만 거슬러 본다.
    strict면 본인의 말(신청인, 저장한 성명)도 흔한 말(성명, 날짜)도 아닌 호칭이나 이름이 있을 때에도 그 글을 돌려준다."""
    s = re.split(MARKED + r'|다\.|\n', before)[-1]; flat = re.sub(r'\s', '', s)
    kin = re.search(r'(?:^|[\s의])(?:부|모|처|父|母)\s*(?:[:：(]|\s[가-힣]{2,4}\s*$)', s)
    if kin or my_info.OTHERS.search(flat) or my_info.KIN.search(flat) or my_info.CHIEF.search(s): return s.strip()
    if not strict or MY_NAME.search(my_info.hide(s)): return ''
    saved = any(MY_NAME.search(m) for _, m in my_info.marks())
    before, colon, name = re.sub(r'\d+|(?<!\S)[년월일](?!\S)', ' ', s.replace('：', ':')).rpartition(':')
    words = re.split(r'\s{2,}', before.rpartition(':')[2].strip()) if colon else name.split()
    n = max(1, next((i for i, w in enumerate(reversed(words)) if len(w) > 1), len(words)))      # 「성   명」처럼 한 글자씩 띄운 이름은 붙여서 본다
    last, rest = ''.join(words[-n:]), ' '.join(words[:-n])
    if not colon: last, name = (rest, last) if rest else ('', last)
    ours = fine(name) or not saved and re.fullmatch(r'\s*[가-힣](?:\s*[가-힣]){1,3}\s*', name) and my_info.whose(name) is None      # 저장한 성명이 없으면 이름만 보고는 누구인지 모른다
    return '' if fine(last) and ours else s.strip()


def fine(t):
    """서명 자리 앞에 와도 되는 글: 빈 글, 「성명」 같은 흔한 말, 본인을 뜻하는 말. 「접수」, 「확인」은 담당자의 자리일 수 있어 넣지 않는다."""
    return bool(my_info.SIGNER.fullmatch(my_info.plain(t))) or my_info.whose(t) == 'mine'


def not_mine(doc, p, off):
    """하나뿐인 서명 자리가 다른 사람의 것으로 보이거나 누구의 것인지 모르면 그 까닭이 되는 글. 같은 줄의 앞 글, 표의 왼쪽 칸과 묶음 제목, 앞 문단과 번호가 붙은 제목을 본다."""
    text, tc = ptext(p)[:off], next((a for a in p.iterancestors() if a.tag == TC), None)
    here, tail = role(text, True), re.split(MARKED + r'|다\.', text)[-1]
    if here or my_info.MINE.search(re.sub(r'\s', '', tail)) or MY_NAME.search(my_info.hide(tail)): return here
    if tc is not None:
        names, grid = {my_info.norm(a) for al in my_info.ALIASES.values() for a in al}, tables(doc)
        tbl, cells, col, row = next((tbl, cells, c, r) for _, tbl, cells in grid for c, r, _, t in cells if t is tc)
        left = [cell_text(x[3]).strip() for x in sorted(cells, key=lambda x: x[0]) if x[1] == row and x[0] < col and cell_text(x[3]).strip()]
        if left and (MY_NAME.search(my_info.hide(left[-1])) or my_info.whose(left[-1]) == 'mine'): return ''
        if left and not fine(left[-1]) and not (len(left) > 1 and my_info.norm(left[-2]) in names): return left[-1]
        return my_info.someone_else({t: (tbl, cells, c, r) for _, tbl, cells in grid for c, r, _, t in cells}, tc, names, None, tc) or ''
    for i, t in enumerate(my_info.titles_before(p)):
        who = my_info.whose(t)
        if who == 'mine' or i == 0 and MY_NAME.search(my_info.hide(t)): break
        if who != 'none': return t
    return ''


def spot_note(p):
    """자리 목록에 보일 글: 그 문단의 글. 표 안이고 문단에 서명 표시밖에 없으면 그 줄 전체의 글과 그 열의 맨 위 칸."""
    own = re.sub(r'\s+', ' ', my_info.hide(ptext(p))).strip()
    if len(re.sub(MARKED + r'|\W', '', own)) > 1: return own if len(own) <= 80 else '…' + re.sub(r'^[^{}]*\}\}', '', own[-80:])
    tc = next((a for a in p.iterancestors() if a.tag == TC), None)
    if tc is None: return own
    tr = tc.getparent(); spot = lambda x: [int(x.find(f'{{{HP}}}cell{k}').get(n)) for k, n in (('Addr', 'colAddr'), ('Span', 'colSpan'))]
    first, col = tr.getparent().find(f'{{{HP}}}tr'), spot(tc)[0]
    top = '' if first is tr or first is None else next((cell_text(x) for x in first.findall(TC) if spot(x)[0] <= col < sum(spot(x))), '')
    flat = lambda t, n: my_info.cut(re.sub(r'\s+', ' ', t).strip(), n)
    return flat(' | '.join(cell_text(x) for x in tr.findall(TC)), 80) + (f' (열의 맨 위: {flat(top, 20)})' if top.strip() else '')


def sign(z, doc, png, anchor, near=None, nth=None, after=False, height_mm=8):
    """서명 그림을 anchor 앞(after면 뒤)에 글자처럼 넣는다. 자리가 하나로 정해지지 않으면 멈춘다(남의 자리에 넣지 않게).
    돌려주는 값: (zip에 더할 파일 이름, content.hpf에 더할 item, 서명한 줄의 글)."""
    import struct
    if png[:8] != b'\x89PNG\r\n\x1a\n': raise SystemExit('서명 그림은 PNG여야 함(배경이 투명한 PNG가 좋다)')
    if not anchor.strip(): raise SystemExit('anchor가 비었음. 서명할 자리의 글(예: "(인)")을 준다')
    spots = sign_spots(doc, anchor, near)
    if near and not spots:
        spots = sign_spots(doc, anchor, None)
        raise SystemExit(f'{near!r} 다음에 바로 {anchor!r}가 나오는 문단이 없음(사이에 다른 사람의 자리가 있으면 고르지 않는다)' + ''.join(f'\n  {i}) {spot_note(p)}' for i, (p, *_) in enumerate(spots, 1)) + ('\n--near를 빼고 --nth 번호로 고른다' if spots else ''))
    if not spots: raise SystemExit(f'서명 자리를 못 찾음: {anchor!r}. --anchor에 서명할 줄의 글(예: 이름)을 주고 --after를 붙이면 그 글 뒤에 넣는다')
    if nth is None and len(spots) > 1:
        raise SystemExit(f'{anchor!r}가 {len(spots)}곳에 있음. 본인 자리를 --near나 --nth로 고른다' + ''.join(f'\n  {i}) {spot_note(p)}' for i, (p, *_) in enumerate(spots, 1)))
    who = not_mine(doc, *spots[0][:2]) if nth is None and not near else ''
    if who: raise SystemExit(f'다른 사람의 자리로 보이거나 누구의 자리인지 모름: {my_info.cut(who, 40)!r}\n  1) {spot_note(spots[0][0])}\n본인 자리가 맞으면 --nth 1을 붙인다')
    if nth is not None and not 1 <= nth <= len(spots): raise SystemExit(f'자리는 {len(spots)}곳인데 --nth가 {nth}임')
    p, off, end = spots[(nth or 1) - 1]
    if p.find(f'{RUN}/{{{HP}}}pic') is not None: raise SystemExit('그 문단에 이미 그림이 있음(서명을 두 번 넣지 않는다)')
    if after: off = end
    for t in [t for r in p.findall(RUN) for t in r.findall(T)]:
        n = len(t_text(t))
        if off < n or (after and off == n): break
        off -= n
    w_px, h_px = struct.unpack('>II', png[16:24])                    # PNG 머리에서 크기를 읽는다
    h = round(height_mm * 7200 / 25.4); w = round(h * w_px / h_px)
    k = free_number('sign', used_ids(z))
    pic, rest = pic_el(f'sign{k}', w, h, k), split_t(t, off)
    if not after and len(t) == 0: t.text = (t.text or '').rstrip(' ') + ' '      # anchor 앞의 빈칸은 한 칸만 남긴다(그림이 그 자리를 차지한다)
    t.addnext(pic); pic.addnext(rest)
    return f'BinData/sign{k}.png', f'<opf:item id="sign{k}" href="BinData/sign{k}.png" media-type="image/png" isEmbeded="1"/>', spot_note(p)


def save(z, dst, parts, extra=None):
    """임시 파일에 다 쓴 뒤 바꿔 넣는다. 도중에 실패해도 dst(와 원본)는 그대로다."""
    tmp = dst + '.tmp-hwpx'
    try:
        with zipfile.ZipFile(tmp, 'w') as zo:
            for it in z.infolist():
                zo.writestr(it, parts.get(it.filename) or z.read(it.filename), compress_type=zipfile.ZIP_STORED if it.filename == 'mimetype' else zipfile.ZIP_DEFLATED)
            for name, data in (extra or {}).items(): zo.writestr(name, data)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp): os.remove(tmp)


def heading_before(tbl):
    """표 바로 앞의 글 있는 문단(본문 칸의 제목)."""
    p = next((a for a in tbl.iterancestors() if a.tag == P), None)
    while p is not None:
        p = p.getprevious()
        if p is not None and p.tag == P and ptext(p).strip(): return ptext(p).strip()
    return ''


def obj_note(c):
    """inspect에 보이는 양식 개체 한 줄: 종류, 이름, 지금 값."""
    on = '켜짐' if c.get('value') == 'CHECKED' else '꺼짐'
    if c.tag == CHK: return f" (체크박스 {c.get('name')} {on})"
    if c.tag == RADIO: return f" (라디오 {c.get('name')} {on}, 묶음 {c.get('radioGroupName', '')!r}, 글 {c.get('caption', '')!r})"
    return f" ({'입력 상자' if c.tag == EDIT else '콤보 상자'} {c.get('name')}: {field_text(c)!r})"


def composed(p):
    """글자 겹치기로 만든 표시(네모 안의 v 같은 것)는 글로 읽히지 않는다. 어디에 있는지 알려 준다."""
    out = []
    for r in p.findall(RUN):
        for c in r.findall(f'{{{HP}}}compose'):
            after = ''.join(t_text(t) for n in [c, *r.itersiblings(RUN)] for t in (n.itersiblings(T) if n is c else n.findall(T))).strip()
            out.append(f"  ← {after[:8].strip()!r} 앞에 겹친 글자 {c.get('composeText')!r}가 이미 있음(replace로 바꿀 수 없음)")
    return ''.join(out)


def inspect(sec, width=110):
    """표마다 칸 좌표와 칸 안의 문단을 한 줄씩 보인다. replace에 쓸 글은 여기서 그대로 복사한다."""
    memos = kit.hide_memos(sec)
    for i, tbl, cells in tables(sec):
        head = heading_before(tbl)
        frame = len(cells) == 1 and cells[0][3].find(f'.//{TBL}') is not None
        tag = ' ← 틀 표(안쪽 표의 칸을 채운다. 이 칸의 문단은 replace로만 바꾼다)' if frame else ''
        if not frame and len(cells) == 1 and head: tag = f' ← 본문 칸 후보. 앞 제목: {my_info.cut(head, 40)!r}'
        print(f"T{i} {tbl.get('rowCnt')}행×{tbl.get('colCnt')}열{tag}")
        for col, row, span, tc in cells:
            paras = cell_paras(tc); blanks = sum(1 for p in paras if not ptext(p).strip() and p.find(f'.//{TBL}') is None and not has_pic(p))
            pics = sum(1 for p in paras if p.find(f'.//{{{HP}}}pic') is not None)
            texts = [(ptext(p), composed(p)) for p in paras if ptext(p).strip()]
            boxes = ''.join(obj_note(c) for p in paras for c in p.findall(RUN + '/*') if c.tag in (CHK, RADIO, EDIT, COMBO))
            rest = sorted({n for p in paras for n in objects(p)} - {'그림', '체크박스', '라디오 단추', '콤보 상자', '입력 상자'})
            if rest: boxes += f" ({'·'.join(rest)} 있음)"
            print(f"  T{i}:C{col}:R{row}" + (f" (빈 문단 {blanks})" if blanks else '') + (f" (그림 {pics})" if pics else '') + boxes + ('' if texts or pics or boxes else ' (글 없음)'))
            for t, more in texts:
                t = my_info.hide(t); print('      | ' + (t if len(t) <= width else t[:width] + f'…({len(t)}자)') + more)
    for p in sec.iter(P):                               # 표 밖 문단의 글과 양식 개체
        if any(a.tag == TC for a in p.iterancestors()): continue
        t, boxes = my_info.hide(ptext(p)), ''.join(obj_note(c) for c in p.findall(RUN + '/*') if c.tag in (CHK, RADIO, EDIT, COMBO))
        if t.strip() or boxes: print(f'표 밖{boxes} | ' + (t if len(t) <= width else t[:width] + f'…({len(t)}자)') + composed(p))
    if memos: print(f'한글 메모 {len(memos)}개(hangul.py memos로 본다)')


def load(path):
    z = kit.open_hwpx(path)
    return z, kit.read_doc(z), etree.fromstring(z.read('Contents/header.xml'))


def fill_file(src, dst, spec):
    """spec의 set·check·fields·pictures·plain_after를 넣어 dst에 쓴다. 넣은 것의 요약 글을 돌려준다."""
    z, doc, head = load(src)
    with z:
        apply(doc, head, spec)
        extra, items = put_pictures(z, doc, spec.get('pictures', []))
        parts = {**kit.dump_doc(z, doc), 'Contents/header.xml': kit.dump(head)}
        if extra: parts['Contents/content.hpf'] = with_items(z, items)
        save(z, dst, parts, extra)
    count = (('칸', 'set'), ('체크', 'check'), ('입력·콤보', 'fields'), ('그림', 'pictures'))
    return ', '.join(f'{name} {len(extra) if key == "pictures" else len(spec[key])}개' for name, key in count if spec.get(key))


def with_items(z, items):
    """content.hpf의 그림 목록에 items를 더한 바이트."""
    hpf = z.read('Contents/content.hpf').decode() if 'Contents/content.hpf' in z.namelist() else ''
    if hpf.count('</opf:manifest>') != 1: raise SystemExit('content.hpf에 그림 목록(</opf:manifest>)이 없음. 그림을 넣지 않았다')
    return hpf.replace('</opf:manifest>', items + '</opf:manifest>', 1).encode()


def stops(f, word):
    """시험용: f가 word가 든 글로 멈추는지 본다."""
    try: f()
    except SystemExit as e: assert word in str(e), str(e)
    else: raise AssertionError(f'멈추지 않음: {word}')


def selftest():
    ns = f'xmlns:hp="{HP}" xmlns:hh="{HH}"'
    cell = lambda c, r, body: f'<hp:tc><hp:subList>{body}</hp:subList><hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/></hp:tc>'
    para = lambda t, cp='0', pp='0': f'<hp:p paraPrIDRef="{pp}"><hp:run charPrIDRef="{cp}">{"<hp:t>%s</hp:t>" % t if t else ""}</hp:run><hp:linesegarray/></hp:p>'
    sec = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl rowCnt="2" colCnt="2"><hp:tr>{cell(0,0,para("성 명"))}{cell(1,0,para("",cp="1",pp="1"))}</hp:tr>'
                           f'<hp:tr>{cell(0,1,para("내용"))}{cell(1,1,para("",cp="1")+para("")+para("(확인) 년 월 일"))}</hp:tr></hp:tbl></hp:run></hp:p>{para("제출일 : 20 년")}</s>')
    head = etree.fromstring(f'<h {ns}><hh:charProperties itemCnt="2"><hh:charPr id="0" textColor="#000000"/><hh:charPr id="1" textColor="#6182D6"><hh:italic/></hh:charPr></hh:charProperties>'
                            f'<hh:paraProperties itemCnt="2"><hh:paraPr id="0"><hh:align horizontal="LEFT"/></hh:paraPr><hh:paraPr id="1"><hh:align horizontal="CENTER"/></hh:paraPr></hh:paraProperties></h>')
    apply(sec, head, {'set': [{'label': '성명', 'value': '홍길동'}, {'cell': 'T0:C1:R1', 'value': '가\n나\n다'}]})
    cells = tables(sec)[0][2]
    assert cell_text(cells[1][3]) == '홍길동'
    assert cell_text(cells[3][3]) == '가\n나\n다\n(확인) 년 월 일', cell_text(cells[3][3])          # 빈 문단 2개를 쓰고 1개를 더 만들고 확인란은 남는다
    assert cells[1][3].find(f'.//{RUN}').get('charPrIDRef') == '2'                               # 예시 글 모양(1)이 아니라 검은 사본(2)
    cp = head.find(f'.//{{{HH}}}charProperties')
    assert [c.get('id') for c in cp] == ['0', '1', '2'] and cp.get('itemCnt') == '3' and cp[2].find(f'{{{HH}}}italic') is None
    assert cells[1][3].find(f'.//{P}').get('paraPrIDRef') == '1'                                  # 짧은 값은 가운데 맞춤을 그대로
    try: apply(sec, head, {'set': [{'label': '없는칸', 'value': 'x'}]}); raise AssertionError
    except SystemExit: pass
    sec3 = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl rowCnt="1" colCnt="1"><hp:tr>{cell(0,0,para("안내1",cp="1",pp="1")+para("안내2",cp="1",pp="1")+para(""))}</hp:tr></hp:tbl></hp:run></hp:p></s>')
    apply(sec3, head, {'set': [{'cell': 'T0:C0:R0', 'value': '본문1\n본문2', 'overwrite': True}]})
    c3 = tables(sec3)[0][2][0][3]
    assert cell_text(c3) == '본문1\n본문2' and all(r.get('charPrIDRef') not in ('1',) for r in c3.iter(RUN)), cell_text(c3)   # 안내문 모양(1)이 아님
    # 그림이 든 칸: overwrite는 막고, 그림 문단은 빈 문단으로 세지 않는다
    sec4 = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl rowCnt="1" colCnt="1"><hp:tr>{cell(0,0,"<hp:p><hp:run><hp:pic/></hp:run></hp:p>"+para(""))}</hp:tr></hp:tbl></hp:run></hp:p></s>')
    try: apply(sec4, head, {'set': [{'cell': 'T0:C0:R0', 'value': 'x', 'overwrite': True}]}); raise AssertionError('overwrite가 그림을 지움')
    except SystemExit: pass
    apply(sec4, head, {'set': [{'cell': 'T0:C0:R0', 'value': 'x'}]})
    assert len(list(sec4.iter(f'{{{HP}}}pic'))) == 1 and cell_text(tables(sec4)[0][2][0][3]) == '\nx'
    # 누름틀이 든 칸: overwrite를 막는다(짝이 깨진다)
    sec6 = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl rowCnt="1" colCnt="1"><hp:tr>{cell(0,0,chr(60)+"hp:p><hp:run><hp:ctrl><hp:fieldBegin/></hp:ctrl><hp:t>안내</hp:t><hp:ctrl><hp:fieldEnd/></hp:ctrl></hp:run></hp:p>")}</hp:tr></hp:tbl></hp:run></hp:p></s>')
    stops(lambda: apply(sec6, head, {'set': [{'cell': 'T0:C0:R0', 'value': 'x', 'overwrite': True}]}), '누름틀')
    # 이름 칸: 앞부분만 같으면 멈춘다
    sec7 = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl rowCnt="1" colCnt="2"><hp:tr>{cell(0,0,para("연락처(보호자)"))}{cell(1,0,para(""))}</hp:tr></hp:tbl></hp:run></hp:p></s>')
    stops(lambda: find_cell(sec7, {'label': '연락처'}), '앞부분만 같은 칸'); stops(lambda: find_cell(sec7, {'label': '연락처(보호자)', 'nth': 2}), '1번뿐'); stops(lambda: find_cell(sec7, {'cell': 'T9:C0:R0'}), '칸이 없음')
    # 탭 뒤 글도 읽는다
    sec5 = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:t>가<hp:tab/>나다</hp:t></hp:run></hp:p></s>')
    assert ptext(sec5.find(P)) == '가 나다'
    assert ptext(etree.fromstring(f'<hp:p {ns}><hp:run><hp:t>운영<hp:nbSpace/>신청서<hp:fwSpace/>끝</hp:t></hp:run></hp:p>')) == '운영 신청서 끝'
    # 결과 경로: 같은 파일은 글자가 달라도 막고, 이미 있는 파일도 막는다. save는 실패해도 원본을 지킨다
    import io, shutil, struct, tempfile, unicodedata
    dd = tempfile.mkdtemp(); f1 = os.path.join(dd, unicodedata.normalize('NFC', '양식.hwpx')); f2 = os.path.join(dd, unicodedata.normalize('NFD', '양식.hwpx'))
    with zipfile.ZipFile(f1, 'w') as zz: zz.writestr('a.txt', 'x')
    stops(lambda: kit.out_path(f1, os.path.join(dd, '.', os.path.basename(f1))), '다른 파일')
    if os.path.exists(f2): stops(lambda: kit.out_path(f1, f2), '다른 파일')          # 맥만 두 이름을 같은 파일로 본다
    stops(lambda: kit.out_path('없음.hwpx', f1), '이미 있는 파일'); stops(lambda: kit.out_path(f1, os.path.join(dd, 'a.txt')), '끝나야'); stops(lambda: kit.out_path(f1, os.path.join(dd, 'x', 'a.hwpx')), '폴더가 없음')
    size = os.path.getsize(f1)
    with zipfile.ZipFile(f1) as zz:
        try: save(zz, f1, {'a.txt': None}, {'b': object()})   # 쓰다가 실패
        except Exception: pass
    with zipfile.ZipFile(f1) as zz: assert os.path.getsize(f1) == size and zz.read('a.txt') == b'x'
    shutil.rmtree(dd)
    # 서명
    png = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>IIBBBBB', 200, 100, 8, 6, 0, 0, 0)
    zb = io.BytesIO(); zipfile.ZipFile(zb, 'w').close(); zs = zipfile.ZipFile(zb)
    doc = lambda: etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:t>작성인 :        </hp:t></hp:run><hp:run><hp:t>(인)</hp:t></hp:run></hp:p>{para("확인자 성명 : (인)")}</s>')
    shape = lambda p: [('그림' if e.tag.endswith('}pic') else t_text(e)) for r in p.findall(RUN) for e in r if e.tag == T or e.tag.endswith('}pic')]
    stops(lambda: sign(zs, doc(), png, '(인)'), '2곳'); stops(lambda: sign(zs, doc(), png, ' '), '비었음'); stops(lambda: sign(zs, doc(), b'x' * 30, '(인)'), 'PNG'); stops(lambda: sign(zs, doc(), png, '(인)', near='신청인'), '--nth 번호로')
    d = doc(); name, item, where = sign(zs, d, png, '(인)', near='작성인'); pic = d.find(f'.//{{{HP}}}pic')
    assert pic.getparent().getparent() is d.findall(P)[0] and pic.find(f'{{{HP}}}sz').get('width') == str(round(8 * 7200 / 25.4) * 2) and name == 'BinData/sign1.png' and where.startswith('작성인')   # 2:1 비율 유지
    d = doc(); sign(zs, d, png, '(인)', nth=2); assert shape(d.findall(P)[1]) == ['확인자 성명 : ', '그림', '(인)'], shape(d.findall(P)[1])
    one = lambda x: etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:t>{x}</hp:t></hp:run></hp:p></s>')
    d = one('신청인 홍길동 (인)  확인자 김확인 (인)'); sign(zs, d, png, '(인)', near='신청인'); assert shape(d[0]) == ['신청인 홍길동 ', '그림', '(인)  확인자 김확인 (인)'], shape(d[0])
    d = one('신청인<hp:nbSpace/>홍길동<hp:nbSpace/>끝'); sign(zs, d, png, '홍길동', after=True); assert shape(d[0]) == ['신청인 홍길동', '그림', ' 끝'], shape(d[0])
    d = one('신  청  인 :       (  인 )'); sign(zs, d, png, '(인)', near='신청인'); assert shape(d[0]) == ['신  청  인 : ', '그림', '(  인 )'], shape(d[0])      # 띄어 쓴 양식
    for x in ('신청인 홍길동 (서명)    보호자 김보호 (인)', '위 신청인의 보호자 김보호 (인)', '신 청 인 홍길동   보 호 자 김보호 (인)'):      # 사이에 다른 사람의 자리가 있으면 고르지 않는다
        stops(lambda: sign(zs, one(x), png, '(인)', near='신청인'), '다른 사람의 자리')
    d = one('신청인 (인)<hp:tab/>끝'); d.insert(0, etree.fromstring(f'<hp:p {ns}><hp:run><hp:ctrl><hp:footer><hp:subList><hp:p><hp:run><hp:t>제출 (인)</hp:t></hp:run></hp:p></hp:subList></hp:footer></hp:ctrl></hp:run></hp:p>'))
    assert sign(zs, d, png, '(인)')[2] == '신청인 (인) 끝' and d.find(f'.//{{{HP}}}footer//{{{HP}}}pic') is None      # 꼬리말의 (인)은 자리가 아니다
    from PIL import Image, ImageDraw
    for back in ((0, 0, 0, 0), (255, 255, 255, 255)):                 # 서명의 빈 가장자리는 잘라 낸다. 꽉 찬 그림은 그대로 둔다
        im = Image.new('RGBA', (200, 100), back); ImageDraw.Draw(im).line([(80, 40), (120, 60)], fill=(0, 0, 0, 255), width=3); b = io.BytesIO(); im.save(b, 'PNG')
        cut = trim_png(b.getvalue()); w, h = Image.open(io.BytesIO(cut)).size; assert 40 <= w <= 50 and 20 <= h <= 32 and trim_png(cut) == cut, (w, h)
    p = one('예')[0]; p[0].insert(0, etree.fromstring(f'<hp:compose {ns} composeText="v□"/>')); assert "'예' 앞에 겹친 글자 'v□'" in composed(p)
    # 입력 상자는 이름이 같으면 nth로 고른다. 콤보 상자는 고른 값과 첫 항목을 함께 바꾼다
    d = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:edit name="E"/><hp:edit name="E"/><hp:comboBox name="C" selectedValue="옛"><hp:listItem displayText="옛" value="옛"/></hp:comboBox></hp:run></hp:p></s>')
    stops(lambda: set_fields(d, [{'name': 'E', 'value': 'x'}]), '2개 찾음'); stops(lambda: set_fields(d, [{'name': 'E', 'nth': 3, 'value': 'x'}]), '0개 찾음')
    set_fields(d, [{'name': 'E', 'nth': 2, 'value': 'x'}, {'name': 'C', 'value': '새'}]); c = d.find(f'.//{COMBO}')
    assert [field_text(e) for e in d.iter(EDIT)] == ['', 'x'] and field_text(c) == '새' and dict(c[0].attrib) == {'displayText': '새', 'value': '새'}
    # 콤보 상자의 선택지가 여럿이면 고른 것을 맨 앞에 두고(한글이 첫 항목을 보여 준다) 나머지를 남긴다. 목록에 없는 값은 더한다
    for v, want in (('박사', '박사 학사 석사'), ('학사', '학사 석사 박사'), ('수료', '수료 학사 석사 박사')):
        d = etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:comboBox name="C" selectedValue="학사">' + ''.join(f'<hp:listItem displayText="{x}" value="{x}"/>' for x in ('학사', '석사', '박사')) + '</hp:comboBox></hp:run></hp:p></s>')
        set_fields(d, [{'name': 'C', 'value': v}]); c = d.find(f'.//{COMBO}'); assert c.get('selectedValue') == v and [(x.get('value'), x.get('displayText')) for x in c] == [(x, x) for x in want.split()], etree.tostring(c)
    # 도형만 든 문단은 빈 문단이 아니다. 꼬리말이 든 칸은 글만 바꾸고 꼬리말을 남긴다. 넣은 값이 다른 이름과 같아도 자리가 밀리지 않는다
    H2 = etree.fromstring(f'<h {ns}><hh:charProperties itemCnt="1"><hh:charPr id="0" textColor="#000000"/></hh:charProperties><hh:paraProperties itemCnt="1"><hh:paraPr id="0"/></hh:paraProperties></h>')
    tc = lambda c, r, body: f'<hp:tc><hp:subList>{body}</hp:subList><hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/></hp:tc>'
    grid = lambda *rows: etree.fromstring(f'<s {ns}><hp:p><hp:run><hp:tbl>' + ''.join('<hp:tr>' + ''.join(tc(c, r, b) for c, b in enumerate(row)) + '</hp:tr>' for r, row in enumerate(rows)) + '</hp:tbl></hp:run></hp:p></s>')
    q = lambda x: f'<hp:p paraPrIDRef="0"><hp:run charPrIDRef="0">{x}</hp:run></hp:p>'; w = lambda t: q(f'<hp:t>{t}</hp:t>')
    stops(lambda: apply(grid([w('직인'), q('<hp:ellipse/>')]), H2, {'set': [{'label': '직인', 'value': 'x'}]}), '빈 문단이 없는')
    stops(lambda: apply(grid([w('직인'), w('예') + q('<hp:ellipse/>')]), H2, {'set': [{'label': '직인', 'value': 'x', 'overwrite': True}]}), '도형 든 칸')
    d = grid([w('주소'), w('옛 글') + q('<hp:t>둘째</hp:t><hp:ctrl><hp:footer/></hp:ctrl>')]); apply(d, H2, {'set': [{'label': '주소', 'value': '가\n나', 'overwrite': True}]})
    assert cell_text(d.findall(f'.//{TC}')[1]) == '가\n나' and len(d.findall(f'.//{{{HP}}}footer')) == 1, etree.tostring(d)
    d = grid([w('직위'), q(''), w('연락처'), w('010')], [w('대표자'), q('')]); apply(d, H2, {'set': [{'label': '직위', 'value': '대표자'}, {'label': '대표자', 'value': '홍길동'}]})
    assert [cell_text(t) for t in d.findall(f'.//{TC}')] == ['직위', '대표자', '연락처', '010', '대표자', '홍길동']
    stops(lambda: apply(grid([w('가'), q('')]), H2, {'set': [{'label': '가', 'value': '1'}, {'cell': 'T0:C1:R0', 'value': '2'}]}), '같은 칸')
    # 그림 번호: png와 jpg가 같은 번호를 쓰지 않는다
    used = {'photo1'}; assert [free_number('photo', used), free_number('photo', used)] == [2, 3]
    print('ok')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'selftest': selftest()
    elif cmd == 'sign':
        import argparse
        ap = argparse.ArgumentParser(prog='hangul.py sign')
        for x in ('입력', '결과'): ap.add_argument(x)
        ap.add_argument('서명', nargs='?'); ap.add_argument('--me', action='store_true')      # --me: profile sign으로 저장한 서명 그림
        ap.add_argument('--anchor', default='(인)'); ap.add_argument('--near'); ap.add_argument('--nth', type=int); ap.add_argument('--after', action='store_true'); ap.add_argument('--height-mm', type=float)      # 주지 않으면 8mm, 쪽이 늘면 줄인다
        a = ap.parse_args(sys.argv[2:]); src, dst = getattr(a, '입력'), getattr(a, '결과')
        kit.out_path(src, dst)
        if a.me == bool(getattr(a, '서명')): raise SystemExit('서명 그림의 경로나 --me 가운데 하나를 준다')
        if a.me: setattr(a, '서명', my_info.signature())
        if not os.path.isfile(getattr(a, '서명')): raise SystemExit(f"서명 그림이 없음: {getattr(a, '서명')}")
        if a.height_mm is not None and a.height_mm <= 0: raise SystemExit('--height-mm은 0보다 큰 수여야 함')
        with open(getattr(a, '서명'), 'rb') as f: png = f.read()
        if png[:4] == b'\x89PNG': check_png(getattr(a, '서명')); png = trim_png(png)
        import tempfile
        with tempfile.TemporaryDirectory(prefix='hwpx-sign-') as work:
            was, before = kit.layout(src, work, True); sizes = [a.height_mm] if a.height_mm else [8, 6, 5, 4.5, 4, 3.5]
            for mm in sizes:                                   # 크기를 정하지 않았으면 쪽 수가 늘지 않고 내용이 더 넘치지 않는 가장 큰 크기로 넣는다
                z, doc, _ = load(src); memos = kit.hide_memos(doc)
                name, item, where = sign(z, doc, png, a.anchor, a.near, a.nth, a.after, mm); kit.show_memos(doc, memos)
                out = os.path.join(work, 'signed.hwpx')
                with z: save(z, out, {**kit.dump_doc(z, doc), 'Contents/content.hpf': with_items(z, item)}, {name: png})
                now, after = kit.layout(out, work) if was else (None, {})
                spilt = [p for p, x in (after or {}).items() if x > (before or {}).get(p, 0) + 1]
                if now == was and not spilt: break
            kit.put(out, dst)
        print(f"서명 넣음: {a.anchor} {'뒤' if a.after else '앞'}, 높이 {mm:g}mm → {dst}\n서명한 줄: {where}\n미리보기에서 자리를 확인한다")
        if was and now != was: print(f'주의: 서명을 넣자 {was}쪽이 {now}쪽이 됐다. ' + ('이 결과를 버리고 --height-mm을 줄이거나 빼고 다시 넣는다' if a.height_mm else '한글에서 서명 크기나 빈 줄을 줄인다'))
        elif was and spilt: print(f'주의: 서명을 넣자 {spilt[0]}쪽의 내용이 칸 밖으로 넘친다. ' + ('이 결과를 버리고 --height-mm을 줄이거나 빼고 다시 넣는다' if a.height_mm else '한글에서 서명 크기나 빈 줄을 줄인다'))
        elif len(sizes) > 1 and mm < 8: print(f'서명이 더 크면 쪽이 늘거나 내용이 넘쳐서 {mm:g}mm로 줄였다')
    else: print(__doc__); sys.exit(2)
