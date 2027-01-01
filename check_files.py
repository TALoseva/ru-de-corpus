import os

folder = "data/raw/literary"
print(f"Смотрим, что лежит в папке: {folder}")
print("-" * 30)

if os.path.exists(folder):
    files = os.listdir(folder)
    if not files:
        print("Папка пуста!")
    else:
        for f in files:
            # Выводим название файла и его реальный размер
            size = os.path.getsize(os.path.join(folder, f))
            print(f"Имя файла: '{f}' (Размер: {size} байт)")
else:
    print(f"❌ Папка {folder} вообще не существует по этому пути.")