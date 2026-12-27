"""내 정보(프로필)를 이 컴퓨터에만 저장하고, 양식의 이름 칸 옆 빈칸에 넣는다. 보통은 hangul.py가 부른다.

  hangul.py profile                    저장된 항목과 글자 수만 본다(값은 보이지 않는다)
  hangul.py profile ask                사용자가 터미널에서 직접 적는다. 적은 값이 대화에 남지 않는다
  hangul.py profile set 정보.json      {"성명": "…"} 파일의 항목을 더한다. 빈 글("")이면 그 항목을 지운다
  hangul.py profile sign 서명.png      서명 그림을 저장한다(sign --me가 쓴다)

저장하는 곳: 홈 폴더의 .hangul-hajin(환경 변수 HANGUL_HAJIN_HOME으로 바꾼다). 스킬 폴더 밖이라 스킬을 다시 설치하거나 남에게 줘도 함께 가지 않는다.
계좌번호, 카드번호, 비밀번호, 주민등록번호 뒷자리는 저장하지 않는다. 그런 값이 하나라도 있으면 저장도 채우기도 멈춘다.
저장한 값은 도구가 찍는 글에서 {{내:항목}}으로 보인다(hide).
"""
import functools, json, os, re, sys, unicodedata

HOME = os.environ.get('HANGUL_HAJIN_HOME') or os.path.join(os.path.expanduser('~'), '.hangul-hajin')
PATH, SIGN = os.path.join(HOME, 'profile.json'), os.path.join(HOME, 'sign.png')
ALIASES = {                                                   # 항목: 양식에서 같은 뜻으로 쓰는 이름 칸
    '성명': ['성명', '이름', '성함', '신청인', '신청자', '지원자', '신청인성명', '신청자성명', '지원자성명', '작성자성명', '참가자성명', '학생성명', '본인성명', '신청인명', '신청자명', '지원자명', '참가자명', '학생명', '학생이름'], '영문성명': ['영문성명', '영문이름', '성명(영문)', '이름(영문)'], '한자성명': ['한자성명', '성명(한자)', '이름(한자)'],
    '생년월일': ['생년월일'], '주민번호앞자리': ['주민번호앞자리', '주민등록번호앞자리'], '성별': ['성별'],
    '주소': ['주소', '현주소', '거주지', '주소지', '현거주지', '집주소', '거주지주소', '실거주지', '실거주지주소', '자택주소'], '우편번호': ['우편번호'], '연락처': ['연락처', '휴대전화', '휴대폰', '핸드폰', '전화번호', '휴대폰번호', '휴대전화번호', '본인연락처', '본인휴대폰', '본인휴대전화', '전화', '모바일', '휴대', 'mobile', 'h.p', 'h.p.', 'hp', 'tel', 'tel.', 'c.p', 'c.p.', 'phone'],
    '이메일': ['이메일', 'e-mail', 'email', '전자우편', '전자메일', '메일', '이메일주소', 'e-mail주소', 'email주소', '메일주소', 'e메일', '전자우편주소', '전자메일주소'],
    '소속': ['소속', '소속기관', '기관명', '회사명', '직장명'], '부서': ['부서', '부서명'], '직위': ['직위', '직급', '직책'],
    '학교': ['학교', '학교명', '대학교', '대학', '소속학교', '소속대학'], '전공': ['전공', '학과', '학과명', '전공학과', '학부', '소속학과', '학부과', '학부학과', '학과학부', '학과전공', '학부전공', '학과/전공', '전공/학과'], '학년': ['학년'], '학번': ['학번'],
}
BANNED = re.compile(r'계좌|통장|입금|이체|환급|환불|송금|은행|뱅크|카드번호|신용카드|체크카드|보안카드|결제카드|비밀번호|패스워드|암호|비번|(?:공인|공동|금융)인증서|뒷자리|account|bank|password|passwd|^카드$|(?:pw|pwd|pin|cvc|cvv)(?:번호)?$', re.I)      # 빈칸과 기호를 뗀 항목 이름에 쓴다
PASSWORD = r'(?:비밀번호|패스워드|암호|비번|보안카드(?:번호)?|password|passwd|(?<![a-z])(?:pw|pwd|pin|cvc|cvv)(?:번호)?)'
PASS = re.compile(PASSWORD + r'(?:확인|입력|기재|숫자|영문|\d+|자리)*$', re.I)                # 기호를 뗀 이름 칸. 「비밀번호 초기화 사유」는 걸리지 않는다
SEP = r'[\s.·/_()\-\u2010-\u2015\u2212]{0,3}'                     # 숫자 사이의 빈칸, 점, 줄표, 빗금, 괄호
SECRET = re.compile(rf'(?<!\d)\d\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]){SEP}[1-8]\d{{6}}(?!\d)|(?<!\d)(?!(?:(?:19|20)\d\d\D{{0,3}}){{4}})\d{{4}}{SEP}\d{{4}}{SEP}\d{{4}}{SEP}\d{{4}}(?!\d)|(?<!\d)3\d{{3}}{SEP}\d{{6}}{SEP}\d{{4,5}}(?!\d)')      # 주민등록번호 전체, 카드번호(16자리, 14~15자리). 연도 넷은 카드번호가 아니다
ACCOUNT = re.compile(r'(?:은행|뱅크|농협|수협|신협|새마을금고|우체국|저축|증권|(?:^|\s)(?:국민|신한|우리|하나|기업|산업|씨티|제일|카카오|토스|급여)(?=[\s:]))\D{0,12}(?!0\d{1,2}[\s\-]?\d{3,4}[\s\-]?\d{4}(?!\d)|\d{3}-\d\d-\d{5}(?!\d))\d[\d\s\-]{8,}')      # 은행 이름 다음의 번호. 전화번호와 사업자등록번호 모양은 뺀다
CORP = re.compile(r'(?<!\d)\d{6}\s*-?\s*\d{7}(?!\d)')                # 법인등록번호. 주민등록번호와 자릿수가 같다
# 누구의 칸인지: 남을 뜻하는 말, 본인을 뜻하는 말, 누구도 뜻하지 않는 말. 셋 다 아니면 모르는 것으로 보고 채우지 않는다
OTHERS = re.compile(r'보호자|후견인|대리인|위임|수임인|부모|부친|모친|아버지|어머니|배우자|남편|아내|형제|자매|자녀|가족(?!센터|복지|돌봄)|세대주|세대원|교수(?!학습|법)|교사|담임|멘토|지도자|추천(?:인|자|서)|보증|증인|친권자|대표자|기관장|시설장|센터장|학교장(?!학)|확인자|담당자|책임자|접수자|비상연락|비상시|긴급연락|팀원|조원|단원|구성원|동반|과의관계|피(?:신고|신청|청구|보험|상속|추천|해자)')
KIN = re.compile(r'(?:아동|유아|영아|영유아|어린이|노인|환자|피해|가해|동물)(?!학대|복지|학과|교육|센터|권리|돌봄|보호|일자리|예방|구제|안전|날|집|병원)|원아|아기|어르신|할머니|할아버지|조부|조모(?!임)|손자|손녀|아들|며느리|사위(?!원)|장인어른|장모(?!집)|친척|친구|이웃|반려|상대방|중개|설계사|(?<![신광])고인(?!돌)|망인|사망|유족|이전근무|전근무|종전|전직장|前')
CHIEF = re.compile(r'(?:^|[가-힣\s])(?:회|원|학|총|팀|단|소|관|부|과|실|국|처|위원|이사|사|반|점|조|교|의)장(?=님|의|[\s:：()\[\]|,./]|$)')      # 「장학장려금」, 「대회장소」는 걸리지 않는다
MINE = re.compile(r'신청인|신청자|가입자|회원(?!사)|입주자|방문자|예약자|이용자|응시생|입사자|지원자|응모자|응시자|참가자|참여자|참석자|작성자|작성인|제출자|제출인|제안자|신고인|신고자|청구인|민원인|동의자|동의인|서약자|서약인|수강생|교육생|본인(?!부담|확인|서명)|학생(?!처|회|지원|복지|상담|생활)|수험생')
CARED = re.compile(r'(?:진료|치료|혜택)(?:를|을)?받[은는을]분')
THEIRS = re.compile(r'대상자|예금주|수령인|상속|(?:받은|받는|하는|받을)분')                 # 본인을 뜻하는 말이 함께 있으면 본인으로 본다: 「본인(진료받은 분)」
NOBODY = re.compile(r'^(?:개인|확인|승인|날인|법인|할인|일자|한자|숫자|문자)$|일자$')
PLACE = re.compile(r'직장|회사|업체|기업|근무|사업장|사업자|점포|매장|기관|센터|시설|병원|학교|대학(?!생|원생)|소속|단체|법인|협회|재단')      # 곳의 묶음: 주소와 전화번호가 그곳의 것이다
AT_PLACE = {'소속', '부서', '직위', '학교', '전공', '학년', '학번'}      # 그 묶음에서도 본인의 것인 항목
WORDS = re.compile('|'.join(sorted("""신청 지원 참가 참여 참석 접수 등록 응모 응시 제출 작성 기재 기입 인적 신상 기본 기초 일반 개인 상세 세부 필수 선택 공통 주요 기타 사항 정보 현황 내용 개요 내역 자료 항목 구분 분류 유형 성명 이름 성별 생년월일 나이 연령 주소 거주지 거주 연락처 연락
 전화번호 전화 휴대폰 휴대 번호 이메일 메일 우편 학적 학력 경력 병역 자격 면허 어학 수상 이력 이력서 프로필 소개 자기소개 지원서 신청서 원서 재학 휴학 졸업 학년도 학년 학기 전공 학과 부서 직위 직급 직책 상태 여부 분야 부문 동기 계획 목적 희망 일정 일시 기간 장소 방법 서류 유의 주의 참고 안내 요령 비고
 서식 별지 별첨 별표 붙임 첨부 양식 앞쪽 뒤쪽 앞면 뒷면 년도 연도 년 월 일 대회 행사 교육 프로그램 모집 공고 공모전 공모 사업 과제 활동 봉사 장학금 장학 이수 수료 실습 수집 이용 제공 동의 서약 서명 날인 확인 도장 표시 해당 체크 직접 온라인 관련 관한 대한 아래 다음 상기 위 명세 가입 수강 차량 주차권 발급 증명서 동아리 기숙사 입사 좌석 예약 전입 신고 휴가 도서 대출 민원 방문 청구 채용 연구 체험 학습 이용자 제호 호 쪽 란 칸 표 서 및 와 과 등 의 을 를 에 은 는 용""".split(), key=len, reverse=True)))
