#!/usr/bin/env python3
"""Screen and check US-listed companies from SEC XBRL data. Standard library only.

  screen.py screen --year 2025 [--top 25] [--min-rev 20e6] [--max-rev 2e9]
  screen.py check TICKER_OR_CIK
Set SEC_USER_AGENT if the SEC refuses the default client name.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
from datetime import date

UA = os.environ.get("SEC_USER_AGENT", "growth-stock-finder research client")
REVENUE = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
           "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
CASHFLOW = ["NetCashProvidedByUsedInOperatingActivities"]
CAPEX = ["PaymentsToAcquirePropertyPlantAndEquipment"]
GROSS = ["GrossProfit"]
INCOME = ["NetIncomeLoss"]
SHARES = ["WeightedAverageNumberOfDilutedSharesOutstanding"]


def fetch(url, ua=UA):
    time.sleep(0.15)  # stay under the SEC's 10 requests a second
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def frame(tags, year, unit="USD"):
    """{cik: value} for a calendar year. Largest tag wins: some tags hold only part of revenue."""
    out = {}
    for tag in tags:
        url = f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/{unit}/CY{year}.json"
        try:
            rows = json.loads(fetch(url))["data"]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
        for r in rows:
            out[r["cik"]] = max(out.get(r["cik"], r["val"]), r["val"])
    return out


def company(cik):
    """SEC profile: name, tickers, exchanges, industry code."""
    return json.loads(fetch(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))


def words(name):
    return "".join(c if c.isalnum() else " " for c in name.lower().replace("'", "")).split()


def find_cik(ticker):
    """Match the quoted company name to SEC filers, then confirm the ticker."""
    try:
        meta = yahoo(ticker)
        want = words(meta.get("longName") or meta.get("shortName") or "")
    except Exception:
        want = []
    if not want:
        return None
    y, found = date.today().year, {}
    for period in (f"CY{y-1}Q4I", f"CY{y}Q2I"):
        try:
            rows = json.loads(fetch(f"https://data.sec.gov/api/xbrl/frames/us-gaap/Assets/USD/{period}.json"))["data"]
        except urllib.error.HTTPError:
            continue
        for r in rows:
            have = words(r["entityName"])
            if have and have[0] == want[0]:
                found[r["cik"]] = len(set(have) & set(want))
    for cik in sorted(found, key=lambda c: -found[c])[:15]:
        if ticker in company(cik)["tickers"]:
            return cik
    return None


def yahoo(ticker):
    d = json.loads(fetch("https://query1.finance.yahoo.com/v8/finance/chart/" + ticker, "Mozilla/5.0"))
    return d["chart"]["result"][0]["meta"]


def price(ticker):
    """(price, source), or (None, reason)."""
    try:
        return yahoo(ticker)["regularMarketPrice"], "Yahoo"
    except Exception:
        return None, "Yahoo gave no price"


def clamp(x, lo, hi):
    return max(0.0, min(1.0, (x - lo) / (hi - lo)))


def score(growth, prior_growth, fcf_margin, gross_margin, dilution):
    """0-100. Missing gross margin or dilution earns no points."""
    s = 35 * clamp(growth, 0.05, 0.40)
    s += 15 * clamp(prior_growth, 0.05, 0.40)
    s += 25 * clamp(fcf_margin, -0.10, 0.20)
    s += 15 * (clamp(gross_margin, 0.20, 0.70) if gross_margin is not None else 0)
    s += 10 * (1 - clamp(dilution, 0.0, 0.10) if dilution is not None else 0)
    return round(s, 1)


def screen(a):
    y = a.year
    r0, r1, r2 = (frame(REVENUE, y - i) for i in range(3))
    ocf, capex, gross = frame(CASHFLOW, y), frame(CAPEX, y), frame(GROSS, y)
    s0, s1 = frame(SHARES, y, "shares"), frame(SHARES, y - 1, "shares")
    rows = []
    for cik, rev in r0.items():
        if cik not in ocf or not a.min_rev <= rev <= a.max_rev:
            continue
        if r1.get(cik, 0) < a.min_rev / 4 or r2.get(cik, 0) < a.min_rev / 4:
            continue
        g, pg = rev / r1[cik] - 1, r1[cik] / r2[cik] - 1
        fcf = (ocf[cik] - capex.get(cik, 0)) / rev
        gm = gross[cik] / rev if cik in gross else None
        dil = s0[cik] / s1[cik] - 1 if cik in s0 and s1.get(cik) else None
        rows.append((score(g, pg, fcf, gm, dil), cik, rev, g, pg, fcf, gm, dil))
    rows.sort(key=lambda r: -r[0])
    pct = lambda v: "n/a" if v is None else f"{v:.0%}"
    print(f"{len(rows)} companies passed the basic filter for {y}.\n")
    print("| Score | Ticker | CIK | Company | Industry | Revenue $M | Growth | Prior | FCF margin | Gross margin | Share growth |")
    print("|---" * 11 + "|")
    shown = 0
    for sc, cik, rev, *m in rows[: a.top * 4]:
        if shown == a.top:
            break
        c = company(cik)
        # Skip unlisted and OTC names, and finance and real estate (SIC 6000-6799).
        if not c["tickers"] or not {"Nasdaq", "NYSE", "CBOE"} & set(c["exchanges"]) or (c["sic"] or "0")[0] == "6":
            continue
        shown += 1
        print(f"| {sc} | {c['tickers'][0]} | {cik} | {c['name']} | {c['sicDescription']} | {rev/1e6:,.0f} | "
              + " | ".join(map(pct, m)) + " |")
    print("\nGrowth can come from acquisitions, and share growth from splits. Read the filings.")


def annual(facts, tags, unit="USD"):
    """{period end: value} for roughly 12-month periods; latest filing wins."""
    out = {}
    for tag in tags:
        got = {}
        rows = facts.get(tag, {}).get("units", {}).get(unit, [])
        for r in sorted(rows, key=lambda r: r["filed"]):
            if "start" in r and r["form"].startswith("10-K"):
                days = (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days
                if 340 <= days <= 380:
                    got[r["end"]] = r["val"]
        for end, v in got.items():
            out[end] = max(out.get(end, v), v)
    return out


def check(a):
    t = a.ticker.upper().replace(".", "-")
    found = int(t) if t.isdigit() else find_cik(t)
    if not found:
        sys.exit(f"{t}: not matched to an SEC filer. Pass its CIK number instead (foreign, private or renamed?)")
    c, cik = company(found), f"{found:010d}"
    t = c["tickers"][0] if t.isdigit() and c["tickers"] else t
    facts = json.loads(fetch(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"))["facts"]
    g = facts.get("us-gaap", {})
    rev = annual(g, REVENUE)
    if not rev:
        sys.exit(f"{t}: no US-GAAP annual revenue found; read the filings directly")
    ni, ocf, cx, sh = (annual(g, INCOME), annual(g, CASHFLOW), annual(g, CAPEX), annual(g, SHARES, "shares"))
    m = lambda d, e: f"{d[e]/1e6:,.1f}" if e in d else "n/a"
    print(f"# {c['name']} ({t})\n\n| Year end | Revenue $M | Net income $M | Op. cash flow $M | Capex $M | Diluted shares M |")
    print("|---|---|---|---|---|---|")
    ends = sorted(rev)[-6:]
    for e in ends:
        print(f"| {e} | " + " | ".join(m(d, e) for d in (rev, ni, ocf, cx, sh)) + " |")
    p, src = price(t)
    last = ends[-1]
    if p is None or last not in sh:
        print(f"\nValuation not computed: {src if p is None else 'no diluted share count'}.")
    else:
        cap = p * sh[last]
        print(f"\nPrice {p} ({src}). Approx. market cap ${cap/1e6:,.0f}M, {cap/rev[last]:.1f}x sales.")
        print("Uses last annual share count: wrong after a split or large issuance, and for multi-class stock.")
    print(f"Filings: https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("screen"); s.set_defaults(fn=screen)
    s.add_argument("--year", type=int, default=date.today().year - 1)
    s.add_argument("--top", type=int, default=25)
    s.add_argument("--min-rev", type=float, default=20e6)
    s.add_argument("--max-rev", type=float, default=2e9)
    c = sub.add_parser("check"); c.set_defaults(fn=check); c.add_argument("ticker")
    a = ap.parse_args()
    a.fn(a)
