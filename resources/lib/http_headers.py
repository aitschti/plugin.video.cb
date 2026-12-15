"""Request headers for the site, shared by addon.py and the account modules (one browser User-Agent for all)."""

BROWSER_USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36'
ACCEPT_LANGUAGE = 'en-US,en;q=0.9'

REQUEST_HEADERS = {
    'User-Agent': BROWSER_USER_AGENT,
    'Referer': 'https://chaturbate.com/',
    'Origin': 'https://chaturbate.com',
    'Accept': 'application/json, text/javascript, */*; q=0.01',
    'Accept-Language': ACCEPT_LANGUAGE,
    'Accept-Encoding': 'gzip, deflate',
}