DOC = re.compile(r'(?:신청|지원|원|이력|소개|보고|계획|제안|등록|접수|신고|청구)서$|서식$|양식$|(?:신청|등록|가입|발급|예약|접수|청구|신고|채용|참가|대출|모집|수강)$')      # 문서의 제목. 앞에 어떤 주제가 와도 된다. 「임대인 동의서」, 「사업주 확인서」는 남의 것일 수 있어 넣지 않는다
PERSON = re.compile(r'[가-힣]*(?:(?<![할확승법개라자와코])인|(?<![투전한숫문글])자|님|선생|주치의|(?:고용|사업|건물|집|업|견|차|점)주|(?:의|간호|강|변호|회계|세무|상담|복지|보호|관리|기|검)사|(?:직|요|임|사|공무|상담|종업|점)원)(?:들|의|용)?$|분$')      # 사람을 뜻하는 낱말
ELSE = re.compile(r'사람|(?<![부신충])분(?:께|이|은|의|을|들)|선생|담당|사업주|(?:기관|학교|센터|병원|의원|회사|업체|시설|단체|은행)(?:에서|의|이|가|에)|에서(?:작성|적|기재|기입|쓰)|(?<=[가-힣])(?<![없같많])[이가](?:직접)?(?:작성|적|기재|기입|쓰)')      # 다른 사람이나 기관이 적는다는 문장
SAID = re.compile(r'(?:는다|니다|한다|된다|하다|이다|시오|세요|바람|않음|할것|합니다)[.)」]*$')            # 안내하는 문장
HEAD = re.compile(r'\s*(?:(?:\d+|[가-하]|[Ⅰ-Ⅻ])\s*[.)]|[①-⑳□■◆●○◎▶]|제\s*\d)')                       # 번호나 기호가 붙은 제목
CORNER = re.compile(r'(?:구분|관계|항목|분류|대상|유형|내용|구성)?')                                 # 가로로 사람을 나눈 표의 왼쪽 위 칸
SIGNER = re.compile(r'(?:성명|이름|서명|날인|도장|자필|한글|정자|위|와|같이|년|월|일|란|본인|또는|인|\d)*')      # 서명 자리 앞에 와도 되는 흔한 말
OPEN = {'성별', '소속', '부서', '직위', '학교', '전공', '학년'}
HARMLESS = re.compile(r'\((한글|본인|실명|국문|필수|휴대폰|휴대폰번호|휴대전화|휴대전화번호|핸드폰|연락처|H\.?P\.?|C\.?P\.?|도로명|현재|자필|name|e-?mail|교|부|전공|학과)\)', re.I)
MOLD = re.compile(r'년|월|일|자택|직장|휴대폰|휴대전화|우편번호|우|남|여|[\W\d_]')      # 칸에 미리 찍힌 틀 글자: 「년 월 일」, 「(자택)」, 「@」
MARK = re.compile(r'\{\{\s*내\s*:\s*([^{}]+?)\s*\}\}')


