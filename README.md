# Hangul-Hajin — 한글 문서 스킬

Claude Code가 한글(hwp·hwpx) 문서를 쓰고, 채우고, 고치게 하는 스킬입니다. 맥, 윈도, 리눅스에서 씁니다. 한글 프로그램이 없어도 문서를 만들 수 있습니다.

| 이렇게 말하면 | 하는 일 |
|---|---|
| 「이 지원서 양식 채워 줘」 | 받은 모양 그대로 칸을 채웁니다. 저장해 둔 내 정보와 서명을 넣을 수 있습니다 |
| 「이 과제 안내문으로 보고서 써 줘」 | 방향을 먼저 맞추고, 출처를 확인하며 쓰고, 표지·차례·표·각주·참고문헌이 든 한글 파일로 만듭니다 |
| 「교수님이 단 메모 반영해 줘」 | 한글 메모를 번호 붙은 표로 뽑고, 지적받은 곳만 고치고, 번호마다 고친 문장을 보여 줍니다 |
| 「안내문(계획서, 공문, 소식지) 만들어 줘」 | 갈래에 맞는 디자인으로 새 문서를 만듭니다 |
| 「작년 문서처럼 써 줘」 | 예시의 글꼴과 모양을 그대로 씁니다 |
| 「이 문서 점검해 줘」 | 빈칸, 잘림, 수치, 개인정보, 어색한 쪽 나눔을 찾습니다 |

잘못 채울 수 있으면 멈추고 알려 줍니다. 원본 파일은 바꾸지 않습니다.

## 설치

