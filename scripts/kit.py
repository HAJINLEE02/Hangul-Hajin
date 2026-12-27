"""여러 도구가 함께 쓰는 것: rhwp 찾기, hwp를 hwpx로 바꾸기, 입력과 결과 경로 검사, 구역 읽고 쓰기."""
import glob, json, os, re, shutil, subprocess, sys, zipfile
from lxml import etree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HP = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'; PARA, SEG = HP + 'p', HP + 'linesegarray'
os.environ.setdefault('RHWP_WEBFONT_CACHE', os.path.join(ROOT, '.tools', 'webfonts'))      # rhwp가 받는 글꼴을 홈 폴더의 .cache가 아니라 이 폴더에 둔다
FORCE = '--force' in sys.argv                             # 이미 있는 결과 파일을 덮어써도 된다는 뜻
sys.argv = [a for a in sys.argv if a != '--force']


def rhwp():
    """rhwp 실행 파일. 환경 변수 RHWP, 없으면 setup이 받은 것(.tools). 없으면 None."""
    own = glob.glob(os.path.join(glob.escape(ROOT), '.tools', '**', 'rhwp.exe' if os.name == 'nt' else 'rhwp'), recursive=True)
    return next((os.path.abspath(p) for p in [os.environ.get('RHWP')] + own if p and os.path.isfile(p)), None)


def run(cmd, cwd=None):
    """rhwp에는 cwd로 임시 폴더를 주고 파일 이름만 넘긴다(윈도 계정 이름이 한글이면 임시 폴더 경로에도 한글이 든다)."""
    return subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', cwd=cwd)


def fresh(path, always=False):
    """미리보기용 사본에서, 줄 배치 캐시가 일부만 남은 문서(고친 문서)의 캐시를 모두 지운다. rhwp는 남은 캐시의 옛 자리를 그대로 믿어 글을 자르거나 겹쳐 그린다. 한글은 다시 계산한다.
    always: 온전한 문서도 지운다(고친 문서와 같은 조건으로 비교할 때)."""
    with open_hwpx(path) as z:
        doc = read_doc(z); has = [bool(m[2]) for _, m in layouts(doc)]
        if not any(has) or all(has) and not always: return
        for x in list(doc.iter(SEG)): x.getparent().remove(x)
        new = {n: dump(s) for n, s in zip(section_names(z), doc)}
        with zipfile.ZipFile(path + '.new', 'w') as o:
            for i in z.infolist(): o.writestr(i, new.get(i.filename) or z.read(i.filename))
    os.replace(path + '.new', path)


def draw(tool, work, name, out='out.pdf'):
    """work 폴더의 name을 rhwp로 그린다. (PDF 경로나 None, rhwp가 한 말)"""
    pdf = os.path.join(work, out)
    if os.path.exists(pdf): os.remove(pdf)
    if name.endswith('.hwpx'): fresh(os.path.join(work, name))
    r = run([tool, 'export-pdf', name, '-o', out], work)
    ok = not r.returncode and os.path.exists(pdf) and os.path.getsize(pdf)
    return pdf if ok else None, r.stdout + r.stderr


def layout(path, work, again=False):
    """미리보기의 (쪽 수, {쪽: 가장 많이 넘친 mm}). rhwp가 없거나 그리지 못하면 (None, None). again: 고친 문서와 비교할 원본. 줄을 다시 나눠 그린다."""
    tool = rhwp()
    if not tool: return None, None
    shutil.copyfile(path, os.path.join(work, 'look.hwpx'))      # 한글이 든 경로를 피하려고 사본으로 본다
    if again: fresh(os.path.join(work, 'look.hwpx'), True)
    pdf, said = draw(tool, work, 'look.hwpx', 'look.pdf'); n, over = re.search(r'(\d+)페이지', said), {}
    if not pdf: return None, None
    for page, px in re.findall(r'LAYOUT_OVERFLOW\w*: page=(\d+).*?overflow=([\d.]+)px', said):
        over[int(page) + 1] = max(over.get(int(page) + 1, 0), float(px) * 25.4 / 96)      # rhwp는 96dpi 화소로 알려 준다
    return int(n[1]) if n else None, over


def pages(path, work): return layout(path, work)[0]


