#!/usr/bin/env python3
"""한글(hwp·hwpx) 문서 도구의 입구. 어느 운영체제에서나 이 파일 하나만 부른다.

  python3 hangul.py setup                              처음 한 번. 전용 파이썬 환경과 rhwp를 이 폴더 안에 받는다
양식
  python3 hangul.py inspect 양식 [--full]              표마다 칸 좌표와 칸 안의 글을 본다
  python3 hangul.py map 양식 [--json]                  이름 칸, 빈 줄이 있는 표, 안내문을 찾는다
  python3 hangul.py fill 양식 결과.hwpx [값.json] [--me]  양식을 채운다. --me는 저장한 내 정보로 이름 칸 옆 빈칸을 채운다
  python3 hangul.py profile [ask | set 정보.json | sign 서명.png]   내 정보와 서명 그림을 이 컴퓨터에만 저장한다
  python3 hangul.py unnest 입력.hwpx 결과.hwpx          긴 내용이 잘리지 않게 바깥 틀 표를 푼다
  python3 hangul.py sign 입력.hwpx 결과.hwpx 서명.png --anchor "(인)" --near "신청인"
        저장한 서명이면 서명.png 대신 --me. 자리가 여럿이면 --nth 2, 이름 뒤에 넣으려면 --anchor "홍길동" --after, 크기는 --height-mm 8
  python3 hangul.py check 파일 [--base 원본양식]         채운 양식을 점검한다(종료 값 0 막힘 없음, 1 막힘, 2 넘침 검사 못 함)
  python3 hangul.py diff 전 후                         두 문서의 글이 어디가 다른지 본다
  python3 hangul.py pdf 파일 [결과.pdf]                 미리보기 PDF를 만든다(제출본은 한글에서 저장한다)
  python3 hangul.py memos 파일.hwpx [결과.md]           한글 메모를 표로 뽑는다
  python3 hangul.py convert 파일.hwp 결과.hwpx           hwp를 hwpx로 바꾸기만 한다(메모는 옮기지 못한다)
새 문서(hangeul-gosu 엔진)
  python3 hangul.py read 자료                           hwp·hwpx·pdf·docx·xlsx·pptx·csv 같은 자료를 글로 읽는다
  python3 hangul.py new 설계서.json 결과.hwpx [--draft]    설계서로 새 문서를 만들고 쪽 채움·차례·점검까지 한다(--draft는 만들기만)
  python3 hangul.py like 예시 내용.txt 결과.hwpx          예시 문서의 모양 그대로 새 문서를 만든다(모양 보기: like 예시 --show)
  python3 hangul.py proof 파일.hwpx                     새로 쓴 문서의 문장·수치·표·개인정보·쪽 빈 자리를 점검한다
  python3 hangul.py tool 이름 인자…                     vendor/hangeul-gosu/tools의 도구를 부른다(예: tool autofit 만들기.py 결과.hwpx --tails)
  python3 hangul.py run 만들기.py 인자…                 엔진을 쓰는 파이썬 스크립트를 돌린다(from gosu import Book)

  python3 hangul.py selftest [--all]                   도구가 제대로 도는지 본다

양식과 파일 자리에는 hwp와 hwpx를 모두 쓸 수 있다. 「.hwpx」라고 적은 자리는 hwpx만 된다. 원본은 덮어쓰지 않는다.
결과 파일이 이미 있으면 멈춘다. 덮어써도 되면 명령 끝에 --force를 붙인다. 저장한 내 정보의 값은 화면에 {{내:항목}}으로 보인다. 윈도에서는 python3 대신 py를 쓴다.
"""
import hashlib, json, os, platform, re, shutil, struct, subprocess, sys, tempfile, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, 'scripts')
VENV = os.path.join(HERE, '.venv')
PY = os.path.join(VENV, *(('Scripts', 'python.exe') if os.name == 'nt' else ('bin', 'python')))
GOSU = os.path.join(HERE, 'vendor', 'hangeul-gosu')
EXE = 'rhwp.exe' if os.name == 'nt' else 'rhwp'
PACKAGES = ['lxml>=5,<7', 'pillow>=10,<13']
NEW_PACKAGES = ['resvg-py>=0.3,<1', 'numpy>=1.26,<3', 'qrcode>=7.4,<9', 'olefile>=0.46,<1', 'pypdf>=4,<8', 'xlrd>=2,<3']      # 새 문서 만들기에 쓴다. 파이썬 3.10 이상
FULL = os.path.join(VENV, 'new-docs-ready')               # 새 문서 꾸러미까지 설치했다는 표시
COMMANDS = {
    'inspect': ['hwpx_form.py', 'inspect'], 'map': ['hwpx_form.py', 'map'], 'fill': ['hwpx_form.py', 'fill'],
    'unnest': ['hwpx_unnest.py'], 'sign': ['hwpx_fill.py', 'sign'], 'check': ['hwpx_check.py'],
    'diff': ['hwpx_diff.py'], 'pdf': ['hwpx_pdf.py'], 'memos': ['hwpx_memos.py'], 'profile': ['my_info.py'], 'convert': ['to_hwpx.py'],
}
READS = {'inspect': 1, 'map': 1, 'fill': 1, 'unnest': 1, 'sign': 1, 'check': 1, 'diff': 2, 'pdf': 1, 'memos': 1, 'convert': 1, 'proof': 1, 'like': 1}      # 명령 뒤에 오는 한글 파일의 수
GOSU_COMMANDS = {'new': None, 'like': 'like', 'read': 'extract', 'proof': 'check_all'}
TESTS = [['hwpx_fill.py', 'selftest'], ['hwpx_form.py', 'selftest'], ['hwpx_memos.py', '--selftest'], ['hwpx_diff.py', '--selftest'], ['test_unnest.py'], ['test_check.py'], ['test_my_info.py'], ['test_toc.py'], ['test_entry.py']]
DEBUG = os.environ.get('HANGUL_HAJIN_DEBUG') == '1'         # 파이썬 오류를 줄이지 않고 그대로 본다

