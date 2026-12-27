"""hwpx_unnest를 시험한다: 틀 표 풀기, 앞뒤 글과 쪽 설정 남기기, 새 쪽, 긴 표, 제목 줄."""
import os, sys
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwpx_unnest as u, kit

NS = 'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head"'
S = lambda body: etree.fromstring(f'<s {NS}>{body}</s>')
P = lambda t, a='': f'<hp:p id="1" pageBreak="0"{a}><hp:run>{t}</hp:run></hp:p>'
W = lambda t: P(f'<hp:t>{t}</hp:t>')
T = lambda body, r=1, c=1, tac='1', cap='': f'<hp:tbl pageBreak="TABLE" rowCnt="{r}" colCnt="{c}"><hp:pos treatAsChar="{tac}" horzRelTo="COLUMN"/>{cap}<hp:tr><hp:tc><hp:subList id="">{body}</hp:subList></hp:tc></hp:tr></hp:tbl>'
show = lambda s: [('표' if p.find(f'{u.RUN}/{u.TBL}') is not None else ''.join(p.itertext())[:6]) + ('*' if p.get('pageBreak') == '1' else '') for p in s.findall(u.P)]
same = lambda s: (etree.tostring(s), u.unnest(s), etree.tostring(s))

inner = P(T(W('제목'))) + P(T(W('가' * 400)))
s = S(W('머리') + P(T(inner))); assert u.frames(s) == (1, 0) and u.unnest(s) == (1, 1) and show(s) == ['머리', '표', '표'], show(s)
long = u.body_tables(s)[1]
assert long.get('pageBreak') == 'CELL' and dict(long.find(u.HP + 'pos').attrib) == {'treatAsChar': '0', 'horzRelTo': 'PARA', 'vertRelTo': 'PARA', 'vertOffset': '0', 'horzOffset': '0', 'flowWithText': '1', 'allowOverlap': '0'} and u.body_tables(s)[0].get('pageBreak') == 'TABLE'
a, r, b = same(s); assert r == (0, 0) and a == b                                              # 이미 푼 문서는 그대로 둔다
# 틀 표와 쪽 설정(secPr)·글·누름틀이 한 문단에 있으면 앞뒤 문단으로 남긴다(한글이 저장한 hwpx 모양)
s = S('<hp:p id="0"><hp:run><hp:secPr id="s"/><hp:ctrl/></hp:run><hp:run><hp:t>앞</hp:t>' + T(inner) + '<hp:t>뒤 글</hp:t></hp:run></hp:p>')
assert u.unnest(s) == (1, 1) and show(s) == ['앞', '표', '표', '뒤 글'] and s[0].find(f'.//{u.HP}secPr') is not None, show(s)
s = S('<hp:p id="0"><hp:run><hp:secPr id="s"/></hp:run><hp:run>' + T(inner) + '<hp:t/></hp:run></hp:p>'); u.unnest(s); assert show(s) == ['', '표', '표'], show(s)
s = S('<hp:p><hp:run><hp:t>  </hp:t>' + T(inner) + '</hp:run></hp:p>'); u.unnest(s); assert show(s) == ['표', '표'], show(s)      # 빈칸만 든 앞 글은 버린다
s = S(P(T(P(T(W('짧은 글')))))); assert u.unnest(s) == (1, 0) and show(s) == ['표']                 # 안쪽 표가 모두 짧아도 푼다
# 틀 표가 둘(쪽마다 하나): 둘째의 첫 문단은 새 쪽에서 시작한다. 사이의 문단이 이미 새 쪽이면 더 넣지 않는다
two = P(T(W('동의서') + P(T(W('항목'), 2, 2))))
s = S(P(T(inner)) + two); assert u.unnest(s)[0] == 2 and show(s) == ['표', '표', '동의서*', '표'], show(s)
s = S(P(T(inner) + T(inner))); assert u.unnest(s)[0] == 2 and show(s) == ['표', '표', '표*', '표'] and b'ns0' not in etree.tostring(s), show(s)   # 한 문단에 틀 표 둘
s = S(P(T(inner)) + W('붙임').replace('pageBreak="0"', 'pageBreak="1"') + two); u.unnest(s); assert show(s) == ['표', '표', '붙임*', '동의서', '표'], show(s)
s = S(P('<hp:t>붙임</hp:t>' + T(inner)).replace('pageBreak="0"', 'pageBreak="1"', 1)); u.unnest(s); assert show(s) == ['붙임*', '표', '표'], show(s)
s = S(P(T(inner)) + P(T(W('보통 표'), 2, 2))); a, r, b = same(s); assert r == (0, 0) and a == b and u.frames(s) == (1, 1)   # 보통 표가 섞이면 그대로
try: u.unnest(S(P(T(inner, cap=f'<hp:caption><hp:subList>{W("캡션")}</hp:subList></hp:caption>')))); raise AssertionError('캡션이 없어졌는데 멈추지 않음')
except SystemExit as e: assert '글이 없어지거나' in str(e)
# 표 바로 앞 제목 줄(두 줄까지)에 「다음 문단과 함께」를 켠 문단 모양 사본을 붙인다. 긴 문단과 표 문단은 그대로 둔다
Q = lambda t, pp='0': f'<hp:p paraPrIDRef="{pp}"><hp:run>{t}</hp:run></hp:p>'
sec = S(Q('<hp:t>' + '긴 본문 ' * 30 + '</hp:t>') + Q('<hp:t>&lt;해당자만&gt;</hp:t>') + Q('<hp:t>1. 제목</hp:t>') + Q(T(W('')), '1') + Q('<hp:t>끝 줄</hp:t>'))
head = S('<hh:paraProperties itemCnt="2">' + ''.join(f'<hh:paraPr id="{i}"><hh:breakSetting keepWithNext="0"/></hh:paraPr>' for i in '01') + '</hh:paraProperties>')
assert u.keep_titles(sec, head) == 2 and [p.get('paraPrIDRef') for p in sec] == ['0', '2', '2', '1', '0']
assert head[0].get('itemCnt') == '3' and [x[0].get('keepWithNext') for x in head[0]] == ['0', '0', '1'] and u.keep_titles(sec, head) == 0
# 줄 배치 캐시: 바뀐 칸과 그 바깥 틀의 것만 지운다. 모두 지우면 빽빽한 한 쪽 양식이 두 쪽이 된다
# (문단 단위. 본문 문단까지 지우면 표 한 칸만 채워도 표 밖의 안내문이 다시 나뉜다)
def seg_doc(a='가', b='나', *ys):
    seg = lambda *v: '<hp:linesegarray>' + ''.join(f'<hp:lineseg vertpos="{y}"/>' for y in v) + '</hp:linesegarray>'
    para = lambda t, *v: f'<hp:p><hp:run><hp:t>{t}</hp:t></hp:run>{seg(*v)}</hp:p>'
    cell = lambda t, *v: f'<hp:tc><hp:subList>{para(t, *v)}</hp:subList><hp:cellSz width="100" height="9"/></hp:tc>'
    return kit.etree.fromstring(f'<doc xmlns:hp="{kit.HP[1:-1]}"><sec>{para("앞", 0)}<hp:p><hp:run><hp:tbl><hp:tr>{cell(a, 0)}{cell(b, *(ys or (0, 5)))}</hp:tr></hp:tbl></hp:run>{seg(9)}</hp:p></sec></doc>')
