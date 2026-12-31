import json, ssl, urllib.parse, urllib.request
import certifi
import flet as ft

API = "https://cdn.tsetmc.com/api"
CTX = ssl.create_default_context(cafile=certifi.where())

def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        return json.load(r)

def history(code):
    rows = get(f"/ClosingPrice/GetClosingPriceDailyList/{code}/0")["closingPriceDaily"]
    rows = sorted((r for r in rows if r["qTotTran5J"] > 0), key=lambda r: r["dEven"], reverse=True)
    out, k = [], 1.0
    for i, r in enumerate(rows[:250]):
        out.append((r["priceMax"] * k, r["priceMin"] * k, r["pClosing"] * k))
        # تعدیل قیمت‌های قبل از مجمع یا افزایش سرمایه
        if i + 1 < len(rows) and rows[i + 1]["pClosing"]:
            k *= r["priceYesterday"] / rows[i + 1]["pClosing"] or 1
    return out[::-1]

def ema(v, n):
    out = [v[0]]
    for x in v[1:]:
        out.append(out[-1] + (x - out[-1]) * 2 / (n + 1))
    return out

def analyze(data):
    high, low, close = (list(x) for x in zip(*data))
    price = close[-1]
    sma20, sma50 = sum(close[-20:]) / 20, sum(close[-50:]) / 50
    diff = [b - a for a, b in zip(close, close[1:])]
    up = down = 0
    for i, d in enumerate(diff):
        n = min(i + 1, 14)
        up += (max(d, 0) - up) / n
        down += (max(-d, 0) - down) / n
    rsi = 100 * up / (up + down) if up + down else 50
    macd = [a - b for a, b in zip(ema(close, 12), ema(close, 26))]
    sig = ema(macd, 9)
    std = (sum((c - sma20) ** 2 for c in close[-20:]) / 20) ** 0.5
    hh, ll = max(high[-14:]), min(low[-14:])
    stoch = 100 * (price - ll) / (hh - ll) if hh > ll else 50
    atr = sum(max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
              for i in range(-14, 0)) / 14
    vote = lambda buy, sell: 1 if buy else -1 if sell else 0
    items = [
        ("میانگین ۲۰ روزه", vote(price > sma20, price < sma20)),
        ("میانگین ۲۰ و ۵۰", vote(sma20 > sma50, sma20 < sma50)),
        ("MACD", vote(macd[-1] > sig[-1], macd[-1] < sig[-1])),
        ("RSI", vote(rsi < 30, rsi > 70)),
        ("استوکاستیک", vote(stoch < 20, stoch > 80)),
        ("بولینگر", vote(price < sma20 - 2 * std, price > sma20 + 2 * std)),
    ]
    return price, rsi, atr, items

def main(page: ft.Page):
    page.title = "تحلیل بورس"
    page.rtl = True
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16
    out = ft.Column(spacing=8)

    def show(*controls):
        out.controls = list(controls)
        page.update()

    def run(job):
        show(ft.ProgressRing())
        def work():
            try:
                job()
            except Exception as e:
                show(ft.Text(f"دریافت داده انجام نشد. اینترنت را بررسی و VPN را خاموش کنید.\n{e}"))
        page.run_thread(work)

    def open_symbol(code, name):
        def job():
            data = history(code)
            if len(data) < 50:
                return show(ft.Text("سابقه معاملات این نماد برای تحلیل کافی نیست."))
            price, rsi, atr, items = analyze(data)
            score = sum(v for _, v in items)
            label, color = (("خرید", "green") if score >= 2 else
                            ("فروش", "red") if score <= -2 else ("صبر", "orange"))
            rows = [ft.Text(name, size=22, weight="bold"),
                    ft.Text(label, size=40, weight="bold", color=color),
                    ft.Text(f"قیمت پایانی: {price:,.0f} ریال"),
                    ft.Text(f"RSI: {rsi:.0f}")]
            if score >= 2:
                rows += [ft.Text(f"حد ضرر: {price - 2 * atr:,.0f}"),
                         ft.Text(f"حد سود: {price + 3 * atr:,.0f}")]
            rows.append(ft.Divider())
            words = {1: ("خرید", "green"), -1: ("فروش", "red"), 0: ("خنثی", None)}
            rows += [ft.Row([ft.Text(n), ft.Text(words[v][0], color=words[v][1])],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN) for n, v in items]
            rows.append(ft.Text("این تحلیل توصیه سرمایه‌گذاری نیست.", size=12))
            show(*rows)
        run(job)

    def search(e):
        q = (box.value or "").strip()
        if not q:
            return
        def job():
            found = get("/Instrument/GetInstrumentSearch/" + urllib.parse.quote(q))["instrumentSearch"]
            if not found:
                return show(ft.Text("نمادی پیدا نشد."))
            show(*[ft.ListTile(title=ft.Text(s["lVal18AFC"]), subtitle=ft.Text(s["lVal30"]),
                   on_click=lambda e, s=s: open_symbol(s["insCode"], s["lVal18AFC"]))
                   for s in found[:20]])
        run(job)

    box = ft.TextField(label="نام نماد، مثلا فولاد", on_submit=search)
    page.add(ft.SafeArea(ft.Column([box, ft.FilledButton("جستجو", on_click=search), out])))

ft.app(main)
