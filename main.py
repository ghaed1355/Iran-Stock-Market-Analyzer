import hashlib, os
from concurrent.futures import ThreadPoolExecutor
import flet as ft
import engine as E

COLORS = {"خرید": "green", "فروش": "red", "نگهداری": "amber"}

def T(s, **k): return ft.Text(str(s), **k)
def card(*c, **k): return ft.Card(ft.Container(ft.Column(list(c), spacing=4), padding=12, **k))
def pair(a, b, color=None):
    return ft.Row([T(a), T(b, color=color, weight="bold")], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
def money(x): return f"{x/1e10:,.1f} میلیارد تومان" if abs(x) >= 1e10 else f"{x/10:,.0f} تومان"
SITES = [("مدیریت فناوری بورس (TSETMC)", "https://www.tsetmc.com"), ("بورس تهران", "https://tse.ir"),
         ("فرابورس", "https://ifb.ir"), ("کدال", "https://codal.ir"), ("سازمان بورس", "https://seo.ir"),
         ("فیپیران (صندوق‌ها)", "https://fipiran.ir"), ("دیتا بورس", "https://databourse.ir")]

def chart(data):
    c = [d[2] for d in data[-90:]]
    avg20 = [sum(c[max(0, i-19):i+1]) / min(i+1, 20) for i in range(len(c))]
    line = lambda v, color, w: ft.LineChartData([ft.LineChartDataPoint(i, y) for i, y in enumerate(v)], color=color, stroke_width=w)
    return card(T("نمودار قیمت: سبز = قیمت، نارنجی = میانگین ۲۰ روزه", size=12),
        T(f"بیشترین {max(c):,.0f} | کمترین {min(c):,.0f}", size=12),
        ft.LineChart([line(c, "teal", 3), line(avg20, "orange", 1)], min_y=min(c)*.97, max_y=max(c)*1.03, height=220))

def main(page: ft.Page):
    page.title = "Iran Stock Market Analyzer"
    page.rtl, page.padding, page.theme_mode = True, 8, ft.ThemeMode.DARK
    page.theme = ft.Theme(color_scheme_seed="teal")
    cols = [ft.ListView(expand=True, spacing=6, padding=6) for _ in range(9)]
    an, scan_c, val_c, fund_c, new_c, port_c, event_c, site_c, official_c = cols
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
            official(code, name)
            if not data:
                return show(an, *head[an], T(f"{name}: هنوز معامله‌ای ثبت نشده است."))
            if len(data) < 80:
                price = data[-1][2]
                return show(an, *head[an], card(T(name, size=22, weight="bold"), T("نماد تازه‌وارد؛ سیگنال خرید/فروش ندارد"),
                    pair("روز معاملاتی", len(data)), pair("قیمت پایانی (ریال)", f"{price:,.0f}"),
                    pair("تغییر از اولین روز", f"{(price/data[0][2]-1)*100:+.1f}٪"),
                    pair("حجم امروز", f"{data[-1][3]:,.0f}")), chart(data), *add_form(code, name))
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
            out.insert(len(head[an]) + 1, chart(data))
            out += [*add_form(code, name),
                    T("تحلیل خودکار است و تضمین سود یا توصیه قطعی سرمایه‌گذاری نیست.", size=11)]
            show(an, *out)
        run(an, job)

    def add_form(code, name):
        qty = ft.TextField(label="تعداد", keyboard_type="number", expand=True)
        buy = ft.TextField(label="قیمت خرید", keyboard_type="number", expand=True)
        which = ft.Dropdown(value="0", options=[ft.dropdown.Option(str(i), f"سبد {i+1}") for i in range(4)])
        def add(e):
            try: n, b = float(qty.value), float(buy.value)
            except (TypeError, ValueError): return page.open(ft.SnackBar(T("تعداد و قیمت را عددی وارد کنید")))
            p = load(); p[int(which.value)].append([code, name, n, b]); save(p)
            page.open(ft.SnackBar(T("به سبد اضافه شد")))
        return [which, ft.Row([qty, buy]), ft.FilledButton("افزودن به سبد", on_click=add)]

    def official(code, name):
        url = f"https://www.tsetmc.com/instInfo/{code}"
        official_c.controls = [T(name, size=22, weight="bold"),
            ft.FilledButton("باز کردن صفحه رسمی در TSETMC", on_click=lambda e: page.launch_url(url))]

    def events():
        out = [*head[event_c]]
        for title, q in (("دعوت به مجمع سالیانه (تقسیم سود)", "دعوت به مجمع عمومی عادی سالیانه"), ("افزایش سرمایه", "افزایش سرمایه")):
            out.append(T(title, size=18, weight="bold"))
            seen = set()
            for x in E.codal(q):
                if x.get("Symbol") in seen: continue
                seen.add(x.get("Symbol"))
                url = "https://codal.ir" + x.get("Url", "")
                out.append(ft.Card(ft.ListTile(title=T(x.get("Symbol")), subtitle=T(f"{x.get('Title')}\n{x.get('PublishDateTime')}"),
                    on_click=lambda e, url=url: page.launch_url(url))))
        show(event_c, *out)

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
        def one(x):
            try: return x, E.days(x["insCode"])
            except Exception: return x, None
        rows = list(filter(E.is_stock, E.market()))
        show(new_c, ft.ProgressBar(), T(f"بررسی {len(rows)} نماد؛ چند دقیقه صبر کنید."))
        with ThreadPoolExecutor(10) as pool: res = list(pool.map(one, rows))
        new = sorted((r for r in res if r[1] is not None and 0 < r[1] < 60), key=lambda r: r[1])
        bad = sum(r[1] is None for r in res)
        show(new_c, *head[new_c], T(f"دریافت‌نشده: {bad} نماد", size=12),
             *([item(x, x["lvc"], f"{d} روز معامله") for x, d in new] or [T("مورد تازه‌ای پیدا نشد.")]))

    def portfolio():
        ps = load(); out = [*head[port_c]]; all_total = all_cost = all_day = failed = 0
        for i, p in enumerate(ps):
            total = cost = today = 0; rows = []
            for j, (code, name, qty, buy) in enumerate(p):
                try:
                    d = E.history(code); price = d[-1][2]
                    today += (price - d[-2][2]) * qty if len(d) > 1 else 0
                    sig = E.analyze(d)["signal"] if len(d) >= 80 else "نگهداری"
                except Exception: price, sig = buy, "نگهداری"; failed += 1
                total += price*qty; cost += buy*qty
                def remove(e, i=i, j=j):
                    q = load(); q[i].pop(j); save(q); run(port_c, portfolio)
                rows.append(ft.Row([ft.Text(f"{name}: {sig}\n{qty:,.0f} سهم | خرید {buy:,.0f} | اکنون {price:,.0f}\nسود/زیان {(price/buy-1)*100 if buy else 0:+.1f}٪",
                            color=COLORS[sig], expand=True), ft.IconButton(ft.Icons.DELETE, on_click=remove)]))
            out.append(card(T(f"سبد {i+1}", size=18, weight="bold"), *(rows or [T("خالی")]),
                            pair("ارزش روز", money(total)), pair("سود/زیان کل", money(total-cost), "green" if total >= cost else "red"),
                            pair("تغییر آخرین روز معامله", money(today), "green" if today >= 0 else "red")))
            all_total += total; all_cost += cost; all_day += today
        out.insert(len(head[port_c]), card(T("مجموع همه سبدها", size=18, weight="bold"),
            pair("ارزش روز", money(all_total)), pair("سود/زیان کل", money(all_total-all_cost), "green" if all_total >= all_cost else "red"),
            pair("تغییر آخرین روز معامله", money(all_day), "green" if all_day >= 0 else "red"),
            *([T(f"{failed} نماد دریافت نشد و با قیمت خرید حساب شد.", color="amber")] if failed else [])))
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
    head[event_c] = [button("دریافت آخرین اطلاعیه‌ها", event_c, events), T("از کدال؛ تاریخ برگزاری را داخل اطلاعیه ببینید.", size=12)]
    head[site_c] = [ft.Card(ft.ListTile(title=T(n), subtitle=T(u), on_click=lambda e, u=u: page.launch_url(u))) for n, u in SITES]
    head[official_c] = [T("اول در تب تحلیل یک نماد را باز کنید.")]
    for c in cols: c.controls = list(head[c])
    names = ["تحلیل", "اسکن", "ارزشمندها", "صندوق‌ها", "تازه‌واردها", "سبدها", "مجامع", "سایت‌ها", "صفحه رسمی"]
    tabs = ft.Tabs(expand=True, scrollable=True, on_change=lambda e: run(port_c, portfolio) if tabs.selected_index == 5 else None,
                   tabs=[ft.Tab(text=n, content=c) for n, c in zip(names, cols)])
    saved = page.client_storage.get("isma.lock")
    pw = ft.TextField(label="رمز ورود" if saved else "رمز جدید (حداقل ۴ کاراکتر)", password=True, can_reveal_password=True)
    msg = ft.Text(color="red")
    def enter(e):
        v = pw.value or ""
        if len(v) < 4: msg.value = "حداقل ۴ کاراکتر"
        else:
            salt = bytes.fromhex(saved[:32]) if saved else os.urandom(16)
            key = salt.hex() + hashlib.pbkdf2_hmac("sha256", v.encode(), salt, 100000).hex()
            if saved and key != saved: msg.value = "رمز اشتباه است"
            else:
                if not saved: page.client_storage.set("isma.lock", key)
                page.controls.clear(); page.add(ft.SafeArea(tabs, expand=True))
        page.update()
    pw.on_submit = enter
    page.add(ft.SafeArea(ft.Column([T("Iran Stock Market Analyzer", size=20), pw, ft.FilledButton("ورود", on_click=enter), msg])))

ft.app(main)
