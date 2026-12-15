"""Chaturbate online account: session cookie storage and account API calls.

The add-on does not log in itself. The user copies the cookie "sessionid" from a logged-in browser
(see account_server.py). That cookie alone is enough; with "Keep me logged in" it lasts 60 days.
Its value never goes to the log.

The follow counts tell whether the session is valid: without one the site redirects to the login page.
The room list ignores follow=true without a valid session and returns all rooms, hence the check
against the counts in online_favourites().
"""
import gzip
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import zlib

import xbmc
import xbmcvfs

try:
    from resources.lib.http_headers import BROWSER_USER_AGENT, ACCEPT_LANGUAGE
except ImportError:
    # RunScript (helperscript.py) runs with resources/lib as source dir
    from http_headers import BROWSER_USER_AGENT, ACCEPT_LANGUAGE

ADDON_NAME = "plugin.video.cb"
ADDON_SHORTNAME = "CB"

BASE = "https://chaturbate.com"
COOKIE_NAME = "sessionid"
ACCOUNT_FILE = xbmcvfs.translatePath("special://profile/addon_data/%s/account.json" % ADDON_NAME)
TIMEOUT = 20
PATH_COUNTS = "/follow/api/online_followed_rooms/"
PATH_FOLLOWED = "/api/ts/roomlist/room-list/?enable_recommendations=false&follow=true&limit=%d&offset=%d"
LIST_LIMIT = 90
LIST_MAX_PAGES = 20
# Start page: the logged-in user is part of a JSON string in a script, quotes escaped as "
RE_USERNAME = re.compile(r'logged_in_user.{0,80}?username\\u0022:\s*\\u0022([A-Za-z0-9_\-]+)\\u0022')


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("%s Account: %s" % (ADDON_SHORTNAME, msg), level)


def parse_cookie_input(text):
    """Session id from what the user pasted: the bare value, 'sessionid=value' or a whole Cookie header.
    Returns the value or None."""
    text = (text or "").strip().strip('"').strip("'")
    if not text:
        return None
    match = re.search(r'(?:^|[;\s])' + re.escape(COOKIE_NAME) + r'\s*=\s*([^;\s]+)', text)
    value = match.group(1) if match else text
    value = value.strip('"')
    if not re.fullmatch(r"[A-Za-z0-9]{16,128}", value):
        return None
    return value


def load():
    """Stored account dict ({session_id, username}) or None."""
    try:
        with open(ACCOUNT_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if data.get("session_id") else None
    except (OSError, ValueError):
        return None


def save(session_id, username):
    xbmcvfs.mkdirs(os.path.dirname(ACCOUNT_FILE))
    with open(ACCOUNT_FILE, "w", encoding="utf-8") as f:
        json.dump({"session_id": session_id, "username": username}, f)


def delete():
    if os.path.exists(ACCOUNT_FILE):
        os.remove(ACCOUNT_FILE)


def expire():
    """The site no longer accepts the stored session: remove it, so the online items disappear."""
    log("session expired, stored cookie removed")
    delete()


def session_key(acc):
    """Short hash of the stored session, to tell a new cookie from the old one without keeping the value."""
    return hashlib.sha256(acc["session_id"].encode()).hexdigest()[:12]


def is_connected():
    return load() is not None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # A redirect to the login page means "not logged in", so don't follow it
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def call(session_id, path, form=None, referer=None, csrftoken=None, xhr=True, timeout=TIMEOUT):
    """One request to the site with the session cookie (POST if form is given).
    Returns (http status, text, response headers); status 0 if the site could not be reached."""
    cookie = "%s=%s" % (COOKIE_NAME, session_id)
    if csrftoken:
        cookie += "; csrftoken=" + csrftoken
    headers = {"User-Agent": BROWSER_USER_AGENT, "Accept-Language": ACCEPT_LANGUAGE, "Accept-Encoding": "gzip, deflate",
               "Referer": referer or BASE + "/", "Cookie": cookie}
    if xhr:
        headers.update({"X-Requested-With": "XMLHttpRequest", "Accept": "application/json, text/plain, */*"})
    else:
        headers["Accept"] = "text/html,application/xhtml+xml,*/*;q=0.8"
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers.update({"Content-Type": "application/x-www-form-urlencoded", "Origin": BASE})
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method="POST" if data else "GET")
    try:
        res = _OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        res = e
    except (urllib.error.URLError, OSError) as e:
        log("request failed: %s" % e.__class__.__name__, xbmc.LOGWARNING)
        return 0, "", {}
    try:
        raw = res.read()
        enc = (res.headers.get("Content-Encoding") or "").lower()
        if "gzip" in enc:
            raw = gzip.decompress(raw)
        elif "deflate" in enc:
            try:
                raw = zlib.decompress(raw)
            except zlib.error:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    except (OSError, zlib.error) as e:
        log("reading the answer failed: %s" % e.__class__.__name__, xbmc.LOGWARNING)
        return 0, "", {}
    return res.code, raw.decode("utf-8", "replace"), res.headers


