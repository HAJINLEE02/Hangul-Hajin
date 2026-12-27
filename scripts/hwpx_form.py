"""양식(hwp·hwpx) 채우기의 입구. 값 파일 하나로 두 엔진을 함께 쓴다. 보통은 hangul.py가 부른다.
  A = hwpx_fill.py(이 폴더): 좌표·nth로 칸 지정, 예시 글 모양을 검은 보통 글씨로, 체크박스, 사진
  B = vendor/hangeul-gosu/tools/fill_form.py: 표 줄 채우기·늘리기, 합계 줄, 아래 칸, 제목 아래 문단, 글 바꾸기, 안내문 지우기

사용: hangul.py inspect 양식 [--full] | map 양식 [--json] | fill 양식 결과.hwpx [값.json] [--me]
값.json의 항목과 뜻은 guide/values.md에 있다. --me는 저장한 내 정보(my_info.py)로 이름 칸 옆 빈칸을 채운다.

B는 이름만 맞으면 묻지 않고 채운다. 그래서 채우기 전에 precheck가 잘못 채울 수 있는 곳을 모두 찾아 한꺼번에 알리고 멈춘다.
차례: A → B(안내문 지우기) → B(글 바꾸기) → precheck → B(채우기) → 넣은 글이 결과에 모두 있는지 확인. 하나라도 틀리면 결과 파일을 만들지 않는다.
"""
import copy, json, os, re, shutil, sys, tempfile, zipfile
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(os.path.dirname(HERE), 'vendor', 'hangeul-gosu', 'tools', 'fill_form.py')
sys.path.insert(0, HERE)
import hwpx_fill, hwpx_memos, kit, my_info
from hwpx_check import plain_color

HP = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'
HH = '{http://www.hancom.co.kr/hwpml/2011/head}'
A_KEYS = {'set', 'check', 'fields', 'pictures'}
DROPS = {'drop', 'drop_guides'}
LS = '\u2028'                                               # 줄바꿈 표시(B에 넘길 때만 쓴다)
B_KEYS = {'cells', 'below', 'after', 'rows', 'total', 'trim_rows'}
FIND = {'name', 'cell', 'label', 'nth', 'near'}
ITEM = {'set': {'cell', 'label', 'nth', 'value', 'overwrite'}, 'check': FIND | {'on'}, 'fields': FIND | {'value'}, 'pictures': {'cell', 'label', 'nth', 'image', 'images', 'width_mm', 'height_mm'}}


def gosu():
    """B의 함수(이름 칸 찾기 규칙)를 그대로 쓴다. 규칙을 베껴 두면 서로 어긋난다."""
    d = os.path.dirname(B)
    if d not in sys.path: sys.path.insert(0, d)
    import fill_form
    return fill_form


def stop(problems):
    raise SystemExit('채우지 않고 멈춤. 결과 파일을 만들지 않았다. 고칠 것 ' + f'{len(problems)}개:\n' + '\n'.join(f'- {p}' for p in problems))


def normalize(spec):
    """값 파일의 모양과 값의 종류를 본다. 숫자는 글로 바꾼다. 틀린 곳을 모두 모아 알린다. 빈 값으로 둔 항목은 뺀다(map이 만든 뼈대)."""
    if not isinstance(spec, dict): raise SystemExit('값 파일은 { }로 싼 JSON이어야 함')
    bad = []

    def text(v, at, name=''):
        if isinstance(v, bool) or not isinstance(v, (str, int, float)): bad.append(f'{at}: 따옴표로 싼 글이어야 함({my_info.cut(json.dumps(v, ensure_ascii=False), 40)})'); return ''
        v = str(v).replace('\r\n', '\n')
        if re.search('[\x00-\x08\x0b-\x1f\ud800-\udfff\ufffe\uffff]', v): bad.append(f'{at}: 쓸 수 없는 제어 문자가 들었음')
        no = my_info.forbidden(name, v)
        if no: bad.append(f'{at}: {no}')
        return v

    def kind(v, t, at, say):
        if isinstance(v, t): return True
        bad.append(f'{at}: {say}'); return False

    out, empty = {}, []
    for k, v in spec.items():
        if k in ('cells', 'below', 'after', 'total', 'replace', 'rows'):
            if not kind(v, dict, k, '{"이름": 값} 모양이어야 함'): continue
            got = {}
            for name, x in v.items():
                at = f'{k}[{name}]'
                if k == 'rows':
                    if kind(x, list, at, '[["첫 칸", "둘째 칸"], …] 모양이어야 함'):
                        rows = [[text(c, f'{at}[{i}]', (name.split('|') + [''] * len(r))[j]) for j, c in enumerate(r)] for i, r in enumerate(x) if kind(r, list, f'{at}[{i}]', '["첫 칸", "둘째 칸"] 모양이어야 함(rows)')]
                        got[name] = [r for r in rows if any(c.strip() for c in r)]
                elif k == 'total' and isinstance(x, list): got[name] = [text(c, at, name) for c in x]
                else: got[name] = text(x, at, '' if k == 'replace' else name)
                if k == 'replace' and got[name] == '' and x == '': bad.append(f'{at}: 바꿀 값이 빈 글임. 쓰지 않을 항목은 지운다. 글을 지우려면 빈칸 하나(" ")를 준다')
                if not name.strip(): bad.append(f'{k}: 이름이 빈 글인 항목이 있음')
            out[k] = {n: x for n, x in got.items() if x not in ('', [])}; empty += [n for n, x in got.items() if x in ('', [])]
        elif k == 'replace_once':
            if kind(v, list, k, '[["옛 글", "새 글"]] 모양이어야 함'):
                olds = [r[0] for r in v if isinstance(r, list) and r] + list(spec['replace'] if isinstance(spec.get('replace'), dict) else [])
                bad += [f'{k}: 옛 글이 같은 항목이 둘임: {x!r}(replace와도 겹치지 않아야 함)' for i, x in enumerate(olds) if x in olds[:i]]
                out[k] = [[text(c, f'{k}[{i}]') for c in r] for i, r in enumerate(v) if kind(r, list, f'{k}[{i}]', '["옛 글", "새 글"] 모양이어야 함')]
                if any(len(r) != 2 or not r[0].strip() for r in out[k]): bad.append(f'{k}: ["옛 글", "새 글"] 두 개씩이고 옛 글은 빈 글이 아니어야 함')
        elif k in ITEM:
            if not kind(v, list, k, '[{…}] 모양이어야 함'): continue
            out[k] = []
            for i, it in enumerate(v):
                at = f'{k}[{i}]'
                if not kind(it, dict, at, '{…} 모양이어야 함'): continue
                it = dict(it)
                if set(it) - ITEM[k]: bad.append(f"{at}: 모르는 항목 {', '.join(sorted(set(it) - ITEM[k]))}")
                where = sorted(set(it) & {'cell', 'label', 'name', 'near'})
                if not where: bad.append(f'{at}: cell이나 label이 있어야 함')
                if len(where) > 1: bad.append(f"{at}: {'·'.join(where)} 가운데 하나만 쓴다")
                bad += [f'{at}.{w}: 빈 글이 아닌 글이어야 함' for w in where if not isinstance(it[w], str) or not it[w].strip()]
                if 'nth' in it and 'cell' in it and k not in ('check', 'fields'): bad.append(f'{at}.nth: 좌표(cell)와 함께 쓰지 않는다')
                if 'value' in ITEM[k]: it['value'] = text(it.get('value'), at + '.value', str(it.get('label') or it.get('name') or ''))
                if k == 'pictures':
                    pics = it.get('images', [it.get('image')])
                    if not isinstance(pics, list) or not pics or not all(isinstance(x, str) and x.strip() for x in pics) or len({'image', 'images'} & set(it)) != 1:
                        bad.append(f'{at}: "image": "파일"이나 "images": ["파일", …] 가운데 하나가 있어야 함')
                if 'nth' in it and (isinstance(it['nth'], bool) or not isinstance(it['nth'], int) or it['nth'] < 1): bad.append(f'{at}.nth: 1부터 세는 수여야 함')
                for m in ('width_mm', 'height_mm'):
                    if m in it and (isinstance(it[m], bool) or not isinstance(it[m], (int, float)) or it[m] <= 0): bad.append(f'{at}.{m}: 0보다 큰 수여야 함')
                for b in ('overwrite', 'on'):
                    if b in it and not isinstance(it[b], bool): bad.append(f'{at}.{b}: true나 false여야 함')
                if it.get('value', 'x') == '': empty.append(it.get('label') or it.get('cell') or it.get('name') or at)      # 빈 값으로 칸을 지우지 않는다
                else: out[k].append(it)
        elif k in ('drop', 'allow_multi'):
            if kind(v, list, k, '["글", …] 모양이어야 함'):
                out[k] = [text(x, k) for x in v]
                if any(not x.strip() for x in out[k]): bad.append(f'{k}: 빈 글이 들었음')
        elif k in ('drop_guides', 'trim_rows'):
            if kind(v, bool, k, 'true나 false여야 함'): out[k] = v
        else: bad.append(f'모르는 항목: {k}')
    if bad: stop(bad)
    if empty: print('  건너뜀(값이 빈 글): ' + ', '.join(empty), file=sys.stderr)
    return {k: v for k, v in out.items() if v}


