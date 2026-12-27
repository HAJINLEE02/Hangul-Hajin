"""시험: 내 정보는 본인 칸 하나에만 들어가고, 저장하면 안 되는 값은 막힌다."""
import json, os, re, stat, subprocess, sys, tempfile, unicodedata, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(); os.environ['HANGUL_HAJIN_HOME'] = os.path.join(work, '내 정보')
sys.path.insert(0, HERE)
import hwpx_fill, hwpx_form, kit, my_info

NS = 'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head"'
para = lambda t='': f'<hp:p paraPrIDRef="0"><hp:run charPrIDRef="0">{"<hp:t>%s</hp:t>" % t if t else ""}</hp:run></hp:p>'
cell = lambda c, r, t, span=1, rows=1: f'<hp:tc><hp:subList>{para(t)}</hp:subList><hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="{span}" rowSpan="{rows}"/><hp:cellSz width="1000" height="500"/></hp:tc>'
row = lambda *cells: '<hp:tr>' + ''.join(cells) + '</hp:tr>'
table = lambda cols, *rows: f'<hp:p><hp:run><hp:tbl rowCnt="{len(rows)}" colCnt="{cols}">{"".join(rows)}</hp:tbl></hp:run></hp:p>'


def make(name, body):
    path = os.path.join(work, name)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('mimetype', 'application/hwp+zip'); z.writestr('Contents/section0.xml', f'<hs:sec xmlns:hs="s" {NS}>{body}</hs:sec>')
        z.writestr('Contents/header.xml', f'<hh:head {NS}><hh:charProperties itemCnt="1"><hh:charPr id="0" textColor="#000000"/></hh:charProperties><hh:paraProperties itemCnt="1"><hh:paraPr id="0"><hh:align horizontal="LEFT"/></hh:paraPr></hh:paraProperties></hh:head>')
    return path


def values(path):
    z, doc, _ = hwpx_fill.load(path); z.close()
    return {f'T{i}:C{c}:R{r}': hwpx_fill.cell_text(tc) for i, _, cells in hwpx_fill.tables(doc) for c, r, _, tc in cells}


# 저장: 막을 값은 막고, 막힌 값이 섞이면 아무것도 저장하지 않는다
for bad in ({'계좌번호': '1'}, {'주민등록번호': '010101-3234567'}, {'주민번호앞자리': '0101013'}, {'메모': '010101 3234567'}, {'메모': '1234-5678-9012-3456'}, {'비밀번호': 'x'}, {'성명': 3}):
    hwpx_fill.stops(lambda: my_info.save({'이메일': 'a@b.kr', **bad}), '저장하지 않음')
assert not os.path.exists(my_info.PATH)
hwpx_fill.stops(my_info.load, '저장한 내 정보가 없음')
js = os.path.join(work, 'in.json')
with open(js, 'w', encoding='utf-8-sig') as f: json.dump({'성명': ' 홍길동 ', '연락처': '010-0000-0000', '학교': '한글대학교', '반려동물': '고양이', '학년': '3'}, f)
my_info.main(['set', js])
with open(js, 'w', encoding='utf-8') as f: json.dump({'학년': ''}, f)
my_info.main(['set', js]); assert my_info.load() == {'성명': '홍길동', '연락처': '010-0000-0000', '학교': '한글대학교', '반려동물': '고양이'}
if os.name != 'nt': assert stat.S_IMODE(os.stat(my_info.PATH).st_mode) == 0o600 and stat.S_IMODE(os.stat(my_info.HOME).st_mode) == 0o700

# 채우기: 본인 칸 하나만. 보호자 묶음, 뜻이 다른 괄호, 이미 글이 있는 칸은 건드리지 않는다
form = make('a.hwpx', table(3, row(cell(0, 0, '신청인', rows=2), cell(1, 0, '성 명'), cell(2, 0, '')), row(cell(1, 1, '전화번호(직장)'), cell(2, 1, '')), row(cell(0, 2, '학교명', 2), cell(2, 2, '')),
                            row(cell(0, 3, '보호자', rows=2), cell(1, 3, '연락처'), cell(2, 3, '')), row(cell(1, 4, '성명'), cell(2, 4, '')), row(cell(0, 5, '이메일', 2), cell(2, 5, '')), row(cell(0, 6, '반려동물', 2), cell(2, 6, '강아지')))
            + table(2, row(cell(0, 0, '지도교수 확인', 2)), row(cell(0, 1, '성명'), cell(1, 1, ''))) + para('신청인 :      (인)'))
