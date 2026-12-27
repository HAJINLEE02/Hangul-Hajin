"""채운 양식(hwp·hwpx)을 내기 전에 기계로 볼 수 있는 것을 본다.
사용: hangul.py check 파일 [--base 원본양식]

문제마다 한 줄을 낸다. --base를 주면 원본 양식도 같이 보고, 양식에 처음부터 있던 문제에 표시를 붙인다.
- [막힘] 틀 표: 본문 전체가 바깥 1×1 표 안에 있다. 내용이 한 쪽을 넘으면 한글에서도 잘린다 → unnest
- [막힘] 넘침: rhwp가 칸이나 쪽 밖으로 넘친 내용을 찾았다(내용이 잘린다). 원본 양식의 같은 쪽도 그만큼(3mm까지 차이) 넘쳤으면 [확인]
- [막힘] 마크다운 흔적: 글에 `**`, 줄 머리 `#`, `|` 가 남았다
- [확인] 예시 글 모양: 기울임이거나 검정이 아닌 글(#222222 같은 검정에 가까운 무채색은 본문으로 본다). 안 지운 예시이거나, 예시 모양을 물려받은 내용이다
- [확인] 빈 자리: `20  년  월  일`, `00일`, `(  )`, `○○○`, `{{이름}}`처럼 안 채운 자리
- [확인] 서명 자리: `(인)`·`(서명)`·`(서명 또는 인)`·`(날인)`이 든 문단에 그림이 없다
- [확인] 한글 메모: 검토자의 메모가 남았다. 메모 속의 글은 점검하지 않는다
- [확인] 줄 배치 캐시: 고친 글의 둘레에 옛 줄 배치가 남아 있으면 글이 겹쳐 보인다 → unnest가 지운다
종료 값: 0 막힘 없음([확인]은 있을 수 있다), 1 [막힘]이 있음, 2 넘침을 검사하지 못함(rhwp가 없거나 실패).
"""
import argparse, copy, os, re, sys, tempfile
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, my_info
from hwpx_fill import t_text

HP = 'http://www.hancom.co.kr/hwpml/2011/paragraph'
HH = 'http://www.hancom.co.kr/hwpml/2011/head'
q = lambda ns, n: f'{{{ns}}}{n}'


def plain_color(c):
    """검정·흰색, 그리고 검정에 가까운 무채색(#111111, #222222, #333333)은 본문 글씨로 본다. 양식이 본문을 #222222로 쓰기도 한다."""
    c = c.lstrip('#').upper()
    if c in ('000000', 'FFFFFF', 'NONE'): return True
    if len(c) != 6: return False
    v = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return max(v) <= 0x33 and max(v) - min(v) <= 0x10


def markdown(text):
    """글에 남은 마크다운. 논문 표의 유의수준 별표(0.21**, ** p<0.01)는 마크다운이 아니다."""
    t = re.sub(r'(?<=[\d)])\*{1,3}|(?<!\*)\*{1,3}(?=\s*p\s*[<≤=])', '', text)
    return '**' in t or bool(re.match(r'\s*(#{1,6} |\|)', text))