def sections(path):
    with zipfile.ZipFile(path) as z: return kit.read_doc(z), etree.fromstring(z.read('Contents/header.xml'))


def precheck(path, spec, out):
    """B가 잘못 채울 수 있는 곳을 모두 찾아 멈춘다. 채울 빈칸이 예시 글 모양(색·기울임)이면 검은 보통 글씨로 바꾼 사본을 out에 쓴다.
    채울 파일의 경로를 돌려준다."""
    F, (doc, head), bad, seen, plain, taken, grew = gosu(), sections(path), [], {}, [], {}, False
    allow = set(spec.get('allow_multi', []))
    guide = {cp.get('id') for cp in head.iter(HH + 'charPr') if cp.find(HH + 'italic') is not None or not plain_color(cp.get('textColor') or '#000000')}
    at = {tc: f'T{i}:C{col}:R{row}' for i, _, cells in hwpx_fill.tables(doc) for col, row, _, tc in cells}
    struck = guide | {cp.get('id') for cp in head.iter(HH + 'charPr') if hwpx_fill.struck(cp)}      # 빈칸에 걸린 취소선도 함께 지운다
    runs = lambda tc, ids=guide: [r for p in F.cell_paras(tc) for r in p.findall(HP + 'run') if r.get('charPrIDRef') in ids]
    objects = lambda tc: any(c.tag != HP + 't' for p in F.cell_paras(tc) for c in p.findall(HP + 'run/*'))
    names, notes = {F.norm(k) for kind in ('cells', 'below', 'total') for k in spec.get(kind, {})}, []

    def target(kind, k, tc, found=True):
        if found: seen.setdefault(k, []).append(at[tc])
        other = taken.setdefault(tc, f'{kind}[{k}]')
        if other != f'{kind}[{k}]': bad.append(f'{other}과 {kind}[{k}]: 두 항목이 같은 칸 {at[tc]}을 채움. 하나만 남긴다')
        old = F.cell_raw(tc)
        if objects(tc): bad.append(f'{kind}[{k}]: 채울 칸 {at[tc]}에 표·그림·체크박스·꼬리말 같은 것이 들었음. 그대로 채우면 지워질 수 있다. set으로 좌표를 주거나 replace를 쓴다')
        elif old and not (kind == 'cells' and old in F.UNITS):
            bad.append(f'{kind}[{k}]: 채울 칸 {at[tc]}에 이미 글이 있음({my_info.cut(old, 30)!r}{", 예시 글 모양" if runs(tc) else ""}). 바꿔도 되면 set + "overwrite": true, 일부만 바꾸려면 replace')
        else: plain.extend(runs(tc, struck))

    for tbl in doc.iter(HP + 'tbl'):
        grid = F.grid_of(tbl)
        for (r, c), (tc, rs, cs) in grid.items():
            for kind, pos in (('cells', (r, c + cs)), ('below', (r + rs, c))):
                for k in spec.get(kind, {}):
                    if F.cell_text(tc) == F.norm(k) and pos in grid: target(kind, k, grid[pos][0])
        trs = tbl.findall(HP + 'tr')
        for k, data in spec.get('rows', {}).items():
            ks = [F.norm(x) for x in k.split('|')]
            if not trs or F.row_texts(trs[0])[:len(ks)] != ks: continue
            seen.setdefault('rows ' + k, []).append(at[trs[0].find(HP + 'tc')].split(':')[0])
            body = [tr for tr in trs[1:] if (F.row_texts(tr) or [''])[0] not in F.TOTAL]
            texts, styled = [F.row_texts(tr) for tr in body], [r for tr in body for tc in tr.findall(HP + 'tc') for r in runs(tc)]
            use = [tr for tr, t in zip(body, texts) if not any(t)] or body[-1:]      # B가 채우거나 베낄 줄
            if any(objects(tc) for tr in use for tc in tr.findall(HP + 'tc')):
                bad.append(f'rows[{k}]: 채울 줄에 표·그림·체크박스 같은 것이 들었음. 줄을 늘리면 그것까지 베낀다. set으로 좌표를 하나씩 준다')
            if any(''.join(r.itertext()).strip() for r in styled) or any(re.match(r'[(\[<※]?예(시|[:)])', x) for t in texts for x in t):
                bad.append(f'rows[{k}]: 표에 예시 줄(색·기울임 글이나 「예)」로 시작하는 글)이 있음. rows는 예시 줄을 남기고 그 뒤에 줄을 붙인다. 예시 칸을 set + "overwrite": true로 하나씩 바꾼다(좌표는 inspect)')
            elif texts and all(any(t) for t in texts) and any(len(t) > 1 and t[0] and not any(t[1:]) for t in texts):
                bad.append(f'rows[{k}]: 첫 칸만 적힌 줄(번호, 회차 등)이 있음. rows는 그 줄을 비워 둔 채 아래에 새 줄을 붙인다. set으로 좌표를 하나씩 준다')
            sums = [(F.row_texts(tr) or [''])[0] in F.TOTAL for tr in trs[1:]]
            if any(a and not b for a, b in zip(sums, sums[1:])): bad.append(f'rows[{k}]: 가운데에 소계·합계 줄이 있음. 값이 소계 아래의 줄로 넘어갈 수 있다. set으로 좌표를 하나씩 준다')
            kept = [my_info.cut(' | '.join(t), 40) for t in texts if any(t)]
            if kept: notes.append(f'rows[{k}]: 이미 글이 있는 {len(kept)}줄은 그대로 둔다({kept[0]}{" 등" if kept[1:] else ""}). 결과에서 줄의 차례를 확인한다')
            plain.extend(styled + [r for tr in use if not any(F.row_texts(tr)) for tc in tr.findall(HP + 'tc') for r in runs(tc, struck - guide)])
            wide = min((len(t) for t in texts), default=0)
            if any(len(row) > wide for row in data): bad.append(f'rows[{k}]: 값이 표의 칸보다 많음(한 줄에 칸 {wide}개). 남는 값이 버려진다')
        for tr in trs:
            tcs = tr.findall(HP + 'tc')
            for k, v in spec.get('total', {}).items():
                if len(tcs) < 2 or F.cell_text(tcs[0]) != F.norm(k): continue
                if isinstance(v, list) and len(v) > len(tcs) - 1: bad.append(f'total[{k}]: 값이 칸보다 많음(칸 {len(tcs) - 1}개)')
                for i, tc in enumerate(tcs[1:1 + len(v)] if isinstance(v, list) else tcs[-1:]): target('total', k, tc, i == 0)
    for k in spec.get('after', {}):
        n = sum(1 for sec in doc for p in F.top_paras(sec) if F.norm(F.ptext(p)) == F.norm(k) and not F.has_obj(p))
        if n > 1: bad.append(f'after[{k}]: 제목이 {n}번 나옴. 하나로 정할 수 없다')
        if n == 1: grew = below_title(F, doc, head, k, at, bad) or grew
    for kind in ('cells', 'below', 'total', 'rows'):                 # B는 채운 뒤의 글을 다시 이름 칸으로 읽는다
        for k, v in spec.get(kind, {}).items():
            for x in (c for r in v for c in (r if isinstance(r, list) else [r])) if isinstance(v, list) else [v]:
                if F.norm(x) in names: bad.append(f'{kind}[{k}]: 넣을 값 {x!r}이 다른 항목의 이름과 같음. 두 항목을 모두 set으로 옮기고 cell에 좌표를 준다')
    for k, cells in seen.items():
        if len(cells) < 2: continue
        if k.startswith('rows '): bad.append(f'rows[{k[5:]}]: 머리 줄이 같은 표가 {len(cells)}번 나옴({", ".join(cells)}). set으로 좌표를 준다')
        elif k not in allow: bad.append(f'이름 칸 {k!r}: {len(cells)}번 나옴(채울 칸 {", ".join(cells)}). 하나만 채우려면 set에 좌표나 nth(1부터)를 주고, 모두 채우려면 allow_multi에 이름을 넣는다')
    if bad: stop(list(dict.fromkeys(bad)))
    for n in notes: print('  ' + n, file=sys.stderr)
    if not plain and not grew: return path
    st = hwpx_fill.Styles(head)
    for r in plain: r.set('charPrIDRef', st.plain_char(r.get('charPrIDRef')))
    with zipfile.ZipFile(path) as z: hwpx_fill.save(z, out, {**kit.dump_doc(z, doc), 'Contents/header.xml': kit.dump(head)})
    return out