z, doc, _ = hwpx_fill.load(form); z.close()
items, said = my_info.matches(doc, my_info.load(), {})
assert [i['cell'] for i in items] == ['T0:C2:R0', 'T0:C2:R2'], items
said = '\n'.join(said); assert 'T0:C2:R3' in said and 'T0:C2:R4' in said and 'T1:C1:R1' in said and '없음: 이메일' in said and '홍길동' not in said, said
out = os.path.join(work, 'out.hwpx')
hwpx_form.fill(form, out, my_info.expand({'replace_once': [['신청인 :      (인)', '신청인 : {{내:성명}} (인)']]}), my_info.load())
got = values(out); assert (got['T0:C2:R0'], got['T0:C2:R2'], got['T0:C2:R4'], got['T1:C1:R1'], got['T0:C2:R6']) == ('홍길동', '한글대학교', '', '', '강아지'), got
z, doc, _ = hwpx_fill.load(out); z.close(); assert any(hwpx_fill.ptext(p) == '신청인 : 홍길동 (인)' for p in doc.iter(hwpx_fill.P))
two = make('b.hwpx', table(2, row(cell(0, 0, '성명'), cell(1, 0, '')), row(cell(0, 1, '이름'), cell(1, 1, ''))))
z, doc, _ = hwpx_fill.load(two); z.close()
items, said = my_info.matches(doc, my_info.load(), {}); assert not items and '여럿' in said[1], said          # 누구 칸인지 알 수 없다
items, said = my_info.matches(doc, my_info.load(), {'set': [{'cell': 'T0:C1:R1', 'value': '김보호'}]}); assert not items          # 한 칸을 값 파일로 채워도 남은 칸이 내 칸이라는 뜻은 아니다
hwpx_fill.stops(lambda: my_info.expand({'cells': {'x': '{{내:여권번호}}'}}), '여권번호')

# 남의 칸으로 보이거나 누구 칸인지 모르면 채우지 않는다. 본인 묶음과 흔한 제목이면 채운다
one = lambda *head: table(4, *(row(cell(0, i, h, 4)) for i, h in enumerate(head)), row(cell(0, len(head), '성명'), cell(1, len(head), ''), cell(2, len(head), '연락처'), cell(3, len(head), '')))
pair = lambda a, b: table(4, row(cell(0, 0, a, 2), cell(2, 0, b, 2)), row(cell(0, 1, '성명'), cell(1, 1, ''), cell(2, 1, '연락처'), cell(3, 1, '')))
left = lambda who: table(3, row(cell(0, 0, who), cell(1, 0, '성명'), cell(2, 0, '')))


def cells_of(body, spec=None):
    z, doc, _ = hwpx_fill.load(make('w.hwpx', body)); z.close()
    return [i['cell'] for i in my_info.matches(doc, my_info.load(), spec or {})[0]]


for body in (one('보호자 인적사항'), one('보호자 인적사항', '아래를 빠짐없이 적는다'), para('2. 보호자') + para('※ 아래 표를 작성한다') + one(), para('2. 지도교수 추천서') + one('인적사항'), para('법정후견인') + one(), para('세대주') + one(),
             para('임대인') + one(), para('회장') + one(), para('신원보증 정보') + one(), para('신청인과의 관계') + one(), left('부'), left('모'), left('법정후견인'), left('알 수 없는 묶음'), pair('지도교수', '보호자')):
    assert cells_of(body) == [], (cells_of(body), body[:300])