필요한 것은 [Claude Code](https://claude.com/claude-code)와 [파이썬](https://www.python.org/downloads/) 3.10 이상입니다(3.9에서는 양식 채우기만 되고, 자료 읽기와 새 문서 만들기는 안 됩니다). 처음 한 번은 인터넷이 필요합니다. 디스크를 230MB쯤 씁니다.

### Claude에게 맡기기

1. Claude Code를 엽니다.
2. 아래 글을 그대로 붙여 넣습니다.

   > https://github.com/HAJINLEE02/Hangul-Hajin 를 홈 폴더의 `.claude/skills/hangul-hajin`에 받아 줘. `.claude/skills/hangul-hajin/SKILL.md`가 있어야 해. 그다음 `hangul.py setup`까지 실행해 줘.

3. 「설치 끝」이 나오면 새 대화를 엽니다.

### 직접 하기

1. [hangul-hajin.zip](https://github.com/HAJINLEE02/Hangul-Hajin/releases/latest/download/hangul-hajin.zip)을 받습니다. 압축을 풀고 `hangul-hajin` 폴더를 `.claude` 폴더 안의 `skills` 폴더에 넣습니다. `hangul-hajin` 바로 안에 `SKILL.md`가 있어야 합니다. `skills` 폴더가 없으면 만듭니다. `.claude` 폴더가 없으면 Claude Code를 한 번 실행합니다.
   - 맥: Finder에서 Cmd+Shift+G를 누르고 `~/.claude`를 넣으면 숨김 폴더가 열립니다.
   - 윈도: 탐색기 주소창에 `%USERPROFILE%\.claude`를 넣습니다.
2. 설치 명령을 실행합니다. 마지막 줄에 「설치 끝」이 나오면 됩니다.
   - 맥·리눅스: 「터미널」 앱을 열고 `python3 ~/.claude/skills/hangul-hajin/hangul.py setup`
   - 윈도: 시작 메뉴에서 「PowerShell」을 열고 `py "$env:USERPROFILE\.claude\skills\hangul-hajin\hangul.py" setup`. `py`가 없다고 나오면 `python`으로 바꿔 씁니다.
3. Claude Code에서 새 대화를 엽니다.

| 설치 끝에 나온 글 | 뜻과 할 일 |
|---|---|
| 설치 끝 | 모두 됩니다 |
| 설치했지만 시험이 틀렸음 | 그 위에 「틀림」이라고 적힌 기능이 이 컴퓨터에서 바르게 돌지 않습니다. 나온 글을 [Issues](https://github.com/HAJINLEE02/Hangul-Hajin/issues)에 남겨 주세요 |
| 설치 끝 (새 문서 만들기 안 됨) | 양식 채우기만 됩니다. 바로 윗줄의 「주의」가 파이썬 때문이라고 하면 파이썬 3.10 이상을 설치하고, 꾸러미 때문이라고 하면 인터넷을 확인하세요. 그다음 `setup`을 다시 실행하세요 |
| 설치 끝 (rhwp 없음) | hwpx 양식은 채울 수 있습니다. hwp 변환, 미리보기, 넘침 검사, 새 문서의 쪽 채움과 차례 쪽 번호는 안 됩니다. 인터넷을 확인하고 `setup`을 다시 실행하세요 |

## 내 정보 저장하기(하지 않아도 됩니다)

양식에 되풀이해 쓰는 성명, 연락처, 학교 같은 것을 한 번 저장해 두면 Claude가 알맞은 칸에 넣습니다. 처음에는 비어 있습니다.

- 맥·리눅스: `python3 ~/.claude/skills/hangul-hajin/hangul.py profile ask`
- 윈도: `py "$env:USERPROFILE\.claude\skills\hangul-hajin\hangul.py" profile ask`

터미널에서 직접 적으면 적은 값이 대화에 남지 않습니다. 서명은 PNG 그림으로 준비하고 Claude에게 「이 그림을 내 서명으로 저장해 줘」라고 말합니다. 배경이 투명하면 가장 좋습니다.

- 정보는 홈 폴더의 `.hangul-hajin`에만 저장합니다. 이 스킬 폴더에는 들어가지 않으므로, 스킬을 다른 사람에게 줘도 정보는 가지 않습니다.
- 암호화하지 않습니다. 여럿이 한 계정을 쓰는 컴퓨터에서는 저장하지 마세요.
- 주민등록번호 뒷자리, 계좌번호, 카드번호, 비밀번호는 저장되지 않습니다. 양식에 직접 쓰세요.
- 서명은 넣어 달라고 말할 때만 넣습니다. 다른 사람의 자리로 보이면 멈추고 묻습니다. 넣은 자리는 내기 전에 직접 확인하세요.
- 도구는 저장한 성명, 연락처, 주소를 화면에 찍지 않습니다. 다만 Claude가 채운 문서를 그림으로 확인하면 그 값을 보게 됩니다. 원하지 않으면 「채운 결과는 내가 볼게」라고 말하세요.

## 쓸수록 맞춰집니다

결과를 고쳐 달라고 하면, 다음에도 쓸 규칙을 홈 폴더의 `.hangul-hajin/rules.md`에 한 줄로 적습니다. 다음 문서부터 그 규칙을 먼저 따릅니다. 파일을 열어 직접 고치거나 지워도 됩니다.

## 견본으로 시험해 보기

맥·리눅스:

```
cd ~/.claude/skills/hangul-hajin
python3 hangul.py fill examples/form.hwpx ~/견본양식.hwpx examples/values.json
python3 hangul.py pdf ~/견본양식.hwpx
python3 hangul.py new examples/report.json ~/견본보고서.hwpx
python3 hangul.py pdf ~/견본보고서.hwpx
```

윈도(PowerShell):

```
cd "$env:USERPROFILE\.claude\skills\hangul-hajin"
py hangul.py fill examples/form.hwpx "$env:USERPROFILE\견본양식.hwpx" examples/values.json
py hangul.py pdf "$env:USERPROFILE\견본양식.hwpx"
py hangul.py new examples/report.json "$env:USERPROFILE\견본보고서.hwpx"
py hangul.py pdf "$env:USERPROFILE\견본보고서.hwpx"
```

홈 폴더에 채운 신청서 한 쪽과 보고서 네 쪽의 미리보기 PDF가 나옵니다. 견본의 이름과 수치는 지어낸 것입니다. 화면에는 점검한 내용도 나옵니다. 「고칠 것 0」이면 잘 된 것입니다. 「살펴볼 것」은 Claude나 사람이 한 번 읽어 볼 곳입니다. 자세한 점검 결과는 보고서 옆의 `.check.txt` 파일에 있습니다. 다시 해 볼 때는 명령 끝에 `--force`를 붙입니다.

## 알아 둘 것

- **제출할 PDF는 한글에서 저장하세요.** 미리보기는 줄 나눔이 한글과 조금 다를 수 있습니다. 차례의 쪽 번호도 한글에서 확인하세요.
- 결과는 hwpx입니다. hwp가 꼭 필요하면 한글에서 「다른 이름으로 저장 → HWP」로 저장하세요.
- 한글 메모는 hwpx에서만 읽습니다. 메모가 든 hwp를 받았으면 한글에서 「다른 이름으로 저장 → HWPX」로 저장해서 주세요.
- hwp 양식은 hwpx로 바꿔서 채웁니다. 원본과 똑같이 바꾸지 못하면 멈춥니다.
- 도구는 문서를 인터넷으로 보내지 않습니다. 설치할 때와, 처음 보는 글꼴이 든 문서를 미리 볼 때 필요한 파일만 받습니다. 글꼴을 받지 않게 하려면 환경 변수 `RHWP_WEBFONT_OFFLINE=1`을 줍니다. 그때와 인터넷이 없을 때는 비슷한 글꼴로 보여 줍니다. 다만 Claude가 읽은 내용은 Claude 서비스로 전달됩니다.
- Claude가 쓴 글의 사실과 출처는 내기 전에 직접 확인하세요. 학교나 기관의 AI 사용 규정도 따르세요.

## 확인한 환경

| 환경 | 확인 |
|---|---|
| 맥(애플 실리콘), 파이썬 3.9·3.13 | 설치, 견본, 실제 관공서·학교 양식, 새 문서 만들기(3.9는 양식 채우기까지) |
| 윈도 서버(GitHub의 시험용 컴퓨터), 파이썬 3.10·3.13 | 설치, 견본, 새 문서 만들기, hwp 변환, 한국어 명령 창에서 내 정보 적기, 한글과 빈칸이 든 폴더 |
| 우분투 리눅스(GitHub의 시험용 컴퓨터), 파이썬 3.10·3.13 | 설치, 견본, 새 문서 만들기, hwp 변환 |

한글 프로그램이 깔린 개인 윈도 컴퓨터에서는 아직 확인하지 못했습니다. `setup` 끝의 시험에서 「틀림」이 나오면 그 글을 [Issues](https://github.com/HAJINLEE02/Hangul-Hajin/issues)에 남겨 주세요. Issues는 누구나 봅니다. 개인정보가 든 문서나 글은 올리지 마세요.

`SKILL.md`와 `guide` 폴더는 Claude가 읽는 설명서입니다. 사람은 읽지 않아도 됩니다.

## 지우기

1. `.claude/skills/hangul-hajin` 폴더를 지웁니다.
2. 저장한 내 정보, 서명, 규칙까지 지우려면 홈 폴더의 `.hangul-hajin` 폴더도 지웁니다.

다른 곳에는 아무것도 설치하지 않습니다.

## 가져다 쓴 것

| 이름 | 쓰는 곳 | 라이선스 |
|---|---|---|
| [hangeul-gosu](https://github.com/yoorrard/hangeul-gosu) 3.9.0(커밋 658db25), 유영재(yoorrard) | 새 문서 엔진, 표 줄 채우기, 점검(`vendor/hangeul-gosu`). 고친 곳은 그 폴더의 `CHANGES.md`에 있음 | MIT |
| [Lucide](https://lucide.dev) 아이콘 | 새 문서의 아이콘(hangeul-gosu에 들어 있음) | ISC |
| [rhwp](https://github.com/edwardkim/rhwp) 0.9.1 | hwp 변환, 넘침 검사, 미리보기. `setup`이 확인값을 대조하고 받음 | MIT |
| 글꼴(함초롬바탕·돋움, Pretendard, Noto Sans KR 등) | 미리보기. 이 저장소에는 없음. rhwp가 문서에 든 글꼴을 글꼴 배포 서버(jsDelivr)에서 받아 이 폴더의 `.tools`에 둠 | 각 글꼴의 이용 조건 |
| lxml, Pillow, resvg-py, NumPy, qrcode, olefile, pypdf, xlrd | `setup`이 받는 파이썬 꾸러미 | 각 꾸러미의 라이선스 |

이 스킬은 MIT 라이선스입니다. 한글과컴퓨터와 관계가 없습니다.
