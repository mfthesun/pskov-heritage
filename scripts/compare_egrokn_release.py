"""Сравнить региональную выборку проекта с федеральной выгрузкой в ZIP."""
import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from scripts.prepare_heritage import PSKOKN, parse_map_point, read_boundary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--pskokn', type=Path, default=PSKOKN)
    args = parser.parse_args()
    csv.field_size_limit(16 * 1024 * 1024)
    key = 'Id - идентификатор'
    region = 'Псковская область'
    with (args.pskokn / 'egrokn_pskov.csv').open(encoding='utf-8-sig', newline='') as stream:
        prior = list(csv.DictReader(stream))
    baseline = {r[key]: r for r in prior}
    assert len(baseline) == len(prior)
    boundary = read_boundary(args.pskokn).geometry.union_all()
    current = {}
    city = set()
    national = 0
    with zipfile.ZipFile(args.archive) as archive:
        member, = [name for name in archive.namelist() if name.endswith('.csv')]
        with archive.open(member) as binary, io.TextIOWrapper(binary, encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            assert set(reader.fieldnames) == set(prior[0])
            for r in reader:
                national += 1
                point = parse_map_point(r['На карте'])
                in_city = point is not None and boundary.covers(point)
                if in_city:
                    city.add(r['Номер в реестре'])
                if r['Регион'] == region or r[key] in baseline or in_city:
                    if not r[key] or r[key] in current:
                        raise ValueError('Повтор или отсутствие ID записи')
                    current[r[key]] = r
    fields = Counter()
    changes = []
    for identifier in sorted(baseline.keys() | current.keys()):
        old, new = baseline.get(identifier), current.get(identifier)
        if old is None or new is None:
            action, changed = ('добавлена' if new else 'отсутствует'), []
        else:
            changed = [field for field in old if old[field] != new[field]]
            if not changed:
                continue
            fields.update(changed)
            action = 'изменена'
        changes.append([identifier, (new or old)['Номер в реестре'], action, ' | '.join(changed)])
    target = Path('data/processed')
    with (target / 'egrokn_release_changes.csv').open('w', newline='') as stream:
        w = csv.writer(stream, lineterminator='\n')
        w.writerow(['record_id', 'registry_number', 'change', 'fields'])
        w.writerows(changes)
    prior_numbers = {r['Номер в реестре'] for r in prior}
    current_numbers = {r['Номер в реестре'] for r in current.values()}
    prior_objects = {r['Номер в реестре']: r for r in prior}
    objects = {r['Номер в реестре']: r for r in current.values()}
    assert len(prior_objects) == len(prior) and len(objects) == len(current)
    with (target / 'egrokn_object_changes.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['registry_number', 'old_record_id', 'new_record_id', 'changed_fields'])
        for number in sorted(prior_numbers | current_numbers):
            old, new = prior_objects.get(number, {}), objects.get(number, {})
            fields_changed = [field for field in old if old[field] != new.get(field)]
            if fields_changed or not old:
                writer.writerow([number, old.get(key), new.get(key),
                                 ' | '.join(fields_changed) if old else 'новая запись'])
    old_city = {r['Номер в реестре'] for r in prior
                if (point := parse_map_point(r['На карте'])) is not None and boundary.covers(point)}
    city_rows = []
    for r in current.values():
        point = parse_map_point(r['На карте'])
        if point is not None and boundary.covers(point):
            city_rows.append([r[key], r['Номер в реестре'], point.x, point.y,
                              r['признак актуальности'], r['признак публичности']])
    with (target / 'egrokn_release_city.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['record_id', 'registry_number', 'longitude', 'latitude', 'actual_flag', 'public_flag'])
        writer.writerows(sorted(city_rows))
    with args.archive.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    stats = dict(archive=args.archive.name, sha256=digest, national_rows=national,
                 prior_rows=len(prior), added_numbers=len(current_numbers - prior_numbers),
                 removed_numbers=len(prior_numbers - current_numbers),
                 city_added=len(city - old_city), city_removed=len(old_city - city), selected_rows=len(current), city_registry_numbers=len(city),
                 region_rows=sum(r['Регион']==region for r in current.values()),
                 changes=dict(Counter(r[2] for r in changes)), fields=dict(fields))
    (target / 'egrokn_release_summary.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
