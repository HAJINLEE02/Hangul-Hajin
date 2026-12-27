"""양식 전체를 감싼 바깥 1x1 틀 표를 풀어 안쪽 문단·표를 본문으로 올린다.

왜: 표 안의 표는 한글도 rhwp도 쪽을 넘겨 나누지 못한다. 칸 내용이 한 쪽보다 길면 잘린다.
사용: hangul.py unnest 입력.hwpx 결과.hwpx
틀 표가 여럿이면(쪽마다 하나) 모두 풀고, 둘째부터는 새 쪽에서 시작하게 한다. 본문에 보통 표가 섞여 있으면 풀지 않는다.
틀 표와 같은 문단에 든 글, 쪽 설정, 누름틀은 앞뒤 문단으로 남긴다. 바깥 틀 선은 없어진다.
푼 뒤에 긴 표(글자 300자 이상 또는 10행 이상)는 「글자처럼 취급」을 끄고 쪽 넘김(CELL)을 켠다.
줄 배치 캐시(linesegarray)는 바뀐 틀의 것만 지운다(kit.settle). 한글은 캐시가 없으면 다시 계산한다.
표 바로 앞의 제목 줄(글이 있는 본문 문단, 그 앞 줄까지 두 줄)에는 「다음 문단과 함께」를 켠다. 앞 칸이 길어져도
제목 줄이 쪽 끝에 혼자 남지 않고 표와 같이 다음 쪽으로 간다.
"""
import copy, os, sys
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from hwpx_fill import save

HP, HH = '{http://www.hancom.co.kr/hwpml/2011/paragraph}', '{http://www.hancom.co.kr/hwpml/2011/head}'
P, RUN, TBL = HP + 'p', HP + 'run', HP + 'tbl'
all_text = lambda sec: ''.join(''.join(t.itertext()) for t in sec.iter(HP + 't'))


def body_tables(sec):
    return sec.findall(f'{P}/{RUN}/{TBL}')


def is_frame(tbl):
    return tbl.get('rowCnt') == '1' and tbl.get('colCnt') == '1' and tbl.find(f'.//{TBL}') is not None


def frames(sec):
    """(본문의 틀 표 수, 본문의 보통 표 수). 보통 표가 0일 때만 푼다."""
    tops = body_tables(sec); n = sum(map(is_frame, tops))
    return n, len(tops) - n


def unnest(sec):
    """본문의 표가 모두 틀 표일 때만 푼다. (푼 틀 표 수, 쪽 넘김을 켠 긴 표 수)를 돌려준다.
    보통 표가 섞여 있으면 손대지 않는다(이미 푼 문서, 본문 칸에 표를 붙여 넣은 문서)."""
    n, plain = frames(sec)
    if not n or plain: return 0, 0
    before, first, broke = all_text(sec).split(), True, False
    for p in sec.findall(P):
        broke = broke or p.get('pageBreak') == '1'                # 앞 틀 표 뒤에 이미 쪽 나눔이 있는가
        if p.find(f'{RUN}/{TBL}') is None: continue
        out, top = [], 0                                          # top: 이 틀 표에서 나온 첫 문단의 자리
        for piece in split(p):
            if piece.tag == P: out.append(piece); continue
            out += piece.find(f'{HP}tr/{HP}tc/{HP}subList').findall(P)
            if not top and p.get('pageBreak') == '1' or not first and not broke: out[top].set('pageBreak', '1')
            first, broke, top = False, False, len(out)
        at = sec.index(p); out[-1].tail = p.tail; sec.remove(p)
        for k, x in enumerate(out): sec.insert(at + k, x)
    if ''.join(all_text(sec).split()) != ''.join(before): raise SystemExit('틀 표를 풀면 글이 없어지거나 차례가 바뀜(표 캡션 등). 풀지 않고 멈춤. 한글에서 바깥 표를 직접 지운다')
    return n, sum(map(let_flow, body_tables(sec)))


def split(p):
    """틀 표가 든 문단을 [앞 문단, 틀 표, 뒤 문단, …]으로 나눈다. 글도 개체도 없는 문단은 버린다."""
    shell = lambda: etree.Element(P, dict(p.attrib))
    out, cur = [], shell()

    def flush():
        nonlocal cur
        for r in cur.findall(RUN):
            if not len(r): cur.remove(r)
        if any(c.tag != HP + 't' or ''.join(c.itertext()).strip() for r in cur for c in r):
            if out: cur.set('pageBreak', '0')
            out.append(cur)
        cur = shell()

    for run in p.findall(RUN):
        r = etree.SubElement(cur, RUN, dict(run.attrib))
        for c in list(run):
            if c.tag == TBL: flush(); out.append(c); r = etree.SubElement(cur, RUN, dict(run.attrib))
            else: r.append(c)
    flush()
    return out


