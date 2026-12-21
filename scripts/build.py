#!/usr/bin/env python3
"""Validate paper sources and generate repository documents and a static site."""

import argparse
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

from catalog import ROOT, ValidationError, load_catalog, validate_catalog
from schema import SchemaLoadError
from render import build_site, render_documents, view_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--check-data', action='store_true')
    modes.add_argument('--query-input', action='store_true', help='Stream validated catalog and vocabularies to the query CLI without building files')
    modes.add_argument('--check-repo', action='store_true')
    parser.add_argument('--allow-draft', action='store_true', help='Validate incomplete drafts with --check-data; cannot publish')
    parser.add_argument('--format', choices=('text', 'json'), default='text')
    parser.add_argument('--github-stars', action='store_true', help='Fetch GitHub stars for generated site data')
    parser.add_argument('--community-signals', action='store_true', help='Refresh GitHub stars and Hugging Face paper upvotes by arXiv ID')
    parser.add_argument('--signal-cache', type=Path, help='External dated community snapshot cache used during signal refresh')
    parser.add_argument('--out', type=Path, default=ROOT/'dist')
    parser.add_argument('--repository', default=json.loads((ROOT/'data/site.json').read_text())['repository'])
    args = parser.parse_args()
    if args.allow_draft and not args.check_data:
        parser.error('--allow-draft requires --check-data')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', args.repository):
        parser.error('--repository must be owner/name')
    catalog, vocabularies = load_catalog()
    try:
        errors = validate_catalog(catalog, vocabularies, allow_draft=args.allow_draft)
    except SchemaLoadError as exc:
        errors = [ValidationError('schema/', '', 'schema', str(exc), 'Check the YAML schema modules.')]
    if args.query_input:
        if errors:
            print(json.dumps([asdict(e) for e in errors], ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps({'catalog': catalog, 'vocabularies': vocabularies}, ensure_ascii=False, allow_nan=False))
        return 0
    if args.format == 'json':
        print(json.dumps([asdict(e) for e in errors], ensure_ascii=False, indent=2))
    else:
        for e in errors:
            print(f'{e.file}: {e.field} [{e.code}] {e.message} — {e.hint}')
    if errors:
        return 1
    if args.check_repo:
        stale = [str(path.relative_to(ROOT)) for path, content in render_documents(view_model(catalog, vocabularies, args.repository)).items()
                 if not path.exists() or path.read_text() != content]
        if stale:
            print('Generated documents out of date: '+', '.join(stale))
            return 1
    elif not args.check_data:
        if args.github_stars or args.community_signals:
            from stars import enrich_stars
            catalog = enrich_stars(catalog, os.getenv('GITHUB_TOKEN'), args.signal_cache, include_hf=args.community_signals)
        build_site(catalog, vocabularies, args.repository, args.out)
    if args.format == 'text':
        print(f"Validated {len(catalog['papers'])} papers.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