def left(doc, old): kit.settle(doc, kit.layouts(old)); return [''.join(p.itertext()) for p in doc.iter(kit.PARA) if p.find(kit.SEG) is not None]
assert left(seg_doc(), seg_doc()) == ['앞', '가나', '가', '나']                   # 그대로면 모두 남는다
assert left(seg_doc(a='긴 값'), seg_doc()) == ['앞', '나']                        # 바뀐 문단과 그 바깥 문단만 지우고, 옆 칸과 본문의 다른 문단은 남긴다
assert left(seg_doc(b='가'), seg_doc()) == ['앞', '가']                                 # 글이 다른 칸과 같아져도 줄 배치가 다르면 지운다
assert left(seg_doc('가', '나', 0, 5, 0), seg_doc('가', '나', 0, 5, 0)) == ['앞', '가']  # 쪽을 넘어 나뉜 칸은 늘 지운다
half = seg_doc(); half[0][1].find('.//' + kit.HP + 'tc').find('.//' + kit.PARA).remove(half.find('.//' + kit.HP + 'tc').find('.//' + kit.SEG))
assert left(half, half) == ['앞', '나']                                                 # 안쪽 문단의 캐시가 빠져 있으면 바깥도 지운다

cutout = seg_doc(); cutout[0].remove(cutout[0][0]); longer = seg_doc(); longer[0].append(kit.etree.fromstring(kit.etree.tostring(longer[0][0], encoding='unicode').replace('앞', '뒤에 오는 긴 글')))
assert left(cutout, seg_doc()) == ['가', '나']                                    # 본문 문단만 지운 문서: 하나를 지워 고친 문서임을 남긴다(미리보기가 옛 자리를 믿지 않게)
cutout = kit.etree.fromstring(kit.etree.tostring(longer)); cutout[0].remove(cutout[0][1]); assert left(cutout, longer) == ['뒤에 오는 긴 글']

# 메모 속 문단에는 캐시가 없다. 그 때문에 메모가 달린 칸을 바뀐 칸으로 보지 않는다. 메모를 뺐다가 되돌려도 같다
def noted():
    d = seg_doc(); run = d.find('.//' + kit.HP + 'tc').find('.//' + kit.HP + 'run')
    run.append(kit.etree.fromstring(f'<hp:ctrl xmlns:hp="{kit.HP[1:-1]}"><hp:fieldBegin type="MEMO"><hp:subList><hp:p><hp:run><hp:t>메모</hp:t></hp:run></hp:p></hp:subList></hp:fieldBegin></hp:ctrl>')); return d
d = noted(); kit.hide_memos(d); assert left(d, noted()) == ['앞', '가나', '가', '나']
assert len(left(noted(), noted())) == 4

# 미리보기: 캐시가 일부만 남은 문서는 모두 지운 사본으로 그린다. 온전한 문서는 그대로 둔다
import tempfile, zipfile
with tempfile.TemporaryDirectory() as t:
    for doc, n, always in ((seg_doc(), 4, False), (half, 0, False), (seg_doc(), 0, True)):
        f = os.path.join(t, 'a.hwpx')
        with zipfile.ZipFile(f, 'w') as z: z.writestr('mimetype', 'application/hwp+zip'); z.writestr('Contents/header.xml', '<a/>'); z.writestr('Contents/section0.xml', kit.etree.tostring(doc[0]))
        kit.fresh(f, always)
        with zipfile.ZipFile(f) as z: assert z.read('Contents/section0.xml').count(b'<hp:linesegarray') == n and z.namelist()[0] == 'mimetype'

print('ok')
