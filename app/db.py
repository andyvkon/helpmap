import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / 'data' / 'data.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_columns(conn):
    """Add HelpMap ingestion metadata without breaking existing databases."""
    existing = {row[1] for row in conn.execute('PRAGMA table_info(grants)').fetchall()}
    additions = {
        'weekly_service_hours': 'REAL',
        'source_name': 'TEXT',
        'source_url': 'TEXT',
        'source_record_id': 'TEXT',
        'phone': 'TEXT',
        'city': 'TEXT',
        'county_geoid': 'TEXT',
        'state': 'TEXT',
        'zip': 'TEXT',
        'verification_date': 'TEXT',
        'imported_at': 'TEXT',
    }
    for name, sql_type in additions.items():
        if name not in existing:
            conn.execute(f'ALTER TABLE grants ADD COLUMN {name} {sql_type}')


def ensure_feedback_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS resource_feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        submission_id TEXT UNIQUE NOT NULL,
        resource_id INTEGER NOT NULL REFERENCES grants(id),
        accurate INTEGER NOT NULL CHECK (accurate IN (0,1)),
        reasons TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        created_at INTEGER NOT NULL,
        reviewed_at INTEGER
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_time ON resource_feedback(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_resource_time ON resource_feedback(resource_id,created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_review ON resource_feedback(reviewed_at,id)")


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS grants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        summary TEXT,
        status TEXT CHECK(status IN ("draft","published")) NOT NULL DEFAULT "draft",
        lat REAL,
        lng REAL,
        category TEXT NOT NULL,
        working_hours TEXT,
        weekly_service_hours REAL,
        url TEXT,
        address TEXT,
        source_name TEXT,
        source_url TEXT,
        source_record_id TEXT,
        phone TEXT,
        city TEXT,
        county_geoid TEXT,
        state TEXT,
        zip TEXT,
        verification_date TEXT,
        imported_at TEXT
    )''')
    _ensure_columns(conn)
    cur.execute('''CREATE TABLE IF NOT EXISTS resource_source_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        resource_id INTEGER NOT NULL,
        source_name TEXT NOT NULL,
        source_record_id TEXT NOT NULL,
        raw_data TEXT,
        needs_review INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (resource_id) REFERENCES grants(id),
        UNIQUE (source_name, source_record_id)
    )''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_grants_status ON grants(status)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_grants_status_lat ON grants(status, lat)')
    # Match the normalized state equality used by exact-state pages and
    # bounded staging fingerprint scans; leave existing geo indexes intact.
    cur.execute('CREATE INDEX IF NOT EXISTS idx_grants_status_state_lat ON grants(status, upper(trim(state)), lat)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_grants_source_record ON grants(source_name, source_record_id)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_grants_title_address ON grants(title, address)')
    ensure_feedback_schema(conn)
    conn.commit()
    conn.close()

