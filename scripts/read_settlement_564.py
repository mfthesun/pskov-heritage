"""Извлечь точки приложения 1 приказа № 564 из 98-страничного PDF (258)."""
import argparse
import csv
import re
import subprocess
from pathlib import Path

from shapely.geometry import Polygon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    args = parser.parse_args()
    text = subprocess.check_output(['pdftotext', '-layout', '-f', '8', '-l', '16', args.pdf, '-']).decode()
    rows = []
    for page, block in enumerate(text.split('\f'), 8):
        for line in block.splitlines():
            match = re.fullmatch(r'\s*(\d+)\s+(\d+\.\d+)\s+(\d+\.\s*\d+)\s*', line)
            if match:
                number, north, east = match.groups()
                rows.append((page, int(number), float(north), float(east.replace(' ', ''))))
    assert [r[1] for r in rows] == [*range(1, 266), 1] and rows[0][2:] == rows[-1][2:]
    polygon = Polygon([(east, north) for _, _, north, east in rows])
    print(f'{len(rows)} строк, площадь {polygon.area:.2f} м², валидность {polygon.is_valid}')
    with Path('data/processed/settlement_564_msk60.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['pdf_page', 'point', 'x_north_m', 'y_east_m'])
        writer.writerows(rows)


if __name__ == '__main__':
    main()
