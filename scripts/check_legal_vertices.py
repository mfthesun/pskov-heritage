"""Сверка таблиц пяти приказов после antiword -m UTF-8.txt (файлы ID.txt)."""
import argparse
import csv
import re
from pathlib import Path

from shapely.geometry import Polygon


def read_points(text):
    points = []
    for line in text.splitlines():
        cells = [re.sub(r'\s', '', value).replace(',', '.') for value in line.strip('|').split('|')]
        if len(cells) == 3 and cells[0].isdigit() and all(re.fullmatch(r'\d+(?:\.\d+)?', value) for value in cells[1:]):
            points.append((int(cells[0]), float(cells[1]), float(cells[2])))
    return points


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('text_dir', type=Path)
    args = parser.parse_args()
    with Path('data/raw/pokrova_boundaries_msk60.csv').open() as source:
        baseline = [(int(r['point']), float(r['x_north_m']), float(r['y_east_m']))
                    for r in csv.DictReader(source) if r['area'] == 'TERR']
    rows = []
    for number in ('202', '065', '003', '0001', '0003'):
        points = read_points((args.text_dir / f'{number}.txt').read_text())
        if len(points) < 4 or points[0] != points[-1]:
            raise ValueError(f'{number}: контур неполон')
        if number in ('202', '065') and points != baseline:
            raise ValueError(f'{number}: расхождение с TERR')
        polygon = Polygon([(y, x) for _, x, y in points])
        print(number, len(points), round(polygon.area, 2), polygon.is_valid)
        rows.extend((number, i, *point) for i, point in enumerate(points, 1))
    with Path('data/processed/legal_source_vertices.csv').open('w', newline='') as output:
        writer = csv.writer(output, lineterminator='\n')
        writer.writerow(['download_id', 'vertex', 'point', 'x_north_m', 'y_east_m'])
        writer.writerows(rows)


if __name__ == '__main__':
    main()
