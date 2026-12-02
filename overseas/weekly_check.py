# -*- coding: utf-8 -*-
"""[해외 전용] 해외 주간 점검 — 숫자 부분 계산 (읽기 전용, 외부 패키지 없이 파이썬 기본만 사용).
※ pandas는 윈도우 스마트 앱 컨트롤에 가끔 막혀서(9/28~) 일부러 안 씀.
자료: 야후 차트 API(지수 종가), FRED CSV(금리차·회사채 금리차). 키 필요 없음.
신호 정의는 백테스트로 확인한 것만:
  추가매수 = 종가가 20일선보다 10% 이상 아래 (해외리포트/백테스트/10_survivorship_free.py)
  시장 위치 = 200일선 / 10개월선 위·아래 (16_portfolio_weapons.py)
  경고등 4개 = 10년-3개월 역전, 10년-2년 역전, 회사채 금리차 6개월 +0.5%p 급등, 3%p 이상 (03_risk_signals.py)
  적립 타이밍 = 월 말일 ~ 다음 달 3번째 거래일 (08_us_known_indicators.py)
결과: out/YYYY-MM-DD_숫자.txt  (텔레그램 1통째 HTML + 근거). 발송은 send_weekly.py가 함.
원본: PC의 해외리포트/주간점검/weekly_check.py (12/1). 국내 매매 봇과 무관 — 읽기 전용."""
import os, json, csv, io, urllib.request, urllib.parse, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()   # 한국 날짜(서버는 UTC)
UA = {"User-Agent": "Mozilla/5.0"}
get = lambda url: urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
mean = lambda xs: sum(xs) / len(xs)

def yahoo(sym, rng="2y"):
    for k in range(4):
        try:
            raw = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval=1d"); break
        except Exception:
            if k == 3: raise
            import time; time.sleep(10 * (k + 1))
    j = json.loads(raw)
    r = j["chart"]["result"][0]; ts = r["timestamp"]; cl = r["indicators"]["quote"][0]["close"]
    off = r["meta"].get("gmtoffset", -18000)
    return [(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date(), c) for t, c in zip(ts, cl) if c is not None]

def fred(series, start):
    for k in range(3):
        try:
            raw = urllib.request.urlopen(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start}", timeout=90).read(); break
        except Exception:
            if k == 2: raise
            import time; time.sleep(15 * (k + 1))
    rows = list(csv.reader(io.StringIO(raw.decode())))[1:]
    return [(dt.date.fromisoformat(d), float(v)) for d, v in rows if v not in ("", ".")]

import urllib.parse
notes, sig_on, idx = [], [], {}
for sym, nm in [("^GSPC", "S&P500"), ("^NDX", "나스닥100")]:
    s = yahoo(sym); d, last = s[-1]; c = [v for _, v in s]
    m20, m200 = mean(c[-20:]), mean(c[-200:])
    # 끝난 달의 월말 종가 10개
    me = {}
    for dd, v in s:
        if (dd.year, dd.month) != (today.year, today.month): me[(dd.year, dd.month)] = v
    mes = [me[k] for k in sorted(me)][-10:]; m10 = mean(mes)
    wk = [v for dd, v in s if dd <= d - dt.timedelta(days=7)][-1]
    hi = max(v for dd, v in s if dd >= d - dt.timedelta(days=365))
    g20 = (last / m20 - 1) * 100
    # 최근 25일의 200일선 위/아래 → 지난 5거래일 안에 '뚫음/깨짐'(직전 20일 반대편) 있었나
    pos = [c[-k] > mean(c[-k - 199:len(c) - k + 1]) for k in range(25, 0, -1)]   # 오래된 것 → 오늘
    cross = None
    for j in range(20, 25):
        if pos[j] and not any(pos[j - 20:j]): cross = "up"
        if (not pos[j]) and all(pos[j - 20:j]): cross = "down"
    idx[nm] = dict(last=last, d=d, g20=g20, a200=(last / m200 - 1) * 100, cross=cross, a10=(mes[-1] / m10 - 1) * 100, wk=(last / wk - 1) * 100, hi=(last / hi - 1) * 100)
    if g20 <= -10: sig_on.append(nm)
    notes.append(f"{nm} {d} 종가 {last:,.2f} / 20일선 {m20:,.2f} ({g20:+.2f}%) / 200일선 {m200:,.2f} / 10개월선 {m10:,.2f}(직전 월말 {mes[-1]:,.2f}) / 200일선 대비 {idx[nm]['a200']:+.2f}% / 10개월선 대비 {idx[nm]['a10']:+.2f}% / 1주 {idx[nm]['wk']:+.2f}% / 1년 고점 대비 {idx[nm]['hi']:+.2f}%")

