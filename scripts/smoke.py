"""Check that every static file the app references exists, and optionally that a running server serves every page and asset.

Usage: python scripts/smoke.py [BASE_URL]
"""

import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLASKR = ROOT / "flaskr"
sys.path.insert(0, str(FLASKR))

from utils.data import AREA_IMAGES, AREAS, BOSSES, CLASSES, ENEMIES  # noqa: E402

STATIC_REF = re.compile(r"url_for\(\s*['\"]static['\"]\s*,\s*filename\s*=\s*['\"]([^'\"]+)['\"]")


def referenced_assets():
    assets = set()
    for template in (FLASKR / "templates").rglob("*.html"):
        assets.update(STATIC_REF.findall(template.read_text()))
    for css in (FLASKR / "static").rglob("*.css"):
        assets.update(m.removeprefix("/static/") for m in re.findall(r"url\(\"?(/static/[^\")]+)", css.read_text()))
    assets.update(AREA_IMAGES.values())
    for data in CLASSES.values():
        assets.update([data["image"], data["battle_image"]])
    for enemy in [e for area in ENEMIES.values() for e in area] + list(BOSSES.values()):
        assets.add(enemy["image"])
    return sorted(assets)


class Client:
    """Keeps the session cookie by hand, since http.cookiejar drops Secure cookies over plain http."""

    def __init__(self, base):
        self.base = base.rstrip("/")
        self.cookie = None

    def request(self, path, data=None):
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(self.base + path, data=body)
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        opener = urllib.request.build_opener(NoRedirect)
        try:
            resp = opener.open(req)
        except urllib.error.HTTPError as err:
            resp = err
        set_cookie = resp.headers.get("Set-Cookie")
        if set_cookie and set_cookie.startswith("session="):
            self.cookie = set_cookie.split(";", 1)[0]
        return resp.status, resp.read()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def check_server(base, assets):
    failures = []
    client = Client(base)

    def expect(path, status, data=None):
        got, _ = client.request(path, data)
        print(f"{got} {path}")
        if got != status:
            failures.append(f"{path}: expected {status}, got {got}")

    expect("/healthz", 200)
    expect("/", 200)
    expect("/start", 200)
    expect("/game", 302)
    expect("/start", 302, {"player_class": "2", "player_name": "Smoke"})
    expect("/game", 200)
    for area in AREAS:
        got, _ = client.request(f"/explore?location={area}")
        print(f"{got} /explore?location={area}")
        if got not in (200, 302):
            failures.append(f"/explore?location={area}: got {got}")
        expect(f"/battle?location={area}", 200)
    expect("/inventory", 200)
    expect("/merchant/buy_items", 200)
    expect("/victory", 302)
    for asset in assets:
        expect("/static/" + urllib.parse.quote(asset), 200)
    expect("/reset-game", 200, {})
    return failures


def main():
    assets = referenced_assets()
    missing = [a for a in assets if not (FLASKR / "static" / a).is_file()]
    print(f"{len(assets)} referenced static files, {len(missing)} missing")
    for a in missing:
        print(f"MISSING {a}")
    failures = check_server(sys.argv[1], assets) if len(sys.argv) > 1 else []
    for f in failures:
        print(f"FAIL {f}")
    if missing or failures:
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
