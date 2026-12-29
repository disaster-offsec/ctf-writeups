#!/usr/bin/env python3
"""Создаёт каркас нового райтапа из шаблонов.

Usage:
  ./tools/new_writeup.py <путь/до/тапки> "Название таска"

Путь — папка тапки относительно корня репо. Первый сегмент — events/ или
platforms/ (два корневых каталога репо, см. CHECKLIST п.15). Примеры:

  ./tools/new_writeup.py events/kubok-ctf-2026/web/01-new-task "Новый таск"
  ./tools/new_writeup.py platforms/portswigger/csrf/06-csrf-referrer-validation "CSRF where ..."
  ./tools/new_writeup.py platforms/hackthebox/machines/cohort "Cohort"

Создаёт:
  <путь>/README.md         — из templates/writeup-README.md
  <путь>/EXPLANATION.md    — из templates/writeup-EXPLANATION.md

Подстановки в шаблоне:
  {{TITLE}} — второй аргумент (символ | экранируется, чтобы не ломать таблицу)
  {{CLASS}} — второй сегмент пути (у platforms/* это всегда имя платформы,
              у events/* — имя события). Если хочешь красивое имя в шапке
              («PortSwigger Web Security Academy») — поправь руками, скрипт
              не хранит словарей красивых имён.
  {{DATE}}  — сегодня, формат дд.мм.гггг
"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / "templates"

# Каркас репо: два корневых каталога. Это конвенция структуры (CHECKLIST п.15),
# а не список контента — новые платформы и события под них подпадают сами.
ROOT_DIRS = {"events", "platforms"}


def die(msg: str) -> None:
    print(f"Ошибка: {msg}")
    sys.exit(1)


def normalize(raw: str) -> list[str]:
    """'\\events\\kubok-2026\\web\\' -> ['events', 'kubok-2026', 'web']."""
    p = raw.replace("\\", "/").strip().strip("/")
    parts = [seg for seg in p.split("/") if seg]
    if not parts:
        die("пустой путь. Пример: events/kubok-ctf-2026/web/01-task \"Название\"")
    if raw.startswith("/") or ".." in parts:
        die(f"путь должен быть относительным без '..': {raw}")
    if parts[0] not in ROOT_DIRS:
        die(f"первый сегмент должен быть {' или '.join(sorted(ROOT_DIRS))}, "
            f"получено: {parts[0]}/. Пример: events/kubok-ctf-2026/web/01-task")
    return parts


def fill(template_path: Path, title: str, cls: str) -> str:
    if not template_path.is_file() or template_path.stat().st_size == 0:
        die(f"шаблон {template_path} отсутствует или пуст")
    text = template_path.read_text(encoding="utf-8")
    today = date.today().strftime("%d.%m.%Y")
    return text.replace("{{TITLE}}", title) \
               .replace("{{CLASS}}", cls) \
               .replace("{{DATE}}", today)


def main() -> None:
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    parts = normalize(sys.argv[1])
    title = sys.argv[2].strip()
    if not title:
        die("название таска пустое")
    title = title.replace("|", "\\|")  # не ломаем шапку-таблицу

    target = ROOT.joinpath(*parts)
    readme = target / "README.md"
    if readme.exists():
        die(f"{readme} уже существует — не перезаписываю.")

    # {{CLASS}} = второй сегмент: имя события (events/...) или платформы (platforms/...)
    cls = parts[1]

    target.mkdir(parents=True, exist_ok=True)
    (target / "README.md").write_text(fill(TPL / "writeup-README.md", title, cls), encoding="utf-8")
    (target / "EXPLANATION.md").write_text(fill(TPL / "writeup-EXPLANATION.md", title, cls), encoding="utf-8")

    for f in (target / "README.md", target / "EXPLANATION.md"):
        if f.stat().st_size == 0:
            die(f"{f} получился пустым — подстановка шаблона сломалась")

    print(f"Создано: {target.relative_to(ROOT)}/README.md")
    print(f"Создано: {target.relative_to(ROOT)}/EXPLANATION.md")
    print()
    print("Дальше:")
    print("  1. Заполни README: TL;DR → Steps → Why it works → Defense, поправь шапку")
    print("     (Платформа, Категория, Сложность) и EXPLANATION.md (теория класса)")
    print("  2. Скрины и файлы задачи — рядом с README (fig1.png, exploit.py, ...)")
    print("  3. Когда райтап дописан — Статус draft → done, иначе числится черновиком")
    print("  4. ./tools/index.py    # обновить индексные таблицы")
    print("  5. ./tools/check.py    # проверить, что не забыл")
    print(f"  6. git add -A && git commit -m \"[{parts[1]}] суть\"")


if __name__ == "__main__":
    main()
