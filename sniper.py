"""Watches product pages and texts you the moment the price drops.

How it finds the price, in order:
  1. schema.org Product data the store already embeds for Google (JSON-LD)
  2. Open Graph / microdata price tags
  3. a CSS selector you give it in watchlist.json ("selector": "...")
An item can list several stores ("stores": [...]); every store is checked and
you get told where it's cheapest. Every check is saved to prices.db (SQLite), so it knows the price history and
only alerts on a real drop, not on every run.
"""
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from notify import notify

HERE = Path(__file__).parent
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/126.0 Safari/537.36",
    "Accept-Language": "en-CA,en;q=0.9",
}
NUM = re.compile(r"(\d{1,3}(?:[,\s]\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")


def to_number(text):
    if text is None:
        return None
    m = NUM.search(str(text).replace("\u00a0", " "))
    return float(m.group(1).replace(",", "").replace(" ", "")) if m else None


def _offers_price(node):
    if isinstance(node, list):
        for n in node:
            p = _offers_price(n)
            if p is not None:
                return p
        return None
    if not isinstance(node, dict):
        return None
    t = node.get("@type")
    types = t if isinstance(t, list) else [t]
    if "Product" in types or "ProductGroup" in types:
        return _offers_price(node.get("offers"))
    if any(x in types for x in ("Offer", "AggregateOffer")):
        for key in ("price", "lowPrice"):
            if node.get(key) is not None:
                return to_number(node[key])
        spec = node.get("priceSpecification")
        if spec:
            return _offers_price(spec if isinstance(spec, list) else [spec]) or to_number(
                (spec[0] if isinstance(spec, list) else spec).get("price"))
    if "@graph" in node:
        return _offers_price(node["@graph"])
    return None


def extract_price(html, selector=None):
    soup = BeautifulSoup(html, "html.parser")
    if selector:
        el = soup.select_one(selector)
        if el:
            return to_number(el.get("content") or el.get_text(" "))
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        p = _offers_price(data)
        if p is not None:
            return p
    for attrs in ({"property": "product:price:amount"}, {"property": "og:price:amount"}, {"itemprop": "price"}):
        el = soup.find(attrs=attrs)
        if el:
            p = to_number(el.get("content") or el.get_text(" "))
            if p is not None:
                return p
    return None


def db():
    con = sqlite3.connect(HERE / "prices.db")
    con.execute("create table if not exists prices (url text, name text, price real, checked_at text)")
    return con


def last_prices(con, url, n=24):
    rows = con.execute("select price from prices where url=? order by checked_at desc limit ?", (url, n)).fetchall()
    return [r[0] for r in rows]


def should_alert(price, history, drop_percent=10, target=None):
    """Alert if the price fell below a target, or dropped drop_percent below the recent typical price."""
    if price is None:
        return False, ""
    if target is not None and price <= target and (not history or history[0] > target):
        return True, f"hit your target of ${target:,.2f}"
    if history:
        typical = sorted(history)[len(history) // 2]  # median of recent checks
        if price <= typical * (1 - drop_percent / 100) and history[0] > price:
            return True, f"down {100 * (1 - price / typical):.0f}% from ${typical:,.2f}"
    return False, ""


def check(item, con, html=None):
    if html is None:
        resp = requests.get(item["url"], headers=HEADERS, timeout=30)
        resp.raise_for_status()
        html = resp.text
    price = extract_price(html, item.get("selector"))
    history = last_prices(con, item["url"])
    alert, why = should_alert(price, history, item.get("drop_percent", 10), item.get("target_price"))
    con.execute("insert into prices values (?,?,?,?)",
                (item["url"], item["name"], price, datetime.now(timezone.utc).isoformat()))
    con.commit()
    print(f"{item['name']}: {'?' if price is None else f'${price:,.2f}'}" + (f"  ALERT ({why})" if alert else ""))
    if alert:
        notify("Price drop", f"{item['name']} is now ${price:,.2f}, {why}", item["url"])
    return price, alert


def check_stores(item, con, pages=None):
    """One product sold at several stores: check every store, alert on the cheapest."""
    results = []
    for store in item["stores"]:
        try:
            html = None if pages is None else pages[store["url"]]
            if html is None:
                resp = requests.get(store["url"], headers=HEADERS, timeout=30)
                resp.raise_for_status()
                html = resp.text
            price = extract_price(html, store.get("selector"))
            if price is not None:
                results.append((price, store))
        except requests.RequestException as e:
            print(f"  {store.get('name', store['url'])}: could not load page ({e})", file=sys.stderr)
    if not results:
        print(f"{item['name']}: no store returned a price")
        return None, None, False
    price, best = min(results, key=lambda r: r[0])
    key = "cheapest:" + item["name"]
    history = last_prices(con, key)
    alert, why = should_alert(price, history, item.get("drop_percent", 10), item.get("target_price"))
    con.execute("insert into prices values (?,?,?,?)", (key, item["name"], price, datetime.now(timezone.utc).isoformat()))
    con.commit()
    others = ", ".join(f"{s.get('name', '?')} ${p:,.2f}" for p, s in sorted(results, key=lambda r: r[0])[1:])
    print(f"{item['name']}: cheapest at {best.get('name', best['url'])} ${price:,.2f}" + (f" (also: {others})" if others else "")
          + (f"  ALERT ({why})" if alert else ""))
    if alert:
        notify("Price drop", f"{item['name']} is ${price:,.2f} at {best.get('name', 'a store')}, {why}", best["url"])
    return price, best, alert


def run(watchlist):
    load_dotenv(HERE / ".env")
    items = json.loads(Path(watchlist).read_text())
    con = db()
    for item in items:
        try:
            check_stores(item, con) if "stores" in item else check(item, con)
        except requests.RequestException as e:
            print(f"{item['name']}: could not load page ({e})", file=sys.stderr)
        time.sleep(2)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--watchlist", default=str(HERE / "watchlist.json"))
    ap.add_argument("--every", type=int, default=0, help="keep running, checking every N minutes (60 = hourly)")
    a = ap.parse_args()
    if not Path(a.watchlist).exists():
        sys.exit("Copy watchlist.example.json to watchlist.json and put your products in it.")
    while True:
        run(a.watchlist)
        if not a.every:
            break
        time.sleep(a.every * 60)