def below_title(F, doc, head, title, at, bad):
    """after의 제목 아래에 글을 넣을 자리가 있는지 본다. 바로 다음 제목이 나오면 빈 문단을 만들어 둔다(만들었으면 True).
    B는 자리가 없으면 제목을 베껴 넣는데, 그러면 입력 상자 표나 이미 있는 글 앞에 글이 끼고 쪽 나눔까지 베낀다."""
    colors = F.colors_of(head)
    paras = next(ps for ps in map(F.top_paras, doc) if any(F.norm(F.ptext(p)) == F.norm(title) and not F.has_obj(p) for p in ps))
    i = next(i for i, p in enumerate(paras) if F.norm(F.ptext(p)) == F.norm(title) and not F.has_obj(p))
    q = next((p for p in paras[i + 1:i + 4] if F.has_obj(p) or not (F.is_guide(p, colors) or F.ptext(p).strip().startswith('※'))), None)
    if q is not None:
        tbl, text = q.find(f'{HP}run/{HP}tbl'), F.ptext(q).strip()
        if tbl is not None: bad.append(f'after[{title}]: 제목 바로 아래가 표임. 표 안에 쓸 글이면 set으로 좌표를 준다(첫 칸 {at[tbl.find(f".//{HP}tc")]})'); return False
        if F.has_obj(q): bad.append(f'after[{title}]: 제목 바로 아래 문단에 그림이나 개체가 있음'); return False
        if not text: return False
        if not re.match(r'([0-9]+|[가-하]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+)[.)]|[□■◆▶○●<\[【〔]|제\s*\d+', text):
            bad.append(f'after[{title}]: 제목 아래에 이미 글이 있음({my_info.cut(text, 30)!r}). 안내문이면 drop에 넣어 지우고, 바꿀 글이면 replace_once를 쓴다'); return False
    new = copy.deepcopy(paras[i]); like = F.body_template(paras)
    for r in new.findall(HP + 'run'):
        for c in list(r): r.remove(c)
        if like: r.set('charPrIDRef', like[1])
    for c in [c for c in new if c.tag != HP + 'run'] + new.findall(HP + 'run')[1:]: new.remove(c)
    if like: new.set('paraPrIDRef', like[0])
    for k in ('pageBreak', 'columnBreak'): new.get(k) and new.set(k, '0')
    paras[i].addnext(new)
    return True


