"""시험: 잘못된 입력을 주면 입구(hangul.py)가 짧은 까닭을 말하고 멈춘다. 파이썬 오류 더미를 보이지 않고, 있던 파일을 바꾸지 않는다."""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import hangul
FORM = os.path.join(ROOT, 'examples', 'form.hwpx')
work = tempfile.TemporaryDirectory(prefix='hangul-entry-'); os.chdir(work.name)


def H(*a, **env):
    r = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(ROOT, 'hangul.py'), *a], capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, **env)); return r.returncode, r.stdout + r.stderr


def put(name, text):
    with open(name, 'w', encoding='utf-8') as f: f.write(text)


def read(name):
    with open(name, 'rb') as f: return f.read()


os.mkdir('폴더.hwpx'); put('깨짐.hwpx', '글'); put('내용.txt', '본문'); put('옛.hwp', 'x'); put('목록.json', '[1]'); put('글.json', '{'); shutil.copyfile(FORM, '양식.hwpx')
with zipfile.ZipFile('딴것.hwpx', 'w') as z: z.writestr('a.txt', 'x')
with open('옛글.txt', 'wb') as f: f.write('본문'.encode('cp949'))
BAD = (('없음.hwpx', '파일이 없음'), ('폴더.hwpx', '폴더임'), ('깨짐.hwpx', 'hwpx 파일이 아니거나'), ('딴것.hwpx', 'hwpx 파일이 아니거나'))
cases = [([c, f] + rest, say) for f, say in BAD for c, rest in (('inspect', []), ('fill', ['결과.hwpx', '목록.json']), ('sign', ['결과.hwpx', '서명.png', '--anchor', '(인)']), ('pdf', []), ('memos', []))]
cases += [(['diff', '양식.hwpx', '없음.hwpx'], '파일이 없음'), (['sign', '옛.hwp', '결과.hwpx', '--me'], 'hwpx만 받음'), (['fill', '옛.hwp', '옛.hwp', '--force'], '.hwpx로 끝나야 함')]
if os.path.exists(hangul.FULL):
    cases += [([c, f] + rest, say) for f, say in BAD for c, rest in (('like', ['--show']), ('like', ['내용.txt', '결과.hwpx']), ('proof', []))]
    cases += [(['like', '양식.hwpx', '내용.txt', '없는폴더/결과.hwpx'], '폴더가 없음'), (['like', '양식.hwpx', '옛글.txt', '결과.hwpx'], 'UTF-8'), (['proof', '옛.hwp'], 'hwpx만 받음'), (['read', '폴더.hwpx'], '읽을 글이 없음'), (['read', '딴것.hwpx'], '읽을 글이 없음'), (['read', '없음.hwpx'], '없습니다'),
              (['new', '목록.json', '결과.hwpx'], 'blocks'), (['new', '글.json', '결과.hwpx'], 'JSON'),
              # 차례 도구는 앞에서 만든 문서에만 다시 쓴다. 받은 파일이나 만들기 스크립트를 결과 자리에 주면 멈춘다
              (['tool', 'toc', '만들기.py', '양식.hwpx'], '이미 있는 파일'), (['tool', 'toc', '만들기.py', '만들기.py'], '.hwpx로 끝나야 함'), (['tool', 'autofit', '만들기.py', '없는폴더/결과.hwpx'], '폴더가 없음')]
put('만들기.py', 'import sys\nfrom gosu import Book\nb = Book(preset="plain", fonts="basic")\nb.page(1)\nb.para("본문이다. " * 30)\nb.save(sys.argv[1])\n')
before = {f: read(f) for f in os.listdir() if os.path.isfile(f)}
with hangul.ThreadPoolExecutor(6) as pool: got = list(pool.map(lambda c: H(*c[0]), cases))
for (a, say), (code, text) in zip(cases, got): assert code and say in text and 'Traceback' not in text and len(text) < 400, (a, code, text[-500:])
assert {f: read(f) for f in os.listdir() if os.path.isfile(f)} == before, set(os.listdir()) ^ set(before)

# 생각하지 못한 오류도 한 줄로. HANGUL_HAJIN_DEBUG=1이면 그대로 보인다
err = '앞글\nTraceback (most recent call last):\n  File "a.py"\nKeyError: 1\n'
hangul.DEBUG = False; assert hangul.brief(err).startswith('앞글\n생각하지 못한 오류로 멈춤: KeyError: 1\n') and hangul.brief('됨\n') == '됨\n'
hangul.DEBUG = True; assert hangul.brief(err) == err

if os.path.exists(hangul.FULL) and hangul.rhwp_there():      # 쪽 채움이 결과 옆의 비슷한 이름을 건드리지 않고, 그 결과에는 차례 도구를 다시 쓸 수 있고, 점검은 사용자의 파일 이름으로 말한다
    mine = ['글_s.hwpx', '글_t1.hwpx', '글_t2.hwpx']
    for f in mine: put(f, '내 파일')
    code, text = H('tool', 'autofit', '만들기.py', '글.hwpx', '--tails'); assert not code and all(read(f) == '내 파일'.encode() for f in mine), text
    code, text = H('tool', 'toc', '만들기.py', '글.hwpx'); assert '이미 있는' not in text and 'b.toc()가 없습니다' in text, text
    code, text = H('proof', '글.hwpx'); assert '점검: 글.hwpx' in text and 'doc.hwpx' not in text + read('글.hwpx.check.txt').decode(), text