def norm(s):
    """이름 칸의 글을 비교할 모양으로. 뜻을 바꾸지 않는 괄호만 뗀다: 「전화(직장)」, 「생년월일(6자리)」는 다른 칸으로 본다."""
    return HARMLESS.sub('', re.sub(r'[\s·:：*※]', '', unicodedata.normalize('NFC', s))).lower()


def violations(prof):
    bad = []
    for k, v in prof.items():
        name = plain(k)
        if not name: bad.append('이름이 빈 항목이 있음')
        elif not isinstance(v, str): bad.append(f'{k}: 따옴표로 싼 글이어야 함')
        elif BANNED.search(name): bad.append(f'{k}: 저장하지 않는 항목. 양식에 직접 쓴다')
        elif '주민' in name and (k != '주민번호앞자리' or not re.fullmatch(r'\d{6}', v)): bad.append(f'{k}: 주민등록번호는 「주민번호앞자리」에 앞 6자리만 저장한다')
        elif secret(name, v) or ACCOUNT.search(f'{name} {wide(v)}'): bad.append(f'{k}: 주민등록번호 전체, 카드번호, 계좌번호로 보이는 값')
    return bad


def forbidden(name, value):
    """양식에 넣지 않을 값이면 그 까닭. name은 이름 칸의 글(모르면 빈 글). 주민등록번호 전체, 카드번호, 계좌번호, 비밀번호는 사용자가 한글에서 직접 쓴다."""
    n, value = plain(name), wide(value)
    if re.search(r'(?:계좌|통장|카드)번호|(?:입금|환급|환불|은행|지급)계좌', n) and len(re.sub(r'\D', '', value)) > 5 or PASS.search(n) and value.strip(): return '계좌번호, 카드번호, 비밀번호는 넣지 않는다. 그 칸은 비워 두고 사용자가 한글에서 직접 쓴다'
    if secret(n, value): return '주민등록번호 전체나 카드번호로 보이는 값은 넣지 않는다. 그 칸은 비워 두고 사용자가 한글에서 직접 쓴다'


def newly(was, now):
    """채운 문서(now)에 새로 들어간 막을 값의 자리. 어느 항목으로 넣었든 칸의 왼쪽 이름, 맨 위의 이름, 문단의 글로 찾는다. 원래 문서(was)에 있던 글은 보지 않는다."""
    from hwpx_fill import P, cell_text, ptext, tables
    out, old = [], {cell_text(tc).strip() for _, _, cells in tables(was) for *_, tc in cells} | {''}
    for i, _, cells in tables(now):
        for col, row, _, tc in cells:
            t = cell_text(tc).strip()
            if t in old: continue
            left = [cell_text(x[3]).strip() for x in sorted(cells, key=lambda x: x[0]) if x[1] == row and x[0] < col]
            top = [cell_text(x[3]).strip() for x in sorted(cells, key=lambda x: x[1]) if x[1] < row and x[0] <= col < x[0] + x[2]]
            for name in [n for n in left if n][-1:] + [n for n in top if n][:1]:
                why = forbidden(name, t) if len(name) <= 40 else None
                if why: out.append(f'T{i}:C{col}:R{row}({cut(name, 20)!r} 칸): {why}'); break
    lines = [ptext(p) for p in was.iter(P)]; whole = wide('\n'.join(lines)); lines = set(lines)
    for t in dict.fromkeys(ptext(p) for p in now.iter(P)):
        if t in lines: continue
        said = re.search(PASSWORD + r'\s*(?:\([^)]*\))?\s*[:：]\s*([^\s_:：]{2,})', t, re.I); found = secret('', t)
        if said and said.group() not in whole: out.append('문단의 비밀번호: ' + forbidden('비밀번호', 'x'))
        elif found and found.group() not in whole: out.append(f'문단: {forbidden("", t)}')
    return out


