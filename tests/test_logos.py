"""U4 : logos téléchargés pendant la collecte — seules de vraies images raisonnables sont gardées."""
import logos as L


def test_accepts_only_known_image_signatures():
    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 400
    assert L.mime_of(png) == "image/png"
    assert L.mime_of(b"\xff\xd8\xff" + b"\0" * 400) == "image/jpeg"
    assert L.mime_of(b"RIFF\0\0\0\0WEBP" + b"\0" * 400) == "image/webp"
    assert L.mime_of(b"<svg onload=alert(1)>" + b" " * 400) is None
    assert L.mime_of(b"<html>" + b" " * 400) is None
    assert L.mime_of(b"\x89PNG\r\n\x1a\n" + b"\0" * (L.MAX_BYTES + 1)) is None
    assert L.is_placeholder(b"\x89PNG\r\n\x1a\n" + b"\0" * 100)


def test_sources_and_domain():
    assert L.domain_of("https://www.loreal-finance.com/fr") == "loreal-finance.com"
    assert L.domain_of(None) == ""
    s = list(L.sources({"id": "OR.PA", "website": "https://www.loreal.com"}))
    assert s[0].endswith("/OR.PA.png") and "domain=loreal.com" in s[1]
    assert len(list(L.sources({"id": "X"}))) == 1
