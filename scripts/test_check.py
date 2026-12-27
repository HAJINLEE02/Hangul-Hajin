"""hwpx_check의 판단을 시험한다: 마크다운 흔적과 유의수준 별표, 본문 색, 빈 자리, 예시 글, 서명 자리."""
import os, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwpx_check as c

for s in ('*** p<0.001, ** p<0.01, * p<0.05', '0.835***', '−0.12** (0.04), 0.31**', '0.21**, 0.35**'): assert not c.markdown(s), s
for s in ('**굵게** 쓴 말', '# 제목', '| 가 | 나 |', '**굵게'): assert c.markdown(s), s
assert c.plain_color('#000000') and c.plain_color('#222222') and not c.plain_color('#0000FF') and not c.plain_color('#6182D6')

ns = f'xmlns:hp="{c.HP}" xmlns:hh="{c.HH}"'
para = lambda t, cp='0': f'<hp:p><hp:run charPrIDRef="{cp}"><hp:t>{t}</hp:t></hp:run></hp:p>'
head = f'<h {ns}><hh:charPr id="0" textColor="#000000"/><hh:charPr id="1" textColor="#0000FF"/></h>'


def result(*bodies, base=None):
    """body마다 구역 하나. 넘침은 진짜 문서로만 볼 수 있어 뺀다."""
    with tempfile.TemporaryDirectory() as t:
        def make(name, bodies):
            with zipfile.ZipFile(os.path.join(t, name), 'w') as z:
                for i, b in enumerate(bodies): z.writestr(f'Contents/section{i}.xml', f'<s {ns}>{b}</s>')
                z.writestr('Contents/header.xml', head)
            return os.path.join(t, name)
        lines, code = c.check(make('a.hwpx', bodies), make('b.hwpx', base) if base else None)
        assert (code == 1) == any(l.startswith('[막힘]') for l in lines), (code, lines)
        return ' / '.join(l for l in lines if '넘침' not in l)


tbl = lambda body: f'<hp:p><hp:run><hp:tbl rowCnt="1" colCnt="1"><hp:tr><hp:tc><hp:subList>{body}</hp:subList></hp:tc></hp:tr></hp:tbl></hp:run></hp:p>'
frame = tbl(tbl(para('글')))
c.kit.layout = lambda path, work, again=False: (None, None)
assert result(para('제출일 : 2027년 1월 5일')) == ''
for body, word in ((para('제출일 : 20   년   월   일'), '빈 자리'), (para('예: 홍길동', '1'), '예시 글'), (para('신청인 : 홍길동 (인)'), '서명 자리'), (para('신청인 : 홍길동 ( 서명 또는 인 )'), '서명 자리'), (para('20 년 1월 2일'), '빈 자리'), (para('성명: ○○○'), '빈 자리'), (para('{{성명}}'), '빈 자리'), (para('**중요**'), '[막힘] 마크다운'), (frame, '[막힘] 틀 표'), (frame + frame, '[막힘] 틀 표'), (frame + tbl(para('글')), '[확인] 틀 표')):
    assert word in result(body) and word in result(para('첫 구역'), body), (word, result(body))      # 둘째 구역에 있어도 찾는다
assert '[확인] 마크다운 흔적' in result(para('**중요**'), base=[para('**중요**')]) and '[막힘]' in result(para('**중요**'), base=[para('중요')])
c.kit.rhwp = lambda: '가짜'                                          # 넘침 줄을 쪽과 mm로 바꾸는지, 원본도 넘친 쪽은 낮추는지
spill = lambda work: {1: 14.0, 2: 5.0, 3: 20.0} if not work.endswith('base') else {1: 13.0, 3: 1.0}
c.kit.layout = lambda path, work, again=False: (None, spill(work))
with tempfile.TemporaryDirectory() as t:
    f = os.path.join(t, 'a.hwpx')
    with zipfile.ZipFile(f, 'w') as z: z.writestr('Contents/section0.xml', f'<s {ns}>{para("글")}</s>'); z.writestr('Contents/header.xml', head)
    lines, code = c.check(f, f)
    c.kit.layout = lambda path, work, again=False: (1 if work.endswith('base') else 2, spill(work))
    assert '원본 양식은 1쪽인데 2쪽임' in c.check(f, f)[0][0]
    assert code == 1 and [l[:4] for l in lines] == ['[확인]', '[막힘]', '[막힘]'] and '1쪽 14mm' in lines[0] and '원본 양식은 1mm' in lines[2], lines
    c.kit.layout = lambda path, work, again=False: (None, None)
    assert c.check(f)[1] == 2                                       # 넘침을 못 보았으면 0이 아니다
print('ok')
