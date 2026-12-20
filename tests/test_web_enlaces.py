"""Universal Links / App Links files: public, JSON, no redirect, no auth."""
from web import enlaces


def test_apple_app_site_association(web_ctx):
    r = web_ctx.cliente().get("/.well-known/apple-app-site-association", follow_redirects=False)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
    d = r.json()["applinks"]["details"][0]
    assert d["appIDs"] == ["8S9257SG3Q.com.ahilallevas.app"]
    assert d["components"] == [{"/": "/grupos/unirse/*"}]


def test_assetlinks(web_ctx):
    r = web_ctx.cliente().get("/.well-known/assetlinks.json", follow_redirects=False)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
    (e,) = r.json()
    assert e["relation"] == ["delegate_permission/common.handle_all_urls"]
    assert e["target"]["package_name"] == "com.ahilallevas.app"
    assert e["target"]["sha256_cert_fingerprints"] == list(enlaces.ANDROID_FINGERPRINTS) and e["target"]["sha256_cert_fingerprints"]


def test_only_share_links(web_ctx):
    assert all(p.startswith("/grupos/unirse/") for p in enlaces.SHARED_PATHS)


def test_robots_and_sitemap(web_ctx):
    c = web_ctx.cliente()
    r = c.get("/robots.txt", follow_redirects=False)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert "Sitemap: " in r.text and r.text.strip().endswith("/sitemap.xml")
    r = c.get("/sitemap.xml", follow_redirects=False)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert r.text.count("<loc>") == len(enlaces.INDEXABLE) and "/privacidad</loc>" in r.text and "unirse" not in r.text


def test_only_privacy_and_landing_are_indexable(web_ctx):
    c = web_ctx.cliente()
    assert 'name="robots"' not in c.get("/privacidad").text
    assert 'name="robots"' not in c.get("/").text
    assert 'content="noindex"' in c.get("/entrar").text
