"""Connect the online account: a small web page in the local network takes the session cookie.

Kodi shows the address and a code. The user opens the page on a PC or phone, pastes the cookie
sessionid and the code. The server runs only while the Kodi dialog is open.
"""
import html
import random
import socket
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import xbmc
import xbmcgui

try:
    from resources.lib import account
    from resources.lib.lang import L
except ImportError:
    # RunScript (helperscript.py) runs with resources/lib as source dir
    import account
    from lang import L

# Not the ports of SC (8094-8097)
PORTS = (8093, 8092, 8091, 8090)
TIME_LIMIT = 600
MAX_BODY = 8192
MAX_TRIES = 10


# White page with an orange logo, a tab bar and blue pill buttons, in the look of the site
STYLE = (
    "*{box-sizing:border-box}"
    "body{margin:0;background:#fff;color:#222;font-family:Ubuntu,'UbuntuRegular','Segoe UI',Arial,Helvetica,sans-serif;"
    "font-size:16px;line-height:1.5}"
    "header{padding:.6em 1.25em 0;border-bottom:1px solid #e4e6e8}"
    "header .logo{font-family:'Trebuchet MS',Ubuntu,Arial,sans-serif;font-style:italic;font-weight:800;"
    "font-size:1.9em;color:#f47321;letter-spacing:.01em;line-height:1.2}"
    "nav{display:flex;gap:1.5em;margin-top:.45em}"
    "nav span{display:inline-block;padding:.35em .1em;font-size:.9em;font-weight:500;color:#1f2b35;"
    "text-transform:uppercase;border-bottom:3px solid transparent}"
    "nav span.on{color:#1f6aa3;border-bottom-color:#1f6aa3}"
    "main{max-width:40em;margin:1.75em auto;padding:0 1em}"
    "h1{font-size:1.4em;font-weight:600;margin:0 0 .9em;color:#1f2b35}"
    ".card{background:#fff;border:1px solid #dfe2e5;border-radius:8px;padding:1.25em 1.5em;margin-bottom:1.25em}"
    ".card.steps{background:#f4f5f7;border-color:#eceef0}"
    "ol{margin:0;padding-left:1.25em}li{margin:.35em 0}"
    "code{background:#eaf3fb;border:1px solid #cfe2f3;border-radius:4px;padding:.05em .4em;color:#1f6aa3}"
    "label{display:block;color:#1f2b35;font-size:.9em;font-weight:500;margin:.9em 0 .35em}"
    "textarea,input{width:100%;background:#fff;color:#222;border:1px solid #cfd3d7;border-radius:8px;"
    "font:inherit;padding:.6em .8em;outline:none}"
    "textarea:focus,input:focus{border-color:#1f6aa3}"
    "input[name=code]{max-width:8em;letter-spacing:.2em;font-weight:600}"
    "button{display:block;margin-top:2em;background:#1d5b87;color:#fff;border:1px solid #1d5b87;border-radius:999px;"
    "font:inherit;font-size:.95em;font-weight:500;padding:.5em 1.6em;cursor:pointer}"
    "button:hover{background:#246ea3;border-color:#246ea3}"
    ".msg{border-radius:8px;padding:.75em 1em;margin-bottom:1.25em}"
    ".err{background:#fdeceb;border:1px solid #f3c4c0;color:#8a1f16}"
    ".ok{background:#eaf6ee;border:1px solid #bfe3ca;color:#1d5a32}")


def _page(body_html):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>CB</title><style>" + STYLE + "</style></head><body>"
            "<header><div class='logo'>CB</div><nav><span class='on'>%s</span></nav></header><main>"
            % html.escape(L(30800, "Online account")) +
            body_html + "</main></body></html>").encode("utf-8")


def _form(message=""):
    e = html.escape
    return _page(
        "<h1>%s</h1>" % e(L(30816, "Connect CB to your Chaturbate account")) +
        (message or "") +
        "<div class='card steps'><ol><li>%s</li><li>%s</li><li>%s</li></ol></div>" % (
            e(L(30817, "Log in on chaturbate.com in a browser and tick \"Keep me logged in\". The session then lasts 60 days from the login, using it does not extend it. Without the tick it ends when the browser closes.")),
            e(L(30836, "Open the cookies of https://chaturbate.com. Chrome, Edge: F12 > Application > Cookies. Firefox: Shift+F9 (Storage) > Cookies.")),
            e(L(30837, "Copy the value of {0} and paste it below, together with the code shown in Kodi."))
            .replace("{0}", "<code>%s</code>" % account.COOKIE_NAME)) +
        "<form method='post' class='card'><label for='cookie'>%s</label>"
        "<textarea id='cookie' name='cookie' rows='3' autocomplete='off' spellcheck='false'></textarea>"
        % e(L(30818, "Session cookie")) +
        "<label for='code'>%s</label><input id='code' name='code' inputmode='numeric' maxlength='4' autocomplete='off'>"
        % e(L(30819, "Code shown in Kodi")) +
        "<button type='submit'>%s</button></form>" % e(L(30820, "Connect")))


