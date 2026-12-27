"""차례의 쪽 번호: 본문 속의 같은 낱말을 제목으로 보지 않는다. 쪽을 나눈 장, 되풀이되는 절 제목, 두 줄로 나뉜 제목."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'vendor', 'hangeul-gosu', 'tools'))
try: import pagetext
except ImportError: print('건너뜀: 새 문서 꾸러미가 없음'); sys.exit(0)

heads = [[1, 'Ⅰ', '서론'], [2, '1', '소결'], [1, 'Ⅱ', '결과'], [2, '1', '소결'], [2, '2', '아주 긴 제목이 두 줄로'], [1, '', '참고문헌']]
lines = [['차례'], ['Ⅰ.서론', '이보고서는결과를정리한다', '1.소결', '참고문헌을본다'], ['Ⅱ', '결과', '글', '1.소결', '2.아주긴제목이', '두줄로'], ['참고문헌']]
got = pagetext.place([''.join(p) for p in lines], lines, heads, 1)
assert got == ([1, 1, 2, 2, 2, 3], []), got
assert pagetext.place(['글'], [['글']], [[1, 'Ⅰ', '없는 제목']], 0) == ([None], ['없는 제목'])
assert pagetext.place(['1.가나', '나'], [['1.가', '-1-'], ['나']], [[2, '1', '가']], 0) == ([1], [])      # 쪽 끝에 혼자 남은 제목은 다음 쪽
assert pagetext.place(['차례', '긴제목을본다.글', '아주긴제목'], [['차례'], ['긴제목을', '본다.글'], ['아주긴', '제목']], [[1, '', '본다'], [1, '', '긴 제목']], 1) == ([1, 2], [])      # 글에서 찾을 때도 앞 제목 뒤부터 찾는다
pagetext.svgtext.chars = lambda s: [(1, 10, 9, '머'), (1, 100, 9, '본'), (1, 1100, 9, '끝')]
assert pagetext.rows('') == ['머', '본', '끝'] and pagetext.rows('', (20, 270)) == ['본']      # 머리말과 꼬리말은 뺀다
print('test_toc: 통과')
