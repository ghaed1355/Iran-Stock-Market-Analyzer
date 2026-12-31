import json, ssl, time, urllib.parse, urllib.request
import certifi

API = "https://cdn.tsetmc.com/api"
CTX = ssl.create_default_context(cafile=certifi.where())
CACHE = {}

def get(path, ttl=120):
    hit = CACHE.get(path)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
        data = json.load(r)
    CACHE[path] = time.time(), data
    return data

def search(q):
    return get("/Instrument/GetInstrumentSearch/" + urllib.parse.quote(q))["instrumentSearch"][:20]

def history(code):
    rows = get(f"/ClosingPrice/GetClosingPriceDailyList/{code}/0")["closingPriceDaily"]
    rows = sorted((r for r in rows if r["qTotTran5J"] > 0), key=lambda r: r["dEven"], reverse=True)
    out, k = [], 1.0
    for i, r in enumerate(rows[:300]):
        out.append((r["priceMax"] * k, r["priceMin"] * k, r["pClosing"] * k, r["qTotTran5J"]))
        if i + 1 < len(rows) and rows[i + 1]["pClosing"] and r["priceYesterday"]:
            k *= r["priceYesterday"] / rows[i + 1]["pClosing"]
    return out[::-1]

def ema(v, n):
    out = [v[0]]
    for x in v[1:]:
        out.append(out[-1] + (x - out[-1]) * 2 / (n + 1))
    return out

avg = lambda v: sum(v) / len(v) if v else 0
vote = lambda buy, sell: 1 if buy else -1 if sell else 0
mid = lambda h, l, n, e: (max(h[e-n:e]) + min(l[e-n:e])) / 2

def rsi(c, n=14):
    u = d = 0
    for i in range(1, len(c)):
        m = min(i, n); x = c[i] - c[i-1]
        u += (max(x, 0) - u) / m; d += (max(-x, 0) - d) / m
    return 100 * u / (u + d) if u + d else 50

def sar(h, l):
    up, s, ep, af = True, l[0], h[0], .02
    for i in range(1, len(h)):
        s += af * (ep - s)
        if (up and l[i] < s) or (not up and h[i] > s):
            up, s, ep, af = not up, ep, (l[i] if up else h[i]), .02
        elif (up and h[i] > ep) or (not up and l[i] < ep):
            ep, af = (h[i] if up else l[i]), min(af + .02, .2)
    return s, up

def analyze(data):
    h, l, c, v = map(list, zip(*data))
    n, p = len(c), c[-1]
    tp = [(a + b + d) / 3 for a, b, d in zip(h, l, c)]
    sma = lambda k: avg(c[-k:])
    r = rsi(c)
    rs = [rsi(c[:i]) for i in range(n - 13, n + 1)]
    srsi = (r - min(rs)) / (max(rs) - min(rs)) * 100 if max(rs) > min(rs) else 50
    macd = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    msig = ema(macd, 9)
    hh, ll = max(h[-14:]), min(l[-14:])
    k = 100 * (p - ll) / (hh - ll) if hh > ll else 50
    std = avg([(x - sma(20)) ** 2 for x in c[-20:]]) ** .5
    md = avg([abs(x - avg(tp[-20:])) for x in tp[-20:]])
    cci = (tp[-1] - avg(tp[-20:])) / (.015 * md) if md else 0
    pdm, mdm, tr = [], [], []
    for i in range(1, n):
        a, b = h[i] - h[i-1], l[i-1] - l[i]
        pdm.append(a if a > b and a > 0 else 0)
        mdm.append(b if b > a and b > 0 else 0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1])))
    atr = avg(tr[-14:])
    pdi, mdi = sum(pdm[-14:]), sum(mdm[-14:])
    adx_now = []
    for e in range(len(tr) - 13, len(tr) + 1):
        a, b = sum(pdm[e-14:e]), sum(mdm[e-14:e])
        adx_now.append(100 * abs(a - b) / (a + b) if a + b else 0)
    adx = avg(adx_now)
    up_i = max(range(25), key=lambda i: h[-25:][i]); dn_i = min(range(25), key=lambda i: l[-25:][i])
    pos = sum(tp[i] * v[i] for i in range(n-14, n) if tp[i] > tp[i-1])
    neg = sum(tp[i] * v[i] for i in range(n-14, n) if tp[i] < tp[i-1])
    mfi = 100 * pos / (pos + neg) if pos + neg else 50
    obv = [0]
    for i in range(1, n):
        obv.append(obv[-1] + v[i] * vote(c[i] > c[i-1], c[i] < c[i-1]))
    cmf = sum(((c[i]-l[i]) - (h[i]-c[i])) / (h[i]-l[i] or 1) * v[i] for i in range(n-20, n)) / (sum(v[-20:]) or 1)
    md5 = [(a + b) / 2 for a, b in zip(h, l)]
    ao = avg(md5[-5:]) - avg(md5[-34:])
    ten, kij = mid(h, l, 9, n), mid(h, l, 26, n)
    past = n - 26
    spanA = (mid(h, l, 9, past) + mid(h, l, 26, past)) / 2
    spanB = mid(h, l, 52, past)
    s, sup = sar(h, l)
    items = [
        ("SMA 20", vote(p > sma(20), p < sma(20))), ("SMA 50", vote(p > sma(50), p < sma(50))),
        ("EMA 9/21", vote(ema(c, 9)[-1] > ema(c, 21)[-1], ema(c, 9)[-1] < ema(c, 21)[-1])),
        ("MACD", vote(macd[-1] > msig[-1], macd[-1] < msig[-1])),
        ("RSI", vote(r < 30, r > 70)), ("Stochastic", vote(k < 20, k > 80)),
        ("Stoch RSI", vote(srsi < 20, srsi > 80)), ("Williams %R", vote(k < 15, k > 85)),
        ("CCI", vote(cci > 100, cci < -100)), ("ROC 12", vote(p > c[-13], p < c[-13])),
        ("Bollinger", vote(p < sma(20) - 2*std, p > sma(20) + 2*std)),
        ("ADX/DMI", vote(adx > 25 and pdi > mdi, adx > 25 and mdi > pdi)),
        ("Aroon", vote(up_i > dn_i, dn_i > up_i)), ("MFI", vote(mfi < 20, mfi > 80)),
        ("OBV", vote(obv[-1] > avg(obv[-20:]), obv[-1] < avg(obv[-20:]))),
        ("CMF", vote(cmf > .05, cmf < -.05)), ("Awesome Osc.", vote(ao > 0, ao < 0)),
        ("Parabolic SAR", vote(sup, not sup)),
        ("تنکان/کیجون", vote(ten > kij, ten < kij)),
        ("ابر کومو", vote(p > max(spanA, spanB), p < min(spanA, spanB))),
        ("چیکو اسپن", vote(p > c[-27], p < c[-27])),
    ]
    score = sum(x for _, x in items) / len(items)
    hi, lo = max(h[-120:]), min(l[-120:])
    weekly = c[::-1][::5][::-1]
    wk = ema(weekly, 5)[-1] > ema(weekly, 13)[-1]
    signal = "خرید" if score >= .25 and wk else "فروش" if score <= -.25 else "نگهداری"
    return dict(price=p, items=items, score=score, signal=signal, weekly=wk, rsi=r, adx=adx,
        stop=p - 2*atr, target=p + 3*atr, pattern=triangle(h, l), vol=v[-1] / (avg(v[-21:-1]) or 1),
        ichi=[("تنکان‌سن", ten), ("کیجون‌سن", kij), ("سنکو A", spanA), ("سنکو B", spanB), ("چیکو (قیمت امروز)", p)],
        fib=[(f"{x*100:.1f}٪", hi - (hi - lo)*x) for x in (0, .236, .382, .5, .618, .786, 1)])