assert cells_of(pair('신청인', '보호자')) == ['T0:C1:R1'] and cells_of(pair('보호자', '신청인')) == ['T0:C3:R1']
for body in (one(), one('인적사항'), one('신청인 인적사항', '아래를 빠짐없이 적는다'), para('2027년 장학금 지원 신청서') + one(), para('대회장소 안내') + one(), para('1. 보호자') + para('2. 기본 정보') + one()): assert cells_of(body) == ['T0:C1:R%d' % body.count('colSpan="4"'), 'T0:C3:R%d' % body.count('colSpan="4"')], body[:300]
assert cells_of(table(4, row(cell(0, 0, '대상자(진료받은 분)'), cell(1, 0, ''), cell(2, 0, '성명'), cell(3, 0, '')))) == [] and cells_of(left('본인\n(진료받은 분)')) == ['T0:C2:R0']
assert cells_of(left('신청인')) == cells_of(left('인적 사항')) == ['T0:C2:R0']
# 목록에 없는 호칭이나 곳의 이름이면 모르는 것으로 보고 채우지 않는다
for who in ('아동 인적사항', '어르신 정보', '할머니', '원아 기본 정보', '반려동물 정보', '보험설계사 정보', '사업장 정보', '이전 근무처 정보', '의료기관 정보', '재학 학교 정보', '실습기관 정보', '사고 상대방 인적사항', '처음 보는 호칭'):
    for body in (one(who), para('2. ' + who) + one(), para('■ ' + who) + one(), table(1, row(cell(0, 0, who))) + one(), table(2, row(cell(0, 0, '2'), cell(1, 0, who))) + one(), left(who), one(who, '연락 정보')): assert cells_of(body) == [], (who, cells_of(body), body[:200])
for body in (para('5. 개업공인중개사') + one(), para('2. 아들') + one(), para('3. 고인과 유족') + one(), para('처음 보는 호칭') + one(), one('신청인 직장 정보')): assert cells_of(body) == [], body[:200]
for head in ('참가 신청서', '1. 신청인 인적사항', '가. 기본 정보', '[별지 제1호 서식]', '아동학대 예방교육 참가 신청서', '2027년 심사위원 모집 지원서'): assert len(cells_of(para(head) + one())) == 2, head
assert len(cells_of(para('2027 한글 서포터즈') + para('참가 신청서') + one('1. 인적사항'))) == 2
by = lambda *heads: table(len(heads), row(*(cell(i, 0, h) for i, h in enumerate(heads))), *(row(cell(0, r, k), *(cell(i, r, '') for i in range(1, len(heads)))) for r, k in enumerate(('성명', '연락처'), 1)))      # 열이 사람을 나누는 표
for heads in (('관계', '부', '모'), ('구분', '세대주', '신청인'), ('구분', '가해차량', '피해차량'), ('구분', '정', '부'), ('', '아동'), ('구분', '아동'), ('관계', '배우자')): assert cells_of(by(*heads)) == [], heads
assert cells_of(by('구분', '신청인', '배우자')) == cells_of(by('구분', '내용')) == ['T0:C1:R1', 'T0:C1:R2']
assert cells_of(table(5, row(cell(0, 0, '아동'), cell(1, 0, '성명'), cell(2, 0, ''), cell(3, 0, '연락처'), cell(4, 0, '')))) == []      # 묶음 제목은 그 줄의 모든 이름 칸에 걸린다
assert cells_of(para('장학생 추천서') + table(4, row(cell(0, 0, '세부사업'), cell(1, 0, '학생 중심 미래설계', 3)), row(cell(0, 1, '성명'), cell(1, 1, ''), cell(2, 1, '연락처'), cell(3, 1, '')))) == []      # 값에 든 「학생」은 본인이라는 뜻이 아니다
assert cells_of(table(3, row(cell(0, 0, '구분'), cell(1, 0, '□ 신규  □ 계속', 2)), row(cell(0, 1, '성명'), cell(1, 1, ''), cell(2, 1, '사진')))) == ['T0:C1:R1']
assert cells_of(table(3, row(cell(0, 0, '성명', rows=2), cell(1, 0, '한글'), cell(2, 0, '')), row(cell(1, 1, '영문'), cell(2, 1, '')))) == ['T0:C2:R0']
for name in ('지원자', '학생 성명', '성명\n(Name)', '연락처(휴대전화번호)', '연 락 처(C.P)', '휴대전화\n(연락처)', '본인 연락처', '대학(교)'): assert cells_of(table(2, row(cell(0, 0, name), cell(1, 0, '')))), name
z, doc, _ = hwpx_fill.load(make('w.hwpx', table(2, row(cell(0, 0, '생년월일(YYYY.MM.DD)'), cell(1, 0, '')), row(cell(0, 1, '연락처'), cell(1, 1, '(자택)'))))); z.close()
said = '\n'.join(my_info.matches(doc, my_info.load(), {})[1]); assert 'T0:C1:R0' in said and 'T0:C1:R1' in said, said      # 본인 칸일 수 있는데 못 채운 칸은 알린다
assert cells_of(table(2, row(cell(0, 0, '담당자'), cell(1, 0, '')), row(cell(0, 1, '연락처'), cell(1, 1, '')))) == []
assert cells_of(table(4, row(cell(0, 0, '사업명'), cell(1, 0, '말벗', 3)), row(cell(0, 1, '성명'), cell(1, 1, ''), cell(2, 1, '연락처'), cell(3, 1, '')))) == ['T0:C1:R1', 'T0:C3:R1']
mine = table(2, row(cell(0, 0, '성명'), cell(1, 0, '홍길동')), row(cell(0, 1, '연락처'), cell(1, 1, '')))
assert cells_of(mine + para('2. 팀 구성') + table(2, row(cell(0, 0, '성명'), cell(1, 0, '')))) == ['T0:C1:R1']                    # 이미 찬 칸도 센다
assert cells_of(one() + table(3, row(cell(0, 0, '성명'), cell(1, 0, '소속'), cell(2, 0, '역할')), row(cell(0, 1, ''), cell(1, 1, ''), cell(2, 1, '')))) == ['T0:C1:R0', 'T0:C3:R0']      # 명단의 머리 줄은 세지 않는다
nested = cell(1, 0, '').replace('<hp:t', '<hp:t').replace('</hp:run></hp:p></hp:subList>', '</hp:run></hp:p>' + table(1, row(cell(0, 0, '안쪽'))) + '</hp:subList>')
assert cells_of(table(2, row(cell(0, 0, '성명'), nested))) == []                    # 안쪽 표가 든 칸은 빈칸이 아니다

