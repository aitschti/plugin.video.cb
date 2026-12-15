import sys
import os
import sqlite3
import xbmc
import xbmcvfs

ADDON_NAME = "plugin.video.cb"
DB_FAVOURITES_FILE = "favourites-cb.db"
DB_FAVOURITES = xbmcvfs.translatePath("special://profile/addon_data/%s/%s" % (ADDON_NAME, DB_FAVOURITES_FILE))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# xbmc.log(ADDON_NAME + ": " + str(sys.argv), 1)

def connect_favourites_db():
    "Connect to favourites database and create one, if it does not exist." 
    
    # The add-on data folder does not exist yet on a fresh install
    xbmcvfs.mkdirs(os.path.dirname(DB_FAVOURITES))
    db_con = sqlite3.connect(DB_FAVOURITES)
    c = db_con.cursor()
    try:
        c.execute("SELECT * FROM favourites;")
    except sqlite3.OperationalError:
        c.executescript("CREATE TABLE favourites (user primary key);")
    return db_con


def add_favourite(user):
    "Adds username to database. Remove first if already exists."

    db_con = connect_favourites_db()
    c = db_con.cursor()
    c.execute("DELETE FROM favourites WHERE user = ?", (user,))
    db_con.commit()
    try:
        c.execute("INSERT INTO favourites VALUES(?)", (user,))
        db_con.commit()
    except sqlite3.IntegrityError:
        pass


def remove_favourite(user):
    "Removes username from database."

    db_con = connect_favourites_db()
    c = db_con.cursor()
    try:
        c.execute("DELETE FROM favourites WHERE user = ?", (user,))
        db_con.commit()
    except sqlite3.IntegrityError:
        pass

def ctx_online_favourite(action, user):
    "Follows or unfollows a room with the connected online account."
    import xbmcgui
    import account
    from lang import L
    heading = L(30801, "Online favourites")
    acc = account.load()
    if not acc:
        return
    add = action == "add"
    ok = account.set_follow(acc["session_id"], user, add)
    if ok is None:
        # Remove the session, so the online items disappear until the account is connected again
        account.expire()
        xbmcgui.Dialog().ok(L(30800, "Online account"), L(30815, "The online account session has expired. Connect it again under Tools > Connect online account."))
        if in_online_list():
            xbmc.executebuiltin("Container.Update(plugin://%s/,replace)" % ADDON_NAME)
        else:
            xbmc.executebuiltin("Container.Refresh")
        return
    if not ok:
        xbmcgui.Dialog().notification(heading, L(30832, "The online favourite could not be changed."), xbmcgui.NOTIFICATION_ERROR, 4000)
        return
    xbmcgui.Dialog().notification(heading, (L(30830, "Added: {0}") if add else L(30831, "Removed: {0}")).format(user), xbmcgui.NOTIFICATION_INFO, 4000)
    # The counts follow the change at once (measured); refresh the online list to show it
    if in_online_list():
        xbmc.executebuiltin("Container.Refresh")


def in_online_list():
    return "account=favourites" in xbmc.getInfoLabel("Container.FolderPath")


if sys.argv[2]:
    cmd = sys.argv[2]
    if cmd == "ctx_online_favourite":
        ctx_online_favourite(sys.argv[3], sys.argv[4])
    if cmd == "account_connect":
        import account_server
        if account_server.connect_dialog():
            xbmc.executebuiltin("Container.Refresh")
    if cmd == "add_favourite":
        add_favourite(sys.argv[3])
    if cmd == "remove_favourite":
        remove_favourite(sys.argv[3])
        xbmc.executebuiltin("Container.Refresh")
