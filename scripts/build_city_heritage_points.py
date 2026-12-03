"""Join city coordinates to the corresponding ЕГРОКН release; add sourced identified sites."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import geopandas as gpd
from shapely.geometry import Polygon
from pyproj import Transformer

from scripts.plot_pokrova_boundaries import MSK60

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/processed'
ARCHIVE = (Path.home() / 'Загрузки/Культурное наследие Пскова/08 Карты и данные'
           / 'Справочные выгрузки/data-70-structure-16.csv(1).zip')
CATEGORIES = {'Федерального значения': 'federal', 'Регионального значения': 'regional'}


def feature(p, coordinates):
    x, y = coordinates
    if not (28.1 < x < 28.6 and 57.65 < y < 58.0):
        raise ValueError(f'Точка вне обзорного охвата: {x}, {y}')
    return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [x, y]}, 'properties': p}


def registered(archive):
    summary = json.loads((DATA / 'egrokn_release_summary.json').read_text())
    with archive.open('rb') as src:
        if hashlib.file_digest(src, 'sha256').hexdigest() != summary['sha256']:
            raise ValueError('Не тот выпуск ЕГРОКН для текущей городской выборки')
    with (DATA / 'egrokn_release_city.csv').open(encoding='utf-8-sig', newline='') as stream:
        city = {r['record_id']: r for r in csv.DictReader(stream)}
    if len(city) != len({r['registry_number'] for r in city.values()}) or len(city) != summary['city_registry_numbers']:
        raise ValueError('Некорректные уникальные идентификаторы городской выборки')
    selected = {}
    csv.field_size_limit(16 * 1024 * 1024)
    with ZipFile(archive) as z:
        member, = [name for name in z.namelist() if name.endswith('.csv')]
        with z.open(member) as binary, io.TextIOWrapper(binary, encoding='utf-8-sig', newline='') as stream:
            for r in csv.DictReader(stream):
                identifier = r['Id - идентификатор']
                if identifier not in city:
                    continue
                xy = city[identifier]
                number = r['Номер в реестре']
                if identifier in selected or number != xy['registry_number']:
                    raise ValueError(f'Несовпадение или повтор идентификаторов ЕГРОКН: {identifier}')
                selected[identifier] = feature(dict(
                    name=r['Объект'].strip(), address=(r['Полный адрес'] or r['Адрес постановки']).strip(),
                    status=CATEGORIES[r['Категория историко-культурного значения'].strip()],
                    source='Выгрузка ЕГРОКН, CSV датирован 30.11.2026', record_id=identifier, registry_number=number,
                    actual_flag=xy['actual_flag'], public_flag=xy['public_flag'], location_basis='Координаты ЕГРОКН',
                ), (float(xy['longitude']), float(xy['latitude'])))
    if set(selected) != set(city):
        raise ValueError(f'Отсутствуют строки ЕГРОКН: {sorted(set(city) - set(selected))}')
    return [selected[k] for k in sorted(selected)]


def identified():
    points = gpd.read_file(DATA / 'heritage.gpkg', layer='heritage_points_city').to_crs('EPSG:4326')
    legacy = {row['feature_id'].split(':')[-1]: row.geometry for _, row in points.iterrows()
              if row['status'] == 'identified'}
    evidence = (
        ('0a9b4660-4e2a-4cde-942e-016b88de0690',
         'Мемориальное родовое захоронение псковских купцов-староверов Хмелинских и Батовых',
         'Мироносицкое кладбище', 'Приказ Государственного комитета Псковской области по охране ОКН от 28.12.2016 № 564, приложение 2, п. 332'),
        ('9e7de212-e014-4195-9d29-4619b9c8a4e8',
         'Культурный слой Ансамбля Снетогорского монастыря',
         'ул. Снятная Гора, 1', 'Акт ГИКЭ от 07.06.2022 со ссылкой на приказ № 313 от 22.06.2021'),
        ('7a028d67-55e7-41dc-8307-9229775a61ba',
         'Ансамбль Спасо-Мирожского монастыря. Хозяйственный корпус',
         'Мирожский монастырь, юго-восточная часть территории', 'Приказ Комитета по охране ОКН Псковской области от 21.03.2022 № 238'),
    )
    for key, name, address, source in evidence:
        p = legacy[key]
        yield feature(dict(name=name, address=address, status='identified', source=source,
                           record_id=key, registry_number=None, location_basis='Точка слоя наследия проекта'), (p.x, p.y))
    polygon = Polygon([(1274267.93, 500831.21), (1274270.57, 500831.78),
                       (1274271.24, 500828.71), (1274268.60, 500828.13)])
    centroid = polygon.centroid
    coords = Transformer.from_crs(MSK60, 'EPSG:4326', always_xy=True).transform(centroid.x, centroid.y)
    yield feature(dict(name='Воинское захоронение Владимира Сергеевича Семенова',
                       address='ул. Аллейная, 14, Иоанно-Богословское кладбище', status='identified',
                       source='Приказ Комитета по охране ОКН Псковской области от 22.11.2021 № 662',
                       record_id='d5607b07-68e5-4c5e-80c8-edb2632d882a', registry_number=None,
                       location_basis='Центроид территории из координат приказа № 662'), coords)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', nargs='?', default=ARCHIVE, type=Path)
    parser.add_argument('--output', type=Path, default=DATA / 'city_heritage_points.geojson')
    args = parser.parse_args()
    features = registered(args.archive) + list(identified())
    counts = Counter(f['properties']['status'] for f in features)
    by_status = dict(sorted(counts.items()))
    collection = {'type': 'FeatureCollection', 'counts': by_status, 'features': features}
    with args.output.open('w', encoding='utf-8') as stream:
        stream.write(json.dumps({k: v for k, v in collection.items() if k != 'features'}, ensure_ascii=False)[:-1])
        stream.write(', "features": [\n')
        stream.write(',\n'.join(json.dumps(f, ensure_ascii=False) for f in features))
        stream.write('\n]}\n')
    print(by_status)


if __name__ == '__main__':
    main()
