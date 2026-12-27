"""rhwp로 쪽 그림(SVG)을 만든다. hangeul-gosu의 tools/render.py가 GOSU_RENDER_CMD로 부른다: draw.py 파일.hwpx 폴더
약속: 폴더에 r00.svg, r01.svg …를 쓰고 「pages 쪽수」를 찍는다. 크로미움이 없어도 쪽을 재고 채울 수 있다."""
import glob, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

src, out = sys.argv[1:3]
with tempfile.TemporaryDirectory(prefix='hangul-draw-') as t:
    shutil.copyfile(src, os.path.join(t, 'in.hwpx'))
    r = kit.run([kit.rhwp() or sys.exit('rhwp가 없음. hangul.py setup을 다시 실행한다'), 'export-svg', 'in.hwpx', '-o', 'svg'], t)
    got = glob.glob(os.path.join(glob.escape(t), 'svg', '*.svg'))
    if r.returncode or not got: sys.exit('rhwp가 쪽을 그리지 못함: ' + (r.stderr or r.stdout).strip()[-300:])
    got.sort(key=lambda p: int((re.findall(r'\d+', os.path.basename(p)) or ['0'])[-1]))      # 10쪽이 2쪽 앞에 오지 않게 수로 센다
    for f in os.listdir(out):                                 # 앞에 그린 쪽이 섞이지 않게
        if re.fullmatch(r'r\d+\.svg', f): os.remove(os.path.join(out, f))
    wide = max(2, len(str(len(got) - 1)))                     # 100쪽이 넘어도 이름 차례가 쪽 차례와 같게
    for i, p in enumerate(got): shutil.copyfile(p, os.path.join(out, f'r{i:0{wide}d}.svg'))
print('pages', len(got))
