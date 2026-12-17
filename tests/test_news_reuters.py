"""Reuters via Google Actualités : titre nettoyé, articles d'autres sites écartés."""
import news


def test_reuters_title_suffix_removed():
    assert news.gnews_item("Gold rebounds as markets assess Fed outlook - Reuters", "https://www.reuters.com", "reuters.com") == \
        "Gold rebounds as markets assess Fed outlook"


def test_other_sites_are_dropped():
    assert news.gnews_item("Something - Yahoo Finance", "https://finance.yahoo.com", "reuters.com") is None
    assert news.gnews_item("Fake - Reuters", "https://reuters.com.evil.example", "reuters.com") is None
    assert news.gnews_item(" - Reuters", "https://www.reuters.com", "reuters.com") is None


def test_feeds_declared():
    names = [f[0] for f in news.FEEDS]
    assert "Reuters Marchés" in names and "Reuters Économie" in names