def look(path):
    """글과 구조를 본다. [(막힘·확인, 종류, 설명)]"""
    import hwpx_unnest                                          # 서로 부르지 않게 여기서 부른다
    with kit.open_hwpx(path) as z: doc, head = kit.read_doc(z), etree.fromstring(z.read('Contents/header.xml'))
    memos = kit.hide_memos(doc)
    out, found = [], [hwpx_unnest.frames(s) for s in doc]
    if memos: out.append(('확인', '한글 메모', f'{len(memos)}개가 남음. 제출할 파일이면 한글에서 메모를 지운다'))
    if any(n and not plain for n, plain in found): out.append(('막힘', '틀 표', '본문 전체가 바깥 1×1 표 안에 있음. 내용이 한 쪽을 넘으면 잘림 → unnest'))
    if any(n and plain for n, plain in found): out.append(('확인', '틀 표', '틀 표 모양의 표가 있는데 본문에 다른 표도 있어 unnest가 풀지 않음. 잘림을 PDF로 본다'))
    example = {cp.get('id') for cp in head.iter(q(HH, 'charPr')) if cp.find(q(HH, 'italic')) is not None or not plain_color(cp.get('textColor') or '#000000')}
    struck = {cp.get('id') for cp in head.iter(q(HH, 'charPr')) for s in cp.findall(q(HH, 'strikeout')) if s.get('shape', 'NONE') not in ('NONE', '3D')}
    for p in doc.iter(q(HP, 'p')):
        runs = p.findall(q(HP, 'run'))
        text = ''.join(t_text(t) for r in runs for t in r.findall(q(HP, 't')))
        if not text.strip(): continue
        say = repr(my_info.cut(text.strip(), 40))
        styled = ''.join(t_text(t) for r in runs if r.get('charPrIDRef') in example for t in r.findall(q(HP, 't'))).strip()
        if styled: out.append(('확인', '예시 글 모양', repr(my_info.cut(styled, 40))))
        cut = ''.join(t_text(t) for r in runs if r.get('charPrIDRef') in struck for t in r.findall(q(HP, 't'))).strip()
        if cut: out.append(('확인', '취소선이 그어진 글', repr(my_info.cut(cut, 40))))
        if markdown(text): out.append(('막힘', '마크다운 흔적', say))
        if re.search(r'(?<!\d)20\s+년|년\s{2,}월|월\s{2,}일|(?<!\d)00[일시]|\(\s{2,}\)|_{3,}|[○◯]{2,}|\{\{.*?\}\}', text): out.append(('확인', '빈 자리', say))
        if re.search(r'\(\s*(인|서명|날인|서명\s*(또는|/|,|·)\s*(날)?인)\s*\)', text) and p.find(f'{q(HP, "run")}/{q(HP, "pic")}') is None: out.append(('확인', '서명 자리에 그림 없음', say))
    n = kit.settle(copy.deepcopy(doc), kit.layouts(doc))
    if n: out.append(('확인', '줄 배치 캐시', f'{n}개가 남음 → unnest'))
    return out


def check(path, base=None):
    """(문제 줄, 종료 값)"""
    with tempfile.TemporaryDirectory(prefix='hwpx-check-') as work:
        cur = kit.to_hwpx(path, work); found, (count, over) = look(cur), kit.layout(cur, work, bool(base))      # 원본과 비교할 때는 둘 다 줄을 다시 나눠 그린다
        old, old_over, sizes = set(), {}, []
        if base:
            import hwpx_unnest
            sub = os.path.join(work, 'base'); os.mkdir(sub); b = kit.to_hwpx(base, sub); old = set(look(b))
            if not any(k[:2] == ('막힘', '틀 표') for k in found):      # 채운 파일이 이미 풀렸으면 원본도 풀어서 같은 조건으로 본다
                hwpx_unnest.convert(b, os.path.join(sub, 'open.hwpx')); b = os.path.join(sub, 'open.hwpx')
            was, old_over = kit.layout(b, sub, True); old_over = old_over or {}; sizes = [was, count]
    out = []
    for level, kind, text in found:
        mark = (level, kind, text) in old and kind in ('예시 글 모양', '마크다운 흔적', '취소선이 그어진 글')
        out.append(f"[{'확인' if mark else level}] {kind}: {text}" + (' (원본 양식에도 있는 글)' if mark else ''))
    if sizes and all(sizes) and sizes[0] != sizes[1]: out.append(f'[확인] 쪽 수(미리보기 기준): 원본 양식은 {sizes[0]}쪽인데 {sizes[1]}쪽임. 한 쪽짜리 양식이 밀렸으면 글이나 서명 크기를 줄인다')
    if over is None: out.append('[확인] 넘침 검사를 못 함: rhwp가 없거나 이 파일을 그리지 못함. 한글에서 열어 쪽마다 눈으로 본다')
    for page, mm in sorted((over or {}).items()):
        if mm <= old_over.get(page, -9) + 3: out.append(f'[확인] 넘침: {page}쪽 {mm:.0f}mm(원본 양식도 이 쪽이 {old_over[page]:.0f}mm 넘침). 한글에서 열어 잘리는지 본다')
        else:
            was = f'. 원본 양식은 {old_over[page]:.0f}mm' if page in old_over else ''
            out.append(f'[막힘] 넘침: {page}쪽에서 내용이 {mm:.0f}mm 넘침(rhwp{was}). 틀 표를 풀거나 내용을 줄인다')
    return out, 1 if any(l.startswith('[막힘]') for l in out) else 2 if over is None else 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(prog='hangul.py check', usage='hangul.py check 파일 [--base 원본양식]')
    ap.add_argument('path'); ap.add_argument('--base')
    a = ap.parse_args()
    lines, code = check(a.path, a.base)
    print('\n'.join(lines) if lines else '문제 없음')
    sys.exit(code)
