"""hwpx의 한글 메모를 번호 붙은 표(md)로 뽑는다.
사용: hangul.py memos 파일.hwpx [결과.md]
메모는 Contents/section*.xml의 <hp:fieldBegin type="MEMO">에 있다.
메모가 달린 글은 그 fieldBegin과 짝이 되는 <hp:fieldEnd beginIDRef=...> 사이의 글이다.
"""
import os, sys
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, my_info
from hwpx_fill import HP, P, RUN, T, ptext, t_text

END = f'{{{HP}}}fieldEnd'


def memos(doc):
    """문서에 나온 순서대로 [{author, memo, anchor, para}]"""
    fields = kit.memo_fields(doc)
    notes = [' / '.join(x for x in (ptext(p).strip() for p in f.iter(P)) if x) for f in fields]
    kit.hide_memos(doc)                                     # 메모 속의 글을 본문으로 읽지 않는다
    out = []
    for f, note in zip(fields, notes):
        author = next((s.text or '' for s in f.iter(f'{{{HP}}}stringParam') if s.get('name') == 'Author'), '')
        home = next(a for a in f.iterancestors() if a.tag == P)
        out.append({'author': author, 'memo': note, 'anchor': marked(doc, f), 'para': ptext(home).strip()})
    return out


def marked(doc, begin):
    """begin부터 짝이 되는 fieldEnd까지의 글. 짝이 없으면 빈 글이다."""
    on, got, last = False, [], None
    for run in doc.iter(RUN):
        for el in run:
            if el.tag == T and on:
                if last is not None and run.getparent() is not last: got.append(' ')      # 여러 문단에 걸친 메모
                got.append(t_text(el)); last = run.getparent()
            elif el.tag == f'{{{HP}}}ctrl':
                for c in el:
                    if c is begin: on = True
                    elif on and c.tag == END and c.get('beginIDRef') == begin.get('id'): return ''.join(got).strip()
    return ''


def read(path):
    with kit.open_hwpx(path) as z: return memos(kit.read_doc(z))


def table(rows):
    cell = lambda t, n: my_info.cut(t, n).replace('|', '\\|').replace('\n', ' ')
    lines = ['| 번호 | 작성자 | 메모 | 메모가 달린 글 | 문단 |', '|---|---|---|---|---|']
    lines += [f"| {i} | {cell(r['author'], 40)} | {cell(r['memo'], 600)} | {cell(r['anchor'], 200)} | {cell(r['para'], 300)} |" for i, r in enumerate(rows, 1)]
    return '\n'.join(lines)


def selftest():
    p = lambda x: f'<hp:p><hp:run>{x}</hp:run></hp:p>'
    w = lambda t: f'<hp:t>{t}</hp:t>'
    begin = lambda i, body, who='검토자': (f'<hp:ctrl><hp:fieldBegin id="{i}" type="MEMO"><hp:parameters><hp:stringParam name="Author">{who}</hp:stringParam></hp:parameters>'
                                        f'<hp:subList>{body}</hp:subList></hp:fieldBegin></hp:ctrl>')
    end = lambda i: f'<hp:ctrl><hp:fieldEnd beginIDRef="{i}"/></hp:ctrl>'
    link = '<hp:ctrl><hp:fieldBegin id="3" type="HYPERLINK"><hp:parameters><hp:stringParam name="Path">주소</hp:stringParam></hp:parameters></hp:fieldBegin></hp:ctrl>'
    read_ = lambda x: memos(etree.fromstring(f'<s xmlns:hp="{HP}">{x}</s>'))
    r = read_(p(w('앞 글 ') + begin(7, p(w('첫 줄')) + p(w('둘째 &amp; 줄'))) + w('표시한<hp:nbSpace/>글') + end(7) + w(' 뒤 글')) + p(w('다른 문단')))
    assert r == [{'author': '검토자', 'memo': '첫 줄 / 둘째 & 줄', 'anchor': '표시한 글', 'para': '앞 글 표시한 글 뒤 글'}], r
    r = read_(p(begin(1, p(link + w('메모 속 링크') + end(3)), '가|나') + w('바깥 ') + begin(2, p(w('안쪽 메모'))) + w('겹친 글') + end(2)) + p(w('다음 문단') + end(1)))      # 겹친 메모, 메모 속 누름틀, 두 문단에 걸친 메모
    assert [(x['memo'], x['anchor']) for x in r] == [('메모 속 링크', '바깥 겹친 글 다음 문단'), ('안쪽 메모', '겹친 글')], r
    assert table(r).splitlines()[2].startswith('| 1 | 가\\|나 | 메모 속 링크')
    assert read_(p(w('메모 없음'))) == []
    print('selftest 통과')


if __name__ == '__main__':
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    if sys.argv[1] == '--selftest': selftest(); sys.exit()
    if len(sys.argv) > 2: kit.out_path(sys.argv[1], sys.argv[2], ('.md', '.txt'))
    rows = read(sys.argv[1])
    out = f'메모 {len(rows)}개: {sys.argv[1]}\n\n{table(rows)}\n'
    if len(sys.argv) > 2:
        with open(sys.argv[2], 'w', encoding='utf8') as f: f.write(out)
        print(f'메모 {len(rows)}개 → {sys.argv[2]}')
    else: print(out)
