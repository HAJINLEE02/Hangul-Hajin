"""시험: like가 표지·차례·틀 표를 본문으로 잡지 않고, [[○○]]를 빨간 글씨로 남긴다. 엔진의 기울임과 그림 제목 묶기, 수치 점검도 함께 본다. hangul.py selftest가 부른다."""
import contextlib, io, os, re, subprocess, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = os.path.join(ROOT, 'vendor', 'hangeul-gosu')
sys.path[:0] = [os.path.join(G, 'engine'), os.path.join(G, 'tools')]
import build, like
HP, HH = like.HP, like.HH
work = tempfile.TemporaryDirectory(prefix='hangul-like-test-'); at = lambda name: os.path.join(work.name, name)

seed = at('예시.hwpx')
build.build({'preset': 'plain', 'fonts': 'basic', 'running_head': '작은 머리말', 'blocks': [
    ['cover', {'title': '작년 보고서', 'subtitle': '운영 통계 분석', 'date': '2026. 6. 1.', 'org': '한글대학교'}], ['toc'],
    ['chapter', 'Ⅰ', '문제 제기'], ['para', '이 문단은 본문이다. 본문은 양쪽 정렬이고 표지의 글보다 길다. 그래서 가장 많이 쓰인 모양이 본문으로 뽑혀야 한다.'], ['section', 1, '자료'], ['para', '둘째 문단도 본문이다. 이 줄도 길게 써 둔다.'],
    {'type': 'table', 'caption': '<표 1> 작년 이용자', 'cols': [60, 60], 'header': ['구분', '이용자'], 'rows': [['오전', '10'], ['오후', '20']]},
    ['caption', '<그림 1> 이용률'], ['colchart', ['가', '나'], [[1, 2]], ['올해']], ['caption', '<그림 2> 앞 그림의 제목'],
    ['heading', '참고문헌'], ['references', ['누리시. (2027). *2026년 운영 통계* [데이터 세트]. 유의수준은 0.21*, 5*3*2로 적는다.']]]}, seed)
z = zipfile.ZipFile(seed); head, sec = (like.etree.fromstring(z.read(n)) for n in ('Contents/header.xml', 'Contents/section0.xml'))
italic = {c.get('id') for c in head.iter(HH + 'charPr') if c.find(HH + 'italic') is not None}
assert [''.join(t.itertext()) for r in sec.iter(HP + 'run') if r.get('charPrIDRef') in italic for t in r.iter(HP + 't')] == ['2026년 운영 통계']
assert '0.21*, 5*3*2' in ''.join(sec.itertext()).replace('\xa0', ' ')                     # 곱하기와 유의수준 별표는 그대로
glued = {p.get('id') for p in head.iter(HH + 'paraPr') if p.find(HH + 'breakSetting').get('keepWithNext') == '1'}
tops = sec.findall(HP + 'p'); i = next(i for i, p in enumerate(tops) if '<그림 1>' in like.ptext(p))
assert [p.get('paraPrIDRef') in glued for p in tops[i:i + 3]] == [True, True, False]      # 제목 → 그래프 → 제목이 한 쪽에

ref = like.Ref(seed); t = ref.tmpl
assert ref.cover and '작년 보고서' in like.ptext(ref.boxed(t['title']) if ref.boxed(t['title']) is not None else t['title'])
assert like.ptext(t['body']).startswith('이 문단은 본문이다') and '문제 제기' in like.ptext(t['h1']) and ref.size(t['h1']) > ref.size(t['body']) and like.ptext(t['meta']).startswith('2026')
assert ref.tbl(ref.table).get('colCnt') == '2' and ref.tbl(ref.table).get('rowCnt') == '3', '1칸짜리 틀이 아니라 자료 표'
with open(at('내용.txt'), 'w', encoding='utf-8') as f: f.write('# 새 안내\n> 2027. 3. 2. [[○○]]\n\nⅠ. 개요\n본문이다. [[확인: 신청 기간]]을 적는다.\n\n| 구분 | 수 |\n| 가 | [[○○]] |\n')
with contextlib.redirect_stdout(io.StringIO()) as shown: like.build(seed, at('내용.txt'), at('결과.hwpx'))
assert '예시의 글 그대로임' in shown.getvalue() and '「작은 머리말」' in shown.getvalue(), shown.getvalue()      # 남은 머리말을 알린다
z = zipfile.ZipFile(at('결과.hwpx')); head, sec = (like.etree.fromstring(z.read(n)) for n in ('Contents/header.xml', 'Contents/section0.xml'))
red = {c.get('id') for c in head.iter(HH + 'charPr') if c.get('textColor') == like.RED}
said = ''.join(''.join(t.itertext()) for t in sec.iter(HP + 't'))
assert [''.join(t.itertext()) for r in sec.iter(HP + 'run') if r.get('charPrIDRef') in red for t in r.findall(HP + 't')] == ['○○', '[신청 기간 확인]', '○○'], said
assert '[[' not in said and '작년' not in said and '이용자' not in said, said                 # 예시의 글(표 제목까지)이 남지 않는다