# 본인을 뜻하는 말이 섞였거나, 남이 적는다는 문장이거나, 긴 제목이어도 모르는 말이 남으면 채우지 않는다
base = one()
for t in ['신청인의 모','신청인 부','학생의 모','신청인의 동거인','공동신청인','제2 신청인','신청인의 주치의','참가자 인솔 감독','지원자 지도 코치','학생 간병인','신청인 외 1인','작성자의 상급 관리','참가 학생의 인솔 선생님','신청인이 지정한 수익','참가자의 동행','신청인의 고용 사업주','지원자를 추천한 분',
 '임대인 동의서','집주인 동의서','사업주 확인서','고용주 확인서','의사 소견 확인서','주치의 확인서','인솔자 서약서','감독 코치 동의서','간병인 신청서','동거인 확인서','양도인 동의서','매도인 확인서','공동연구자 동의서','주민 동의서',
 '아래 사항은 사업주가 작성합니다','※ 아래는 의료기관에서 작성합니다','다음은 학교에서 작성하여 주시기 바랍니다','위 학생을 아래 사람이 인솔합니다','아래 사람에게 수령을 맡깁니다','아래 분께 진료 결과를 알려 주세요','※ 이하는 주민센터에서 적습니다','※ 아래는 병원에서 작성합니다',
 '2027학년도 동행 인솔 선생님','함께 참가하는 동료 (2인 1조)','집을 빌려주는 사람(갑) 인적 사항','함께 살면서 위급한 때에 신청인 대신 연락을 받고 결정을 내려 줄 수 있는 분의 인적 사항']:
    for body in (para(t) + base, one(t), left(t), para('2. ' + t) + base, by('구분', t), table(1, row(cell(0, 0, t))) + base): assert cells_of(body) == [], (t, body[:200])
small = table(2, row(cell(0, 0, '관계'), cell(1, 0, '모')))
for body in (para('2. 보호자') + small + base, table(1, row(cell(0, 0, '보호자 인적사항'))) + small + base, base + para('(임대인)'), table(4, row(cell(0, 0, '관계'), cell(1, 0, '모'), cell(2, 0, '성별'), cell(3, 0, '여')), row(cell(0, 1, '성명'), cell(1, 1, ''), cell(2, 1, '연락처'), cell(3, 1, ''))),
             table(5, row(cell(0, 0, '성명'), cell(1, 0, ''), cell(2, 0, '연락처'), cell(3, 0, ''), cell(4, 0, '보호자', rows=2)), row(cell(0, 1, '주소'), cell(1, 1, '', 3)))): assert cells_of(body) == [], (cells_of(body), body[:300])
