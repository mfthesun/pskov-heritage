"""Каталог двух нумерованных серий и точных копий в корне каталога выгрузки."""
import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    rows = []
    other = []
    for path in sorted(args.directory.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {'.pdf', '.doc', '.docx'}:
            continue
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        match = re.match(r'^(?:(\d{3})_Приказ|(\d{4})_([^_]+)_)', path.name)
        if match:
            portal, ministry, tag = match.groups()
            rows.append((portal or ministry, tag or 'pravo', path.suffix.lower(), digest))
        else:
            other.append(digest)
    aliases = Counter(other)
    with Path('data/processed/legal_download_manifest.csv').open('w', newline='') as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(['download_id', 'section', 'format', 'sha256', 'other_matching_files'])
        writer.writerows((*row, aliases[row[-1]]) for row in rows)


if __name__ == '__main__':
    main()
