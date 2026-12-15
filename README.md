# CB (plugin.video.cb)

A kodi plugin for streaming cams from chaturbate.com. Works with Kodi 21 and newer.

> **Note (December 2026):** since December 11, 2026 the stream servers (live.mmcdn.com) answer with HTTP 403 unless the request comes over HTTP/2, with browser-like request headers and from a client that offers only modern TLS ciphers. Clients that still offer the legacy ciphers of older OpenSSL defaults, as Kodi 21's network library does, are refused even over HTTP/2. The add-on therefore hands the stream to inputstream.adaptive, which loads it through Kodi's network library over HTTP/2 with the add-on's headers and a modern cipher list (Kodi's `sslcipherlist` option). Since December 12 the servers also refuse browser user agents from clients that are no browser, so the add-on sends the user agent of Apple's media player (AppleCoreMedia) for the stream.

Tested on Android (Fire TV) and Windows, should work fine with other Linux systems. Not available in a kodi repository, so use "Install from ZIP" in kodi and point to the zip file to install (Allow install from unknown source under Settings > System > Add-ons Unknown sources).

## Features

- **New: your Chaturbate account in Kodi.** Connect your account once, see the rooms you follow in Kodi and follow or unfollow rooms from any list. See [Online account](#online-account).
- Listing of cams for all main categories
- Pagination for listings (set cams per page and type of listing in settings)
- Search for cam (exact name and fuzzy search)
- Favourites list (with backup/restore function. Set path in settings first!). Cams that are online come first, then the offline ones, each by name.
- Online status of favourites, checked when opening the list: live cams show their preview image, all others a status icon (offline, private, group/hidden, away) and the status in the label. Can be turned off in settings.
- Selecting a cam that is not available only shows its status, a stream that is already playing keeps running.
- When streaming a cam use info button for additional info about the room.
- Languages: English, German, Spanish, French, Italian, Portuguese (Brazil), Dutch and Polish. Follows the Kodi language by default, can be set separately in the add-on settings.

## Recommended settings

- Tested with Estuary skin only
- "Info wall" is the recommended view for listings as you get a little more details about the cam
- Sort by play counter, descending (shows and sort by viewer number)
- "Delete thumbnails every time you open a list" is on by default. Preview images carry a time stamp, so Kodi loads fresh ones anyway; deleting the old ones keeps Kodi's image cache from filling up. Tools > Delete Thumbnails does the same by hand.

## Online account

CB can show the rooms you follow with your Chaturbate account and follow or unfollow rooms from Kodi. If you don't connect an account, nothing changes and CB works as before.

### What you get

- In the main menu: **Online favourites** and **Online account**, shown in blue. Online favourites lists the rooms that are online at the top, the offline ones below.
- In the context menu of every cam: **Add online favourite**, and in the online favourites **Remove online favourite**, also in blue. The orange entries are your local favourites, they stay as they are.
- **Online account** lets you check the session, enter a new session cookie or disconnect the account.

### Connecting your account

CB doesn't log in by itself. Instead you log in once in a browser and give CB the session cookie of that login. This is easiest on a PC.

1. In Kodi, open Tools > **Connect online account**. Kodi shows an address like `http://192.168.1.20:8093` and a four-digit code.
2. On a PC in the same network, log in on chaturbate.com in your browser and tick **Keep me logged in**.
3. Open the cookies of chaturbate.com:
   - **Chrome, Edge:** F12 > Application > Cookies > `https://chaturbate.com`
   - **Firefox:** Shift+F9 (Storage) > Cookies > `https://chaturbate.com`
4. Copy the value of `sessionid`.
5. Open the address from Kodi in the browser, paste the value, enter the code and press Connect.

Kodi then shows "Connected as" with your user name, and the blue entries appear in the main menu.

**Tip:** Log in for Kodi in a private browser window, copy the cookie there and close the window **without logging out**. Kodi then has a session of its own, and logging out or in again in your normal browser doesn't affect it.

### How long it lasts

With "Keep me logged in" the session lasts 60 days from the login. Using it doesn't extend it. Without the tick it ends when the browser closes, so always tick it for Kodi.

CB checks the session when you open the add-on, once per Kodi start and then every 12 hours. When it has ended, CB shows a short message once and removes the session. The blue entries disappear until you connect again with a new cookie. Your local favourites are never touched.

### What CB does with the cookie

- It is stored only on this Kodi device, in the add-on's data folder, and never written to the Kodi log.
- It is sent only to chaturbate.com, for the online favourites and for checking the session.
- The connection page runs only while its dialog is open in Kodi, for at most 10 minutes, and only accepts the code shown in Kodi.
- Online account > Disconnect online account deletes it from the device.

Treat the cookie like a password: whoever has it is logged in as you.

## Coming from cb20

CB has a new add-on id, so Kodi treats it as a separate add-on with its own settings and favourites. Both can be installed at the same time.

- **Favourites:** run Tools > Backup Favourites in cb20, set the same backup folder in CB and run Tools > Restore Favourites there. Both add-ons use the same file name for the backup, so a backup of one overwrites a backup of the other in the same folder.