for t in ['회원 가입','수강 신청','차량 등록','주차권 발급','증명서 발급','동아리 가입','기숙사 입사 신청','좌석 예약','전입 신고','휴가 신청','도서 대출','민원 접수','방문 예약','보험금 청구','인턴 채용','백일장 참가','연구 참여 동의','체험 학습 신청','입사 지원','정보 공개 청구','2027 탄소중립 서포터즈 참가신청서','참가 신청서','개인정보 수집·이용 동의서','가입자 인적사항','회원 정보','1. 신상 명세','□ 가입자','학생 인적사항','지원자 정보','Ⅰ. 기본 사항','광주 청년 창업 지원 신청서','한국교육개발원 연수 신청서','아래와 같이 신청합니다','※ 굵은 선 안은 적지 마세요']:
    for body in (para(t) + base, one(t), para('1. ' + t) + base): assert len(cells_of(body)) == 2, t
for t in ('H.P', 'H.P.', '모바일', 'TEL.', 'Mobile', '전화', '현 거주지', '집 주소', '성 명(자필)', '연락처(핸드폰)'): assert my_info.matches(hwpx_fill.load(make('w.hwpx', table(2, row(cell(0, 0, t), cell(1, 0, '')))))[1], {'성명': 'a', '연락처': 'b', '주소': 'd'}, {})[0], t
z, doc, _ = hwpx_fill.load(make('w.hwpx', para('처음 보는 호칭') + base + para('') + para('2. 보호자') + base)); z.close(); said = my_info.matches(doc, my_info.load(), {})[1]      # 모르는 칸만 붙여 넣을 값으로 보인다. 남의 칸은 보이지 않는다
assert [x['cell'] for x in json.loads(next(l for l in said if '붙인다: ' in l).split('붙인다: ')[1])['set']] == ['T0:C1:R0', 'T0:C3:R0'], said

# 막을 값: 이름을 띄어 쓰거나 숫자 사이를 다르게 써도 막는다. 전화번호, 날짜, 연도, 금액은 막지 않는다
for k, v in (('통장번호', '1'), ('계 좌 번 호', '1'), ('환불 입금처', '1'), ('주 민 번 호', '1'), ('CVC', '1'), ('비번', '1'), ('신용카드', '1'), (' ', 'x'), ('메모', '900101.1234567'), ('메모', '900101 – 1234567'), ('메모', '3782 822463 10005'), ('메모', '4111.1111.1111.1111'), ('메모', '한글은행 110-123-456789'),
             ('메모', '900101/1234567'), ('메모', '900101_1234567'), ('메모', '900101 (1234567)'), ('메모', '９００１０１－１２３４５６７'), ('메모', '4111/1111/1111/1111'), ('패스워드', 'x'), ('홈택스 PW', 'x'), ('보안카드', '1'), ('농협', '302-1234-5678-91'), ('카카오뱅크', '3333-01-2345678'), ('국민', '123456-04-123456'), ('급여이체', '110-123-456789'), ('환급받을 곳', '신한 110-123-456789'), ('메모', '법인카드 1234-5678-9012-3456'), ('성명', '900101-1234567 (법인)')): assert my_info.violations({k: v}), (k, v)
for v in ('010-1234-5678', '2027. 3. 2.', '2024 2025 2026 2027', '1,000,000원', '9788912345678', '123-45-67890'): assert not my_info.violations({'메모': v}) and not my_info.forbidden('메모', v), v
assert not my_info.violations({'하나': '010-1234-5678', '학번': '2027123456', '국민연금 상담': '1355', '법인등록번호': '110111-1234567', '정보처리산업기사 번호': '21201123456', '산업안전기사': '21-401-12345', '기업 사업자번호': '123-45-67890', '어학인증서번호': 'A-1234'})
for name, v in (('성명', '900101-1234567'), ('계좌번호', '110-123-456789'), ('비밀번호', 'abcd'), ('패스워드', 'abcd'), ('주민등록번호', '900101/1234567'), ('주민등록번호', '９００１０１-１２３４５６７')): hwpx_fill.stops(lambda: hwpx_form.normalize({'set': [{'label': name, 'value': v}]}), '직접 쓴다'); hwpx_fill.stops(lambda: hwpx_form.normalize({'cells': {name: v}}), '직접 쓴다')
assert not my_info.forbidden('법인등록번호', '110111-1234567') and not my_info.forbidden('계좌번호', '통장 사본 붙임') and not my_info.forbidden('입금일', '2027. 03. 02.')