def secret(name, value):
    """주민등록번호 전체나 카드번호가 들었는지. 법인등록번호라고 적힌 13자리만 뺀다."""
    v = re.sub(r'(법인\s*(?:등록)?\s*번호\W{0,3})' + CORP.pattern, r'\1', wide(value))
    return SECRET.search(CORP.sub('', v) if re.search(r'법인(?:등록)?번호', plain(name)) else v)


def wide(s):
    """전각 숫자와 기호를 보통 글자로."""
    return unicodedata.normalize('NFKC', s)


def plain(name):
    return re.sub(r'[\W_]', '', wide(name))


def load():
    """프로필을 읽는다. 저장하면 안 되는 값이 하나라도 있으면 멈춘다."""
    if not os.path.exists(PATH): raise SystemExit('저장한 내 정보가 없음. 사용자가 터미널에서 hangul.py profile ask로 적거나, profile set으로 넣는다')
    try:
        with open(PATH, encoding='utf-8-sig') as f: prof = json.load(f)
    except (OSError, ValueError) as e: raise SystemExit(f'내 정보 파일을 읽지 못함: {PATH}({e.__class__.__name__})')
    bad = violations(prof) if isinstance(prof, dict) else ['{"항목": "값"} 모양이 아님']
    if bad: raise SystemExit(f'내 정보에 문제가 있어 쓰지 않음. {PATH}를 고친다:\n  ' + '\n  '.join(bad))
    return prof


def private():
    """가릴 값 [(값, 항목)]. 긴 것부터."""
    try:
        with open(PATH, encoding='utf-8-sig') as f: prof = json.load(f)
        got = [(unicodedata.normalize('NFC', v.strip()), k) for k, v in prof.items() if isinstance(v, str) and k not in OPEN and len(v.strip()) >= (2 if '성명' in k else 4)]
    except (OSError, ValueError, AttributeError): return []
    return sorted(got, key=lambda x: -len(x[0]))


@functools.lru_cache(1)
def marks():
    """화면에 찍지 않을 값: [(찾는 식, 바꿀 글)]. 저장한 그대로의 값은 {{내:항목}}, 띄어쓰기나 기호가 다르거나 잘린 값은 {{내:항목 일부}}로 바꾼다. 학교, 전공, 직위처럼 문서에 흔히 나오는 말은 그대로 둔다."""
    got, like, sep = private(), [], r'[^\d\n]{0,3}'
    exact = [(rf'(?<![가-힣]){re.escape(v)}(?=님|씨|은|는|이|가|을|를|의|과|와|에게|께|도|$|[^가-힣])' if re.fullmatch('[가-힣]{2}', v) else rf'(?<![A-Za-z]){re.escape(v)}(?![A-Za-z])' if re.fullmatch(r'[A-Za-z][A-Za-z\s.,\-]*', v) else (r'(?<!\d)' if v[0].isdigit() else '') + re.escape(v) + (r'(?!\d)' if v[-1].isdigit() else ''), k) for v, k in got]
    for v, k in got:
        nums, words, flat = re.findall(r'\d+', v), [x for x in re.split(r'[\s,()]+', v) if x], re.sub(r'\D', '', v)
        day = re.fullmatch(r'\D*((?:19|20)\d\d)\D{0,3}(\d{1,2})\D{0,3}(\d{1,2})\D*', v) if '생년' in k or '생일' in k else None
        if re.fullmatch(r'[가-힣\s]{2,}', v) and '성명' in k:
            x = re.sub(r'\s', '', v); like.append((r'\s{0,3}'.join(x) if len(x) > 2 else rf'(?<![가-힣]){x[0]}\s{{1,3}}{x[1]}(?![가-힣])', k))
        elif re.fullmatch(r'[A-Za-z][A-Za-z\s.,\-]*', v):                    # 영문 성명: 성과 이름의 차례, 쉼표, 붙임표가 달라도 찾는다
            w = [x for x in re.split(r'[^A-Za-z]+', v) if x]
            orders = {tuple(w[i:] + w[:i]) for i in range(len(w))}
            like += [(r'(?<![A-Za-z])' + r'[\s,.\-]{0,3}'.join('-?'.join(x) for x in o) + r'(?![A-Za-z])', k) for o in sorted(orders)]
        elif '@' in v: like.append((re.escape(v.split('@')[0]) + r'\s*@[\w.\-]*', k))
        elif day:
            y, m, d = day.group(1), int(day.group(2)), int(day.group(3))
            like += [(rf'(?<!\d){y}{sep}0?{m}{sep}0?{d}(?!\d)', k), (rf'(?<!\d){y[2:]}{sep}{m:02}{sep}{d:02}(?!\d)', k)]
        elif 9 <= len(flat) <= 13 and v[0] in '0+(' and not re.search(r'[^\d\s().+\-/]', v):      # 전화번호: 나라 번호와 앞의 0이 있거나 없거나 같은 번호다
            d = '0' + flat[2:].lstrip('0') if flat.startswith('82') else flat if flat[0] == '0' else flat[-10:]
            a = 2 if d.startswith('02') else 3
            a, b, c = d[:a].lstrip('0'), d[a:-4], d[-4:]
            like += [(rf'(?<!\d)(?:\+?\d{{1,3}}{sep})?0?{a}{sep}{b}{sep}{c}(?!\d)', k), (rf'(?<!\d){b}{sep}{c}(?!\d)', k), (rf'(?<!\d)0?{a}{sep}{b}(?:{sep}\d{{1,3}})?(?!{sep}\d)', k)]
        elif len(flat) >= 6 and not re.search(r'[^\d\s().\-/]', v): like.append((rf'(?<!\d){sep.join(nums)}(?!\d)', k))
        elif re.fullmatch(r'[A-Za-z\d\s\-]+', v) and nums: like.append((r'(?<![A-Za-z\d])' + r'[\s\-]{0,2}'.join(re.findall(r'\d+|[A-Za-z]+', v)) + r'(?![A-Za-z\d])', k))      # 영문이 섞인 학번
        elif len(words) > 2:                                              # 주소: 두 줄로 나뉘거나 잘린 조각
            like += [(r'[\s,()]*'.join(map(re.escape, words[i:j])), k) for n in range(len(words), 1, -1) for i, j in ((i, i + n) for i in range(len(words) - n + 1)) if n > 2 or re.search(r'\d', ''.join(words[i:j]))]
    return [(re.compile(x), '{{내:%s}}' % k) for x, k in exact] + [(re.compile(x, re.I), '{{내:%s 일부}}' % k) for x, k in like]


