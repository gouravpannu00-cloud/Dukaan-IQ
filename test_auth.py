"""Authentication test suite for DukaanIQ (run while server is on :5000).

Covers: TEST 1 correct login, TEST 2 wrong password, TEST 3 wrong email,
TEST 4 empty fields, TEST 5 dashboard redirect, TEST 6 session persists
on refresh, TEST 7 logout destroys session — plus whitespace/case
robustness (the reported failure mode).
"""
import requests

BASE = "http://127.0.0.1:5000"
EMAIL, PASSWORD = "admin@dukaaniq.com", "admin123"
passed = []


def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    passed.append(cond)
    print(f"[{status}] {name} {detail}")
    assert cond, f"{name} {detail}"


def fresh():
    return requests.Session()


# --- form structure ------------------------------------------------------
html = fresh().get(BASE + "/login").text
check("login form fields", 'name="email"' in html and 'name="password"' in html
      and 'method="post"' in html)

# --- TEST 1 + 5: correct credentials -> redirect to /dashboard ----------
s = fresh()
r = s.post(BASE + "/login", data={"email": EMAIL, "password": PASSWORD})
check("TEST 1 correct login accepted", r.history and r.history[0].status_code == 302, f"-> {r.url}")
check("TEST 5 redirect lands on dashboard", r.url.rstrip("/").endswith("/dashboard")
      and "Business Dashboard" in r.text)

# --- TEST 6: session survives refresh ------------------------------------
r2 = s.get(BASE + "/dashboard")
check("TEST 6 session persists on refresh", r2.status_code == 200 and "Business Dashboard" in r2.text)
r3 = s.get(BASE + "/api/kpis")
check("TEST 6 api accessible with session", r3.status_code == 200 and "total_revenue" in r3.json())

# --- TEST 2: wrong password ----------------------------------------------
r = fresh().post(BASE + "/login", data={"email": EMAIL, "password": "wrongpass"}, allow_redirects=False)
check("TEST 2 wrong password rejected", r.status_code == 401 and "Invalid email or password." in r.text)

# --- TEST 3: wrong email ---------------------------------------------------
r = fresh().post(BASE + "/login", data={"email": "nobody@example.com", "password": PASSWORD},
                 allow_redirects=False)
check("TEST 3 wrong email rejected (generic msg)", r.status_code == 401
      and "Invalid email or password." in r.text)

# --- TEST 4: empty fields ---------------------------------------------------
r = fresh().post(BASE + "/login", data={"email": "", "password": ""}, allow_redirects=False)
check("TEST 4 empty fields -> validation msg", r.status_code == 400
      and "Please enter both your email and password." in r.text)
r = fresh().post(BASE + "/login", data={"email": EMAIL, "password": ""}, allow_redirects=False)
check("TEST 4 empty password -> validation msg", r.status_code == 400
      and "Please enter both" in r.text)

# --- robustness: whitespace / case accidents -------------------------------
r = fresh().post(BASE + "/login", data={"email": " admin@duk aaniq.com ", "password": PASSWORD})
check("email with spaces normalized", r.url.rstrip("/").endswith("/dashboard"), f"-> {r.url}")
r = fresh().post(BASE + "/login", data={"email": "ADMIN@DUKAANIQ.COM", "password": PASSWORD})
check("uppercase email accepted", r.url.rstrip("/").endswith("/dashboard"), f"-> {r.url}")
r = fresh().post(BASE + "/login", data={"email": EMAIL, "password": PASSWORD + " "})
check("password trailing space tolerated", r.url.rstrip("/").endswith("/dashboard"), f"-> {r.url}")

# --- TEST 7: logout destroys session ----------------------------------------
s = fresh()
s.post(BASE + "/login", data={"email": EMAIL, "password": PASSWORD})
r = s.post(BASE + "/logout", allow_redirects=False)
check("TEST 7 logout redirects to login", r.status_code == 302 and "/login" in r.headers.get("Location", ""))
r = s.get(BASE + "/dashboard")
check("TEST 7 dashboard locked after logout", r.url.rstrip("/").endswith("/login"), f"-> {r.url}")
r = s.get(BASE + "/api/kpis")
check("TEST 7 api returns 401 after logout", r.status_code == 401)

print(f"\n{sum(passed)}/{len(passed)} auth checks passed")
