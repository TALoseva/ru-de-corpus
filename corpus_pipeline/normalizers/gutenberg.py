"""
Удаление шапок/подвалов Project Gutenberg и склейка жёстких переносов строк.

ИСПРАВЛЕНО по сравнению с исходной версией:
  * Строки «Title|Author|Language|Copyright...» раньше удалялись ПО ВСЕЙ КНИГЕ (в том числе абзацы, начинающиеся
    со слова Language/Title). Теперь — только в шапке файла, если маркера START нет (первые 40 строк);
  * склейка переносов: раньше склеивались лишь строки, где следующая начинается со строчной буквы. В немецком
    с большой буквы пишутся существительные, поэтому переносы перед ними не склеивались. Теперь абзац склеивается,
    если он выглядит как «жёстко перенесённый» (строки примерно одной длины), а диалоги и стихи остаются построчными;
  * склейка через пустую строку (когда каждая строка текста — отдельный «абзац», как в присланном файле Достоевского):
    склеиваем только если предыдущий блок длинный, не заканчивается знаком конца фразы, а следующий начинается со строчной;
  * в набор знаков конца фразы добавлены немецкие кавычки “ ” и ’.
"""
import re
import statistics


class GutenbergNormalizer:
    START = re.compile(r'\*{3,}\s*START OF.*?PROJECT GUTENBERG.*?\*{3,}', re.IGNORECASE | re.DOTALL)
    END = re.compile(r'\*{3,}\s*END OF.*?PROJECT GUTENBERG.*?\*{3,}', re.IGNORECASE | re.DOTALL)
    METADATA = re.compile(r'^(Title|Author|Translator|Release date|Language|Produced by|Copyright)\b.*$',
                          re.MULTILINE | re.IGNORECASE)
    _TERMINAL = re.compile(r'[.!?…:;"»“”’\)\]—]\s*$')
    _LOWER_START = re.compile(r'[a-zäöüßа-яё]')

    def __init__(self, join_soft_wraps=True, join_across_blank_lines=True, header_lines=40):
        self.join_soft_wraps = join_soft_wraps
        self.join_across_blank_lines = join_across_blank_lines
        self.header_lines = header_lines

    def normalize(self, text: str) -> str:
        if not text:
            return text

        # 1. Шапка и подвал
        start = self.START.search(text)
        if start:
            text = text[start.end():]
        else:
            # маркера нет: метаданные чистим только в самом начале файла
            lines = text.split('\n')
            head = self.METADATA.sub('', '\n'.join(lines[: self.header_lines]))
            text = head + '\n' + '\n'.join(lines[self.header_lines:])
        end = self.END.search(text)
        if end:
            text = text[: end.start()]

        # 2. Склейка жёстких переносов
        if self.join_soft_wraps:
            text = self._join_hard_wraps(text)
        if self.join_across_blank_lines:
            text = self._join_blocks(text)

        return re.sub(r'\n{3,}', '\n\n', text).strip()

    # --------------------------------------------------------------- helpers
    def _join_hard_wraps(self, text: str) -> str:
        """Абзац = блок строк без пустых строк. Если строки примерно одной длины — это жёсткий перенос, склеиваем."""
        out = []
        for block in re.split(r'\n\s*\n', text):
            lines = [ln.strip() for ln in block.split('\n') if ln.strip()]
            if len(lines) <= 2 or not self._looks_hard_wrapped(lines):
                out.append('\n'.join(lines))
            else:
                out.append(' '.join(lines))
        return '\n\n'.join(out)

    @staticmethod
    def _looks_hard_wrapped(lines) -> bool:
        body = [len(ln) for ln in lines[:-1]]            # последняя строка абзаца обычно короче
        if len(body) < 2:
            return False
        longest = max(body)
        if longest < 40 or longest > 120:
            return False
        # почти все строки (кроме последней) близки к максимальной ширине
        near = sum(1 for n in body if n >= 0.7 * longest)
        dash_dialogue = sum(1 for ln in lines if ln.startswith(('—', '-', '–')))
        return near / len(body) >= 0.8 and dash_dialogue <= len(lines) // 3

    def _join_blocks(self, text: str) -> str:
        blocks = text.split('\n\n')
        out = []
        for blk in blocks:
            if (out and '\n' not in out[-1] and len(out[-1]) >= 40
                    and not self._TERMINAL.search(out[-1])
                    and '\n' not in blk and self._LOWER_START.match(blk)):
                out[-1] = out[-1] + ' ' + blk
            else:
                out.append(blk)
        return '\n\n'.join(out)