def line_breaks(path, out):
    """replace로 넣은 줄바꿈 표시(LS)를 한글의 줄 바꿈 요소로 바꾼다. B는 개행 문자를 글자로 넣는다."""
    with kit.open_hwpx(path) as z:
        doc = kit.read_doc(z)
        for t in list(doc.iter(HP + 't')):
            pieces = [(0, t.text or '')] + [(None, c) for c in t]
            for _, c in reversed(pieces[1:]):
                first, *rest = (c.tail or '').split(LS); c.tail = first or None
                for x in reversed(rest): b = etree.Element(HP + 'lineBreak'); b.tail = x or None; t.insert(t.index(c) + 1, b)
            first, *rest = pieces[0][1].split(LS); t.text = first or None
            for x in reversed(rest): b = etree.Element(HP + 'lineBreak'); b.tail = x or None; t.insert(0, b)
        hwpx_fill.save(z, out, kit.dump_doc(z, doc))
    return out


def guides(doc, head):
    """색 글씨 안내문 문단의 글. 글의 절반이 넘게 색 글씨면 본문이 색 글씨인 양식이라 가려내지 못한다(None)."""
    F = gosu(); colors = F.colors_of(head)
    paras = [p for p in doc.iter(HP + 'p') if F.ptext(p).strip() and not F.has_obj(p) and not hwpx_fill.aside(p)]
    out = [F.ptext(p).strip() for p in paras if F.is_guide(p, colors)]
    return None if len(out) * 2 > len(paras) else out


def check_drops(path, spec):
    """지울 안내문이 있는지, 지우면 안 될 것이 함께 지워지지 않는지 본다."""
    F, (doc, head), bad = gosu(), sections(path), []
    colors, paras = F.colors_of(head), [p for p in doc.iter(HP + 'p') if F.ptext(p).strip() and not F.has_obj(p)]
    if spec.get('drop_guides') and guides(doc, head) is None: bad.append('drop_guides: 글의 절반이 넘게 색 글씨라 안내문을 가려내지 못함. 지울 글을 drop에 하나씩 적는다')
    gone = [p for p in paras if spec.get('drop_guides') and F.is_guide(p, colors)]
    bad += [f'drop_guides: 머리말·꼬리말·각주·캡션의 색 글씨까지 지우게 됨({my_info.cut(F.ptext(p).strip(), 30)!r}). 지울 글을 drop에 하나씩 적는다' for p in gone if hwpx_fill.aside(p)]
    for d in spec.get('drop', []):
        hit = [p for p in paras if F.ptext(p).strip().startswith(d)]; gone += hit
        if not hit: bad.append(f'drop: 지울 글을 못 찾음: {d!r}')
        if len({F.ptext(p).strip() for p in hit}) > 1: bad.append(f'drop: {d!r}로 시작하는 서로 다른 글이 {len(hit)}곳에 있음. 하나로 정해지게 더 길게 적는다')
    for p in gone:
        if hwpx_fill.has_pic(p): bad.append(f'지울 안내문에 체크박스나 입력 상자가 함께 들었음: {my_info.cut(F.ptext(p).strip(), 30)!r}. 이 문단은 replace로 바꾼다')
    if bad: stop(list(dict.fromkeys(bad)))


def show_map(src, as_json):
    """B의 자리 찾기 결과를 보인다. 안내문은 한꺼번에 지우는 drop_guides 대신 drop 목록으로 바꿔, 무엇이 지워지는지 읽고 고르게 한다."""
    r = [kit.run([sys.executable, '-X', 'utf8', B, src, '--map'] + x) for x in ([], ['--json'])]
    if any(x.returncode for x in r): raise SystemExit(f'양식을 읽지 못함: {r[0].stderr.strip()[-200:]}')
    sk, notes = json.loads(r[1].stdout), [l for l in r[0].stdout.split('\n뼈대(')[0].splitlines() if l and not l.startswith('안내문')]
    if sk.pop('drop_guides', None):
        found = guides(*sections(src))
        if found is None: notes.append('색 글씨가 글의 절반이 넘어 안내문을 가려내지 못함. 지울 글은 drop에 직접 적는다')
        else: sk['drop'] = list(dict.fromkeys(re.sub(r'\{\{[^}]*$', '', my_info.hide(t, False)[:80]) for t in found)); notes += [f'안내문이나 예시(색 글씨): {my_info.cut(t, 40)} → drop' for t in sk['drop']]
    if as_json: print(json.dumps(sk, ensure_ascii=False, indent=2)); return
    print('\n'.join(dict.fromkeys(notes)) or '찾은 자리 없음')
    print('\n값 파일 뼈대(--json이면 이것만 나온다). 쓰지 않을 항목은 지운다. drop에는 지울 글만 남긴다(제목이나 제출 요건은 뺀다):')
    print(json.dumps(sk, ensure_ascii=False, indent=2))


def replace_once(path, pairs):
    """한 번만 나오는 글인지 문서 전체에서 센 뒤 {옛 글: 새 글}로 돌려준다(글자 모양을 지키는 B의 replace로 바꾼다)."""
    F, doc = gosu(), sections(path)[0]
    texts = [F.ptext(p) for p in doc.iter(HP + 'p')]
    n = {old: sum(t.count(old) for t in texts) for old, _ in pairs}
    bad = [f'replace_once: {old!r}가 {k}번 나옴(한 번이어야 함)' + ('. 앞뒤 글까지 넣어 한 곳만 맞게 한다' if k else '. inspect --full이 보인 글을 빈칸까지 그대로 쓴다') for old, k in n.items() if k != 1]
    if bad: stop(bad)
    return dict(pairs)


