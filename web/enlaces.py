"""Public files for other systems: Universal Links (iOS) and App Links (Android) in `/.well-known`, which let the native
apps open shared links, plus `robots.txt` and `sitemap.xml` for search engines.

Only person-to-person share links are listed (group invite links). Never sign-in, OAuth, MCP, admin or API paths.
The same allowlist lives in the apps (`AppLinks` in AhiCore, `EnlacesApp` in Android): keep the three in sync.
"""
from fastapi import APIRouter
from fastapi import Depends
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from .deps import settings as get_settings

router = APIRouter()

# Path patterns the apps may open (`*` = anything below). iOS `components` and Android `pathPrefix` use these.
SHARED_PATHS = ("/grupos/unirse/*",)

IOS_APP_ID = "8S9257SG3Q.com.ahilallevas.app"   # Team ID + bundle id
ANDROID_PACKAGE = "com.ahilallevas.app"

# SHA-256 certificate fingerprints allowed to claim the Android links.
ANDROID_FINGERPRINTS = (
    # Debug keystore (~/.android/debug.keystore): lets the emulator verify the links.
    "04:D4:F1:6D:D2:59:43:2E:E0:94:EB:B7:BB:CD:F3:7E:7B:B6:C4:C9:71:D9:9A:17:B1:A5:EC:F1:7D:B3:17:77",
    # Play App Signing key (Play Console > App integrity > App signing): what installs from Play are signed with.
    "5D:1F:88:81:B0:C4:7E:23:33:9E:C2:03:85:1D:29:14:88:81:71:9D:E9:BE:8A:20:A9:3F:53:E3:A1:F8:3C:A1",
    # The SHA-256 in Play's own «Digital Asset Links» snippet on that page.
    "34:CA:A5:0C:51:E5:53:A5:78:EC:9F:44:D8:D4:B3:94:FA:04:A8:01:98:FF:CE:E7:AD:CF:F3:30:54:F8:B5:C8",
    # Upload key (~/.ahilallevas-keys/upload.jks): sideloaded release builds.
    "16:D2:A9:32:3F:33:65:2E:4C:CA:C5:AA:32:D5:E9:42:20:2B:51:E4:4C:13:EE:2A:21:51:DF:EB:9B:64:02:31",
)


def _json(data):
    return JSONResponse(data, media_type="application/json", headers={"Cache-Control": "public, max-age=3600"})


@router.get("/.well-known/apple-app-site-association")
def apple_app_site_association():
    return _json({"applinks": {"details": [{"appIDs": [IOS_APP_ID], "components": [{"/": p} for p in SHARED_PATHS]}]}})


@router.get("/.well-known/assetlinks.json")
def assetlinks():
    return _json([{"relation": ["delegate_permission/common.handle_all_urls"],
                   "target": {"namespace": "android_app", "package_name": ANDROID_PACKAGE,
                              "sha256_cert_fingerprints": list(ANDROID_FINGERPRINTS)}}])


# Pages search engines may index. Every other page carries `noindex` (web/plantillas/base.html); the landing is its own
# template without it, and privacidad.html clears the block.
INDEXABLE = ("/", "/privacidad")


@router.get("/robots.txt")
def robots(settings=Depends(get_settings)):
    base = settings.base_url.rstrip("/")
    return PlainTextResponse(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
                             headers={"Cache-Control": "public, max-age=86400"})


@router.get("/sitemap.xml")
def sitemap(settings=Depends(get_settings)):
    base = settings.base_url.rstrip("/")
    urls = "".join(f"<url><loc>{base}{p}</loc></url>" for p in INDEXABLE)
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=86400"})
