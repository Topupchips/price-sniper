# Price Sniper

Checks the price of anything you want every hour and texts you the second it drops, at whichever store is cheapest.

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

Watch one product across several stores and get told where it's cheapest:

```json
[
  {
    "name": "Sony WH-1000XM5 headphones",
    "drop_percent": 10,
    "target_price": 349.99,
    "stores": [
      {"name": "Amazon", "url": "https://www.amazon.ca/dp/..."},
      {"name": "Best Buy", "url": "https://www.bestbuy.ca/en-ca/product/..."},
      {"name": "Walmart", "url": "https://www.walmart.ca/en/ip/..."}
    ]
  }
]
```

```
Price drop
Sony WH-1000XM5 headphones is $329.99 at Walmart, down 18% from $399.99
```

* `stores` every store selling it. Each check finds the cheapest one and tracks that price.
* `url` instead of `stores` if you only care about one page.
* `target_price` alert once the cheapest price is at or under this.
* `drop_percent` alert when it falls this far below the median of recent checks.
* `selector` (optional, per store) a CSS selector for the price, for the odd site with no product data.

## Free hourly checks in the cloud

Commit your `watchlist.json` to your fork, add `NTFY_TOPIC` (or the Twilio fields) as repo secrets,
and the GitHub Action in `.github/workflows/hourly.yml` runs it every hour for free.

## Be nice

Check each page at most once an hour, and read the store's terms. Some big stores block scripts;
for those, use the `selector` option on a price tracker page or the store's official API.

Made by [@anshgotenks](https://www.instagram.com/anshgotenks).
