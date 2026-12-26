import sys, pathlib, sqlite3
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import sniper

LD = '''<html><head><script type="application/ld+json">
{"@context":"https://schema.org","@type":"Product","name":"Headphones",
 "offers":{"@type":"Offer","price":"249.99","priceCurrency":"CAD"}}</script></head></html>'''
OG = '<meta property="product:price:amount" content="1,299.00">'
SEL = '<div><span class="now">$179.99</span></div>'

def test_jsonld():
    assert sniper.extract_price(LD) == 249.99

def test_open_graph():
    assert sniper.extract_price(OG) == 1299.0

def test_selector():
    assert sniper.extract_price(SEL, ".now") == 179.99

def test_alert_on_drop_not_on_flat():
    hist = [249.99] * 6
    assert sniper.should_alert(249.99, hist)[0] is False
    ok, why = sniper.should_alert(179.99, hist, drop_percent=10)
    assert ok and "down 28%" in why

def test_target_price():
    assert sniper.should_alert(199.0, [249.99], target=200)[0] is True
    assert sniper.should_alert(199.0, [198.0], target=200)[0] is False  # already below, no repeat alert

def test_check_records_history(tmp_path, monkeypatch):
    monkeypatch.setattr(sniper, "HERE", tmp_path)
    con = sniper.db()
    item = {"name": "Headphones", "url": "https://example.com/p"}
    sniper.check(item, con, html=LD)
    assert sniper.last_prices(con, item["url"]) == [249.99]

def test_cheapest_store_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(sniper, "HERE", tmp_path)
    con = sniper.db()
    item = {"name": "Headphones", "stores": [
        {"name": "Store A", "url": "https://a.example/p"},
        {"name": "Store B", "url": "https://b.example/p"}]}
    pages = {"https://a.example/p": LD, "https://b.example/p": SEL.replace("$179.99", '<meta itemprop="price" content="179.99">')}
    price, best, _ = sniper.check_stores(item, con, pages=pages)
    assert price == 179.99 and best["name"] == "Store B"