def hide(text, torn=True):
    """도구가 찍는 글에서 저장한 값을 {{내:항목}}으로 바꾼다. 값 파일에 그대로 옮겨 써도 expand가 되돌린다. torn: 잘린 조각도 찾는다(문단 전체를 줄 때는 False)."""
    if marks(): text = unicodedata.normalize('NFC', text)
    for find, mark in marks(): text = find.sub(lambda _: mark, text)
    return scraps(text) if torn else text


def scraps(text):
    """다른 도구가 먼저 자른 글에서, 잘린 자리(…) 바로 옆에 남은 값의 조각(4자부터, 성명은 2자부터)을 가린다."""
    parts = text.split('…'); skip = ' -.,()/'
    vals = [(''.join(c for c in v if c not in skip), k) for v, k in private()] if len(parts) > 1 else []
    def head(t, back=False):
        for v, k in vals:
            got, end = '', 0
            for i, c in enumerate(reversed(t) if back else t, 1):
                if c in skip: continue
                more = c + got if back else got + c
                if more not in v: break
                got, end = more, i
            rest = t[:-end] if back else t[end:]                    # 한쪽만 잘렸으면 조각은 값의 처음이나 끝이다. 가운데 조각은 양쪽이 다 잘렸을 때만 나온다
            if len(got) >= (2 if '성명' in k else 4) and (not rest.strip(skip) or rest[-1 if back else 0] == '\n' or (v.startswith(got) if back else v.endswith(got))): return t[:-end] + '{{내:%s 일부}}' % k if back else '{{내:%s 일부}}' % k + t[end:]
        return t
    return '…'.join(head(head(t) if i else t, True) if i < len(parts) - 1 else head(t) if i else t for i, t in enumerate(parts))


def cut(text, n):
    """보일 글을 줄인다. 먼저 가리고 자른다(잘린 값은 가릴 수 없다)."""
    t = hide(text); return t if len(t) <= n else re.sub(r'\{\{[^}]*$', '', t[:n]) + '…'


def private_dir():
    os.makedirs(HOME, exist_ok=True)
    if os.name != 'nt': os.chmod(HOME, 0o700)                 # 윈도의 사용자 폴더는 처음부터 본인만 읽는다


def save(prof):
    bad = violations(prof)
    if bad: raise SystemExit('저장하지 않음:\n  ' + '\n  '.join(bad))
    private_dir(); tmp = PATH + '.tmp'
    if os.path.exists(tmp): os.remove(tmp)
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f: json.dump(prof, f, ensure_ascii=False, indent=1)
    os.replace(tmp, PATH)


def signature():
    if not os.path.exists(SIGN): raise SystemExit('저장한 서명 그림이 없음. hangul.py profile sign 서명.png로 저장하거나, 서명 그림의 경로를 준다')
    return SIGN


def expand(x, prof=None):
    """값 파일의 {{내:성명}}을 저장한 값으로 바꾼다. 없는 항목이면 멈춘다."""
    names, holder = set(), [prof]

    def text(s):
        def one(m):
            if holder[0] is None: holder[0] = load()
            k = unicodedata.normalize('NFC', m.group(1))
            if not holder[0].get(k): names.add(k); return m.group()
            return holder[0][k]
        return MARK.sub(one, s)

    def walk(v):
        if isinstance(v, str): return text(v)
        if isinstance(v, list): return [walk(i) for i in v]
        return {text(k): walk(i) for k, i in v.items()} if isinstance(v, dict) else v

    out = walk(x)
    part = sorted(n for n in names if n.endswith(' 일부'))
    if part: raise SystemExit(', '.join('{{내:%s}}' % n for n in part) + ': 문서의 글이 저장한 값과 표기가 달라 되돌릴 수 없음. 그 칸은 좌표(cell)로 주고, 값에는 「 일부」를 뺀 표시를 쓴다')
    if names: raise SystemExit('내 정보에 없는 항목: ' + ', '.join(sorted(names)) + '. 사용자에게 묻고 profile set으로 넣는다')
    return out