def open_hwpx(path):
    """hwpx를 연다. 없는 파일, hwp, 다른 파일이면 알아들을 수 있는 글로 멈춘다."""
    if not os.path.isfile(path): raise SystemExit(f'파일이 없음: {path}')
    if path.lower().endswith('.hwp'): raise SystemExit(f'이 명령은 hwpx만 받음: {path}\n한글에서 「다른 이름으로 저장 → HWPX」로 저장한 파일을 쓴다')
    try:
        z = zipfile.ZipFile(path)
        if 'Contents/section0.xml' in z.namelist():
            for n in section_names(z) + ['Contents/header.xml']: etree.fromstring(z.read(n))
            return z
    except (zipfile.BadZipFile, OSError, KeyError, RuntimeError, etree.XMLSyntaxError): pass      # RuntimeError: 암호가 걸린 zip
    raise SystemExit(f'hwpx 파일이 아니거나 깨졌거나 암호가 걸림: {path}')


def section_names(z):
    return sorted((n for n in z.namelist() if re.fullmatch(r'Contents/section\d+\.xml', n)), key=lambda n: int(re.search(r'\d+', n).group()))


def read_doc(z):
    """모든 구역을 <doc> 아래에 모아 한 문서처럼 다룬다. 표 번호는 구역을 이어서 센다."""
    doc = etree.Element('doc')
    for n in section_names(z): doc.append(etree.fromstring(z.read(n)))
    return doc


def memo_fields(doc):
    return [f for f in doc.iter('{http://www.hancom.co.kr/hwpml/2011/paragraph}fieldBegin') if f.get('type') == 'MEMO']


def hide_memos(doc):
    """한글 메모 속의 글을 잠시 뺀다. 메모의 글을 본문으로 세거나 바꾸지 않게 한다. show_memos로 되돌린다."""
    kept = [(f.get('id'), f.index(sub), sub) for f in memo_fields(doc) for sub in f if sub.tag.endswith('}subList')]
    for _, _, sub in kept: sub.getparent().remove(sub)
    return kept


def show_memos(doc, kept):
    here = memo_fields(doc)
    for fid, at, sub in kept:
        f = next((x for x in here if x.get('id') == fid), None)
        if f is None: raise SystemExit('메모가 달린 글이 지워져 메모를 잃게 됨. 그 글은 replace_once로 바꾼다')
        here.remove(f); f.insert(at, sub)


def dump(el):
    return etree.tostring(el, xml_declaration=True, encoding='UTF-8', standalone=True, with_tail=False)


def layouts(doc):
    """줄 배치 캐시(linesegarray)를 그대로 두어도 되는지 볼 표시. 문단마다 (문단, (안의 내용, 칸 너비, 줄 배치)). 안쪽 문단이 먼저 나온다. 메모 속은 보지 않는다."""
    out = []
    def go(e, wide=None):
        if e.tag == HP + 'tc': wide = tuple(e.find(HP + x).get(y) for x, y in (('cellSz', 'width'), ('cellMargin', 'left'), ('cellMargin', 'right')) if e.find(HP + x) is not None)
        memo = e.tag == HP + 'fieldBegin' and e.get('type') == 'MEMO'
        kids = tuple(go(c, wide) for c in e if isinstance(c.tag, str) and c.tag != SEG and not (memo and c.tag == HP + 'subList'))
        mark = hash((e.tag, tuple(sorted(e.attrib.items())), e.text, kids))
        if e.tag == PARA: out.append((e, (mark, wide, tuple(etree.tostring(s) for s in e.iterfind(SEG)))))
        return hash((mark, e.tail))
    go(doc); return out


