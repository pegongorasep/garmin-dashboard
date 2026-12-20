"""Universal Links (iOS) and App Links (Android): `/.well-known` files that let the native apps open shared links.

Only person-to-person share links are listed (group invite links). Never sign-in, OAuth, MCP, admin or API paths.
The same allowlist lives in the apps (`AppLinks` in AhiCore, `EnlacesApp` in Android): keep the three in sync.
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

# Path patterns the apps may open (`*` = anything below). iOS `components` and Android `pathPrefix` use these.
SHARED_PATHS = ("/grupos/unirse/*",)

IOS_APP_ID = "8S9257SG3Q.com.ahilallevas.app"   # Team ID + bundle id
ANDROID_PACKAGE = "com.ahilallevas.app"

# SHA-256 certificate fingerprints allowed to claim the Android links.
# TODO: add the Play App Signing key SHA-256 (Play Console > Setup > App signing) once the account is approved,
# and the upload key SHA-256 (`keytool -list -v -keystore upload.jks`) if release APKs signed with it are sideloaded.
ANDROID_FINGERPRINTS = (
    # Debug keystore (~/.android/debug.keystore): lets the emulator verify the links.
    "04:D4:F1:6D:D2:59:43:2E:E0:94:EB:B7:BB:CD:F3:7E:7B:B6:C4:C9:71:D9:9A:17:B1:A5:EC:F1:7D:B3:17:77",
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