lights = []
try:
    st = (today - dt.timedelta(days=400)).isoformat()
    t3, t2, baa = fred("T10Y3M", st), fred("T10Y2Y", st), fred("BAA10Y", st)
    bm = {}
    for dd, v in baa: bm[(dd.year, dd.month)] = v          # 월말 값(그달 마지막)
    ks = sorted(bm); b6 = bm[ks[-1]] - bm[ks[-7]]
    lights = [("금리차(10년-3개월)", t3[-1][1] < 0, f"{t3[-1][1]:+.2f}%p ({t3[-1][0]:%m/%d})"),
              ("금리차(10년-2년)", t2[-1][1] < 0, f"{t2[-1][1]:+.2f}%p ({t2[-1][0]:%m/%d})"),
              ("신용 급등(6개월 +0.5%p)", b6 >= 0.5, f"6개월 {b6:+.2f}%p"),
              ("신용 높음(3%p 이상)", baa[-1][1] >= 3.0, f"{baa[-1][1]:.2f}%p ({baa[-1][0]:%m/%d})")]
    if (today - t3[-1][0]).days > 10 or (today - baa[-1][0]).days > 10:
        notes.append(f"경고등 자료 오래됨: 금리차 {t3[-1][0]} / 회사채 {baa[-1][0]} → 미확인 처리"); lights = []
    for nm, on, v in lights: notes.append(f"경고등 {nm}: {'켜짐' if on else '꺼짐'} {v}")
except Exception as e:
    notes.append(f"경고등 자료 실패(미확인): {e}")

# 적립 타이밍 — 미국 휴장일 반영(뉴욕증권거래소 공식 표 nyse.com/trade/hours-calendars, 12/2 확인. 2029년부터는 표 추가 필요)
NYSE_HOLIDAYS = {dt.date.fromisoformat(x) for x in [
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
    "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29", "2028-06-19", "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25"]}
mon = today - dt.timedelta(days=today.weekday()); fri = mon + dt.timedelta(days=4)
days = [mon + dt.timedelta(days=i) for i in range(-10, 25)]; bd = [x for x in days if x.weekday() < 5 and x not in NYSE_HOLIDAYS]
if today.year > 2028: notes.append("⚠️ 미국 휴장일 표가 2028년까지뿐 — 갱신 필요")
last_bd = [x for i, x in enumerate(bd[:-1]) if bd[i + 1].month != x.month]
me_this = [x for x in last_bd if mon <= x <= fri]
first3 = [x for x in bd if x.month == today.month][:3]
if me_this:
    nxt = [x for x in bd if x > me_this[0]][:3]
    tim = f"{nxt[-1].month}/{nxt[-1].day}({'월화수목금'[nxt[-1].weekday()]})까지 유리"
elif any(mon <= x <= fri for x in first3):
    tim = f"{first3[-1].month}/{first3[-1].day}({'월화수목금'[first3[-1].weekday()]})까지 유리 (월초)"
else:
    tim = "이번 주는 아무 때나 (월말·월초 아님)"
notes.append("적립 타이밍: " + tim + " (미국 휴장일 반영)")

# 채점표: 기관 S&P500 2027 목표 (해외리포트/전망_채점표.md)
tg = {"모건스탠리": 8700, "UBS": 8200, "JP모건 PB": 8600, "신한(평균)": 8300}
try:
    base = [v for dd, v in yahoo("^GSPC", "3mo") if dd <= dt.date(2026, 11, 17)][-1]
    tg["골드만(+18%)"] = round(base * 1.18)
    notes.append(f"골드만: 11/17 종가 {base:,.2f} × 1.18 = {base*1.18:,.0f} (원문은 배당 포함 총수익 +18%)")
except Exception as e:
    notes.append(f"골드만 기준가 실패: {e}")
avg = mean(list(tg.values())); sp = idx["S&P500"]["last"]
notes.append("목표: " + ", ".join(f"{k} {v:,}" for k, v in tg.items()) + f" / 평균 {avg:,.0f}")