def settle(doc, old):
    """old(고치기 전의 layouts)와 똑같은 문단만 줄 배치 캐시를 남기고, 바뀐 문단과 그 문단을 감싼 바깥 문단의 것은 지운다. 지운 수를 돌려준다.
    모두 지우면 손대지 않은 글까지 한글이 줄을 다시 나눠, 빽빽한 한 쪽 양식이 두 쪽이 된다. 바뀐 문단에 남기면 옛 줄 수로 그려 글이 겹친다."""
    dirty, split, n, now, known = set(), {}, 0, layouts(doc), {m for _, m in old}
    for p, mark in now:
        box, segs = p.getparent(), p.findall(SEG)
        if box not in split:                                        # 쪽을 넘어 나뉜 칸(줄의 자리가 되돌아감): 앞이 바뀌면 나뉘는 자리도 바뀌므로 늘 지운다
            tops = [int(x.get('vertpos', 0)) for x in box.iterfind(f'{PARA}/{SEG}/{HP}lineseg')] if box.getparent() is not None and box.getparent().tag == HP + 'tc' else []
            split[box] = tops != sorted(tops)
        if segs and p not in dirty and not split[box] and mark in known: continue
        for x in segs: p.remove(x); n += 1
        dirty.update(p.iterancestors())
    if not n and len(now) < len(old):                               # 본문 문단을 지우기만 했음: 가장 짧은 본문 문단의 것을 지워, 고친 문서임을 fresh가 알게 한다(짧은 줄은 다시 나눠도 그대로다)
        own = [p for p, m in now if m[2] and p.getparent().tag != HP + 'subList']
        for x in min(own, key=lambda p: (len(p.findall(f'{SEG}/{HP}lineseg')), len(''.join(p.itertext())))).findall(SEG) if own else []: x.getparent().remove(x); n += 1
    return n


def dump_doc(z, doc):
    settle(doc, layouts(read_doc(z)))
    return {n: dump(s) for n, s in zip(section_names(z), doc)}


def out_path(src, dst, ext='.hwpx'):
    """결과 경로를 본다. 확장자가 다르거나, 폴더가 없거나, 이미 있는 파일이면 멈춘다(원본을 덮어쓰지 않게)."""
    if not dst.lower().endswith(ext): raise SystemExit(f"결과 파일 이름은 {ext if isinstance(ext, str) else ' 또는 '.join(ext)}로 끝나야 함: {dst}")
    if not os.path.isdir(os.path.dirname(os.path.abspath(dst))): raise SystemExit(f'결과를 둘 폴더가 없음: {os.path.dirname(dst)}')
    if os.path.exists(dst):
        if os.path.exists(src) and os.path.samefile(src, dst): raise SystemExit('입력과 출력은 다른 파일이어야 함')
        if not FORCE: raise SystemExit(f'이미 있는 파일: {dst}\n다른 이름을 쓴다. 덮어써도 되는 파일이면 명령 끝에 --force를 붙인다')


def put(tmp, dst):
    """다 만든 파일을 dst에 놓는다. 옆에 먼저 쓰고 바꿔 넣어, 도중에 실패해도 반쯤 쓴 파일이 남지 않는다."""
    near = dst + '.tmp'
    try: shutil.copyfile(tmp, near); os.replace(near, dst)
    finally:
        if os.path.exists(near): os.remove(near)


def to_hwpx(path, work):
    """hwp면 work 폴더에 hwpx로 바꾼 파일을, hwpx면 그 경로를 돌려준다. 원본과 같게 바꾸지 못하면 멈춘다."""
    if not path.lower().endswith('.hwp'): open_hwpx(path).close(); return path
    if not os.path.isfile(path): raise SystemExit(f'파일이 없음: {path}')
    tool, name, ask = rhwp(), os.path.basename(path), '한글에서 「다른 이름으로 저장 → HWPX」로 저장한 파일을 쓴다'
    if not tool: raise SystemExit(f'hwp를 바꿀 rhwp가 없음. hangul.py setup을 다시 실행하거나, {ask}')
    out = os.path.join(work, 'in.hwpx')
    shutil.copyfile(path, os.path.join(work, 'in.hwp'))
    r = run([tool, 'export-hwpx', 'in.hwp', 'in.hwpx', '--verify', '--verify-pages', '--json'], work)
    try: v = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError): v = {}
    if not os.path.exists(out): raise SystemExit(f'hwp를 읽지 못함: {name}. {ask}\n{(r.stderr or r.stdout).strip()[-200:]}')
    if r.returncode or not v.get('verify', {}).get('identical') or not v.get('verifyPages', {}).get('identical'):
        raise SystemExit(f'hwp를 원본과 똑같이 바꾸지 못함: {name}. {ask}')
    print(f'hwp → hwpx: {name} (본문과 쪽 나눔이 원본과 같음. 한글 메모는 옮기지 못한다)', file=sys.stderr)
    return out
