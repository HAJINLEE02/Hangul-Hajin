"""설계서(JSON)로 새 한글 문서를 만든다. 보통은 hangul.py가 부른다: hangul.py new 설계서.json 결과.hwpx [--draft]
차례: 만들기 → 쪽을 아래까지 채우고 꼬리 줄 정리 → 차례의 쪽 번호 → 점검. --draft는 만들기만 한다.
hangeul-gosu의 도구들은 결과 옆에 작업 파일을 여럿 남긴다. 그래서 임시 폴더에서 만들고 문서와 점검 기록만 옮긴다.
종료 값: 0 고칠 것 없음, 1 만들지 못했거나 점검에서 고칠 것이 나옴, 2 만들었지만 쪽 채움이나 차례 쪽 번호를 하지 못함."""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, my_info

TOOLS = os.path.join(kit.ROOT, 'vendor', 'hangeul-gosu', 'tools')


def tool(name, *args):
    path = name if os.path.isabs(name) else os.path.join(TOOLS, name + '.py')
    return subprocess.run([sys.executable, '-X', 'utf8', path, *args], capture_output=True, encoding='utf-8', errors='replace')


def main(a):
    draft, a = '--draft' in a, [x for x in a if x != '--draft']
    if len(a) != 2: raise SystemExit('쓰는 법: hangul.py new 설계서.json 결과.hwpx [--draft]')
    src, dst = a; kit.out_path(src, dst)
    if not os.path.isfile(src): raise SystemExit(f'설계서가 없음: {src}')
    try:
        with open(src, encoding='utf-8-sig') as f: spec = json.load(f)
    except ValueError as e: raise SystemExit(f'설계서가 바른 JSON이 아님(UTF-8로 저장한다): {src}\n  {e}')
    if not isinstance(spec, dict) or not isinstance(spec.get('blocks'), list): raise SystemExit(f'설계서는 {{"blocks": [블록…]}} 모양이어야 함(견본: examples/report.json): {src}')
    can_draw = bool(os.environ.get('GOSU_RENDER_CMD'))
    with tempfile.TemporaryDirectory(prefix='hangul-new-') as work:
        out, js = os.path.join(work, 'doc.hwpx'), os.path.join(work, 'result.json')
        r = tool('build', src, out, '--json-result', js, *([] if draft or not can_draw else ['--fit']))
        got = {}
        if os.path.exists(js):
            with open(js, encoding='utf-8') as f: got = json.load(f)
        if r.returncode or not got.get('ok'): raise SystemExit('만들지 못함. 설계서를 고친다: ' + ('\n'.join(got.get('messages', [])) or (r.stderr or r.stdout).strip()[-600:]))
        for m in dict.fromkeys(got['messages']): print('  ' + m)
        code = 2 if can_draw and not draft and not got.get('fitted') else 0
        toc = any((b[0] if isinstance(b, list) and b else b.get('type') if isinstance(b, dict) else None) == 'toc' for b in spec.get('blocks', []))
        if toc and can_draw and not draft:
            make = os.path.join(work, 'make.py')
            with open(make, 'w', encoding='utf-8') as f:
                f.write(f'import json, sys\nsys.path.insert(0, {TOOLS!r})\nfrom build import build\nwith open({os.path.abspath(src)!r}, encoding="utf-8-sig") as f: build(json.load(f), sys.argv[1], base={os.path.dirname(os.path.abspath(src))!r})\n')
            t = tool('toc', make, out)
            done = not t.returncode and os.path.exists(out + '.toc.json'); odd = [l for l in t.stdout.splitlines() if l.startswith(('본문에서 못 찾은', '주의:'))]
            print('  차례: ' + ('쪽 번호를 넣음(미리보기 기준). 한글에서 맞는지 본다' if done else '쪽 번호를 넣지 못함. 한글에서 넣는다. ' + (t.stderr or t.stdout).strip()[-200:]) + ''.join('\n  ' + l for l in odd * done))
            if not done or odd: code = 2
        if not draft:
            kind = spec.get('kind') or ('letter' if spec.get('preset') == 'casual' else 'plan')
            c = tool('check_all', out, *([] if got.get('fitted') else ['--no-render']), '--kind', kind); code = c.returncode or code
            log = out + '.check.txt'
            named = lambda s: s.replace(os.path.realpath(out), dst).replace(out, dst).replace('doc.hwpx', os.path.basename(dst))      # 임시 이름 대신 사용자의 파일 이름으로
            if os.path.exists(log):
                with open(log, encoding='utf-8') as f, open(dst + '.check.txt', 'w', encoding='utf-8') as g: g.write(my_info.hide(named(f.read())))
            print(named(c.stdout.strip()) or c.stderr.strip()[-300:])
        kit.put(out, dst)
        n = kit.pages(out, work)
    print(f"만듦 → {dst} ({f'{n}쪽' if n else '쪽 수는 한글에서 확인'})\n다음: pdf로 모든 쪽 확인")
    return code


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