# rhwp(https://github.com/edwardkim/rhwp, MIT)의 시험한 판. 확인값은 그 판의 SHA256SUMS.txt와 같다. 다르면 설치하지 않는다.
RHWP = 'v0.9.1'
RHWP_SHA256 = {
    'linux-aarch64.tar.gz': '85d17b51b96badadafd4a1f890c0d182a44d3100ff1a9f41c9235bf901f4cdd8',
    'linux-x86_64.tar.gz': '9283dd9ecd3182ddb50eeba9a2f26d2d23b5386e39defb081e52a3706916e65d',
    'macos-aarch64.tar.gz': 'a8217038f2d2ef33b1fcf215cc570faacb09c8d53366f2aaa88701ecb245c125',
    'macos-x86_64.tar.gz': '15ce4148235377b02275fbe16929cb16faac8d151fcd755c6facd58ecafc4f2e',
    'windows-x86_64.zip': '2214c5b07408f18417e450e6e8f44a9f0a4cd917b09839f3ec3577ba19945c9c',
}


def script(args, **kw):
    # -I: 지금 폴더에 있는 같은 이름의 파이썬 파일을 잘못 읽지 않는다. -X utf8: 윈도에서도 한글이 깨지지 않는다
    return subprocess.run([PY, '-I', '-X', 'utf8', os.path.join(SCRIPTS, args[0])] + args[1:], **kw)


def rhwp_there():
    return os.path.isfile(os.environ.get('RHWP', '')) or any(EXE in fs for _, _, fs in os.walk(os.path.join(HERE, '.tools')))


def gosu(args, **kw):
    """hangeul-gosu의 도구나 그 엔진을 쓰는 스크립트를 돌린다. 쪽 그림은 이 폴더의 rhwp로 그린다(크로미움이 필요 없다)."""
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PYTHONNOUSERSITE='1', PYTHONPATH=os.pathsep.join(os.path.join(GOSU, d) for d in ('engine', 'tools')))
    env.pop('GOSU_RENDER_CMD', None)
    if rhwp_there(): env['GOSU_RENDER_CMD'] = json.dumps([PY, '-I', '-X', 'utf8', os.path.join(SCRIPTS, 'draw.py')])
    return subprocess.run([PY, '-X', 'utf8'] + args, env=env, **kw)


def brief(text):
    """도구가 생각하지 못한 오류로 멈췄으면 파이썬 오류 더미를 한 줄로 줄인다."""
    at = text.find('Traceback (most recent call last)')
    return text if DEBUG or at < 0 else f'{text[:at]}생각하지 못한 오류로 멈춤: {text.strip().splitlines()[-1][:300]}\n자세히 보려면 환경 변수 HANGUL_HAJIN_DEBUG=1을 주고 다시 실행한다\n'


