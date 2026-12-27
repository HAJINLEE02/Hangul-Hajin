# 원본과 다른 점

원본: https://github.com/yoorrard/hangeul-gosu (3.9.0, 커밋 658db25, 2026-12-11, MIT, 저작권자 유영재 yoorrard). 원본의 저작권 표시와 허가 글은 `LICENSE`에 그대로 있다.

- 고친 파일
  - `engine/hwpx.py`, `engine/deco.py`: 논문 표의 유의수준 별표(`0.21**`)를 굵게 표시로 읽지 않는다.
  - `tools/toc.py`, `tools/pagetext.py`: 차례의 쪽 번호를 찾을 때 줄 전체가 제목인 곳을 먼저 찾는다. 원본은 본문 속의 같은 낱말(「결과」)을 제목으로 볼 때가 있다. 제목과 같은 머리말은 세지 않는다.
  - `tools/build.py`, `tools/like.py`, `tools/fill_form.py`: 윈도 메모장이 붙이는 BOM이 있어도 읽는다. `build.py`는 `figure`와 `photo`의 상대 경로를 설계서가 있는 폴더에서 찾는다.
  - `tools/autofit.py`, `tools/check_all.py`, `tools/pagetext.py`, `tools/tails.py`, `tools/toc.py`: 폴더나 파일 이름에 대괄호(`[초안]`)가 있어도 쪽 그림을 찾는다.
  - `tools/check_all.py`: 만들 때의 기록이 없는 문서에서는 많이 빈 쪽을 「살펴볼 것」으로 알린다(표지와 차례일 수 있다). 점검표의 경로를 이 묶음의 자리로 적는다.
  - `tools/check_refs.py`: 「기관 이름. (2027)」처럼 이름 뒤에 마침표가 있는 참고문헌도 본문 인용과 맞춘다.
  - `engine/hwpx.py`: 글 속의 줄바꿈을 한글의 줄바꿈 표시(`lineBreak`)로 저장하고, 윈도에서도 파일의 줄 끝을 바꾸지 않는다. 원본으로 윈도에서 만든 문서는 한글에서 그 자리의 줄이 두 번 바뀐다.
  - `engine/hwpx.py`: `*기울임*`을 기울임 글자로 쓴다(APA 참고문헌의 책·학술지 이름).
  - `engine/gosu.py`, `engine/hwpx.py`: 그림 제목(`caption`)을 바로 앞의 그림·그래프와, 앞에 그림이 없으면 다음에 오는 그림·표와 같은 쪽에 묶는다.
  - `tools/like.py`: 본문·장·절의 모양을 찾을 때 표지, 차례, 참고문헌, 제목을 담은 한 칸 틀을 뺀다. 표는 자료가 든 표에서 모양을 가져온다. 표·그림 제목, 단위 줄, 자료 줄을 따로 다룬다. `[[○○]]`를 빨간 글씨로 남긴다. 예시의 표 제목이 새 문서에 남지 않는다. 표의 칸 수가 예시와 달라도 오른쪽 바깥 선과 맨 아래 선을 예시와 같게 한다. 남는 머리말의 글을 알린다. 「- 소속 -」처럼 양끝을 감싼 부제 줄을 「- 항목」으로 보지 않는다.
  - `tools/autofit.py`: 비교하려고 만드는 판(`_s`, `_t1`, `_t2`)을 결과 옆이 아니라 임시 폴더에 둔다.
  - `tools/check_numbers.py`: 「300명(1.6%) 줄었다」의 증감률을 전체 인원의 비율로 보지 않는다. 쉼표가 든 수(17,900명)와 5,000명이 넘는 전체도 읽는다.
  - `tools/pagetext.py`, `tools/check_all.py`: 미리보기에서 쪽 끝에 홀로 남은 제목을 알린다.
  - `tools/extract.py`: hwp를 읽은 뒤의 안내를 이 묶음의 명령(`hangul.py convert`)으로 바꿨다.
  - `tools/selftest.py`: 뺀 파일(`make_bundle.py`)의 시험을 뺐다.
- 뺀 것: 설치 파일(`install.*`), 플러그인 설정, 소개 글과 그 그림, 견본 그림(`samples/images`), 배포 묶음 도구, 크로미움으로 쪽을 그리는 준비 도구(`setup_renderer.*`, `rhwp_www`), 원본의 `SKILL.md`(이 묶음의 `guide/new.md`가 대신한다).
- 쪽 그림은 `GOSU_RENDER_CMD`로 이 묶음의 `scripts/draw.py`(rhwp 실행 파일)를 부른다.