def left_out(path, spec):
    """넣은 글이 결과에 모두 있는지 본다. 없는 글의 목록을 돌려준다."""
    F, doc = gosu(), sections(path)[0]
    whole = F.norm(''.join(F.ptext(p) + '\n' for p in doc.iter(HP + 'p')))
    vals = [it['value'] for it in spec.get('set', [])] + [new for _, new in spec.get('replace_once', [])]
    for k in ('cells', 'below', 'after', 'replace', 'total'):
        for v in spec.get(k, {}).values(): vals += v if isinstance(v, list) else [v]
    vals += [c for rows in spec.get('rows', {}).values() for r in rows for c in r]
    return [l for v in vals for l in v.split('\n') if F.norm(l) not in whole]


def engine_b(cur, work, tag, part):
    jf, nxt = os.path.join(work, tag + '.json'), os.path.join(work, tag + '.hwpx')
    with open(jf, 'w', encoding='utf8') as f: json.dump(part, f, ensure_ascii=False)
    r = kit.run([sys.executable, '-X', 'utf8', B, cur, nxt, jf])
    lines = [l for l in r.stdout.splitlines() if l.startswith('  ')]
    if r.returncode or not os.path.exists(nxt):
        stop([l.strip() for l in lines if l.startswith(('  못 찾음', '  문제'))] or [(r.stderr or r.stdout).strip()[-300:]])
    if lines: print('\n'.join(lines))
    if tag == 'drop': print('  지운 글에 제출 요건이 들었는지 읽는다')
    return nxt


def fill(src, dst, spec, me=None):
    """me: 내 정보. 주면 이름 칸 옆 빈칸을 채울 set 항목을 더한다."""
    kit.out_path(src, dst)
    spec = normalize(spec)
    if me is None and not set(spec) - {'allow_multi', 'trim_rows'}: raise SystemExit('채울 항목이 없음')
    with tempfile.TemporaryDirectory(prefix='hwpx-form-') as work:
        cur = kit.to_hwpx(src, work); first = sections(cur)[0]; was = kit.layouts(first)
        with kit.open_hwpx(cur) as z:                               # 메모 속의 글은 세지도 바꾸지도 않게 빼 두었다가 끝에 되돌린다
            doc = kit.read_doc(z); noted = hwpx_memos.memos(copy.deepcopy(doc)); memos = kit.hide_memos(doc)
            if memos: cur = os.path.join(work, 'body.hwpx'); hwpx_fill.save(z, cur, kit.dump_doc(z, doc))
        if me is not None:
            mine, said = my_info.matches(sections(cur)[0], me, spec); print('\n'.join('  ' + s for s in said))
            if mine: spec['set'] = spec.get('set', []) + mine
            if not set(spec) - {'allow_multi', 'trim_rows'}: raise SystemExit('채울 항목이 없음')
        a = {k: spec[k] for k in A_KEYS if k in spec}
        if spec.get('after'): a['plain_after'] = list(spec['after'])
        if a:
            nxt = os.path.join(work, 'A.hwpx'); said = hwpx_fill.fill_file(cur, nxt, a); cur = nxt
            if said: print('  채움 ' + said)
        if DROPS & set(spec): check_drops(cur, spec); cur = engine_b(cur, work, 'drop', {k: spec[k] for k in DROPS if k in spec})
        swap = {**(replace_once(cur, spec['replace_once']) if spec.get('replace_once') else {}), **spec.get('replace', {})}
        if swap:                                                    # 글을 먼저 바꾸고, 바꾼 글로 이름 칸을 찾는다
            cur = engine_b(cur, work, 'replace', {'replace': {k: v.replace('\n', LS) for k, v in swap.items()}})
            if any('\n' in v for v in swap.values()): cur = line_breaks(cur, os.path.join(work, 'lines.hwpx'))
        b = {k: spec[k] for k in B_KEYS if k in spec}
        if set(b) - {'trim_rows'}: cur = engine_b(precheck(cur, spec, os.path.join(work, 'plain.hwpx')), work, 'B', b)
        lost = left_out(cur, spec)
        if lost: stop([f'넣은 글이 결과에 없음: {my_info.cut(l, 40)!r}. 이 값은 set으로 좌표를 준다(좌표는 inspect)' for l in lost])
        no = my_info.newly(first, sections(cur)[0])
        if no: stop(no)
        with kit.open_hwpx(cur) as z:                               # 처음 양식과 달라진 틀의 줄 배치만 지운다
            doc = kit.read_doc(z); kit.show_memos(doc, memos) if memos else None; kit.settle(doc, was); cur = os.path.join(work, 'last.hwpx'); hwpx_fill.save(z, cur, kit.dump_doc(z, doc))
        if memos:
            for i, (x, y) in enumerate(zip(noted, hwpx_memos.memos(copy.deepcopy(doc))), 1):
                if x['anchor'].strip() and not y['anchor'].strip(): print(f"  주의: 메모 {i}({my_info.cut(x['memo'], 20)!r})이 달린 글이 비었다. 바꿀 글이 메모의 경계를 걸쳤다. 메모가 달린 글 {my_info.cut(x['anchor'], 20)!r}의 안쪽만 바꾸면 메모가 제자리에 남는다")
        kit.put(cur, dst)
    print(f'채움 → {dst}\n다음: ' + ('diff로 고친 곳만 바뀌었는지 확인 → pdf' if set(spec) <= {'replace', 'replace_once'} else 'unnest → (서명) → check → pdf로 모든 쪽 확인'))


