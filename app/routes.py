from typing import Optional, List, Literal
from math import isfinite
from urllib.parse import urlsplit
from fastapi import APIRouter, Query, HTTPException, Depends, Header, Path
from app.db import get_conn
from app.security import require_admin
from app.resource_categories import LABELS, canonicalize

router = APIRouter()

# --- 1. ПОЛУЧЕНИЕ ДАННЫХ ДЛЯ КАРТЫ ---
@router.get('/v2/grants/')

def list_grants(
    q: Optional[str] = None,
    include_status: str = Query('published'),
    x_admin_token: str = Header(default="")
):
    allowed = {'draft', 'published'}
    statuses = [s.strip() for s in include_status.split(',') if s.strip() in allowed]

    if not statuses:
        statuses = ['published']

    if 'draft' in statuses:
        require_admin(x_admin_token)

    placeholders = ','.join('?' * len(statuses))

    sql = f'''
        SELECT id, title, summary, status, lat, lng, category, working_hours, weekly_service_hours, url, address, source_name, source_url, source_record_id, phone, city, state, zip, verification_date, imported_at
        FROM grants 
        WHERE status IN ({placeholders})
    '''
    params = list(statuses)
    
    if q:
        sql += ' AND (title LIKE ? OR summary LIKE ?)'
        like = f'%{q}%'
        params.extend([like, like])
    
    sql += ' ORDER BY id DESC'
    
    conn = get_conn()
    cursor = conn.execute(sql, params)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

# Bounded private moderation list; legacy public and write contracts remain unchanged.
@router.get('/v2/admin/resources')
def list_admin_resources(
    status: Literal['draft', 'published'] = 'draft',
    limit: int = Query(50, ge=1, le=200),
    before: Optional[str] = Query(None, pattern=r'^[1-9][0-9]{0,18}$'),
    q: Optional[str] = Query(None, max_length=200),
    _ = Depends(require_admin),
):
    if before is not None and int(before) > 2**63-1:
        raise HTTPException(422, 'Invalid resource cursor')
    where = 'status = ?'
    params = [status]
    if q:
        where += ' AND (title LIKE ? OR summary LIKE ?)'
        params += [f'%{q}%', f'%{q}%']
    conn = get_conn()
    try:
        # A consistent total and page within this request, not a cross-request snapshot.
        conn.execute('BEGIN')
        total = conn.execute('SELECT COUNT(*) FROM grants WHERE ' + where, params).fetchone()[0]
        if before is not None:
            where += ' AND id < ?'
            params.append(int(before))
        rows = conn.execute(
            'SELECT id, title, category, address, city, state, zip FROM grants WHERE '
            + where + ' ORDER BY id DESC LIMIT ?', [*params, limit + 1],
        ).fetchall()
        items = [dict(row) for row in rows[:limit]]
        # Decimal strings preserve the full SQLite ID domain in JavaScript.
        for row in items:
            row['id'] = str(row['id'])
        return {'items': items, 'total': total,
                'next_before': items[-1]['id'] if len(rows) > limit else None}
    finally:
        conn.close()


# --- 2. СОЗДАНИЕ НОВОЙ ТОЧКИ (ДЛЯ АДМИНКИ) ---
@router.post('/v2/grants/')
def create_grant(data: dict, _ = Depends(require_admin)): # Добавил защиту админом
    required = ['title', 'summary', 'category', 'lat', 'lng']
    if not all(k in data for k in required):
        raise HTTPException(status_code=400, detail=f"Missing fields: {required}")

    # Reject malformed manual entries before starting a write. Keep existing
    # authenticated explicit status behavior, but default newly entered rows to
    # draft. The separate reviewed bulk importer remains unchanged.
    if (not isinstance(data['title'], str) or not data['title'].strip()
            or not isinstance(data['summary'], str)
            or not isinstance(data['category'], str)
            or any(data.get(k) is not None and not isinstance(data[k], str)
                   for k in ('working_hours', 'url', 'address'))):
        raise HTTPException(422, "Invalid resource text")
    category = canonicalize(data['category'])
    status = data.get('status', 'draft')
    if category not in LABELS or not isinstance(status, str) or status not in ('draft', 'published'):
        raise HTTPException(422, "Invalid resource category or status")
    if any(isinstance(data[k], bool) or not isinstance(data[k], (int, float, str)) for k in ('lat', 'lng')):
        raise HTTPException(422, "Invalid coordinates")
    try:
        lat, lng = float(data['lat']), float(data['lng'])
    except (ValueError, OverflowError, TypeError):
        raise HTTPException(422, "Invalid coordinates")
    if not (isfinite(lat) and isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180 and (lat != 0 or lng != 0)):
        raise HTTPException(422, "Invalid coordinates")
    url = data.get('url')
    if url is not None:
        url = url.strip()
    if url:
        try:
            parsed = urlsplit(url)
            # Accessing port validates malformed/out-of-range explicit ports.
            _port = parsed.port
            valid = (parsed.scheme.lower() in ('http', 'https') and parsed.hostname
                     and parsed.username is None and parsed.password is None
                     and not any(ch.isspace() or ord(ch) < 32 for ch in url))
        except ValueError:
            valid = False
        if not valid:
            raise HTTPException(422, "Invalid website URL")

    
    conn = get_conn(); cur = conn.cursor()
    cur.execute(
        '''INSERT INTO grants (title, summary, status, lat, lng, category, working_hours, url, address) 
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (data['title'].strip(), data['summary'], status, lat, lng,
         category, data.get('working_hours'), url, data.get('address'))
    )
    new_id = cur.lastrowid
    conn.commit(); conn.close()
    return {'ok': True, 'id': new_id}

# --- 3. УПРАВЛЕНИЕ СТАТУСОМ (ДЛЯ МОДЕРАЦИИ) ---
@router.patch('/v2/grants/{id}/publish')
def publish_grant(id: int = Path(gt=0, le=2**63-1), _ = Depends(require_admin)):
    conn = get_conn(); cur = conn.cursor()
    cur.execute('UPDATE grants SET status = "published" WHERE id = ?', (id,))
    conn.commit(); conn.close()
    return {'ok': True}

@router.patch('/v2/grants/{id}/unpublish')
def unpublish_grant(id: int = Path(gt=0, le=2**63-1), _ = Depends(require_admin)):
    conn = get_conn(); cur = conn.cursor()
    cur.execute('UPDATE grants SET status = "draft" WHERE id = ?', (id,))
    conn.commit(); conn.close()
    return {'ok': True}

from app.staging_review_import import router as staging_review_router
router.include_router(staging_review_router)
