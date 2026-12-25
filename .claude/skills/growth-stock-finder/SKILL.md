---
name: growth-stock-finder
description: Finds and researches long-term investment candidates, both public stocks and private companies open to outside investors. Use when the user asks for stocks to buy and hold, growth or small-cap ideas, "the next big company", private or pre-IPO shares, startup investing, or a deep check of one named company. Not for day trading, forex or short-term signals.
---

# Growth stock finder

Produce a short, evidence-backed shortlist and the case against each name.
Nobody can know which company will grow; never promise returns, and never
place an order. "Nothing passes today" is a valid result.

## 1. Set the brief
Use what the user already said. Ask once, only for what is missing and matters:
country and broker access, holding period, loss they can accept, exclusions
(sectors, religious or ethical rules), and public, private or both. Defaults:
US-listed, 5+ years, public first. State the defaults used.

## 2. Public companies: screen
    python3 scripts/screen.py screen --year <last full fiscal year> --top 25
This covers US-GAAP filers using SEC data. It misses foreign (IFRS) filers and
companies using unusual tags, so add names from web search on themes the user
likes. A high score means "worth reading", not "buy". Finance and
real estate are left out, and pre-revenue biotech does not fit this score.
Needs network access to data.sec.gov and query1.finance.yahoo.com.

## 3. Check the best 5 to 8
    python3 scripts/screen.py check TICKER_OR_CIK
Then read the latest 10-K and 10-Q and search recent news. Answer with sources:
- Business: what it sells, to whom, and why customers stay.
- Room to grow: market size against today's revenue; share needed to grow 5x.
- Quality: margins, free cash flow, debt, and cash runway if losing money.
- Dilution: share count trend. Growth paid for with new shares may not help holders.
- People: insider ownership, buying and selling, founder involvement, pay.
- Price: what growth the current valuation already assumes.
- Red flags: auditor change, restatement, going-concern note, one customer over
  20% of sales, reverse splits, paid promotion. Any serious one removes the name.

## 4. Private companies
Ordinary investors can only buy where an offering is open to them. Look for:
- Regulated crowdfunding (US Reg CF, Form C; Reg A, Form 1-A) on registered portals,
  or the equivalent regulated platforms in the user's country.
- Pre-IPO secondary marketplaces and funds, often limited to accredited investors.
- Small local businesses for sale or seeking a partner, if the user wants ownership.
Confirm the offering in the regulator's records, not only on the platform page.
Report valuation, revenue, runway, share class, what the security really is
(stock, SAFE, note, or units in a vehicle), fees, and how the holder could ever sell.
Default assumption: money is locked for years and a total loss is common.
Unsolicited "pre-IPO" offers by message or phone are a scam sign: say so.

## 5. Argue against it
For each finalist, write the strongest bear case and three scenarios (bad, base,
good) with explicit growth, margin, share count and exit multiple. Label them
assumptions. Drop any name whose base case does not beat a broad index fund.

## 6. Report
Lead with the answer: at most 5 names, ranked, or none. For each give: the thesis
in two sentences, key numbers with dates, biggest risk, what would prove the thesis
wrong, and confidence (low, medium, high). Then list what was rejected and why, and
what could not be checked. Cite every figure; never fill a gap from memory.
Mention position size: one small company should be an amount the user can lose.

## 7. Keep score
Offer to log picks (date, price, thesis, index level) in `watchlist.csv` in the
user's chosen private location, and to review them against the index each quarter.
Holdings are private: do not commit them to a public repository.