def selftest():
    ns = f'xmlns:hp="{HP[1:-1]}" xmlns:hh="{HH[1:-1]}"'
    para = lambda t='', cp='0': f'<hp:p paraPrIDRef="0"><hp:run charPrIDRef="{cp}">{"<hp:t>%s</hp:t>" % t if t else ""}</hp:run></hp:p>'
    cell = lambda c, r, body: f'<hp:tc><hp:subList>{body}</hp:subList><hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/><hp:cellSz width="1000" height="500"/></hp:tc>'
    row = lambda r, lab, body=None: f'<hp:tr>{cell(0, r, para(lab))}{cell(1, r, body or para())}</hp:tr>'
    tbl = lambda rows: f'<hp:p><hp:run><hp:tbl rowCnt="{rows.count("<hp:tr>")}" colCnt="2">{rows}</hp:tbl></hp:run></hp:p>'
    sec = (f'<hs:sec xmlns:hs="s" {ns}>{tbl(row(0, "성 명") + row(1, "일 시") + row(2, "소 속", para("예시 소속", cp="1")))}{tbl(row(0, "일 시"))}'
           f'{tbl(row(0, "날짜", para("지역")) + row(1, "7/1", para("뉴욕", cp="1")))}{tbl(row(0, "번호", para("이름")) + row(1, "1") + row(2, "2"))}{para("1. 계획")}{para("※ 파란 안내문", cp="1")}{para("", cp="1")}{para("제출일 : 20 년")}{tbl(row(0, "항목", para("금액")) + row(1, "", para(cp="2")))}{tbl(row(0, "비고란", para(cp="2")) + row(1, "참고란", para(cp="2")))}</hs:sec>')
    head = (f'<hh:head {ns}><hh:charProperties itemCnt="3"><hh:charPr id="0" textColor="#000000"/><hh:charPr id="1" textColor="#0000FF"><hh:italic/></hh:charPr><hh:charPr id="2" textColor="#000000"><hh:strikeout shape="SOLID"/></hh:charPr></hh:charProperties>'
            f'<hh:paraProperties itemCnt="1"><hh:paraPr id="0"><hh:align horizontal="LEFT"/></hh:paraPr></hh:paraProperties></hh:head>')
    d = tempfile.mkdtemp(); src, dst = os.path.join(d, 'form.hwpx'), os.path.join(d, 'out.hwpx')
    with zipfile.ZipFile(src, 'w') as z:
        z.writestr('mimetype', 'application/hwp+zip'); z.writestr('Contents/section0.xml', sec); z.writestr('Contents/header.xml', head)

    def stops(spec, word, s=src, o=dst):
        try: fill(s, o, spec)
        except SystemExit as e: assert word in str(e), str(e)
        else: raise AssertionError(f'멈추지 않음: {spec}')
        assert not os.path.exists(dst), '멈췄는데 결과 파일이 생김'

    def cells_of(path):
        F = gosu()
        with zipfile.ZipFile(path) as z: root = etree.fromstring(z.read('Contents/section0.xml'))
        return [[F.cell_raw(tc) for tc in tr.findall(HP + 'tc')] for tr in root.iter(HP + 'tr')], root

    stops({'cells': {'일 시': 'x'}}, '2번 나옴')                      # B는 묻지 않고 2곳을 채운다 → 미리 멈춘다
    stops({'cells': {'소 속': 'x'}}, '예시 글 모양')                 # 예시 글이 든 칸은 set으로 보낸다
    stops({'cells': {'날짜': 'x'}}, '이미 글이')                     # 머리 줄의 옆 칸을 덮어쓰지 않는다
    stops({'rows': {'날짜|지역': [['1/5', '부산']]}}, '예시 줄')        # 예시 줄 뒤에 줄을 붙이지 않게 멈춘다
    stops({'rows': {'번호|이름': [['1', '홍길동']]}}, '첫 칸만')         # 1, 2가 미리 적힌 줄
    stops({'rows': {'항목|금액': [['도서', '100', '비고']]}}, '칸보다 많음')  # 남는 값을 버리지 않는다
    stops({'없는항목': 1}, '모르는 항목'); stops({}, '채울 항목'); stops({'cells': {'성 명': 'x'}}, '다른 파일', o=src)
    stops({'cells': {'성 명': 'x', '없는 칸': 'y'}}, '못 찾음')          # 못 찾은 항목이 있으면 결과를 남기지 않는다
    stops({'replace_once': [['없는 글', 'x']]}, '0번'); stops({'replace_once': [['일 시', 'x']]}, '2번'); stops({'drop': ['없는 안내문']}, '지울 글')
    for bad, word in (([1], '{ }'), ({'set': [{'label': '성 명', 'value': True}]}, 'set[0].value'), ({'set': [{'label': '성 명', 'valeu': 'x'}]}, 'valeu'), ({'set': [{'value': 'x'}]}, 'cell이나 label'),
                      ({'rows': {'항목|금액': ['도서']}}, 'rows'), ({'replace': {'20 년': ''}}, '빈 글'), ({'cells': {'성 명': 'x\x01'}}, '제어 문자'), ({'drop': ['']}, '빈 글'), ({'drop_guides': 'yes'}, 'true'),
                      ({'set': [{'label': 3, 'value': 'x'}]}, 'set[0].label'), ({'set': [{'label': '성 명', 'cell': 'T0:C1:R0', 'value': 'x'}]}, '하나만'), ({'set': [{'cell': 'T0:C1:R0', 'nth': 1, 'value': 'x'}]}, '함께 쓰지'),
                      ({'pictures': [{'label': '성 명', 'images': 'a.png'}]}, 'images'), ({'replace_once': [['20 년', '1'], ['20 년', '2']]}, '둘임'), ({'replace': {'20 년': '1'}, 'replace_once': [['20 년', '2']]}, '둘임')): stops(bad, word)
    fill(src, dst, {'cells': {'성 명': '홍길동'}, 'set': [{'label': '일 시', 'nth': 2, 'value': '12. 15.'}, {'label': '소 속', 'value': '한글학과', 'overwrite': True}],
                    'replace_once': [['20 년', '2027년']], 'after': {'1. 계획': '3월에 & 시작 <1차>'}, 'drop_guides': True})
    rows, root = cells_of(dst); whole = [gosu().ptext(p) for p in root.iter(HP + 'p')]
    assert rows[:4] == [['성 명', '홍길동'], ['일 시', ''], ['소 속', '한글학과'], ['일 시', '12. 15.']], rows   # A와 B가 한 파일에, nth 2만
    assert '제출일 : 2027년' in whole and '※ 파란 안내문' not in whole and '3월에 & 시작 <1차>' in whole, whole      # 안내문을 지워도 방금 넣은 글은 남는다
    ids = {gosu().ptext(p): [r.get('charPrIDRef') for r in p.findall(HP + 'run')] for p in root.iter(HP + 'p')}
    assert '1' not in ids['3월에 & 시작 <1차>'] + ids['한글학과'], ids                                                 # 예시 글 모양(1)이 아닌 검은 사본
    os.remove(dst); fill(src, dst, {'cells': {'일 시': 2027}, 'allow_multi': ['일 시']})                                 # 숫자는 글로 넣는다
    assert [r[1] for r in cells_of(dst)[0] if r[0] == '일 시'] == ['2027', '2027']
    os.remove(dst); fill(src, dst, {'rows': {'항목|금액': [['도서', '100'], ['운영비', '200']]}})                    # 빈 줄 표는 채우고 줄을 늘린다
    assert cells_of(dst)[0][-5:-2] == [['항목', '금액'], ['도서', '100'], ['운영비', '200']], cells_of(dst)[0]
    os.remove(dst); fill(src, dst, {'rows': {'항목|금액': [['도서', '100'], ['운영비', '200']]}, 'cells': {'비고란': '가'}, 'set': [{'label': '참고란', 'value': '나'}]})      # 빈칸에 걸린 취소선은 값에 옮지 않는다
    root = cells_of(dst)[1]; used = {gosu().ptext(p): r.get('charPrIDRef') for p in root.iter(HP + 'p') for r in p.findall(HP + 'run')}; assert '2' not in [used[x] for x in ('100', '200', '가', '나')], used
    # 체크박스(양식 개체)와 그림 칸
    import struct, zlib
    chunk = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    png = os.path.join(d, 'p.png')
    open(png, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 200, 100, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00' * (1 + 600) * 100)) + chunk(b'IEND', b''))
    box = lambda n: f'<hp:p paraPrIDRef="0"><hp:run charPrIDRef="0"><hp:checkBtn name="{n}" value="UNCHECKED"/></hp:run></hp:p>'
    objs = ('<hp:p paraPrIDRef="0"><hp:run charPrIDRef="0"><hp:radioBtn name="R1" value="CHECKED" radioGroupName="g"/><hp:radioBtn name="R2" value="UNCHECKED" radioGroupName="g"/>'
            '<hp:radioBtn name="R3" value="CHECKED" radioGroupName="h"/><hp:edit name="Edit1" multiLine="0"><hp:formCharPr/><hp:sz/></hp:edit>'
            '<hp:comboBox name="ComboBox1"><hp:formCharPr/><hp:listItem displayText="" value="옛"/></hp:comboBox></hp:run></hp:p>')
    sec2 = f'<hs:sec xmlns:hs="s" {ns}>{tbl(row(0, "동의", box("CheckBox1")) + row(1, "미동의", box("CheckBox2")) + row(2, "활동사진"))}{objs}</hs:sec>'
    src2 = os.path.join(d, 'form2.hwpx')
    with zipfile.ZipFile(src2, 'w') as z:
        z.writestr('mimetype', 'application/hwp+zip'); z.writestr('Contents/section0.xml', sec2); z.writestr('Contents/header.xml', head)
        z.writestr('Contents/content.hpf', '<opf:package xmlns:opf="o"><opf:manifest></opf:manifest></opf:package>')
    os.remove(dst); stops({'check': [{'name': '없는상자'}]}, '0개 찾음', s=src2)
    fill(src2, dst, {'check': [{'label': '동의'}, {'name': 'R2'}], 'fields': [{'name': 'Edit1', 'value': '첫 줄\n둘째'}, {'name': 'ComboBox1', 'value': '새 항목'}],
                     'pictures': [{'label': '활동사진', 'image': png}]})
    with zipfile.ZipFile(dst) as z2: x2, hpf2, names2 = z2.read('Contents/section0.xml').decode(), z2.read('Contents/content.hpf').decode(), z2.namelist()
    assert 'name="CheckBox1" value="CHECKED"' in x2 and 'name="CheckBox2" value="UNCHECKED"' in x2, x2[:300]
    assert all(w in x2 for w in ('name="R1" value="UNCHECKED"', 'name="R2" value="CHECKED"', 'name="R3" value="CHECKED"')), x2   # 같은 묶음만 꺼진다
    assert '<hp:formCharPr/><hp:text>첫 줄 둘째</hp:text><hp:sz/>' in x2 and 'value="새 항목"' in x2, x2                             # 한 줄 입력 상자는 줄 바꿈을 빈칸으로
    assert 'BinData/photo1.png' in names2 and 'binaryItemIDRef="photo1"' in x2 and 'id="photo1"' in hpf2
    w, h = (int(v) for v in re.search(r'<hp:curSz width="(\d+)" height="(\d+)"', x2).groups())
    assert abs(w - 2 * h) <= 2, (w, h)                               # 2:1 비율 유지
    # 비어 있는 예시 모양 칸은 검은 글씨로 채운다. 한 칸을 두 항목이 채우거나, 본문이 모두 색 글씨거나, 지울 글이 하나로 정해지지 않으면 멈춘다
    src3 = os.path.join(d, 'c.hwpx')
    def make(body):
        with zipfile.ZipFile(src3, 'w') as z: z.writestr('Contents/section0.xml', f'<hs:sec xmlns:hs="s" {ns}>{body}</hs:sec>'); z.writestr('Contents/header.xml', head)
    make(tbl(row(0, '가', para('', cp='1')) + row(1, '나', para('다')) + row(2, '라')) + para('※ 안내 하나', cp='1') + para('※ 안내 둘', cp='1'))
    os.remove(dst); stops({'cells': {'라': 'x'}, 'below': {'다': 'y'}}, '같은 칸 T0:C1:R2', s=src3); stops({'drop': ['※ 안내']}, '더 길게', s=src3)
    fill(src3, dst, {'cells': {'가': '채움'}, 'drop': ['※ 안내 하나']})
    F = gosu(); root = cells_of(dst)[1]; got = {F.ptext(p): [r.get('charPrIDRef') for r in p.findall(HP + 'run')] for p in root.iter(HP + 'p')}
    assert got['채움'] == ['3'] and '※ 안내 둘' in got and '※ 안내 하나' not in got, got
    os.remove(dst); make(para('[별지]', cp='1') + tbl(row(0, '가')).replace('charPrIDRef="0"', 'charPrIDRef="1"')); stops({'drop_guides': True}, '절반이 넘게', s=src3)
    # 값이 다른 항목의 이름과 같거나, 가운데에 소계 줄이 있거나, 제목 아래가 표·이미 있는 글이면 멈춘다
    make(tbl(row(0, '직위') + row(1, '대표자')) + tbl(row(0, '항목', para('금액')) + row(1, '') + row(2, '소계') + row(3, '') + row(4, '합계')) + para('1. 상자') + tbl(row(0, '')) + para('2. 소개') + para('이미 쓴 소개'))
    stops({'cells': {'직위': '대표자', '대표자': '홍길동'}}, '다른 항목의 이름과 같음', s=src3); stops({'rows': {'항목|금액': [['가', '1'], ['나', '2']]}}, '소계', s=src3)
    stops({'after': {'1. 상자': 'x'}}, '표임', s=src3); stops({'after': {'2. 소개': 'x'}}, '이미 글이', s=src3); stops({'cells': {'직위': 'a\ud800'}}, '제어 문자', s=src3)
    # 바꿀 글이 메모의 경계를 걸치면 알린다. 메모는 그대로 남는다
    import contextlib, io
    note = lambda t: f'<hp:p><hp:run><hp:t>앞 </hp:t><hp:ctrl><hp:fieldBegin id="9" type="MEMO"><hp:subList>{para("고칠 것")}</hp:subList></hp:fieldBegin></hp:ctrl><hp:t>{t}</hp:t><hp:ctrl><hp:fieldEnd beginIDRef="9"/></hp:ctrl><hp:t> 뒤</hp:t></hp:run></hp:p>'
    for old, warned in (('앞 겨냥한 뒤', True), ('겨냥한', False)):
        make(note('겨냥한')); said = io.StringIO()
        with contextlib.redirect_stdout(said): fill(src3, dst, {'replace_once': [[old, '새 글']]})
        assert ('달린 글이 비었다' in said.getvalue()) == warned and hwpx_memos.read(dst)[0]['memo'] == '고칠 것', said.getvalue()
        os.remove(dst)
    # 바로 다음 제목이 나오면 새 문단을 만든다(쪽 나눔은 베끼지 않는다). replace의 줄바꿈은 줄 바꿈 요소가 된다. 빈 값은 칸을 지우지 않는다. 메모 속 글은 세지도 바꾸지도 않는다
    memo = '<hp:ctrl><hp:fieldBegin id="9" type="MEMO"><hp:subList>' + para('사유를 고치세요') + '</hp:subList></hp:fieldBegin></hp:ctrl>'
    make(para('1. 계획').replace('<hp:p ', '<hp:p pageBreak="1" ') + para('2. 예산') + f'<hp:p><hp:run>{memo}<hp:t>사유: 없음</hp:t></hp:run></hp:p>' + tbl(row(0, '성명', para('홍길동'))))
    fill(src3, dst, {'after': {'1. 계획': '내용'}, 'replace_once': [['사유: 없음', '사유: 하나\n둘']], 'set': [{'label': '성명', 'value': '', 'overwrite': True}]})
    root = cells_of(dst)[1]; tops = root.findall(HP + 'p')
    assert [F.ptext(p) for p in tops[:3]] == ['1. 계획', '내용', '2. 예산'] and [p.get('pageBreak') for p in tops[:2]] == ['1', '0'], etree.tostring(root)
    br = root.find(f'.//{HP}lineBreak'); assert br.tail == '둘' and br.getparent().text == '사유: 하나' and cells_of(dst)[0] == [['성명', '홍길동']]
    assert ''.join(root.find(f'.//{HP}fieldBegin').itertext()) == '사유를 고치세요'
    # 글을 바꾼 뒤의 이름 칸으로 찾는다. 예시 줄·개체가 든 줄이 있는 표는 멈추고, 이미 글이 있는 줄은 남긴다. 꼬리말의 색 글씨는 한꺼번에 지우지 않는다
    make(tbl(row(0, '성명(영문)'))); os.remove(dst); fill(src3, dst, {'replace': {'성명(영문)': 'Name'}, 'cells': {'Name': 'Hong'}}); assert cells_of(dst)[0] == [['Name', 'Hong']]; os.remove(dst)
    items = lambda first, body=None: make(tbl(row(0, '항목', para('금액')) + row(1, first, para('1')) + row(2, '', body)))
    items('예) 도서'); stops({'rows': {'항목|금액': [['가', '1']]}}, '예시 줄', s=src3); items('도서', box('C')); stops({'rows': {'항목|금액': [['가', '1']]}}, '체크박스', s=src3)
    items('예산'); fill(src3, dst, {'rows': {'항목|금액': [['가', '2']]}}); assert cells_of(dst)[0] == [['항목', '금액'], ['예산', '1'], ['가', '2']]; os.remove(dst)
    make(para('본문') * 3 + para('※ 안내', cp='1') + '<hp:p><hp:run><hp:ctrl><hp:footer><hp:subList>' + para('기관 이름', cp='1') + '</hp:subList></hp:footer></hp:ctrl></hp:run></hp:p>'); stops({'drop_guides': True}, '꼬리말', s=src3)
    assert guides(*sections(src3)) == ['※ 안내']
    shutil.rmtree(d); print('ok')


if __name__ == '__main__':
    mine, a = '--me' in sys.argv, [x for x in sys.argv[1:] if x != '--me']; cmd = a[0] if a else ''
    if cmd == 'selftest': selftest()
    elif cmd == 'fill' and (len(a) == 4 or mine and len(a) == 3):
        me = my_info.load() if mine else None
        try:
            spec = {}
            if len(a) == 4:
                with open(a[3], encoding='utf-8-sig') as f: spec = json.load(f, strict=False)      # utf-8-sig: 윈도 메모장의 BOM을 받아 준다. strict=False: 글 안에 진짜 줄바꿈이 있어도 읽는다
        except (OSError, ValueError) as e: raise SystemExit(f'값 파일을 읽지 못함: {e}')
        fill(a[1], a[2], my_info.expand(spec, me), me)
    elif cmd in ('map', 'inspect') and [x for x in a[1:] if x not in ('--full', '--json')]:
        with tempfile.TemporaryDirectory(prefix='hwpx-form-') as work:
            src = kit.to_hwpx([x for x in a[1:] if x not in ('--full', '--json')][0], work)
            if cmd == 'inspect':
                z, doc, _ = hwpx_fill.load(src); z.close()
                hwpx_fill.inspect(doc, 10**6 if '--full' in a else 110)
            else: show_map(src, '--json' in a)
    else: print(__doc__); sys.exit(2)