def slope(pts):
    mx, my = avg([x for x, _ in pts]), avg([y for _, y in pts])
    return sum((x-mx)*(y-my) for x, y in pts) / sum((x-mx)**2 for x, _ in pts) / my

def triangle(h, l):
    h, l = h[-60:], l[-60:]
    top = [(i, h[i]) for i in range(3, len(h)-3) if h[i] == max(h[i-3:i+4])]
    bot = [(i, l[i]) for i in range(3, len(l)-3) if l[i] == min(l[i-3:i+4])]
    if len(top) < 3 or len(bot) < 3:
        return None
    a, b, flat = slope(top), slope(bot), .001
    if abs(a) < flat and b > flat: return "مثلث صعودی"
    if a < -flat and abs(b) < flat: return "مثلث نزولی"
    if a < -flat and b > flat: return "مثلث متقارن"

def flow(code):
    rows = get(f"/ClientType/GetClientTypeHistory/{code}")["clientType"]
    rows = sorted(rows, key=lambda r: r["recDate"], reverse=True)
    out = []
    for d in (1, 5, 20):
        x = rows[:d]
        s = lambda key: sum(r[key] for r in x)
        buy = s("buy_I_Value") / (s("buy_I_Count") or 1)
        sell = s("sell_I_Value") / (s("sell_I_Count") or 1)
        out.append((d, s("buy_I_Value") - s("sell_I_Value"), buy / (sell or 1)))
    return out

def fundamentals(code, price):
    e = get(f"/Instrument/GetInstrumentInfo/{code}", 3600)["instrumentInfo"].get("eps") or {}
    eps, spe = e.get("estimatedEPS") or e.get("epsValue"), e.get("sectorPE")
    pe = price / float(eps) if eps and float(eps) > 0 else None
    note = "داده کافی نیست"
    if eps and float(eps) < 0: note = "شرکت زیان‌ده است"
    elif pe and spe:
        note = "ارزان‌تر از صنعت" if pe < .85*float(spe) else "گران‌تر از صنعت" if pe > 1.15*float(spe) else "هم‌سطح صنعت"
    return eps, pe, spe, note

def market():
    q = "&".join(f"paperTypes%5B{i}%5D={i+1}" for i in range(9))
    return get("/ClosingPrice/GetMarketWatch?market=0&industrialGroup=&" + q +
               "&showTraded=false&withBestLimits=false")["marketwatch"]

def is_stock(x):
    return "صندوق" not in x["lvc"] and not any(ch.isdigit() for ch in x["lva"])

cap = lambda x: (x.get("pcl") or 0) * (x.get("ztd") or 0)

def is_fixed(x):
    name = x["lvc"].strip()
    return "صندوق" in name and (name.endswith("-د") or "ثابت" in name)

def fund_stats(data):
    c = [d[2] for d in data[-90:]]
    ret = (c[-1] / c[0] - 1) * 100
    risk = avg([abs(b/a - 1) for a, b in zip(c, c[1:])]) * 100
    return ret, risk, len(c)

def days(code):
    rows = get(f"/ClosingPrice/GetClosingPriceDailyList/{code}/60")["closingPriceDaily"]
    return sum(r["qTotTran5J"] > 0 for r in rows)

def codal(title):
    q = urllib.parse.urlencode(dict(Audited="true", NotAudited="true", Category=-1, LetterType=-1, PageNumber=1,
        Childs="false", Mains="true", Title=title, search="true"))
    req = urllib.request.Request("https://search.codal.ir/api/search/v2/q?" + q, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
        return json.load(r)["Letters"]