def whose(text, key=None):
    """묶음 제목이 누구의 것인지: 'other'(다른 사람), 'mine'(본인), 'none'(누구도 뜻하지 않는 흔한 제목이나 안내 문장), None(모름). key는 채우려는 항목.
    아는 낱말로만 된 제목일 때만 'mine'이나 'none'이다. 「신청인의 동거인」, 「공동신청인」처럼 모르는 말이 남으면 None이다."""
    raw = unicodedata.normalize('NFC', text).strip(); full = re.sub(r'\s', '', raw)
    if OTHERS.search(full[:40]) or CHIEF.search(raw[:60]) or KIN.search(full[:40]): return 'other'
    who = f'(?:{MINE.pattern})'; bare = re.sub(who, '', full); mine = bare != full
    left = lambda t: WORDS.sub('', re.sub(r'[\W\d_ㄱ-ㅎⅠ-Ⅻ①-⑳]', '', re.sub(r'^\s*[가-하]\s*[.)]', '', t)))
    own = bare if not left(bare) else re.sub(who + '(?:본인)?(?:께서|님|은|는|이|가|의|용)?', '', full)
    if SAID.search(full) or raw[:1] == '※': return None if ELSE.search(own) else 'none'
    if re.search(rf'제[2-9]\d*의?{who}|{who}(?:[2-9](?![\d.)년월])|[②-⑨])', full): return None
    if mine: own = CARED.sub('', own)
    if DOC.search(re.sub(r'[(\[<〈「].*?[)\]>〉」]$', '', full)) and not any(PERSON.match(w) and left(re.sub(who, '', w)) for w in re.findall(r'[가-힣]+', raw)): return 'none'
    if PLACE.search(full[:40]) and not re.search('인적|신상', full): return 'none' if key in AT_PLACE else None      # 「신청인 직장」의 주소는 직장의 주소다
    if not left(own): return 'mine' if mine else 'none'
    if '사진' in full[:40]: return 'none'
    core = re.sub(r'^(?:[\dⅠ-Ⅻ①-⑳가-하]{1,2}[.)]|[□■○●◎ㅇ·*※▶\-])+|(?:인적|기본|신상|기초)?(?:사항|정보|현황)$|[()\[\]:：<>]', '', full)
    return 'other' if THEIRS.search(full[:40]) or core in ('부', '모', '처', '父', '母') or 2 <= len(core) <= 8 and core[-1] in '인자주' and not NOBODY.search(core) else None


def titles_before(at):
    """표나 문단 앞의 글을 가까운 것부터. 번호나 기호가 붙은 제목까지만 거슬러 올라간다. 제목을 칸 하나짜리 표에 넣은 양식도 있어 그런 표의 글도 제목으로 본다.
    다른 표를 지나면 번호가 붙은 제목과 남을 뜻하는 글만 모은다(「2. 보호자」 아래에 표가 둘인 양식)."""
    from hwpx_fill import P, TBL, cell_text, ptext, tables
    p, out, over = at if at.tag == P else next((a for a in at.iterancestors() if a.tag == P), None), [], False
    while p is not None and len(out) < 12:
        p = p.getprevious()
        if p is None or p.tag != P: break
        t = ptext(p).strip()
        if p.find(f'.//{TBL}') is not None:
            words = [w for w in (cell_text(tc).strip() for _, _, cells in tables(p) for *_, tc in cells) if w]
            if len(words) == 2 and re.fullmatch(r'(?:\d+|[가-하]|[Ⅰ-Ⅻ])[.)]?', words[0]): words = [f"{words[0].rstrip('.)')}. {words[1]}"]
            if len(words) != 1: over = True; continue
            t = words[0]
        if t and (not over or HEAD.match(t) or whose(t) == 'other'): out.append(t)
        if HEAD.match(t): break
    return out