# 표의 칸 수가 예시와 달라도 오른쪽 바깥 선과 맨 아래 선은 예시와 같다
def edges(ref, tbl):
    fills = {b.get('id'): b for b in ref.header.iter(HH + 'borderFill')}; side = lambda tc, s: (lambda e: (e.get('type'), e.get('width')))(fills[tc.get('borderFillIDRef')].find(HH + s)); trs = tbl.findall(HP + 'tr')
    return side(trs[1].findall(HP + 'tc')[-1], 'rightBorder'), side(trs[-1].findall(HP + 'tc')[0], 'bottomBorder')


ref = like.Ref(seed); old = next(ref.table.iter(HP + 'tbl')); want = edges(ref, old)
for n in (1, 2, 3, 4): assert edges(ref, next(like.make_table(ref.table, [['가'] * n, ['나'] * n, ['다'] * n], ref).iter(HP + 'tbl'))) == want, (n, want)

# 증감률은 전체 인원의 비율이 아니다. 비율이 어긋난 짝은 그대로 알린다. 쉼표가 든 큰 수도 읽는다
def numbers(text):
    with open(at('수치.txt'), 'w', encoding='utf-8') as f: f.write(text)
    r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(G, 'tools', 'check_numbers.py'), at('수치.txt')], capture_output=True, encoding='utf-8'); return int(re.search(r'다시 볼 수치 (\d+)곳', r.stdout).group(1))


assert numbers('오전 이용자는 300명(1.6%) 줄었고, 오후 이용자는 900명(4.2%), 저녁 이용자는 300명(0.8%) 늘었다.') == 0
assert numbers('남자는 15명(75.0%), 여자는 9명(25.0%)이다.') == 1 and numbers('오전 17,900명(23.5%), 저녁 35,900명(47.2%)이 이용했다.') == 0 and numbers('오전 17,900명(23.5%), 저녁 35,900명(57.2%)이 이용했다.') == 1

# 쪽 끝에 홀로 남은 제목을 찾는다. 제목과 문단을 되풀이하면 어느 쪽인가는 제목으로 끝난다. 제목이 아닌 줄은 알리지 않는다
sys.path.insert(0, ROOT)
import hangul
if hangul.rhwp_there():
    doc = at('제목.hwpx'); build.build({'preset': 'plain', 'fonts': 'basic', 'blocks': [b for i in range(1, 121) for b in (['section', i, '절의 이름'], ['para', '한 줄 문단이다.'])]}, doc)
    r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(G, 'tools', 'check_all.py'), doc], capture_output=True, encoding='utf-8'); line = re.search(r'.*쪽 끝에 홀로 남은 제목.*', r.stdout).group()
    assert re.search(r'\[\d쪽 「\d+\. 절의 이름」', line) and '한 줄 문단' not in line, line
# 「- 소속 -」처럼 양끝을 감싼 부제 줄은 「- 항목」의 본으로 쓰지 않는다
for t, there in (('- 한글대학교 연구팀 -', False), ('- 매주 화요일에 연다', True)):
    doc = at('부제.hwpx'); build.build({'preset': 'plain', 'fonts': 'basic', 'blocks': [['section', 1, '절의 이름'], ['para', t], ['para', '본문 문단이다. 본문 문단이다.']]}, doc)
    said = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(G, 'tools', 'like.py'), doc, '--show'], capture_output=True, encoding='utf-8').stdout
    assert ('- 항목' in said) == there and '본문' in said, said
z.close(); print('ok')