pw = make('pw.hwpx', table(2, row(cell(0, 0, '비밀번호'), cell(1, 0, '계좌번호')), row(cell(0, 1, ''), cell(1, 1, ''))) + table(2, row(cell(0, 0, '접속 비밀번호'), cell(1, 0, '')), row(cell(0, 1, '비밀번호 초기화 사유'), cell(1, 1, '')), row(cell(0, 2, '성명'), cell(1, 2, ''))) + para('비밀번호: ______') + para('접속: ____') + para('1. 비밀번호') + para())
for v in ({'below': {'비밀번호': 'qwer1234!'}}, {'rows': {'비밀번호|계좌번호': [['', '110-123-456789']]}}, {'rows': {'비밀번호|계좌번호': [['qwer1234!', '']]}}, {'set': [{'cell': 'T1:C1:R0', 'value': 'qwer1234!'}]}, {'set': [{'cell': 'T0:C1:R1', 'value': '110-123-456789'}]}, {'replace': {'______': 'qwer1234!'}},
          {'replace_once': [['비밀번호: ______', '비밀번호: qwer1234!']]}, {'after': {'1. 비밀번호': 'qwer1234!'}}, {'replace': {'____ ': 'x'}, 'cells': {'성명': '법인카드 1234-5678-9012-3456'}}, {'set': [{'label': '성명', 'value': '900101-1234567 (법인)'}]}, {'replace_once': [['접속: ____', '법인 1234-5678-9012-3456']]}):
    o = os.path.join(work, 'pw_out.hwpx'); hwpx_fill.stops(lambda: hwpx_form.fill(pw, o, v), '직접 쓴다'); assert not os.path.exists(o)
hwpx_form.fill(pw, o, {'cells': {'비밀번호 초기화 사유': '잊음', '성명': '홍길동'}}); assert values(o)['T1:C1:R1'] == '잊음'; os.remove(o)

# 도구가 찍는 글에서는 저장한 값을 가린다. 가린 글을 값 파일에 옮겨 써도 원래 글로 돌아온다
my_info.marks.cache_clear(); t = '성명 홍길동 010-0000-0000 한글대학교'; h = my_info.hide(t)
assert h == '성명 {{내:성명}} {{내:연락처}} 한글대학교' and my_info.expand({h: [h]}) == {t: [t]}, h

def with_profile(**prof):
    with open(my_info.PATH, 'w', encoding='utf-8') as f: json.dump(prof, f, ensure_ascii=False)
    my_info.marks.cache_clear()
# 다른 도구가 먼저 자른 글: 잘린 자리(…) 옆의 조각도 가린다. 잘리지 않은 글과 흔한 말은 그대로 둔다
was = my_info.private(); with_profile(성명='남궁하늘', 연락처='010-7777-1234', 이메일='haneul.n@example.com', 주소='가상시 모의구 시험로 77')
for t, h in (('| …-1234 | 이메일', '| …{{내:연락처 일부}} | 이메일'), ('이메일 | haneul.n@ex…', '이메일 | {{내:이메일 일부}}…'), ('00 …n@example.co / m', '00 …{{내:이메일 일부}}'), ('담당 남궁…', '담당 {{내:성명 일부}}…'),
             ('…의구 시험…', '…{{내:주소 일부}}…'), ('…의구 시험 끝…', '…의구 시험 끝…'), ('…가상의 글…', '…가상의 글…'), ('표 1234', '표 1234'), ('…234 건', '…234 건'), ('h…', 'h…')): assert my_info.hide(t) == h, (t, my_info.hide(t))
with_profile(**{k: v for v, k in was})


with_profile(성명='홍길동', 연락처='010-7777-1234', 주소='가상시 모의구 시험로 77, 101동 202호', 이메일='hong.test@example.com', 생년월일='2001. 3. 5.', 학교='한글대학교')
for t in ('홍 길 동', '010.7777.1234', '01077771234', '010 - 7777 - 1234', '…-7777-1234 확인', '010-7777-12', '| 가상시 모의구 시험로 77,\n| 101동 202호', '가상시 모의구 시험로', 'HONG.TEST@exam', '2001년 03월 05일', '20010305', unicodedata.normalize('NFD', '성명 홍길동, 가상시 모의구 시험로 77')):
    h = my_info.hide(t); assert '{{내:' in h and not re.search(r'홍|길동|7777|시험로|202호|hong|2001', h, re.I), (t, h)
