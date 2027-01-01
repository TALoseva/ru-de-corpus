from pathlib import Path
import re

def remove_html(text):
    # Заменяем <br> на перенос строки
    text = re.sub(r'<br\s*/?>', '\n', text)
    # Заменяем <p> на двойной перенос
    text = re.sub(r'<p[^>]*>', '\n\n', text)
    text = re.sub(r'</p>', '\n\n', text)
    # Удаляем все остальные теги
    text = re.sub(r'<[^>]+>', '', text)
    # Заменяем HTML-сущности
    text = text.replace('&nbsp;', ' ')
    text = text.replace('&lt;', '<')
    text = text.replace('&gt;', '>')
    text = text.replace('&amp;', '&')
    # Убираем множественные переносы
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

# Обрабатываем только русские файлы в processed
for p in Path('data/processed/literary').rglob('*.ru.txt'):
    text = p.read_text(encoding='utf-8')
    if '<' in text[:1000]:  # Проверяем, есть ли теги в начале
        cleaned = remove_html(text)
        p.write_text(cleaned, encoding='utf-8')
        print(f'✅ Очищен: {p.name}')
