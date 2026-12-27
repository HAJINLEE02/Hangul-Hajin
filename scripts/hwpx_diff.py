"""두 한글 문서(hwp·hwpx)의 글이 어디가 다른지 문단 단위로 보인다. 시킨 곳만 바뀌었는지 확인할 때 쓴다.
사용: hangul.py diff 전 후        「-」는 전에만 있는 문단, 「+」는 후에만 있는 문단이다.
글만 비교한다. 글자 모양, 표 크기, 그림, 한글 메모의 차이는 보지 않는다.
"""
import difflib, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from hwpx_fill import P, ptext


def paras(path):
    """본문, 머리말, 표 안의 글 있는 문단을 문서 순서대로."""
    with tempfile.TemporaryDirectory() as t:
        with kit.open_hwpx(kit.to_hwpx(path, t)) as z: doc = kit.read_doc(z)
    kit.hide_memos(doc)
    out = [ptext(p) for p in doc.iter(P)]
    return [x for x in out if x.strip()]


def diff(a, b):
    return [l for l in difflib.ndiff(a, b) if l[0] in '-+']


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        assert diff(['가', '나', '다'], ['가', '라', '다']) == ['- 나', '+ 라'] and diff(['가'], ['가']) == []
        print('ok'); sys.exit()
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    d = diff(paras(sys.argv[1]), paras(sys.argv[2]))
    print('\n'.join(d) if d else '글이 같음')
