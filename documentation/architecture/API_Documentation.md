# Public API and review endpoints

Run `uvicorn main:app --host 127.0.0.1 --port 8000` with an environment-supplied `ADMIN_TOKEN`. Use `/docs` for the current OpenAPI schema.

| Method and route | Behavior |
|---|---|
| `GET /` | Opens the public resource search. |
| `GET /api/v2/resources/nearby` | Requires latitude/longitude, supports optional radius (positive, max 100 miles), canonical category or `all`, and bounded limit. Returns `total`, `truncated`, `resources`; only published rows. |
| `GET /api/v2/grants/` | Backward-compatible route; default published only. The new UI falls back to it lazily only if the bounded endpoint is unavailable with HTTP 404. |
| `GET /statistics` | Opens the coverage dashboard. Public view shows published counts. |
| `GET /api/v2/statistics?scope=review` | Requires valid `X-Admin-Token`. Response contains aggregates including drafts, not their locations or contact details. |
| Moderation mutations | Token required. Keep on a protected same-origin deployment, and do not expose the development admin surface to untrusted networks without a full authorization review. |

```bash
curl 'http://127.0.0.1:8000/api/v2/resources/nearby?lat=42.12&lng=-88.04&radius=10&category=food&limit=50'
```

Do not paste real administrative tokens into code, URLs, issue comments or screenshots. Public map counts describe records, not people served.
