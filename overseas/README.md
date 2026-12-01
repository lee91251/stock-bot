# 해외 주간 점검 (해외 전용 — 국내 매매 봇과 무관)

- 매주 월 08:00 KST, `.github/workflows/overseas_weekly.yml` → 텔레그램 2통. PC 꺼져 있어도 됨. 읽기 전용(커밋·주문 없음).
- 1통째 `weekly_check.py`: S&P500·나스닥100 신호(한 달 평균 대비 −10%, 200일선 상태), 경고등 4개(FRED), 적립 타이밍. 근거 백테스트 = PC `해외리포트/백테스트/`.
- 2통째 = 비밀값 `OVERSEAS_OUTLOOK`(보고서 원문 정리) + `OVERSEAS_CHANGES`(이번 주 바뀐 의견, '없음'이면 칸 생략). 저장소가 공개라 증권사 문구는 파일로 올리지 않음. **Claude가 원문 그대로 갱신**(`gh secret set`), 내 평가·설명·꼬리표 넣지 않음(12/1 회장 지시). 원본 파일은 PC `해외리포트/주간점검/전망_틀.txt`.
- 시험: Actions 탭 → "해외 주간 점검" → Run workflow (제목에 [서버 시험]). 로컬 미리보기: `DRY_RUN=1 python overseas/send_weekly.py`.
- 구성 상세: PC `해외리포트/주간점검/_구성.md`.