def _done(info=None):
    text = html.escape(L(30821, "Connected. You can close this page."))
    if info:
        text = html.escape(L(30807, "Connected as {0}.").format(info["username"])) + "<br>" + text + "<br><br>" + html.escape(L(30838, "The session ends 60 days after the login on chaturbate.com. Then connect again with a new cookie."))
    return _page("<div class='msg ok'>%s</div>" % text)


def _local_ip():
    ip = xbmc.getIPAddress()
    if ip and not ip.startswith("127."):
        return ip
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))  # no packet is sent, only the route is looked up
        ip = s.getsockname()[0]
        s.close()
    except OSError:
        pass
    return ip or "127.0.0.1"


def _make_handler(code, state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # requests may carry the cookie, keep them out of the log

        def _send(self, content, status=200):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if state.get("result"):
                self._send(_done())
            else:
                self._send(_form())

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_BODY:
                # Read what was sent first, otherwise closing the connection resets it before the browser sees the answer
                if 0 < length <= 16 * MAX_BODY:
                    self.rfile.read(length)
                self.close_connection = True
                self._send(_form(), 413)
                return
            fields = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
            err = lambda text: "<div class='msg err'>%s</div>" % html.escape(text)
            with state["lock"]:
                if state.get("result"):
                    self.do_GET()
                    return
                state["tries"] = state.get("tries", 0) + 1
                if state["tries"] > MAX_TRIES:
                    self._send(_form(err(L(30809, "Wrong code."))), 429)
                    return
                if (fields.get("code") or [""])[0].strip() != code:
                    self._send(_form(err(L(30809, "Wrong code."))), 403)
                    return
                session_id = account.parse_cookie_input((fields.get("cookie") or [""])[0])
                info = account.session_info(session_id) if session_id else None
                if info is False:
                    self._send(_form(err(L(30833, "Chaturbate could not be reached. Please try again later."))), 502)
                    return
                if not info:
                    self._send(_form(err(L(30808, "The cookie was not accepted. Check that you are logged in on chaturbate.com and copy it again."))), 400)
                    return
                info["username"] = info["username"] or "?"
                account.save(session_id, info["username"])
                state["result"] = info
                self._send(_done(info))

    return Handler


def start_server(code, state, host=""):
    """HTTP server on the first free port of PORTS, serving in a daemon thread. Returns (server, thread) or (None, None)."""
    for port in PORTS:
        try:
            server = ThreadingHTTPServer((host, port), _make_handler(code, state))
        except OSError as e:
            account.log("port %d not available: %s" % (port, e), xbmc.LOGWARNING)
            continue
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, thread
    return None, None


def connect_dialog():
    """Run the connection page while a Kodi dialog shows address and code. Returns the account info or None."""
    title = L(30802, "Connect online account")
    code = "%04d" % random.randint(0, 9999)
    state = {"lock": threading.Lock()}
    server, thread = start_server(code, state)
    if server is None:
        xbmcgui.Dialog().ok(title, L(30810, "Could not start the connection page: {0}").format(", ".join(map(str, PORTS))))
        return None
    url = "http://%s:%d" % (_local_ip(), server.server_address[1])
    account.log("connection page started on port %d" % server.server_address[1])
    monitor = xbmc.Monitor()
    dlg = xbmcgui.DialogProgress()
    text = L(30804, "Open this address in a browser on your PC or phone (same network):") + "\n[B]%s[/B]\n" % url + \
        L(30805, "Code: {0}").format("[B]%s[/B]" % code)
    dlg.create(title, text)
    start = time.time()
    try:
        while not state.get("result"):
            if dlg.iscanceled() or monitor.waitForAbort(0.5) or time.time() - start > TIME_LIMIT:
                break
            dlg.update(int((time.time() - start) * 100 / TIME_LIMIT), text)
    finally:
        dlg.close()
        server.shutdown()
        server.server_close()
        thread.join(5)
        account.log("connection page stopped")
    info = state.get("result")
    if info:
        xbmcgui.Dialog().ok(title, L(30807, "Connected as {0}.").format(info["username"]) + "\n" + L(30838, "The session ends 60 days after the login on chaturbate.com. Then connect again with a new cookie."))
    return info