def someone_else(spots, tc, names, key=None, value=None):
    """이 이름 칸이 든 묶음의 제목을 본다. 다른 사람의 묶음이거나 누구의 묶음인지 모르면 그 글을, 본인이라고 적혔으면 빈 글을, 흔한 제목뿐이면 None을 돌려준다.
    차례: 값 칸의 열 머리 → 같은 줄의 왼쪽 칸 → 위쪽의 칸(가까운 것부터) → 표 앞의 글 → 이 표가 다른 칸 안에 들었으면 그 칸도 같은 차례로."""
    from hwpx_fill import P, TC, cell_text, ptext
    tbl, cells, col, row = spots[tc]
    size = lambda x, k: int(next((e.get(k) for e in x if e.tag.endswith('}cellSpan')), 1))
    at = lambda c, r: next((x for x in cells if x[0] <= c < x[0] + x[2] and x[1] <= r < x[1] + size(x[3], 'rowSpan')), None)
    text = lambda x: cell_text(x[3]).strip() if x else ''
    known = lambda x: norm(text(x)) in names and whose(text(x)) != 'mine'      # 「성명」, 「연락처」 같은 이름 칸
    beside = lambda x, k: at(x[0] - 1 if k < 0 else x[0] + x[2], x[1])
    strange = lambda x: not known(x) and (not text(beside(x, -1)) or size(x[3], 'rowSpan') > size(tc, 'rowSpan'))      # 이름 칸도, 그 옆의 값도 아니다
    if value is not None:                                                # 「구분 | 세대주 | 신청인」처럼 열이 사람을 나누는 표
        start = spots[value][2]; after, tops = at(start + size(value, 'colSpan'), row), []
        for r in range(row - 1, -1, -1):
            y = at(start, r)
            if y and y not in tops and (y[0] > col or value is tc) and text(y) and not known(beside(y, -1)): tops.append(y)
        many = after is not None and not text(after) and size(after[3], 'rowSpan') <= size(value, 'rowSpan')      # 빈칸이 이어지면 여러 사람의 칸이다
        y = next((y for y in tops if CORNER.fullmatch(plain(text(beside(y, -1))))), tops[-1] if many and tops else None)
        if y:
            who = whose(text(y), key)
            if who == 'mine': return ''
            if who == 'other' or who is None and (many or not re.search(r'[□○◯☐/,·]|\(\s*\)', text(y))): return text(y)
            if value is tc and who == 'none' and y[2] < int(tbl.get('colCnt') or 0) and not SIGNER.fullmatch(plain(text(y))): return text(y)      # 결재란의 「접수」, 「확인」
    c = col - 1
    while c >= 0:
        x = at(c, row); c = (x[0] if x else c) - 1
        if not text(x) or known(beside(x, -1)): continue                 # 왼쪽이 이름 칸이면 그 칸의 값이다
        who, right = whose(text(x), key), beside(x, 1)
        groups = x[0] + x[2] == col or known(right) or size(x[3], 'rowSpan') > max(size(tc, 'rowSpan'), size(right[3], 'rowSpan') if right else 1)
        if who == 'other' or who is None and groups and strange(x): return text(x)
        if who == 'mine' and (strange(x) or len(text(x)) <= 12): return ''
    last = max((x for x in cells if x[1] <= row < x[1] + size(x[3], 'rowSpan')), key=lambda x: x[0])
    if last[0] > col and last[3] is not value and size(last[3], 'rowSpan') > size(tc, 'rowSpan') and whose(text(last), key) == 'other': return text(last)      # 오른쪽 끝의 세로 제목
    r, sure = row - 1, False
    while r >= 0:
        x = at(col, r); r = (x[1] if x else r) - 1
        if not text(x) or known(beside(x, 1)): continue                  # 오른쪽이 이름 칸이면 그 줄들만 묶는 제목이다
        who, wide_one = whose(text(x), key), x[2] >= int(tbl.get('colCnt') or 0) or x[2] > size(tc, 'colSpan')
        if who == 'other' or who is None and wide_one and not sure and strange(x): return text(x)
        if who == 'mine' and (strange(x) or x[2] > size(tc, 'colSpan')): return ''                    # 값에 든 「학생 중심 교육」은 제목이 아니다
        sure = sure or who == 'none' and wide_one and bool(re.search('인적|신상|기본|개인|신청서|지원서', re.sub(r'\s', '', text(x))))      # 「인적 사항」보다 위의 모르는 제목은 보지 않는다
    who = None
    for t in titles_before(tbl):
        who = whose(t, key)
        if who == 'other' or who is None and (HEAD.match(t) or not sure): return t
        if who == 'mine' or DOC.search(re.sub(r'\s', '', t)): break
    home = next((a for a in tbl.iterancestors() if a.tag == P), None); after = home.getnext() if home is not None else None
    if after is not None and after.tag == P and re.fullmatch(r'[(\[<].*[)\]>]', ptext(after).strip()) and whose(ptext(after).strip()[1:-1], key) in ('other', None): return ptext(after).strip()      # 표 바로 아래의 「(임대인)」
    if who == 'mine': return ''
    outer = next((a for a in tbl.iterancestors() if a.tag == TC), None)
    return someone_else(spots, outer, names, key) if outer in spots else None