def _json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _is_login_redirect(status, headers):
    return status in (301, 302, 303) and "/auth/login" in (headers.get("Location") or "")


def counts(session_id, timeout=TIMEOUT):
    """Session check: dict {online, total} of the followed rooms for a valid session,
    None if the site treats the session as logged out (expired or wrong cookie),
    False if the site could not be asked (network, server error, unexpected answer)."""
    status, text, headers = call(session_id, PATH_COUNTS, timeout=timeout)
    if _is_login_redirect(status, headers):
        log("session check: http %s, logged in: no" % status)
        return None
    data = _json(text) if status == 200 else None
    if not isinstance(data, dict) or not isinstance(data.get("total"), int):
        log("session check: http %s, no answer" % status)
        return False
    log("session check: http %s, logged in: yes" % status)
    return {"online": data.get("online") or 0, "total": data["total"]}


def start_page(session_id, timeout=TIMEOUT):
    """Username and csrftoken from the start page: dict {username, csrftoken} (either may be None),
    or False if the page could not be read."""
    status, text, headers = call(session_id, "/", xhr=False, timeout=timeout)
    if status != 200:
        log("start page: http %s" % status)
        return False
    csrftoken = None
    for value in headers.get_all("Set-Cookie") or []:
        match = re.match(r"\s*csrftoken=([^;]+)", value)
        if match:
            csrftoken = match.group(1)
    match = RE_USERNAME.search(text)
    return {"username": match.group(1) if match else None, "csrftoken": csrftoken}


def session_info(session_id, with_name=True, timeout=TIMEOUT):
    """Account data for a session id: dict {online, total, username}.
    None if the session is not logged in, False if the site could not be asked.
    with_name=False skips the start page (large) and leaves username None."""
    info = counts(session_id, timeout=timeout)
    if not info:
        return info
    info["username"] = None
    if with_name:
        page = start_page(session_id, timeout=timeout)
        if page and page["username"]:
            info["username"] = page["username"]
        else:
            log("username not found on the start page", xbmc.LOGWARNING)
    return info


def followed_rooms(session_id, offline=False):
    """Followed rooms from the room list API (all pages): (rooms, total_count),
    or (None, None) if a request fails. Rooms are the raw dicts of the API."""
    rooms, seen, total = [], set(), None
    offset = 0
    for _ in range(LIST_MAX_PAGES):
        path = PATH_FOLLOWED % (LIST_LIMIT, offset) + ("&offline=true" if offline else "")
        status, text, _ = call(session_id, path)
        data = _json(text) if status == 200 else None
        if not isinstance(data, dict) or not isinstance(data.get("rooms"), list):
            log("followed rooms (%s): http %s" % ("offline" if offline else "online", status))
            return None, None
        total = data.get("total_count", 0)
        batch = data["rooms"]
        for room in batch:
            name = room.get("username")
            if name and name not in seen:
                seen.add(name)
                rooms.append(room)
        offset += len(batch)
        if not batch or offset >= total:
            break
    return rooms, total


def online_favourites(session_id):
    """Followed rooms of the account: dict {online: [...], offline: [...]} with the raw room dicts,
    None if the session is not logged in, False if the lists could not be loaded."""
    info = counts(session_id)
    if not info:
        return info
    online, online_total = followed_rooms(session_id)
    offline, offline_total = followed_rooms(session_id, offline=True) if online is not None else (None, None)
    if online is None or offline is None:
        return False
    # Without a valid session the site ignores follow=true and lists all rooms: never show those
    if online_total > info["total"] or offline_total > info["total"]:
        log("followed rooms: totals %d/%d do not fit the %d followed rooms" % (online_total, offline_total, info["total"]),
            xbmc.LOGWARNING)
        return False
    log("followed rooms: %d online, %d offline (counts: %d online, %d total)"
        % (len(online), len(offline), info["online"], info["total"]))
    return {"online": online, "offline": offline}


def set_follow(session_id, room, add):
    """Follow or unfollow one room. Returns True on success, False on an error,
    None if the session is no longer valid."""
    page = start_page(session_id)
    if not page:
        return False
    if not page["csrftoken"]:
        log("start page: no csrftoken", xbmc.LOGWARNING)
        # Logged out (None) or an error (False)
        return None if counts(session_id) is None else False
    room_path = "/%s/" % urllib.parse.quote(room, safe="")
    path = "/follow/%s%s" % ("follow" if add else "unfollow", room_path)
    status, text, headers = call(session_id, path, form={"csrfmiddlewaretoken": page["csrftoken"], "location": "FollowButton"},
                                 referer=BASE + room_path, csrftoken=page["csrftoken"])
    if _is_login_redirect(status, headers):
        log("%s: http %s, logged in: no" % ("follow" if add else "unfollow", status))
        return None
    data = _json(text) if status == 200 else None
    following = data.get("following") if isinstance(data, dict) else None
    log("%s: http %s, following: %s" % ("follow" if add else "unfollow", status, following))
    if following is add:
        return True
    # How the site answers a POST without a valid session is unknown, so ask the session check
    return None if counts(session_id) is None else False
