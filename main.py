from concurrent.futures import ThreadPoolExecutor
import flet as ft
import engine as E

COLORS = {"خرید": "green", "فروش": "red", "نگهداری": "amber"}

def T(s, **k): return ft.Text(str(s), **k)
def card(*c, **k): return ft.Card(ft.Container(ft.Column(list(c), spacing=4), padding=12, **k))
def pair(a, b, color=None):
    return ft.Row([T(a), T(b, color=color, weight="bold")], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
def money(x): return f"{x/1e10:,.1f} میلیارد تومان"

def main(page: ft.Page):
    page.title = "Iran Stock Market Analyzer"
    page.rtl, page.padding, page.theme_mode = True, 8, ft.ThemeMode.DARK
    page.theme = ft.Theme(color_scheme_seed="teal")
    cols = [ft.ListView(expand=True, spacing=6, padding=6) for _ in range(6)]
    an, scan_c, val_c, fund_c, new_c, port_c = cols
    current = {}

    def show(col, *c):
        col.controls = list(c); page.update()

    def run(col, job):
        show(col, ft.ProgressBar(), T("در حال دریافت داده... VPN خاموش باشد."))
        def work():
            try: job()
            except Exception as ex:
                show(col, *head[col], T(f"خطا در دریافت داده: {ex}", color="red"))
        page.run_thread(work)

    def button(text, col, job):
        return ft.FilledButton(text, on_click=lambda e: run(col, job))

    def load(): return page.client_storage.get("isma.portfolios") or [[], [], [], []]
    def save(p): page.client_storage.set("isma.portfolios", p)

    def item(x, sub, extra=""):
        return ft.Card(ft.ListTile(title=T(x["lva"], weight="bold"), subtitle=T(sub), trailing=T(extra),
                       on_click=lambda e: open_symbol(x["insCode"], x["lva"])))

    def open_symbol(code, name):
        tabs.selected_index = 0
        def job():
            data = E.history(code)
            if len(data) < 80:
                return show(an, *head[an], T(f"{name}: نماد جدید است ({len(data)} روز معاملاتی) و سابقه برای تحلیل کافی نیست."))
            a = E.analyze(data)
            current.update(code=code, name=name, price=a["price"])
            out = [*head[an], card(T(name, size=22, weight="bold"),
                   T(a["signal"], size=34, weight="bold", color=COLORS[a["signal"]]),
                   pair("قیمت پایانی (ریال)", f"{a['price']:,.0f}"),
                   pair("امتیاز تکنیکال", f"{a['score']*100:+.0f} از ۱۰۰"),
                   pair("روند هفتگی", "صعودی" if a["weekly"] else "نزولی"),
                   pair("قدرت روند ADX", f"{a['adx']:.0f}"),
                   pair("حجم به میانگین ماه", f"{a['vol']:.1f} برابر"),
                   pair("الگو", a["pattern"] or "مثلثی دیده نشد"),
                   pair("حد ضرر", f"{a['stop']:,.0f}", "red"), pair("هدف", f"{a['target']:,.0f}", "green"))]
            power = None
            try:
                f = E.flow(code); power = f[1][2]
                out.append(card(T("پول حقیقی (+ ورود / − خروج)", weight="bold"),
                    *[pair(f"{d} روز | قدرت خریدار {pw:.2f}", money(net), "green" if net > 0 else "red") for d, net, pw in f],
                    T("خالص حقوقی همین مقدار با علامت مخالف است.", size=11)))
            except Exception: out.append(T("داده حقیقی/حقوقی دریافت نشد."))
            note = None
            try:
                eps, pe, spe, note = E.fundamentals(code, a["price"])
                out.append(card(T("بنیادی", weight="bold"), pair("EPS", eps or "—"),
                    pair("P/E", f"{pe:.1f}" if pe else "—"), pair("P/E صنعت", spe or "—"), pair("ارزیابی", note)))
            except Exception: out.append(T("داده بنیادی دریافت نشد."))
            text = f"از {len(a['items'])} شاخص، {sum(x > 0 for _, x in a['items'])} مورد مثبت و {sum(x < 0 for _, x in a['items'])} مورد منفی است. "
            if power: text += "خریداران حقیقی در ۵ روز اخیر قوی‌تر بوده‌اند. " if power > 1 else "فروشندگان حقیقی در ۵ روز اخیر قوی‌تر بوده‌اند. "
            if note: text += f"از نظر بنیادی: {note}. "
            text += f"در صورت ورود، شکست {a['stop']:,.0f} نشانه خروج است."
            out.insert(len(head[an]) + 1, card(T("جمع‌بندی مشاور", weight="bold"), T(text)))
            words = {1: ("خرید", "green"), -1: ("فروش", "red"), 0: ("خنثی", None)}
            for title, rows in (("اندیکاتورها", [pair(n, *words[x]) for n, x in a["items"]]),
                                ("خطوط ایچیموکو", [pair(n, f"{y:,.0f}") for n, y in a["ichi"]]),
                                ("سطوح فیبوناچی (۱۲۰ روز)", [pair(n, f"{y:,.0f}") for n, y in a["fib"]])):
                out.append(ft.ExpansionTile(title=T(title), controls=[card(*rows)]))
            qty = ft.TextField(label="تعداد", keyboard_type="number", expand=True)
            buy = ft.TextField(label="قیمت خرید", keyboard_type="number", expand=True)
            which = ft.Dropdown(value="0", options=[ft.dropdown.Option(str(i), f"سبد {i+1}") for i in range(4)])
            def add(e):
                try: n, b = float(qty.value), float(buy.value)
                except (TypeError, ValueError): return page.open(ft.SnackBar(T("تعداد و قیمت را عددی وارد کنید")))
                p = load(); p[int(which.value)].append([code, name, n, b]); save(p)
                page.open(ft.SnackBar(T("به سبد اضافه شد")))
            out += [which, ft.Row([qty, buy]), ft.FilledButton("افزودن به سبد", on_click=add),
                    T("تحلیل خودکار است و تضمین سود یا توصیه قطعی سرمایه‌گذاری نیست.", size=11)]
            show(an, *out)
        run(an, job)

    def search(e):
        q = (box.value or "").strip()
        if q:
            run(an, lambda: show(an, *head[an], *([ft.ListTile(title=T(s["lVal18AFC"]), subtitle=T(s["lVal30"]),
                on_click=lambda e, s=s: open_symbol(s["insCode"], s["lVal18AFC"])) for s in E.search(q)] or [T("نمادی پیدا نشد.")])))

    def analyze_many(rows):
        def one(x):
            try:
                d = E.history(x["insCode"])
                return x, len(d), E.analyze(d) if len(d) >= 80 else None
            except Exception: return x, 0, None
        with ThreadPoolExecutor(6) as pool: return list(pool.map(one, rows))

    def top_traded(n):
        return sorted(filter(E.is_stock, E.market()), key=lambda x: x.get("qtc") or 0, reverse=True)[:n]

    def scan(kind):
        def job():
            res = [r for r in analyze_many(top_traded(80)) if r[2]]
            if kind == "tri": res = [r for r in res if r[2]["pattern"]]
            else: res = sorted((r for r in res if r[2]["signal"] == kind), key=lambda r: r[2]["score"], reverse=kind == "خرید")
            show(scan_c, *head[scan_c], T("از ۸۰ نماد پرمعامله"),
                 *([item(x, a["pattern"] or "", f"{a['signal']} {a['score']*100:+.0f}") for x, _, a in res] or [T("موردی پیدا نشد.")]))
        return job

    def valuable():
        rows = sorted(filter(E.is_stock, E.market()), key=E.cap, reverse=True)[:30]
        show(val_c, *head[val_c], *[item(x, x["lvc"], money(E.cap(x))) for x in rows])

    def funds():
        rows = sorted(filter(E.is_fixed, E.market()), key=lambda x: x.get("qtc") or 0, reverse=True)[:25]
        res = []
        for x in rows:
            try:
                ret, risk, days = E.fund_stats(E.history(x["insCode"]))
                if days >= 60: res.append((ret / (1 + risk), ret, risk, days, x))
            except Exception: pass
        res.sort(key=lambda r: r[0], reverse=True)
        show(fund_c, *head[fund_c], T("رتبه بر اساس بازده و نوسان. صندوق‌های تقسیم سود را جدا بررسی کنید.", size=12),
             *([item(x, f"نوسان روزانه {risk:.2f}٪", f"{ret:+.1f}٪ در {days} روز") for _, ret, risk, days, x in res] or [T("موردی پیدا نشد.")]))

    def newest():
        res = [r for r in analyze_many(top_traded(150)) if 0 < r[1] < 60]
        show(new_c, *head[new_c], *([item(x, x["lvc"], f"{d} روز معامله") for x, d, _ in res] or [T("در نمادهای پرمعامله مورد تازه‌ای نیست.")]))

    def portfolio():
        ps = load(); out = [*head[port_c]]
        for i, p in enumerate(ps):
            total = cost = 0; rows = []
            for j, (code, name, qty, buy) in enumerate(p):
                try:
                    d = E.history(code); price = d[-1][2]
                    sig = E.analyze(d)["signal"] if len(d) >= 80 else "نگهداری"
                except Exception: price, sig = buy, "نگهداری"
                total += price*qty; cost += buy*qty
                def remove(e, i=i, j=j):
                    q = load(); q[i].pop(j); save(q); run(port_c, portfolio)
                rows.append(ft.Row([ft.Text(f"{name}: {sig}\n{qty:,.0f} سهم | خرید {buy:,.0f} | اکنون {price:,.0f}\nسود/زیان {(price/buy-1)*100 if buy else 0:+.1f}٪",
                            color=COLORS[sig], expand=True), ft.IconButton(ft.Icons.DELETE, on_click=remove)]))
            out.append(card(T(f"سبد {i+1}", size=18, weight="bold"), *(rows or [T("خالی")]),
                            pair("ارزش روز", money(total)), pair("سود/زیان", money(total-cost), "green" if total >= cost else "red")))
        show(port_c, *out)

    box = ft.TextField(label="نام نماد، مثلا فولاد", on_submit=search)
    head = {
        an: [box, ft.FilledButton("جستجو و تحلیل", on_click=search)],
        scan_c: [ft.Row([button("خرید", scan_c, scan("خرید")), button("فروش", scan_c, scan("فروش")),
                         button("مثلث‌ها", scan_c, scan("tri"))], wrap=True)],
        val_c: [button("نمایش ارزشمندترین‌ها", val_c, valuable)],
        fund_c: [button("بررسی صندوق‌های درآمد ثابت", fund_c, funds)],
        new_c: [button("یافتن نمادهای تازه‌وارد", new_c, newest), T("تقویم عرضه اولیه آینده در این منبع نیست.", size=12)],
        port_c: [button("به‌روزرسانی سبدها", port_c, portfolio)],
    }
    for c in cols: c.controls = list(head[c])
    names = ["تحلیل", "اسکن", "ارزشمندها", "صندوق‌ها", "تازه‌واردها", "سبدها"]
    tabs = ft.Tabs(expand=True, scrollable=True, tabs=[ft.Tab(text=n, content=c) for n, c in zip(names, cols)])
    page.add(ft.SafeArea(tabs, expand=True))

ft.app(main)