def let_flow(tbl):
    """긴 표는 쪽을 넘겨 나눌 수 있게 한다. 켰으면 1."""
    if len(all_text(tbl)) < 300 and int(tbl.get('rowCnt') or 0) < 10: return 0      # ponytail: 길이로만 가름. 짧은 표는 그대로
    tbl.set('pageBreak', 'CELL'); pos = tbl.find(HP + 'pos')
    if pos is not None:
        if pos.get('treatAsChar') == '1':                         # 글자처럼 놓였던 표: 제 문단 자리에 그대로 있게 한다
            tbl.set('textWrap', 'TOP_AND_BOTTOM')
            for k, v in (('vertRelTo', 'PARA'), ('vertOffset', '0'), ('horzOffset', '0'), ('flowWithText', '1'), ('allowOverlap', '0')): pos.set(k, v)
        pos.set('treatAsChar', '0'); pos.set('horzRelTo', 'PARA')
    return 1


def keep_titles(sec, head):
    """표 바로 앞 제목 줄의 문단 모양을 「다음 문단과 함께」를 켠 사본으로 바꾼다. 바꾼 줄 수를 돌려준다.
    사본은 목록 맨 끝에 붙인다(가운데 끼우면 한글이 뒤 번호를 밀려 읽는다). 80자가 넘는 문단은 제목으로 보지 않는다."""
    props = head.find(f'.//{HH}paraProperties')
    if props is None: return 0
    paras = sec.findall(P)
    has_tbl = lambda p: p.find(f'{RUN}/{TBL}') is not None
    text = lambda p: ''.join(''.join(t.itertext()) for t in p.findall(f'{RUN}/{HP}t')).strip()
    title = lambda p: not has_tbl(p) and 0 < len(text(p)) <= 80 and p.find(f'{RUN}/{HP}secPr') is None
    pick = []
    for i in range(len(paras) - 1):
        if title(paras[i]) and has_tbl(paras[i + 1]):
            pick.append(paras[i])
            if i and title(paras[i - 1]): pick.append(paras[i - 1])      # 「<…만 작성>」 + 「* 일정표 제목」처럼 두 줄짜리 제목
    by_id = {x.get('id'): x for x in props.findall(HH + 'paraPr')}
    made, n = {}, 0
    for p in pick:
        old = p.get('paraPrIDRef')
        if old not in made:
            src = by_id.get(old)
            marks = [] if src is None else list(src.iter(HH + 'breakSetting'))
            if not marks: made[old] = None
            elif all(m.get('keepWithNext') == '1' for m in marks): made[old] = old
            else:
                new = copy.deepcopy(src); new.set('id', str(max(int(k) for k in by_id) + 1))
                for m in new.iter(HH + 'breakSetting'): m.set('keepWithNext', '1')
                props.append(new); by_id[new.get('id')] = new; props.set('itemCnt', str(len(props.findall(HH + 'paraPr'))))
                made[old] = new.get('id')
        if made[old] and made[old] != old: p.set('paraPrIDRef', made[old]); n += 1
    return n


def convert(src, dst):
    """src(hwpx)를 풀어 dst에 쓴다. 한 일을 글로 돌려준다."""
    with kit.open_hwpx(src) as z:
        doc, head = kit.read_doc(z), etree.fromstring(z.read('Contents/header.xml'))
        mixed = any(n and plain for n, plain in map(frames, doc))
        opened = [unnest(sec) for sec in doc]
        kept = sum(keep_titles(sec, head) for sec in doc)
        save(z, dst, {**kit.dump_doc(z, doc), 'Contents/header.xml': kit.dump(head)})
    n, long = (sum(x) for x in zip(*opened))
    said = [f'틀 표 {n}개를 풀었음(쪽 넘김을 켠 긴 표 {long}개). 바깥 테두리 선이 없어졌다'] if n else []
    if mixed: said.append('틀 표처럼 보이는 표가 있지만 본문에 보통 표도 있어 풀지 않은 곳이 있음')
    if not said: said.append('틀 표가 없음')
    if kept: said.append(f'표 앞 제목 {kept}줄에 「다음 문단과 함께」를 켰음')
    return '. '.join(said)


if __name__ == '__main__':
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    kit.out_path(*sys.argv[1:])
    print(convert(*sys.argv[1:]))
    print(f'→ {sys.argv[2]}\n다음: check, pdf로 모든 쪽을 본다')