s, n = idx["S&P500"], idx["나스닥100"]
WD = "월화수목금토일"
def trend(v):
    """200일선 상태 → (표시, 뜻). 뜻은 17_ma200_states.py 결과(S&P500 1950~2026)"""
    x, cr = v["a200"], v["cross"]
    if cr == "up": return "🟢⬆ 방금 위로 뚫음", "다시 평온해지는 신호 (1년 뒤 오른 비율 81%)"
    if cr == "down": return "🟠⬇ 방금 아래로 깨짐", "흔들림 시작 · 파는 신호는 아님"
    if x < -10: return "🟣 공포 구간", "큰 흐름보다 10% 넘게 아래 · 더 빠질 수도"
    if abs(x) <= 0.5: return "🟡 갈림길", "200일선에 딱 걸침"
    if x > 0: return "🟢 평온", "급락 위험 낮음"
    return "🔴 거친 구간", "급락 위험 평소의 2~3배"
ts_, tm_ = trend(s); tn_, _ = trend(n)
nlit = sum(on for _, on, _ in lights) if lights else None
lit = "".join("🔴" if on else "⚪" for _, on, _ in lights)
litw = "미확인" if nlit is None else ("조용함" if nlit == 0 else ("주의" if nlit <= 2 else "위험"))
# 맨 위 결론 — 강도 순서 (근거: 10번 20일선 −10% 11사건 1년 +23.6%·8/11 / 17b번 200일선 −10% 24사건 +11.7%·18/24 / 17번 상태별)
deep = [nm for nm, v in idx.items() if v["a200"] < -10]
rough = [nm for nm, v in idx.items() if v["cross"] == "down" or (v["a200"] < -0.5 and v["a200"] >= -10)]
if sig_on:
    head = ["🔔 <b>이번 주 할 일: 추가 매수 검토</b>", f"   {', '.join(sig_on)}: 한 달 새 10% 넘게 급락", "   (강한 신호 · 과거 1년 뒤 11번 중 8번 상승)"]
elif deep:
    head = ["🟣 <b>이번 주 할 일: 적립 + 추가 매수 고려</b>", f"   {', '.join(deep)}: 큰 흐름(200일선)보다 10% 넘게 아래", "   (약한 신호 · 1년 뒤 24번 중 18번 상승, 더 빠진 적도 있음)"]
elif rough:
    head = ["✅ <b>이번 주 할 일: 평소대로 적립</b>", f"   ⚠️ {', '.join(rough)} 흔들림 큼 — 팔 필요는 없음"]
else:
    head = ["✅ <b>이번 주 할 일: 평소대로 적립</b>"]
stale = [f"⚠️ <b>지수 자료가 {s['d'].month}/{s['d'].day} 것 — 오래됨, 아래 숫자 믿지 말 것</b>", ""] if (today - s["d"]).days > 5 else []
dip = "예 🔔" if sig_on else "아니요"
msg = [
    f"📈 <b>해외 주간 점검</b> · {today.month}/{today.day}({WD[today.weekday()]})",
    "",
    *stale,
    *head,
    "",
    "<b>📍 시장</b>",
    f"S&amp;P500  {s['last']:,.0f}  (1주 {s['wk']:+.1f}%)",
    f"나스닥100  {n['last']:,.0f}  (1주 {n['wk']:+.1f}%)",
    f"<i>{s['d'].month}/{s['d'].day} 종가 기준</i>",
    "",
    "<b>🌡 상태</b>",
    f"• 많이 빠졌나: {dip}",
    f"   한 달 평균보다 {s['g20']:+.1f}% (−10%면 알림)",
    f"• 큰 흐름: {ts_}",
    f"   {tm_}" + ("" if tn_ == ts_ else f" (나스닥은 {tn_})"),
    (f"• 경기 경고등: {lit} {litw}" if nlit is not None else "• 경기 경고등: 미확인"),
    f"• 적립 타이밍: {esc(tim)}",
    "",
    "{전망}",
    "",
    "<i>🟢평온 🟡갈림길 🔴거친 구간(급락 위험↑) 🟣공포 구간</i>",
]
score = f"기관 {len(tg)}곳 평균 {avg:,.0f} (지금보다 {(avg/sp-1)*100:+.1f}%)"
open(os.path.join(HERE, "out", f"{today}_숫자.txt"), "w", encoding="utf-8").write(
    "\n".join(msg) + "\n\n=== 채점표 줄 ===\n" + score + "\n\n=== 근거(텔레그램에 안 넣음) ===\n" + "\n".join(notes))
print("ok")