for t in ('가상시 모의구', '2001. 4. 5.', '010-8888-1234', '동 길 홍', '한글대학교 101호'): assert my_info.hide(t) == t, (t, my_info.hide(t))
assert '시험로' not in my_info.cut('주소: 가상시 모의구 시험로 77, 101동 202호', 14)
hwpx_fill.stops(lambda: my_info.expand('{{내:연락처 일부}}'), '표기가 달라')
for prof, hit, miss in (({'연락처': '01012345678'}, ('010-1234-5678', '010 1234 5678', '+82 10-1234-5678', '1234-5678'), ('010-1234-9999', '11,234,567,800')), ({'연락처': '+82 10-1234-5678'}, ('010-1234-5678', '01012345678', '+821012345678'), ()), ({'연락처': '02-123-4567'}, ('02)123-4567', '021234567'), ('02-1234-4567',)),
                        ({'연락처': '+1 (415) 555-0123'}, ('415-555-0123', '(415) 555-0123', '4155550123'), ()), ({'생년월일': '20010305'}, ('2001. 3. 5.', '2001-03-05', '2001년 3월 5일', '010305'), ('2001. 3. 6.', '1.3.5')), ({'성명': '이솔'}, ('이 솔', '신청인: 이 솔 (서명)', '이솔이', '이솔 님'), ('이솔직히', '많이 솔직')),
                        ({'주소': '(02504) 가상시 모의구 시험로 77길 12-3, 101동 1203호(모의동, 시험아파트)'}, ('101동 1203호', '시험로 77길', '12-3 101동', '가상시 모의구 시험로'), ('77길', '101동', '가상시 모의구')), ({'성명': '이수'}, ('이수 (인)',), ('이수증 제출', '모집이수')), ({'영문성명': 'NGUYEN THI HUONG'}, ('NGUYEN, Thi Huong', 'Thi-Huong Nguyen'), ()), ({'영문성명': 'KIM JIWON'}, ('Kim Ji-won', 'Jiwon Kim'), ()), ({'영문성명': 'LI NA'}, ('Na Li',), ('Carolina', 'final name')), ({'학번': '2021ABC123'}, ('2021 abc 123', '2021-ABC-123'), ('2021ABC1234',))):
    with_profile(**prof)
    for t in hit: assert '{{내:' in my_info.hide(t), (prof, t, my_info.hide(t))
    for t in miss: assert my_info.hide(t) == t, (prof, t, my_info.hide(t))
with_profile(성명='홍길동', 연락처='010-0000-0000', 학교='한글대학교')

# 서명: 하나뿐인 자리라도 남의 자리면 넣지 않는다. --nth로 고르면 넣는다
import struct
png = b'\x89PNG\r\n\x1a\n' + b'0' * 8 + struct.pack('>II', 200, 100)
def sign(body, **kw):
    z, doc, _ = hwpx_fill.load(make('s.hwpx', body))
    with z: return hwpx_fill.sign(z, doc, png, '(인)', **kw)[2]


for body in (para('지도교수 : 박교수 (인)'), para('신청인의 부 : 홍판서 (인)'), para('부  홍판서 (인)'), table(2, row(cell(0, 0, '지도교수'), cell(1, 0, '박교수 (인)'))), table(2, row(cell(0, 0, '팀장', 1), cell(1, 0, '본부', 1)), row(cell(0, 1, '(인)'), cell(1, 1, ''))),
             para('지도교수') + para('박교수 (인)'), para('신청인 홍길동 (서명)   원장 김원장 (인)')):
    hwpx_fill.stops(lambda: sign(body), '다른 사람의 자리로 보이거나'); assert sign(body, nth=1)
for body in (para('신청인의 부 : 홍판서 (인)'), para('보호자(신청인과의 관계: 부) 김보호 (인)')): hwpx_fill.stops(lambda: sign(body, near='신청인'), '다른 사람의 자리가 있으면')
for body in (para('신청인 홍길동 (인)'), para('위와 같이 신청합니다.') + para('홍길동 (인)'), para('부 서 : 총무과   성 명 : 홍길동 (인)'), para('지도교수의 승인을 받았습니다. 신청인 홍길동 (인)'), table(2, row(cell(0, 0, '신청인'), cell(1, 0, '홍길동 (인)')))): assert sign(body)
for body in (para('아동 :            (인)'), para('공인중개사 :      (인)'), para('대 표 :       (인)'), para('사고 상대방 :     (인)'), para('보험설계사        (인)'), para('할머니 :     (인)'), para('담당 공인중개사 김가짜       (인)'), para('성명 : 김보호 (인)'), para('김보호 (인)'),
             para('2. 배우자 동의') + para('위 내용에 동의합니다.') + para('2027년    월    일') + para('성명 :        (인)'), table(3, row(cell(0, 0, '아동', rows=2), cell(1, 0, '성명'), cell(2, 0, '(인)')), row(cell(1, 1, '연락처'), cell(2, 1, ''))),
             table(2, row(cell(0, 0, '상대방 인적사항', 2)), row(cell(0, 1, '성명'), cell(1, 1, '(인)'))), table(2, row(cell(0, 0, '구분'), cell(1, 0, '처음 보는 호칭')), row(cell(0, 1, '서명'), cell(1, 1, '(인)')))): hwpx_fill.stops(lambda: sign(body), '누구의 자리인지 모름')
