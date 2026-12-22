import requests

BASE = "http://127.0.0.1:5000"
s = requests.Session()
r = s.post(BASE + "/login", data={"email": "admin@dukaaniq.com", "password": "admin123"})
assert r.status_code == 200 and "dashboard" in r.url, f"login failed {r.status_code} {r.url}"
print("login OK ->", r.url)

def check(name, url, **kw):
    r = s.get(BASE + url, **kw)
    print(f"{name}: HTTP {r.status_code} len={len(r.content)}")
    assert r.status_code == 200, f"{name} failed: {r.text[:300]}"
    return r

check("meta", "/api/meta")
d = check("dashboard", "/api/dashboard").json()
for k in ("kpis", "monthly_trend", "revenue_by_category", "top_products", "sales_by_region", "top_customers", "insights"):
    assert k in d and d[k], f"dashboard missing {k}"
print("dashboard keys OK; months:", len(d["monthly_trend"]))

for period in ("daily", "weekly", "monthly", "yearly"):
    rows = check(f"series {period}", f"/api/sales/series?period={period}").json()["rows"]
    assert rows, period
    print(f"  {period}: {len(rows)} rows, first={rows[0]}")

check("search", "/api/sales/search?q=Arjun")
check("product-summary", "/api/sales/product-summary")
f = check("forecast", "/api/forecast").json()
assert f["status"] == "ok" and len(f["forecast"]) == 30, f
print("forecast metrics:", f["metrics"], "next7:", f["next_7_days_total"])

c = check("customers", "/api/customers").json()
print("segments:", [(x["segment"], x["customers"]) for x in c["summary"]])
assert len(c["customers"]) == 40

inv = check("inventory", "/api/inventory").json()
print("inventory summary:", inv["summary"])
low = [r for r in inv["rows"] if r["status"] != "In Stock"]
assert low, "expected some low/out-of-stock alerts"
pid = inv["rows"][0]["product_id"]; before = inv["rows"][0]["stock_qty"]
r = s.post(BASE + f"/api/inventory/{pid}/adjust", json={"delta": 1})
assert r.status_code == 200 and r.json()["stock_qty"] == before + 1, r.text
r = s.post(BASE + f"/api/inventory/{pid}/adjust", json={"delta": -1})
assert r.json()["stock_qty"] == before
print("inventory adjust OK")

questions = [
    "Which product generates the highest revenue?",
    "Which category has the highest profit?",
    "What is the total monthly revenue?",
    "Which products have low sales?",
    "Which month has the highest sales?",
    "What is the average order value?",
    "Which products are low in stock?",
    "What is the month-on-month growth?",
    "What sales do you forecast for the next 30 days?",
    "Which region has the most revenue?",
    "Who is your top customer?",
    "Give me a summary",
    "blah blah unknown question",
]
for q in questions:
    r = s.post(BASE + "/api/assistant", json={"question": q})
    assert r.status_code == 200, (q, r.text)
    a = r.json()["answer"]
    assert len(a) > 20, (q, a)
    print("Q:", q, "->", a[:110].replace("\n", " "))

x = check("excel export", "/api/export/excel")
assert x.content[:2] == b"PK", "excel not a zip"
print("excel magic OK")
check("csv export", "/api/export/transactions.csv")
p = check("business pdf", "/api/export/business-pdf")
assert p.content[:4] == b"%PDF"
print("pdf magic OK")
months = s.get(BASE + "/api/meta").json()
last_month = months["date_max"][:7]
mp = check("monthly pdf", f"/api/export/monthly-pdf?month={last_month}")
assert mp.content[:4] == b"%PDF"

anon = requests.get(BASE + "/api/kpis")
print("unauthenticated API blocked:", anon.status_code == 401)
assert anon.status_code == 401
print("\nALL CHECKS PASSED")
