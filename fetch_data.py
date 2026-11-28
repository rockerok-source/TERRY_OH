"""시세(yfinance, API 키 불필요) + FRED 공개 CSV -> data/data.json
점수 범위: -100(강한 매도) ~ +100(강한 매수)"""
import json, sys, time, datetime as dt
import numpy as np, pandas as pd, yfinance as yf

W_TECH, W_MACRO = 0.75, 0.25
clip = lambda x, a=-1.0, b=1.0: float(max(a, min(b, x)))

def num(x, d=2):
    try:
        x = float(x)
        return None if np.isnan(x) or np.isinf(x) else round(x, d)
    except Exception:
        return None

def hist(t, period="1y"):
    for i in range(3):
        try:
            df = yf.Ticker(t).history(period=period, interval="1d", auto_adjust=True)
            df = df.dropna(subset=["Close"])
            if len(df) >= 30:
                return df
        except Exception as e:
            print(f"retry {t}: {e}", file=sys.stderr)
        time.sleep(2 * (i + 1))
    return None

def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1/n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))

def analyze(df):
    c, h, l = df["Close"], df["High"], df["Low"]
    last = float(c.iloc[-1])
    r = float(rsi(c).iloc[-1])
    ll, hh = l.rolling(14).min(), h.rolling(14).max()
    k = float((100 * (c - ll) / (hh - ll).replace(0, np.nan)).rolling(3).mean().iloc[-1])
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    mh = float((macd - macd.ewm(span=9, adjust=False).mean()).iloc[-1])
    m20, s20 = c.rolling(20).mean(), c.rolling(20).std()
    pb = float(((c - (m20 - 2*s20)) / (4*s20).replace(0, np.nan)).iloc[-1])
    s50 = float(c.rolling(50).mean().iloc[-1])
    s200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else np.nan
    trend = (last > s50) + ((s50 > s200) if not np.isnan(s200) else 0.5) - 1
    comp = {
        "trend": clip(trend),
        "macd": clip(mh / (last * 0.005)),
        "rsi": clip((50 - r) / 25),
        "stoch": clip((50 - k) / 40),
        "bb": clip((0.5 - pb) / 0.5),
    }
    w = {"trend": .30, "macd": .20, "rsi": .20, "stoch": .15, "bb": .15}
    tech = 100 * sum(comp[x] * w[x] for x in w)
    prev = float(c.iloc[-2])
    return {
        "price": num(last), "chg": num((last / prev - 1) * 100),
        "tech": num(tech, 1),
        "comp": {x: num(v * 100, 0) for x, v in comp.items()},
        "ind": {"rsi": num(r, 1), "stoch": num(k, 1), "macdh": num(mh, 3), "pb": num(pb, 2),
                "sma50": num(s50), "sma200": num(s200),
                "hi52": num(h.max()), "lo52": num(l.min())},
        "spark": [num(x) for x in c.tail(60)],
        "asof": str(df.index[-1].date()),
    }

def macro():
    items = []
    def add(id_, label, value, unit, chg, score, note):
        items.append({"id": id_, "label": label, "value": num(value), "unit": unit,
                      "chg": num(chg), "score": num(score * 100, 0), "note": note})
    d = hist("^VIX", "6mo")
    if d is not None:
        v = float(d.Close.iloc[-1]); add("vix", "VIX 공포지수", v, "", (v / d.Close.iloc[-2] - 1) * 100, clip((20 - v) / 10), "20 미만 안정, 30 초과 공포")
    d = hist("^TNX", "6mo")
    if d is not None and len(d) > 21:
        v = float(d.Close.iloc[-1]); ch = v - float(d.Close.iloc[-21])
        add("tnx", "미 10년물 금리", v, "%", ch, clip(-ch / 0.4), "20일 변화(%p). 급등 시 부담")
    d = hist("DX-Y.NYB", "1y")
    if d is not None and len(d) >= 50:
        v = float(d.Close.iloc[-1]); s = float(d.Close.rolling(50).mean().iloc[-1])
        add("dxy", "달러 인덱스", v, "", (v / d.Close.iloc[-2] - 1) * 100, clip(-(v / s - 1) / 0.03), "50일선 대비. 강달러 부담")
    d = hist("^GSPC", "2y")
    if d is not None and len(d) >= 200:
        v = float(d.Close.iloc[-1]); s = float(d.Close.rolling(200).mean().iloc[-1])
        add("spx", "S&P 500 추세", v, "", (v / d.Close.iloc[-2] - 1) * 100, clip((v / s - 1) / 0.05), "200일선 대비 위치")
    d = hist("HYG", "6mo")
    if d is not None and len(d) >= 50:
        v = float(d.Close.iloc[-1]); s = float(d.Close.rolling(50).mean().iloc[-1])
        add("hyg", "하이일드 채권(HYG)", v, "", (v / d.Close.iloc[-2] - 1) * 100, clip((v / s - 1) / 0.02), "신용 위험 선호도")
    try:  # FRED 공개 CSV (키 불필요)
        f = pd.read_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10Y2Y")
        s = pd.to_numeric(f.iloc[:, 1], errors="coerce").dropna()
        v = float(s.iloc[-1]); add("curve", "장단기 금리차(10Y-2Y)", v, "%p", v - float(s.iloc[-21]), clip(v / 1.0), "음수(역전)는 침체 신호")
    except Exception as e:
        print("FRED fail:", e, file=sys.stderr)
    items = [x for x in items if x["value"] is not None and x["score"] is not None]
    sc = [x["score"] for x in items]
    return {"score": num(np.mean(sc), 1) if sc else None, "items": items}

def main():
    wl = json.load(open("watchlist.json", encoding="utf-8"))["tickers"]
    m = macro()
    ms = m["score"] or 0
    stocks, errors = [], []
    for it in wl:
        df = hist(it["t"])
        if df is None:
            errors.append(it["t"]); continue
        a = analyze(df)
        a.update(t=it["t"], n=it.get("n", ""))
        a["score"] = num(W_TECH * (a["tech"] or 0) + W_MACRO * ms, 1)
        stocks.append(a)
    if not stocks:
        print("모든 종목 실패 - 기존 data.json 유지", file=sys.stderr); sys.exit(1)
    out = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "weights": {"tech": W_TECH, "macro": W_MACRO}, "macro": m,
           "stocks": stocks, "errors": errors}
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    print(f"OK {len(stocks)} stocks, errors={errors}")

if __name__ == "__main__":
    main()
