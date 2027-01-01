"""Устойчивое чтение CSV-реестров (sources.csv, literary_works.csv), которые правятся в Excel / Google Таблицах.

Excel («CSV UTF-8») добавляет в начало файла BOM, а с русскими региональными настройками ставит разделитель «;».
Обычное чтение csv.DictReader(encoding='utf-8') в этом случае ломается: первое поле заголовка получает невидимый
символ («\\ufeffwork_id»), и поле «work_id» не находится.
"""
import csv


def read_csv_dicts(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        head = f.readline()
        f.seek(0)
        delimiter = max([',', ';', '\t'], key=head.count)
        return [{(k or '').strip(): v for k, v in row.items()} for row in csv.DictReader(f, delimiter=delimiter)]