# hwp 양식도 바꾸고 채운다. 견본 양식을 hwp로 만들어 쓴다. 본문이 hwpx를 채운 것과 같아야 한다
if hangul.rhwp_there():
    sys.path.insert(0, hangul.SCRIPTS); import kit
    shutil.copyfile(FORM, 'form.hwpx'); r = kit.run([kit.rhwp(), 'convert', 'form.hwpx', 'form.hwp']); assert os.path.exists('form.hwp'), r.stderr
    os.rename('form.hwp', '한글 양식.hwp'); vals = os.path.join(ROOT, 'examples', 'values.json')
    for a in (['convert', '한글 양식.hwp', '바꿈.hwpx'], ['fill', '한글 양식.hwp', '채움1.hwpx', vals], ['fill', '양식.hwpx', '채움2.hwpx', vals]): rc, said = H(*a); assert rc == 0, (a, said)
    for a in (['바꿈.hwpx', '양식.hwpx'], ['채움1.hwpx', '채움2.hwpx']): rc, said = H('diff', *a); assert rc == 0 and '글이 같음' in said, (a, said)
# 긴 그림은 쪽 본문의 높이를 넘지 않는다. 넓은 그림은 칸 너비에 맞춘다
if importlib.util.find_spec('PIL'):
    from PIL import Image
    for size, tall in (((300, 1500), True), ((1500, 300), False)):
        Image.new('RGB', size, 'white').save('그림.png'); put('그림값.json', json.dumps({'pictures': [{'cell': 'T0:C0:R3', 'image': os.path.abspath('그림.png')}]})); rc, said = H('fill', '양식.hwpx', '그림.hwpx', '그림값.json', '--force'); assert rc == 0, said
        with zipfile.ZipFile('그림.hwpx') as z: x = z.read('Contents/section0.xml').decode('utf-8')
        w, h = map(int, re.search(r'<hp:curSz width="(\d+)" height="(\d+)"', x).groups()); assert abs(w / h - size[0] / size[1]) < 0.02 * w / h and h < 84188 - 8000, (w, h)

# 저장한 내 정보의 값은 어느 명령의 글에도 나오지 않는다. 가려서 보인 경로를 다음 명령에 그대로 옮겨 써도 된다
os.mkdir('정보'); put('정보/profile.json', json.dumps({'성명': '남궁하늘', '연락처': '01077771234', '주소': '가상시 모의구 시험로 77, 101동 202호'}, ensure_ascii=False))
os.mkdir('남궁하늘_서류'); put('값.json', json.dumps({'cells': {'담당자': '{{내:성명}}', '학교명': '{{내:주소}}', '학생 수': '{{내:성명}} 010-7777-1234'}}, ensure_ascii=False)); me = {'HANGUL_HAJIN_HOME': os.path.abspath('정보')}; at = '{{내:성명}}_서류/'
with open('남궁하늘_서류/쓰기.py', 'w', encoding='utf-8') as f: f.write('import sys; print("남궁하늘", sys.argv[1:]); sys.exit("남궁 하늘")')
runs = [['fill', '양식.hwpx', at + '결과.hwpx', '값.json'], ['fill', '양식.hwpx', at + '결과.hwpx', '값.json'], ['inspect', at + '결과.hwpx', '--full'], ['map', at + '결과.hwpx'], ['unnest', at + '결과.hwpx', at + '풂.hwpx'], ['check', at + '결과.hwpx', '--base', '양식.hwpx'], ['diff', '양식.hwpx', at + '결과.hwpx'], ['memos', at + '결과.hwpx'], ['inspect', at + '없음.hwpx']]
if hangul.rhwp_there(): runs.append(['pdf', at + '결과.hwpx'])
if os.path.exists(hangul.FULL): runs += [['read', at + '결과.hwpx'], ['tool', 'extract', at + '결과.hwpx'], ['proof', at + '결과.hwpx'], ['tool', 'check_all', at + '결과.hwpx'], ['like', at + '결과.hwpx', '--show'], ['run', at + '쓰기.py', '{{내:성명}}']]
for a in runs:
    rc, said = H(*a, **me); assert not any(x in said for x in ('남궁하늘', '남궁 하늘', '7777', '시험로')) and 'Traceback' not in said and (said.strip() or a[0] == 'memos'), (a, said[-1500:])
    if a[0] in ('inspect', 'read', 'diff') and '없음' not in a[1]: assert '{{내:성명}}' in said, (a, said[:800])
assert os.path.exists('남궁하늘_서류/결과.hwpx')
if os.path.exists(hangul.FULL): assert '남궁' not in read('남궁하늘_서류/결과.hwpx.check.txt').decode('utf-8')

os.chdir(ROOT); work.cleanup(); print('ok')