for body in (para('성   명 :         (인)'), para('2027년  3월  2일') + para('성명 :      (인)'), para('동 의 자 :      (인)'), para('3. 개인정보 수집·이용 동의') + para('위 내용에 동의합니다.') + para('성명 :     (인)'), para('홍 길 동 (인)'), para('위 아동의 입소를 신청합니다.') + para('신청인 :     (인)'), para('부 서 : 총무과   성    명 :    (인)')): assert sign(body), body
for t in ['신청인의 동거인','신청인 부','공동신청인','제2신청인','참가자 인솔 감독','학생 간병인','신청인의 주치의','참가 학생 인솔 선생님','지원자 지도 코치','신청인의 고용 사업주','접수','확 인','서약 확인','접수 확인','발급 확인']:
    for body in (para(t + ' :      (인)'), para(t + '     (인)'), para(t + '   김가짜  (인)'), table(2, row(cell(0, 0, t), cell(1, 0, '(인)'))), table(2, row(cell(0, 0, t), cell(1, 0, '')), row(cell(0, 1, '(인)'), cell(1, 1, '')))): hwpx_fill.stops(lambda: sign(body), '누구의 자리인지 모름')
for t in ('임대인 동의서', '아래는 병원에서 작성합니다', '위 학생을 아래 사람이 인솔합니다'): hwpx_fill.stops(lambda: sign(para(t) + para('위 내용을 확인합니다.') + para('2027년    월    일') + para('성명 :        (인)')), '누구의 자리인지 모름')
for t in ['신청인 : 홍길동 (인)','신청인 홍길동 (인)','신  청  인 :      홍길동  (인)','신청인        (인)','위 신청인 :     (인)','위 본인 홍길동 (인)','성 명 :  홍 길 동 (인)','신청인 성명 :      (인)','참가자 :     (인)','2027년 3월 2일  신청인 홍길동 (인)','학 번 : 2027123  성 명 :     (인)']: assert sign(para('위와 같이 신청합니다.') + para('2027년   월   일') + para(t)), t
for body in (table(3, row(cell(0, 0, '성명'), cell(1, 0, '홍길동'), cell(2, 0, '(인)'))), table(4, row(cell(0, 0, '소속'), cell(1, 0, '총무과'), cell(2, 0, '성명'), cell(3, 0, '     (인)'))), table(2, row(cell(0, 0, '서명'), cell(1, 0, '(인)')))): assert sign(body), body[:300]
try: sign(table(3, row(cell(0, 0, '구분'), cell(1, 0, '신청인'), cell(2, 0, '세대주')), row(cell(0, 1, '서명'), cell(1, 1, '(인)'), cell(2, 1, '(인)'))))
except SystemExit as e: assert '열의 맨 위: 신청인' in str(e) and '열의 맨 위: 세대주' in str(e), e
assert sign(para('지도교수 박교수 (서명)  신청인 홍길동 (인)'), near='신청인')

# 손으로 고쳐 막을 값을 넣은 파일이면 채우기도 멈춘다. 명령줄에서도 값을 찍지 않는다
r = subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'my_info.py')], capture_output=True, encoding='utf-8'); assert '성명: 3자' in r.stdout and '홍길동' not in r.stdout, r
r = subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'hwpx_form.py'), 'fill', two, os.path.join(work, 'c.hwpx'), '--me'], capture_output=True, encoding='utf-8'); assert r.returncode and '채울 항목이 없음' in r.stderr, r
with open(my_info.PATH, 'w', encoding='utf-8') as f: json.dump({'성명': '홍길동', '계좌번호': '1'}, f)
hwpx_fill.stops(my_info.load, '문제가 있어')
import shutil; shutil.rmtree(work); print('ok')
