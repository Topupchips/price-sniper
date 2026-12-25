# Price Sniper

Checks the price of anything you want every hour and texts you the second it drops.

No API keys and no browser extension. Most stores already put the price in the page for Google
(schema.org product data), so this reads that, saves every check to a small database, and only
alerts on a real drop: below your target price, or a set percent under the usual price.

```
Price drop
Sony WH-1000XM5 headphones is now $329.99, down 18% from $399.99
```

## Run it

```bash
git clone https://github.com/Topupchips/price-sniper
cd price-sniper
pip install -r requirements.txt
cp .env.example .env                     # how you want the alert
cp watchlist.example.json watchlist.json # your products
python sniper.py            # check once
python sniper.py --every 60 # check every hour
```

## The watchlist

```json
[
  {
    "name": "Sony WH-1000XM5 headphones",
    "url": "https://www.bestbuy.ca/en-ca/product/...",
    "drop_percent": 10,
    "target_price": 349.99
  }
]
```

* `target_price` alert once it is at or under this.
* `drop_percent` alert when it falls this far below the median of recent checks.
* `selector` (optional) a CSS selector for the price, for the odd site with no product data.

## Free hourly checks in the cloud

Commit your `watchlist.json` to your fork, add `NTFY_TOPIC` (or the Twilio fields) as repo secrets,
and the GitHub Action in `.github/workflows/hourly.yml` runs it every hour for free.

## Be nice

Check each page at most once an hour, and read the store's terms. Some big stores block scripts;
for those, use the `selector` option on a price tracker page or the store's official API.

Made by [@anshgotenks](https://www.instagram.com/anshgotenks).
