"""Downloads the NSE stock list and daily prices, and saves them as JSON files in /data.
Uses only Python's standard library, so nothing needs to be installed."""
import csv, io, json, os, re, sys, time, datetime, urllib.request, urllib.parse

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "*/*"}
LIMIT = int(os.environ.get("LIMIT") or 300)

STARTER = [
["RELIANCE","Reliance Industries"],["TCS","Tata Consultancy Services"],["HDFCBANK","HDFC Bank"],["INFY","Infosys"],
["ICICIBANK","ICICI Bank"],["HINDUNILVR","Hindustan Unilever"],["ITC","ITC Ltd"],["SBIN","State Bank of India"],
["BHARTIARTL","Bharti Airtel"],["KOTAKBANK","Kotak Mahindra Bank"],["LT","Larsen & Toubro"],["AXISBANK","Axis Bank"],
["ASIANPAINT","Asian Paints"],["MARUTI","Maruti Suzuki"],["SUNPHARMA","Sun Pharmaceutical"],["TITAN","Titan Company"],
["BAJFINANCE","Bajaj Finance"],["WIPRO","Wipro"],["HCLTECH","HCL Technologies"],["ULTRACEMCO","UltraTech Cement"],
["NTPC","NTPC Ltd"],["POWERGRID","Power Grid Corp"],["ONGC","Oil & Natural Gas Corp"],["TATAMOTORS","Tata Motors"],
["TATASTEEL","Tata Steel"],["JSWSTEEL","JSW Steel"],["ADANIENT","Adani Enterprises"],["ADANIPORTS","Adani Ports"],
["COALINDIA","Coal India"],["M&M","Mahindra & Mahindra"],["NESTLEIND","Nestle India"],["TECHM","Tech Mahindra"],
["DRREDDY","Dr Reddy's Laboratories"],["CIPLA","Cipla"],["EICHERMOT","Eicher Motors"],["HEROMOTOCO","Hero MotoCorp"],
["BAJAJ-AUTO","Bajaj Auto"],["GRASIM","Grasim Industries"],["HINDALCO","Hindalco Industries"],["INDUSINDBK","IndusInd Bank"],
["ZOMATO","Zomato"],["DMART","Avenue Supermarts"],["IRCTC","IRCTC"],["VEDL","Vedanta"],["PNB","Punjab National Bank"],
["BANKBARODA","Bank of Baroda"],["YESBANK","Yes Bank"],["IDEA","Vodafone Idea"],["SUZLON","Suzlon Energy"],["PAYTM","One 97 Communications"],
]


def get(url, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            print("  retry", attempt + 1, url[:80], type(e).__name__, str(e)[:60])
            time.sleep(2 * (attempt + 1))
    return None


def file_name(sym):
    return re.sub(r"[^A-Za-z0-9_-]", "_", sym)


def load_stock_list():
    raw = get("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv")
    stocks = []
    if raw:
        try:
            text = raw.decode("utf-8", "ignore")
            for row in csv.DictReader(io.StringIO(text)):
                row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
                if row.get("SERIES") == "EQ" and row.get("SYMBOL"):
                    stocks.append([row["SYMBOL"], row.get("NAME OF COMPANY", row["SYMBOL"]).title()])
        except Exception as e:
            print("Could not read NSE list:", e)
    if len(stocks) < 100:
        print("NSE list unavailable, using the starter list instead.")
        old = "data/stocks.json"
        if os.path.exists(old):
            stocks = json.load(open(old))
        else:
            stocks = STARTER
    return stocks


def fetch_prices(sym):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1y&interval=1d" % urllib.parse.quote(sym + ".NS")
    raw = get(url)
    if not raw:
        return None
    try:
        res = json.loads(raw)["chart"]["result"][0]
        off = res["meta"].get("gmtoffset", 19800)
        q = res["indicators"]["quote"][0]
        dates, candles = [], []
        for i, ts in enumerate(res["timestamp"]):
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
            if None in (o, h, l, c):
                continue
            d = datetime.datetime.utcfromtimestamp(ts + off).strftime("%Y-%m-%d")
            dates.append(d)
            candles.append([round(o, 2), round(h, 2), round(l, 2), round(c, 2)])
        return dates, candles
    except Exception as e:
        print("  bad data for", sym, type(e).__name__)
        return None


def main():
    os.makedirs("data/prices", exist_ok=True)
    stocks = load_stock_list()
    pri = {s[0]: i for i, s in enumerate(STARTER)}
    stocks.sort(key=lambda s: pri.get(s[0], 10 ** 6))  # big names first, the rest keep list order
    json.dump(stocks, open("data/stocks.json", "w"), separators=(",", ":"))
    print("Stocks in list:", len(stocks), "| updating prices for:", min(LIMIT, len(stocks)))

    ok = fails = streak = 0
    for sym, name in stocks[:LIMIT]:
        out = fetch_prices(sym)
        if out and len(out[0]) >= 30:
            dates, candles = out
            json.dump({"s": sym, "n": name, "d": dates, "c": candles},
                      open("data/prices/%s.json" % file_name(sym), "w"), separators=(",", ":"))
            ok += 1
            streak = 0
        else:
            fails += 1
            streak += 1
            if streak >= 25:
                print("25 failures in a row - the data source is probably blocking us. Stopping.")
                break
        time.sleep(0.4)

    json.dump({"updated": datetime.date.today().isoformat(), "ok": ok, "failed": fails},
              open("data/meta.json", "w"))
    print("Done. Updated:", ok, "Failed:", fails)
    if ok == 0:
        sys.exit(1)


main()
