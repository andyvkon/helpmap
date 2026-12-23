"""Private SQLite inbox, with stdlib-only owner maintenance commands."""
import os
import sqlite3
import stat
import time
from contextlib import closing
from pathlib import Path

RETENTION = 90 * 86400
SCHEMA = """CREATE TABLE IF NOT EXISTS partnership_inbox(
 id INTEGER PRIMARY KEY AUTOINCREMENT, submission_id TEXT NOT NULL UNIQUE,
 name TEXT NOT NULL, organization TEXT NOT NULL, email TEXT NOT NULL,
 proposal TEXT NOT NULL, consent_version TEXT NOT NULL,
 fingerprint TEXT NOT NULL, created_at INTEGER NOT NULL, reviewed_at INTEGER
)"""


def private_path():
    value = os.environ.get("HELPMAP_PARTNERSHIP_DB", "")
    path = Path(value)
    if not value or not path.is_absolute() or path.name in {"data.db","preview.db"}:
        raise RuntimeError("Partnership storage not configured")
    # No symlinks, no web directories, no world-readable state; require private dedicated directory.
    if path.resolve() != path or "web" in path.parts:
        raise RuntimeError("Invalid partnership storage location")
    parent = path.parent.stat()
    if parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) != 0o700:
        raise RuntimeError("Partnership directory must be owned by the service and mode 0700")
    return path


def connect():
    path = private_path()
    st = path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != 0o600:
        raise RuntimeError("Invalid private partnership file permissions")
    conn = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA secure_delete=ON")
    return conn


def init_private_db():
    path = private_path()
    # Never overwrite existing data and never create the file from a web request.
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    with closing(connect()) as conn:
        conn.execute(SCHEMA)
        conn.execute("CREATE INDEX IF NOT EXISTS partnership_time ON partnership_inbox(created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS partnership_contact ON partnership_inbox(email,created_at)")
        conn.commit()
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Private partnership database integrity check failed")


def purge_expired(conn, now):
    return conn.execute("DELETE FROM partnership_inbox WHERE created_at<=?", (now-RETENTION,)).rowcount


def backup_empty():
    """One owner-only pre-activation copy; refuse to copy any real inquiry."""
    path = private_path()
    backup = path.with_name("before-activation-empty.sqlite")
    with closing(connect()) as source:
        # Serialize with API writes so the empty check and the backup have the
        # same data snapshot, while the destination is exclusively created.
        source.execute("BEGIN")
        if (source.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0] != 0 or
            source.execute("SELECT 1 FROM sqlite_sequence WHERE name='partnership_inbox'").fetchone()):
            raise RuntimeError("Refusing to back up nonempty private inbox")
        fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(backup)) as destination:
                source.backup(destination)
                if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or destination.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0]:
                    raise RuntimeError("Empty backup integrity check failed")
        except BaseException:
            backup.unlink(missing_ok=True)
            raise
    return backup


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=("init","purge","backup-empty","check"))
    args=parser.parse_args()
    if args.command=="init":
        init_private_db()
        print("Private partnership database initialized; integrity OK")
    elif args.command=="backup-empty":
        backup_empty()
        print("Private empty activation backup: integrity OK")
    elif args.command=="check":
        with closing(connect()) as conn:
            if conn.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise RuntimeError("Private partnership database integrity check failed")
        print("Private partnership database permissions and integrity OK")
    else:
        with closing(connect()) as conn,conn:
            conn.execute("BEGIN IMMEDIATE")
            count=purge_expired(conn,int(time.time()))
        print("Expired partnership submissions purged:",count)
