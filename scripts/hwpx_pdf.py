"""hwp·hwpx로 미리보기 PDF를 만든다(rhwp).
사용: hangul.py pdf 파일 [결과.pdf]     결과 이름을 주지 않으면 「파일.미리보기.pdf」

줄 나눔과 쪽 나눔이 한글과 조금 다를 수 있다. 제출할 PDF는 한글에서 「PDF로 저장하기」로 만든다.
종료 값: 0 만듦, 1 실패, 2 만들었지만 칸 밖으로 넘친 내용이 있음.
"""
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit


def main(src, dst=None):
    if not os.path.isfile(src): raise SystemExit(f'파일이 없음: {src}')
    tool, (stem, ext) = kit.rhwp(), os.path.splitext(src)
    if not tool: raise SystemExit('rhwp가 없어 미리보기를 못 만듦. 한글에서 파일을 열어 확인한다')
    if dst: kit.out_path(src, dst, '.pdf')
    else: dst = stem + '.미리보기.pdf'                     # 이 이름은 이 도구가 만든 것이라 다시 만들 때 바꿔 쓴다
    with tempfile.TemporaryDirectory() as t:              # 한글이 든 경로를 피하려고 사본으로 바꾼다
        name = 'in' + ext.lower(); shutil.copyfile(src, os.path.join(t, name))
        pdf, said = kit.draw(tool, t, name)
        if not pdf: raise SystemExit(f'미리보기를 못 만듦\n{said.strip()[-300:]}')
        kit.put(pdf, dst)
    over = said.count('LAYOUT_OVERFLOW')
    print(f'미리보기 PDF → {dst}')
    if over: print(f'주의: 칸 밖으로 넘친 내용이 {over}곳 있음. 어느 쪽인지, 원본 양식도 그런지는 hangul.py check 파일 --base 원본양식으로 본다. unnest를 아직 안 돌렸으면 돌리고, 돌렸으면 그 쪽의 내용이나 서명 크기를 줄인다', file=sys.stderr)
    return 2 if over else 0


if __name__ == '__main__':
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    sys.exit(main(*[x for x in sys.argv[1:] if x != '-o'][:2]))
