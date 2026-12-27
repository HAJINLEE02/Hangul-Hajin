"""윈도 시험: 한국어 명령 창(코드 페이지 949)에서 사람이 한글을 쳐 넣는 것처럼 profile ask를 돌린다."""
import json, os, subprocess, sys, tempfile, threading, time
from winpty import PtyProcess
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
home = os.path.join(tempfile.mkdtemp(), '내 정보')
env = dict(os.environ, HANGUL_HAJIN_HOME=home)
p = PtyProcess.spawn(['cmd', '/c', 'chcp 949 & py hangul.py profile ask'], cwd=root, env=env, dimensions=(40, 160))
said = []
def listen():
    while True:
        try: said.append(p.read(4096))
        except (EOFError, OSError): return
threading.Thread(target=listen, daemon=True).start()
def wait(text, sec=60):
    end = time.time() + sec
    while text not in ''.join(said):
        if time.time() > end: raise SystemExit(f'나오지 않음: {text}\n' + ''.join(said)[-3000:])
        time.sleep(0.1)
wait('성명: '); p.write('남궁하늘\r')
for _ in range(60):
    if not p.isalive() or '저장함' in ''.join(said): break
    p.write('\r'); time.sleep(0.3)
wait('저장함')
with open(os.path.join(home, 'profile.json'), encoding='utf-8') as f: got = json.load(f)
assert got == {'성명': '남궁하늘'}, ascii(got)
out = subprocess.run([sys.executable, 'hangul.py', 'profile'], cwd=root, env=env, capture_output=True, encoding='utf-8').stdout
assert '성명: 4자' in out and '남궁' not in out, ascii(out)
print('ok')