def shown(run, args, need=None, short=brief):
    """run(args)를 돌리고 도구가 찍은 글을 보인다. 저장한 내 정보의 값은 {{내:항목}}으로 바꿔 보인다(대화에 남지 않게). need: 찍은 글이 없을 때 알릴 말."""
    import my_info
    r = run(args, stdout=subprocess.PIPE if need or my_info.marks() else None, stderr=subprocess.PIPE, encoding='utf-8', errors='replace')
    print(my_info.hide(r.stdout or ''), end=''); print(my_info.hide(short(r.stderr)), end='', file=sys.stderr)
    if need and not (r.stdout + r.stderr).strip(): print(need, file=sys.stderr); return r.returncode or 1
    return r.returncode


def trouble(path, only_hwpx=False):
    """읽을 한글 파일에 문제가 있으면 그 까닭, 없으면 None."""
    if not os.path.isfile(path): return f"{'파일이 아니라 폴더임' if os.path.isdir(path) else '파일이 없음'}: {path}"
    if path.lower().endswith('.hwp'): return f'이 명령은 hwpx만 받음: {path}\n먼저 바꾼다: hangul.py convert 파일.hwp 결과.hwpx' if only_hwpx else None
    try:
        with zipfile.ZipFile(path) as z: names = z.namelist()
    except (zipfile.BadZipFile, OSError): names = []
    return None if {'Contents/header.xml', 'Contents/section0.xml'} <= set(names) else f'hwpx 파일이 아니거나 깨졌거나 암호가 걸림: {path}'


def tell(text):
    import my_info
    print(my_info.hide(text), file=sys.stderr)


def in_the_way(dst, force, *sources):
    """결과를 dst에 쓰면 안 되면 까닭을 찍고 True를 돌려준다."""
    if not os.path.isdir(os.path.dirname(os.path.abspath(dst))): tell(f'결과를 둘 폴더가 없음: {os.path.dirname(dst)}'); return True
    if not os.path.exists(dst): return False
    if any(os.path.exists(x) and os.path.samefile(x, dst) for x in sources): tell('입력과 출력은 다른 파일이어야 함'); return True
    if not force: tell(f'이미 있는 파일: {dst}\n다른 이름을 쓴다. 덮어써도 되는 파일이면 명령 끝에 --force를 붙인다')
    return not force


def new_docs(a):
    """새 문서 명령. 이미 있는 결과 파일은 --force가 있을 때만 다시 쓴다(원본을 덮어쓰지 않게)."""
    if not os.path.exists(FULL):
        old = subprocess.run([PY, '-c', 'import sys; sys.exit(sys.version_info < (3, 10))']).returncode
        print('자료 읽기, 새 문서 만들기, 문서 점검에는 ' + ('파이썬 3.10 이상이 필요함. https://www.python.org/downloads/ 에서 설치하고 setup을 다시 실행한다' if old else
              '더 받을 꾸러미가 있음. 인터넷 연결을 확인하고 setup을 다시 실행한다'), file=sys.stderr); return 3
    force, a = '--force' in a, [x for x in a if x != '--force']
    if a[0] == 'run':
        if len(a) < 2 or not os.path.isfile(a[1]): tell('돌릴 파이썬 파일이 없음'); return 2
        if any(in_the_way(x, force) for x in a[2:] if x.lower().endswith(('.hwpx', '.hwp'))): return 1
        return shown(gosu, a[1:], short=str)                  # 사용자가 쓴 파이썬 파일이다. 고칠 수 있게 오류를 줄이지 않는다
    if a[0] == 'new': return shown(gosu, [os.path.join(SCRIPTS, 'new_doc.py')] + a[1:] + ['--force'] * force)
    if a[0] == 'proof' or a[:2] == ['tool', 'check_all']: return proof(a[1 + (a[0] == 'tool'):])      # 기록 파일의 값도 가린다
    if a[:2] == ['tool', 'like']: a = a[1:]
    name = a[1] if a[0] == 'tool' and len(a) > 1 else GOSU_COMMANDS.get(a[0], '')
    path = os.path.join(GOSU, 'tools', name + '.py')
    if not name.isidentifier() or not os.path.isfile(path): tell('쓸 수 있는 도구: ' + ', '.join(sorted(f[:-3] for f in os.listdir(os.path.join(GOSU, 'tools')) if f.endswith('.py')))); return 2
    if a[0] == 'tool':
        dst = next((x for x in a[3:4] if name in ('autofit', 'build', 'fill_form', 'toc') and not x.startswith('-')), None)
        if dst and not dst.lower().endswith('.hwpx'): tell(f'결과 파일 이름은 .hwpx로 끝나야 함: {dst}'); return 1
        made = name == 'toc' and os.path.exists(str(dst) + '.heads.json')      # 차례 번호는 앞에서 만든 문서에 넣는다: 이 엔진이 만들었다는 기록이 옆에 있으면 다시 써도 된다
        if dst and in_the_way(dst, force or made, a[2]): return 1
        return shown(gosu, [path] + a[2:])
    if a[0] == 'like': return like(path, a[1:], force)
    if '-o' in a and any(in_the_way(x, force, *a[1:a.index('-o')]) for x in a[a.index('-o') + 1:][:1]): return 1
    return shown(gosu, [path] + a[1:], None if '-h' in a else '읽을 글이 없음. 파일이 비었거나, 폴더에 읽을 자료가 없음')


