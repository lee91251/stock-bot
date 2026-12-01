# -*- coding: utf-8 -*-
"""[해외 전용] 해외 주간 점검 텔레그램 발송 — 매주 월 08:00 KST (overseas_weekly.yml). 국내 매매 봇과 무관, 읽기 전용.
1통째: weekly_check.py 계산(할 일·시장 상태)
2통째: 기관 전망 = 비밀값 OVERSEAS_OUTLOOK(보고서 원문 정리) + OVERSEAS_CHANGES(이번 주 바뀐 의견, '없음'이면 칸 생략)
  ※ 저장소가 공개라 증권사 보고서 문구는 파일로 올리지 않고 비밀값에 둠(12/1 카운슬). Claude가 원문 그대로 갱신, 내 평가 넣지 않음(회장 지시).
  ※ 로컬 시험용: 같은 폴더의 outlook.txt / changes.txt 가 있으면 그것을 씀(.gitignore로 커밋 안 됨).
환경변수: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID / OVERSEAS_TEST=1 → 제목에 [서버 시험] / DRY_RUN=1 → 보내지 않고 출력만
1통째·2통째는 따로 처리: 한쪽이 실패해도 다른 쪽은 보내고, 실패는 알림 1통으로 알림(토큰은 메시지에서 지움)."""
import os, re, glob, json, runpy, urllib.request, urllib.parse, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
DRY = os.environ.get("DRY_RUN") == "1"
TOK = os.environ.get("TELEGRAM_TOKEN", "").strip()
CID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
hide = lambda s: str(s).replace(TOK, "***") if TOK else str(s)

def send_one(text):
    if DRY:
        print(text); print("=" * 40); return
    data = urllib.parse.urlencode({"chat_id": CID, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
    try:
        r = json.loads(urllib.request.urlopen(f"https://api.telegram.org/bot{TOK}/sendMessage", data=data, timeout=30).read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:200]
        raise RuntimeError(f"텔레그램 거부 {e.code}: {body}") from None
    except Exception as e:
        raise RuntimeError(f"텔레그램 연결 실패: {type(e).__name__}") from None
    if not r.get("ok"): raise RuntimeError(f"텔레그램 실패: {r.get('description')}")

def send(text, limit=3900):
    """텔레그램 한 통 4,096자 한도 → 넘으면 덩어리(빈 줄 2개) 단위로 나눠 보냄"""
    text = text.strip()
    if len(text) <= limit: return send_one(text)
    parts, cur = [], ""
    for blk in text.split("\n\n\n"):
        if cur and len(cur) + len(blk) + 3 > limit: parts.append(cur); cur = blk
        else: cur = (cur + "\n\n\n" + blk) if cur else blk
    parts.append(cur)
    for p in parts: send_one(p[:4000])

def read_src(env, fname):
    v = os.environ.get(env)
    if v is not None and v.strip(): return v
    fp = os.path.join(HERE, fname)
    return open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""

fails, sp, today = [], None, None
# ── 1통째 ──
try:
    g = runpy.run_path(os.path.join(HERE, "weekly_check.py"), run_name="weekly_check")
    today = g["today"]
    num = open(sorted(glob.glob(os.path.join(HERE, "out", "*_숫자.txt")))[-1], encoding="utf-8").read()
    msg1 = num.split("\n\n=== 채점표 줄 ===")[0].replace("{전망}\n\n", "").replace("{전망}", "")
    m = re.search(r"S&amp;P500  ([\d,]+)", msg1); sp = m.group(1) if m else None
    if os.environ.get("OVERSEAS_TEST") == "1":
        msg1 = msg1.replace("해외 주간 점검</b>", "해외 주간 점검</b> <i>[서버 시험]</i>", 1)
    send(msg1)
except Exception as e:
    fails.append(f"1통째(시장 상태): {hide(e)[:200]}")
# ── 2통째 ──
try:
    import datetime as dt
    if today is None: today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    outlook = read_src("OVERSEAS_OUTLOOK", "outlook.txt")
    if not outlook.strip(): raise RuntimeError("기관 전망 원문(OVERSEAS_OUTLOOK)이 비어 있음")
    ch = read_src("OVERSEAS_CHANGES", "changes.txt").strip()
    sec = "" if ch in ("", "없음") else f"<b>이번 주 바뀐 의견</b>\n{esc(ch)}\n\n"
    msg2 = (outlook.replace("{날짜}", f"{today.month}/{today.day}").replace("{바뀐의견칸}", sec)
            .replace("{현재지수}", f"(지금 {sp})" if sp else ""))
    send(msg2)
except Exception as e:
    fails.append(f"2통째(기관 전망): {hide(e)[:200]}")
# ── 실패 알림 ──
if fails:
    note = "⚠️ <b>해외 주간 점검 일부 실패</b>\n" + "\n".join("• " + esc(f) for f in fails) + "\nClaude 대화창에서 \"해외 점검 실패 고치자\""
    try: send_one(note)
    except Exception: pass
    print(hide("\n".join(fails)))
    raise SystemExit(1)
print("미리보기 완료(보내지 않음)" if DRY else "발송 완료")
