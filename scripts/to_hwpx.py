"""hwp를 hwpx로 바꾼다. 원본과 같게 바꾸지 못하면 멈춘다. hangul.py convert 입력.hwp 결과.hwpx"""
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

if __name__ == '__main__':
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    src, dst = sys.argv[1:3]; kit.out_path(src, dst)
    with tempfile.TemporaryDirectory(prefix='hangul-') as work: shutil.copyfile(kit.to_hwpx(src, work), dst)