def matches(doc, prof, spec):
    """이름 칸 오른쪽의 빈칸에 넣을 [{"cell", "value"}]와 알릴 글. 같은 항목의 칸이 문서에 둘 이상이면(이미 글이 있거나 값 파일로 채우는 칸도 센다) 누구 칸인지 알 수 없어 채우지 않는다."""
    from hwpx_fill import TBL, cell_paras, cell_text, has_pic, tables
    names = {norm(a): k for k, al in ALIASES.items() for a in al}
    names.update({norm(k): k for k in prof if k not in ALIASES})
    given = {norm(it['label']) for it in spec.get('set', []) if isinstance(it, dict) and isinstance(it.get('label'), str)} | {norm(k) for k in spec.get('cells', {})}
    taken = {it.get('cell') for it in spec.get('set', []) if isinstance(it, dict)}
    cand, count, odd, sheet = [], {}, [], list(tables(doc))
    spots = {tc: (tbl, cells, col, row) for _, tbl, cells in sheet for col, row, _, tc in cells}
    for i, tbl, cells in sheet:
        for col, row, span, tc in cells:
            label = cell_text(tc).strip()
            if not label or len(label) > 30: continue
            key, end = names.get(norm(label)), col + span
            right = next((x for x in cells if x[1] == row and x[0] == end), None)
            if key == '성명' and right and norm(cell_text(right[3])) in ('한글', '국문'): end += right[2]; right = next((x for x in cells if x[1] == row and x[0] == end), None)      # 이력서의 「성명 | 한글 | 빈칸」
            if right is None: continue
            right = right[3]; at = f'T{i}:C{end}:R{row}'
            now, below = cell_text(right).strip(), next((x[3] for x in cells if x[0] == col and x[1] == row + 1), None)
            mine = at in taken or norm(label) in given                    # 값 파일이 정한 칸
            if not key:
                if not now and not mine and whose(label) != 'other' and any(len(n) > 1 and n in norm(label) for n in names): odd.append(f'{label!r}({at})')
                continue
            if now and (norm(now) in names or whose(label) in ('mine', 'other') and whose(now) in ('mine', 'other') or below is not None and not cell_text(below).strip()): continue      # 아래로 적는 표의 머리 줄, 「신청인 | 보호자」 같은 묶음 제목
            full = now or right.find(f'.//{TBL}') is not None or any(has_pic(p) for p in cell_paras(right))
            if full and now and not mine and not MOLD.sub('', now): odd.append(f'{label!r}({at}, 미리 찍힌 글 {now[:20]!r})')
            cand.append({'tbl': i, 'row': row, 'key': key, 'label': label, 'at': at, 'open': not full and not mine, 'who': someone_else(spots, tc, names, key, right)})
    for c in cand:                                                       # 연락처와 주소는 같은 줄, 같은 표에 적힌 성명의 것이다
        if c['who'] is not None or c['key'] == '성명': continue
        lead = [x for x in cand if x['key'] == '성명' and x['tbl'] == c['tbl']]
        same = [x for x in lead if x['row'] == c['row'] and x['who']]
        if same or lead and all(x['who'] for x in lead): c['who'] = (same or lead)[0]['who']
    ours = [c for c in cand if not c['who']]
    for c in ours: count[c['key']] = count.get(c['key'], 0) + 1
    ready = [c for c in ours if c['open'] and prof.get(c['key'])]
    one, many = [c for c in ready if count[c['key']] == 1], [c for c in ready if count[c['key']] > 1]
    other = [c for c in cand if c['who'] and c['open']]; lack = [c for c in ours if c['open'] and not prof.get(c['key'])]
    show = lambda L: ', '.join(f"{c['label']}({c['at']})" for c in L).replace('\n', ' ')
    say = ['내 정보로 채움: ' + show(one)] if one else ['내 정보로 채울 칸을 찾지 못함']
    if many: say.append('채우지 않음(같은 항목의 칸이 여럿): ' + show(many))
    theirs = [c for c in other if whose(c['who'], c['key']) == 'other']; unsure = [c for c in other if c not in theirs]
    for what, L in (('다른 사람의 칸으로 보임', theirs), ('누구 칸인지 모름', unsure)):
        if L: say.append(f'채우지 않음({what}): ' + ', '.join(f"{c['label']}({c['at']}, 묶음 {cut(c['who'], 30)!r})" for c in L).replace('\n', ' '))
    if odd: say.append('채우지 않음(이름이 비슷하거나 틀 글자가 있음): ' + ', '.join(odd[:12]).replace('\n', ' ') + (f' 밖에 {len(odd) - 12}칸' if len(odd) > 12 else ''))
    maybe = [{'cell': c['at'], 'value': '{{내:%s}}' % c['key']} for c in many + unsure if prof.get(c['key'])]
    if maybe: say.append('양식을 읽고 본인 칸인 것만 값 파일에 붙인다: ' + json.dumps({'set': maybe[:20]}, ensure_ascii=False))
    if lack: say.append('내 정보에 없음: ' + show(lack))
    return [{'cell': c['at'], 'value': prof[c['key']]} for c in one], say


def show():
    prof = load() if os.path.exists(PATH) else {}
    print(f'저장하는 곳: {HOME}')
    for k, v in prof.items(): print(f'  {k}: {len(v)}자')
    print('비어 있는 항목: ' + (', '.join(k for k in ALIASES if k not in prof) or '없음') + '\n서명 그림: ' + ('있음' if os.path.exists(SIGN) else '없음'))


def ask():
    if not sys.stdin.isatty(): raise SystemExit('이 명령은 사용자가 터미널에서 직접 실행한다(값을 대화에 남기지 않으려는 것이다)')
    prof = load() if os.path.exists(PATH) else {}
    print('적을 것만 적고 Enter를 누른다. 비워 두면 지금 값을 그대로 둔다. 빼기(-)를 적으면 지운다. 계좌번호와 주민등록번호 뒷자리는 적지 않는다.')
    for k in list(ALIASES) + [k for k in prof if k not in ALIASES]:
        try: v = input(f"{k}{'(지금 %d자)' % len(prof[k]) if k in prof else ''}: ").strip()
        except (EOFError, KeyboardInterrupt): raise SystemExit('\n그만둠. 이번에 적은 것은 저장하지 않았다')
        if v == '-': prof.pop(k, None)
        elif v:
            bad = violations({k: v})
            if bad: print('  저장하지 않음: ' + bad[0]); continue
            prof[k] = v
    save(prof); print(f'저장함: {PATH}')


def main(a):
    if not a: return show()
    if a == ['ask']: return ask()
    if a[0] == 'set' and len(a) == 2:
        try:
            with open(a[1], encoding='utf-8-sig') as f: new = json.load(f)
        except (OSError, ValueError) as e: raise SystemExit(f'파일을 읽지 못함: {a[1]}({e.__class__.__name__})')
        if not isinstance(new, dict): raise SystemExit('{"항목": "값"} 모양의 JSON이어야 함')
        prof = load() if os.path.exists(PATH) else {}
        prof.update({unicodedata.normalize('NFC', k).strip(): v.strip() if isinstance(v, str) else v for k, v in new.items()})
        save({k: v for k, v in prof.items() if v != ''})
        return print('저장함: ' + ', '.join(new) + f'\n{a[1]}에 개인정보가 남아 있다. 도구가 지우지 않으므로 직접 지운다')
    if a[0] == 'sign' and len(a) == 2:
        import shutil, hwpx_fill
        if not os.path.isfile(a[1]): raise SystemExit(f'서명 그림이 없음: {a[1]}')
        with open(a[1], 'rb') as f:
            if f.read(4) != b'\x89PNG': raise SystemExit('서명 그림은 PNG여야 함')
        hwpx_fill.check_png(a[1]); private_dir()
        if not (os.path.exists(SIGN) and os.path.samefile(a[1], SIGN)): shutil.copyfile(a[1], SIGN)
        if os.name != 'nt': os.chmod(SIGN, 0o600)
        return print(f'서명 그림을 저장함: {SIGN}')
    print(__doc__, file=sys.stderr); sys.exit(2)


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main(sys.argv[1:])