def like(path, a, force):
    """예시의 모양으로 새 문서를 만든다. 예시가 hwp면 바꿔서 쓰고, 다 만든 뒤에 결과를 제자리에 놓는다."""
    files, flags = [x for x in a if not x.startswith('--')], [x for x in a if x.startswith('--')]
    if '--show' in flags and len(files) != 1 or '--show' not in flags and len(files) != 3: print('쓰는 법: like 예시 --show  또는  like 예시 내용.txt 결과.hwpx', file=sys.stderr); return 2
    missing = [x for x in files[:2] if not os.path.isfile(x)]
    if missing: print(f'파일이 없음: {missing[0]}', file=sys.stderr); return 2
    if len(files) == 3:
        try:
            with open(files[1], encoding='utf-8-sig') as f: f.read()
        except UnicodeDecodeError: print(f'내용 파일은 UTF-8로 저장한 글(.txt)이어야 함: {files[1]}', file=sys.stderr); return 1
    dst = files[2] if len(files) == 3 else None
    if dst and not dst.lower().endswith('.hwpx'): print(f'결과 파일 이름은 .hwpx로 끝나야 함: {dst}', file=sys.stderr); return 1
    if dst and in_the_way(dst, force, *files[:2]): return 1
    with tempfile.TemporaryDirectory(prefix='hangul-like-') as t:
        seed, out = files[0], os.path.join(t, 'out.hwpx')
        if seed.lower().endswith('.hwp'):
            seed = os.path.join(t, 'seed.hwpx'); r = script(['to_hwpx.py', files[0], seed]).returncode
            if r: return r
        import my_info
        got = gosu([path, seed] + (files[1:2] + [out] if dst else []) + flags, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        r = got.returncode; print(my_info.hide(brief(got.stdout).replace(out, dst or '')), end='')
        if dst and not r:
            shutil.copyfile(out, dst + '.tmp'); os.replace(dst + '.tmp', dst); print('다음: pdf로 모든 쪽 확인')
        return r


def proof(a):
    """새로 쓴 문서의 점검. 도구가 남기는 작업 파일이 문서 옆에 쌓이지 않게 임시 폴더에서 하고, 자세한 기록만 옆에 둔다."""
    if not a or not os.path.isfile(a[0]): print('점검할 hwpx 파일을 준다', file=sys.stderr); return 2
    with tempfile.TemporaryDirectory(prefix='hangul-proof-') as t:
        import my_info
        copy = os.path.join(t, 'doc.hwpx'); shutil.copyfile(a[0], copy)
        if os.path.exists(a[0] + '.heads.json'): shutil.copyfile(a[0] + '.heads.json', copy + '.heads.json')      # 만들 때의 기록(표지·차례가 어느 쪽인지)
        r = gosu([os.path.join(GOSU, 'tools', 'check_all.py'), copy] + a[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        named = lambda s: s.replace(os.path.realpath(copy), a[0]).replace(copy, a[0]).replace('doc.hwpx', os.path.basename(a[0]))      # 임시 이름 대신 사용자의 파일 이름으로
        if os.path.exists(copy + '.check.txt'):
            with open(copy + '.check.txt', encoding='utf-8') as f, open(a[0] + '.check.txt', 'w', encoding='utf-8') as g: g.write(my_info.hide(named(f.read())))
        print(my_info.hide(named(brief(r.stdout)).rstrip('\n')))
        return r.returncode


def download(url, path):
    """curl로 받고, curl이 없거나 실패하면 파이썬으로 받는다(맥에 새로 설치한 파이썬은 인증서가 없어 urllib이 실패할 수 있다)."""
    if shutil.which('curl') and not subprocess.run(['curl', '-fsSL', '--retry', '2', '-o', path, url]).returncode: return True
    import urllib.request
    try: urllib.request.urlretrieve(url, path); return True
    except OSError as e: print(e, file=sys.stderr); return False


def install_rhwp():
    """이 컴퓨터에 맞는 rhwp를 받는다. 성공하면 None, 아니면 까닭을 돌려준다."""
    target = os.path.join(HERE, '.tools', 'rhwp-' + RHWP)

    def works():                                          # 파일이 있어도 이 컴퓨터에서 실행되지 않으면 쓸 수 없다
        for d, _, files in os.walk(target):
            if EXE in files:
                try: return subprocess.run([os.path.join(d, EXE), '--version'], capture_output=True, timeout=60).returncode == 0
                except (OSError, subprocess.TimeoutExpired): return False
        return False

    if works(): return None
    system = {'Darwin': 'macos', 'Linux': 'linux', 'Windows': 'windows'}.get(platform.system())
    cpu = {'arm64': 'aarch64', 'aarch64': 'aarch64', 'x86_64': 'x86_64', 'amd64': 'x86_64'}.get(platform.machine().lower())
    if system == 'windows' and cpu: cpu = 'x86_64'        # 이 판은 윈도 ARM용이 따로 없다. 윈도 ARM은 x86_64 프로그램을 돌린다
    name = next((n for n in RHWP_SHA256 if n.startswith(f'{system}-{cpu}.')), None)
    if not name: return f'이 컴퓨터({platform.system()} {platform.machine()})에 맞는 rhwp가 없음'
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(target)) as t:      # 같은 디스크에 풀어야 한 번에 옮길 수 있다
        pack = os.path.join(t, name)
        if not download(f'https://github.com/edwardkim/rhwp/releases/download/{RHWP}/rhwp-{RHWP}-{name}', pack): return 'rhwp를 내려받지 못함'
        with open(pack, 'rb') as f: got = hashlib.sha256(f.read()).hexdigest()
        if got != RHWP_SHA256[name]: raise SystemExit(f'멈춤: 받은 rhwp의 확인값이 정해 둔 값과 다름. 설치하지 않았다. 잠시 뒤 다시 해도 같으면 https://github.com/HAJINLEE02/Hangul-Hajin/issues 에 알린다\n받은 값 {got}')
        out = os.path.join(t, 'out')
        shutil.unpack_archive(pack, out)
        try:
            if os.path.exists(target): shutil.rmtree(target)
            os.replace(out, target)
        except OSError as e: return f'rhwp를 제자리에 놓지 못함({e.strerror}). 이 도구를 쓰는 다른 창을 닫고 setup을 다시 실행한다'
    return None if works() else '받은 rhwp가 이 컴퓨터에서 실행되지 않음'


def pythons():
    """전용 환경을 만들 파이썬. 지금 것이 3.10보다 낮으면(맥에 처음부터 있는 것은 3.9다) 이 컴퓨터에 깔린 더 새것을 먼저 쓴다."""
    out = []
    for n in (13, 12, 14, 11, 15, 10) if sys.version_info < (3, 10) else ():
        spots = [shutil.which(f'python3.{n}')] + [f'{d}/python3.{n}' for d in ('/opt/homebrew/bin', '/usr/local/bin', f'/Library/Frameworks/Python.framework/Versions/3.{n}/bin', os.path.expanduser('~/.local/bin'))]
        if os.name == 'nt': spots = [os.path.join(os.environ.get(v, ''), d, 'python.exe') for v, d in (('LOCALAPPDATA', f'Programs\\Python\\Python3{n}'), ('ProgramFiles', f'Python3{n}'), ('LOCALAPPDATA', f'Python\\pythoncore-3.{n}-64'))]
        out += [p for p in spots if p and os.path.exists(p)][:1]
    return out + [sys.executable]


def pip(packages):
    return not subprocess.run([PY, '-m', 'pip', 'install', '-q', '--no-cache-dir', '--disable-pip-version-check'] + packages).returncode


def setup():
    if sys.version_info < (3, 9): raise SystemExit('파이썬 3.10 이상이 필요함: https://www.python.org/downloads/')
    print('1/3 전용 파이썬 환경')
    if not any(not subprocess.run([p, '-m', 'venv', '--clear', VENV]).returncode for p in pythons()):
        raise SystemExit('전용 환경을 만들지 못함. 우분투·데비안이면 먼저: sudo apt install python3-venv')
    if not pip(PACKAGES): raise SystemExit('lxml·pillow를 설치하지 못함. 인터넷 연결을 확인하고 다시 실행한다')
    new = not subprocess.run([PY, '-c', 'import sys; sys.exit(sys.version_info < (3, 10))']).returncode
    full = new and pip(NEW_PACKAGES)
    if full: open(FULL, 'w').close()
    print('2/3 rhwp(hwp 변환과 미리보기)')
    why = install_rhwp()
    if not why:                                           # 견본을 한 번 그려 자주 쓰는 글꼴(함초롬바탕·돋움)을 이 폴더에 받아 둔다. 그 뒤로는 인터넷이 없어도 같은 모양으로 그린다
        with tempfile.TemporaryDirectory() as t: script(['hwpx_pdf.py', os.path.join(HERE, 'examples', 'form.hwpx'), os.path.join(t, 'a.pdf')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('3/3 시험')
    bad = selftest()
    if why: print(f'주의: {why}. hwpx 양식은 채울 수 있다. hwp 변환, 넘침 검사, 미리보기 PDF, 새 문서의 쪽 채움은 안 된다')
    if not full: print('주의: 새 문서 만들기는 아직 안 된다. ' + ('꾸러미를 받지 못했다. 인터넷 연결을 확인하고 setup을 다시 실행한다' if new else
                       '파이썬 3.10 이상이 필요하다. https://www.python.org/downloads/ 에서 설치하고 setup을 다시 실행한다. 양식 채우기는 된다'))
    if bad: raise SystemExit('설치했지만 시험이 틀렸음. 위의 오류를 본다')
    print('설치 끝' + (' (' + ', '.join([x for x, no in (('rhwp 없음', why), ('새 문서 만들기 안 됨', not full)) if no]) + ')' if why or not full else ''))


def selftest(everything=False):
    """양식 도구의 시험과, 새 문서 하나를 만들어 쪽을 채우고 점검하는 시험. everything이면 hangeul-gosu의 자체 시험(20초쯤)도 돌린다."""
    os.environ['HANGUL_HAJIN_HOME'] = os.path.join(HERE, '.tools', 'no-profile')      # 시험이 사용자의 내 정보를 읽지 않게
    say, jobs = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace'), [(t[0], lambda t=t: script(t, **say)) for t in TESTS]
    if os.path.exists(FULL): jobs += [('새 문서 만들기', lambda: new_doc_test(say)), ('예시 모양으로 만들기', lambda: gosu([os.path.join(SCRIPTS, 'test_like.py')], **say))]
    if everything and os.path.exists(FULL): jobs.append(('hangeul-gosu', lambda: gosu([os.path.join(GOSU, 'tools', 'selftest.py')], **say)))
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for (name, _), r in zip(jobs, pool.map(lambda j: j[1](), jobs)):
            bad += bool(r.returncode)
            print(f"{'틀림' if r.returncode else '맞음'} {name}" + (f'\n{r.stdout}' if r.returncode else ''))
    return bad


def new_doc_test(say):
    """견본 보고서를 만든다. 까다로운 조건도 함께 본다: 대괄호가 든 이름, BOM이 붙은 설계서, 설계서 옆의 그림, 제목과 같은 머리말."""
    with open(os.path.join(HERE, 'examples', 'report.json'), encoding='utf-8') as f: spec = json.load(f)
    spec['running_head'] = '참고문헌'; spec['blocks'].insert(-2, ['figure', '그림.png', 60, {'caption': '<그림 1> 시험'}])
    chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    with tempfile.TemporaryDirectory(prefix='hangul-new-') as t:
        src, out = os.path.join(t, '자료'), os.path.join(t, '[초안] 결과'); os.mkdir(src); os.mkdir(out)
        with open(os.path.join(src, '그림.png'), 'wb') as f: f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 60, 30, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + b'\xcc' * 60) * 30)) + chunk(b'IEND', b''))
        with open(os.path.join(src, '설계서.json'), 'w', encoding='utf-8-sig') as f: json.dump(spec, f, ensure_ascii=False)
        r = gosu([os.path.join(SCRIPTS, 'new_doc.py'), os.path.join(src, '설계서.json'), os.path.join(out, '[초안] 견본.hwpx')], **say)
        want = ['만듦 → '] + ['차례: 쪽 번호를 넣음', '고칠 것 0 '] * rhwp_there()
        made = os.path.join(out, '[초안] 견본.hwpx')
        if os.path.exists(made):                          # 글 속의 줄바꿈을 그대로 두면, 윈도에서 만든 문서는 한글에서 줄이 두 번 바뀐다
            with zipfile.ZipFile(made) as z: x = z.read('Contents/section0.xml')
            if b'\r' in x or re.search(rb'<hp:t>[^<]*\n', x) or b'<hp:lineBreak/>' not in x: r.returncode = 1; r.stdout += '\n표지의 줄바꿈이 줄바꿈 표시로 바뀌지 않음'
        if not all(w in r.stdout for w in want) or sorted(os.listdir(out)) != ['[초안] 견본.hwpx', '[초안] 견본.hwpx.check.txt']: r.returncode = 1; r.stdout += f'\n나와야 할 글: {want}, 남은 파일: {os.listdir(out)}'
        return r


