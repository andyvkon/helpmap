"""Produce a private, read-only review queue; never create release decisions."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import re

from scripts.release_gate import assess, clean_url, fingerprint, read_rows, source_key, value
from scripts.stage_us_resources import CATEGORIES


def select(rows, county, categories, limit, as_of):
    groups = defaultdict(list)
    identities = Counter()
    for _, row in rows:
        identity = (*source_key(row), value(row, "source_record_id"), value(row, "category"))
        identities[identity] += 1
        category = value(row, "category")
        if value(row, "county_geoid") != county or value(row, "state") != "IL" or category not in categories:
            continue
        reasons = assess(row, None, None, as_of)
        if reasons != {"source_not_approved", "record_not_approved"}:
            continue
        groups[category].append((identity, row))
    queues = {}
    for category, items in sorted(groups.items()):
        unique = [row for identity, row in items if identities[identity] == 1]
        queues[category] = sorted(unique, key=lambda row: (
            # Surface working provider URLs before records backed only by an aggregator listing.
            not bool(clean_url(value(row, "application_url") or value(row, "url"))),
            value(row, "city").casefold(), value(row, "title").casefold(), fingerprint(row)
        ))[:limit]
    return queues


def render(queues, county, as_of):
    def link(row, field, label):
        url = clean_url(value(row, field))
        return (f'<a rel="noreferrer noopener" href="{escape(url, quote=True)}">{label}</a>'
                if url.startswith("https://") else "")

    parts = ['<!doctype html><html lang="en"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<meta name="referrer" content="no-referrer">',
             '<title>HelpMap pilot review queue</title>',
             '<style>body{margin:2rem auto;padding:0 1rem;max-width:78rem;font:16px system-ui;color:#14243a;background:#f4f7fa} '
             'header,article{background:white;padding:1rem 1.4rem;border:1px solid #aebdcb;border-radius:.6rem;margin:1rem 0} '
             'a{color:#125596}code{overflow-wrap:anywhere}h3{margin:.3rem 0}.tag{font-weight:bold}</style>',
             '<body><main><header><p class="tag">HELPMAP / INTERNAL QA</p><h1>Illinois pilot review queue</h1>',
             f'<p>County GEOID {escape(county)} · Staging date check {as_of.isoformat()} · '
             f'{sum(map(len, queues.values()))} shortlisted across {sum(bool(q) for q in queues.values())} categories.</p>',
             '<p><strong>Not approved for publication.</strong> Document source reuse rights separately. '
             'Confirm public address, contact, current program and intake, eligibility, and absence of sensitive data for each row.</p></header>']
    for category, rows in queues.items():
        parts.append(f"<h2>{escape(category)} ({len(rows)})</h2>")
        for row in rows:
            info = ", ".join(value(row, key) for key in ("address", "city", "state", "zip"))
            links = " · ".join(filter(None, (link(row, "source_url", "Listing source"),
                                           link(row, "url", "Provider site"),
                                           link(row, "application_url", "Intake page"))))
            parts.append(f"<article><h3>{escape(value(row, 'title'))}</h3>"
                         f"<p>{escape(info)} · {escape(value(row, 'phone') or 'No phone listed')}</p>"
                         f"<p>{escape(value(row, 'source_name'))}{' · ' + links if links else ''}</p>"
                         f"<p>{escape(value(row, 'summary'))}</p>"
                         f"<p><strong>Listed hours:</strong> {escape(value(row, 'working_hours') or 'Check with provider')}<br>"
                         f"<strong>Listed eligibility:</strong> {escape(value(row, 'eligibility') or 'Check with provider')}</p>"
                         f"<small><code>{fingerprint(row)}</code></small></article>")
    return "\n".join(parts) + "\n</main></body></html>\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging", type=Path)
    parser.add_argument("--county", default="17031")
    parser.add_argument("--categories", nargs="+", choices=sorted(CATEGORIES),
                        default=["clothing", "dental", "jobs", "legal", "medical", "utility"])
    parser.add_argument("--limit-per-category", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True, help="new private HTML file")
    args = parser.parse_args()
    if not re.fullmatch(r"17[0-9]{3}", args.county) or not 1 <= args.limit_per_category <= 20:
        parser.error("use an Illinois county GEOID and a per-category limit of 1–20")
    as_of = datetime.now(timezone.utc).date()
    queues = select(read_rows(args.staging), args.county, args.categories, args.limit_per_category, as_of)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(render(queues, args.county, as_of))
    print({key: len(rows) for key, rows in queues.items()})


if __name__ == "__main__":
    main()