def main(a):
    if not a or a[0] in ('-h', '--help', 'help'): print(__doc__); return 0
    if a[0] == 'setup': setup(); return 0
    if a[0] not in COMMANDS and a[0] not in GOSU_COMMANDS and a[0] not in ('selftest', 'tool', 'run'): print(f'모르는 명령: {a[0]}\n{__doc__}', file=sys.stderr); return 2
    if not os.path.exists(PY): print(f'먼저 설치한다: {"py" if os.name == "nt" else "python3"} "{os.path.join(HERE, "hangul.py")}" setup', file=sys.stderr); return 3
    if a[0] == 'selftest': return 1 if selftest('--all' in a) else 0
    sys.path.insert(0, SCRIPTS)
    if a[0] != 'profile' and any('{{' in x for x in a[1:]):           # 도구가 {{내:성명}}으로 가려 보인 경로나 글을 명령에 그대로 옮겨 써도 된다
        import my_info
        a = a[:1] + [my_info.expand(x) for x in a[1:]]
    if a[0] in READS:
        files = a[1:next((i for i, x in enumerate(a) if i and x.startswith('-')), len(a))]
        why = next(filter(None, (trouble(x, a[0] in ('unnest', 'sign', 'memos', 'proof')) for x in files[:READS[a[0]]])), None)
        if not why and a[0] in ('fill', 'unnest', 'sign', 'convert') and len(files) > 1 and not files[1].lower().endswith('.hwpx'): why = f'결과 파일 이름은 .hwpx로 끝나야 함: {files[1]}'
        if why: tell(why); return 1
    if a[0] not in COMMANDS: return new_docs(a)
    return script(COMMANDS[a[0]] + a[1:]).returncode if a[0] == 'profile' else shown(script, COMMANDS[a[0]] + a[1:])


if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr):                    # 윈도 기본 코드 페이지(cp949)에서도 멈추지 않게
        if hasattr(s, 'reconfigure'): s.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    try: sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt: print('\n멈춤', file=sys.stderr); sys.exit(130)
    except Exception as e:                                # 이 파일 안에서 난 생각하지 못한 오류(디스크가 찼거나 권한이 없음 등)
        if DEBUG: raise
        print(f'생각하지 못한 오류로 멈춤: {e.__class__.__name__}: {e}\n자세히 보려면 환경 변수 HANGUL_HAJIN_DEBUG=1을 주고 다시 실행한다', file=sys.stderr); sys.exit(1)
