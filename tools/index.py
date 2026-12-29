#!/usr/bin/env python3
"""Индексирование: генерирует README для всех папок-контейнеров и корневой дашборд.

В коде нет ни одного имени платформы, ивента или категории. Вместо списков —
два структурных правила:

  ТАПКА     = папка, где есть README.md и нет подпапок с README.md
              (материалы типа files/, source/ без README не мешают)
  КОНТЕЙНЕР = папка, у которой есть тапки среди прямых детей или глубже

Скрипт обходит весь репозиторий (кроме tools/ и templates/) и в каждом
контейнере перезаписывает только блок между маркерами:

  <!-- INDEX:START --> ... <!-- INDEX:END -->

Всё вне маркеров (заголовки, описания) не трогается. Если README.md у
контейнера нет — создаётся заготовка «# <имя папки>» + блок. Если README
есть, но маркеров в нём нет — файл пропускается с предупреждением
(считаем его ручным текстом, например это чья-то тапка).

Корневой README — особый случай: в нём собираются таблицы детей events/
и platforms/ (два корневых каталога — конвенция репо, CHECKLIST п.15).

Запуск:
  ./tools/index.py           # записать/обновить все индексы
  ./tools/index.py --check   # только проверить актуальность (использует check.py)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START = "<!-- INDEX:START -->"
END = "<!-- INDEX:END -->"

# Служебные каталоги репо — каркас, контент там не ищем.
SKIP_DIRS = {"tools", "templates"}

# Порядок столбцов и подписи — всё, что можно поменять без правки логики.
COL_GROUP = "Раздел"
COL_TASK = "Задача"
COL_DONE = "done"
COL_DRAFT = "draft"


def subdirs(d: Path) -> list[Path]:
    return sorted((p for p in d.iterdir() if p.is_dir() and not p.name.startswith(".")),
                  key=lambda p: p.name.lower())


def classify(d: Path, memo: dict[Path, str]) -> str:
    """Возвращает 'task' | 'branch' | '' для папки (с memo-кэшем)."""
    if d in memo:
        return memo[d]
    kind = ""
    if not (d.name in SKIP_DIRS or d.name.startswith(".")):
        kid_kinds = [classify(k, memo) for k in subdirs(d)]
        has_readme = (d / "README.md").is_file()
        if has_readme and "task" not in kid_kinds and "branch" not in kid_kinds:
            kind = "task"            # тапка: README есть, вложенных тапок нет
        elif "task" in kid_kinds or "branch" in kid_kinds:
            kind = "branch"          # контейнер: где-то глубже есть тапки
    memo[d] = kind
    return kind


def header_of(d: Path) -> dict[str, str]:
    """Разбирает шапку-таблицу README тапки в словарь («Статус» -> «done»)."""
    rows: dict[str, str] = {}
    for line in (d / "README.md").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            break  # шапка всегда до первого заголовка секции
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 4 and parts[0] == "" and parts[-1] == "":
            key = parts[1].strip("*").strip()
            if key and not set(key) <= {"-", " "}:
                rows[key] = parts[2].strip()
    return rows


def task_title(d: Path) -> str:
    """Название тапки = первый заголовок '# ...' из README (или имя папки)."""
    for line in (d / "README.md").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            if title:
                return md_escape(title)
    return md_escape(d.name)


def md_escape(text: str) -> str:
    for ch, rep in (("\\", "\\\\"), ("[", "\\["), ("]", "\\]"), ("|", "\\|")):
        text = text.replace(ch, rep)
    return text


def collect_tasks(d: Path, memo: dict, acc: list[Path]) -> None:
    for k in subdirs(d):
        kind = classify(k, memo)
        if kind == "task":
            acc.append(k)
        elif kind == "branch":
            collect_tasks(k, memo, acc)


def totals(d: Path, memo: dict) -> tuple[int, int]:
    """(done, draft) по всем тапкам поддерева; тапка без шапки не считается."""
    tasks: list[Path] = []
    collect_tasks(d, memo, tasks)
    done = draft = 0
    for t in tasks:
        status = header_of(t).get("Статус", "").strip().lower()
        if status == "done":
            done += 1
        elif status == "draft":
            draft += 1
    return done, draft


def totals_line(d: Path, memo: dict) -> str:
    done, draft = totals(d, memo)
    line = f"done: {done}/{done + draft}"
    if draft:
        line += f" · draft: {draft}"
    return line


def branch_table(d: Path, memo: dict, base: Path) -> list[str]:
    """Таблица детей-контейнеров: | Раздел | done | draft |."""
    kids = [k for k in subdirs(d) if classify(k, memo) == "branch"]
    if not kids:
        return []
    lines = [f"| {COL_GROUP} | {COL_DONE} | {COL_DRAFT} |", "|---|---|---|"]
    for k in kids:
        done, draft = totals(k, memo)
        rel_path = k.relative_to(base)
        lines.append(f"| [{md_escape(k.name)}/]({rel_path}/) | {done}/{done + draft} | "
                     f"{draft if draft else '—'} |")
    return lines


def tasks_table(d: Path, memo: dict, base: Path) -> list[str]:
    """Таблица прямых детей-тапок: | Задача | Статус |."""
    tasks = [k for k in subdirs(d) if classify(k, memo) == "task"]
    if not tasks:
        return []
    lines = [f"| {COL_TASK} | Статус |", "|---|---|"]
    for t in tasks:
        status = header_of(t).get("Статус", "—").strip() or "—"
        rel_path = t.relative_to(base)
        lines.append(f"| [{task_title(t)}]({rel_path}/) | {status} |")
    return lines


def block_for(d: Path, memo: dict, is_root: bool) -> list[str]:
    lines: list[str] = []
    if is_root:
        # Дашборд: две секции по корневым каталогам. Названия секций —
        # единственные «контентные» слова в скрипте, правь свободно.
        for name, title in (("events", "События"), ("platforms", "Платформы")):
            sub = ROOT / name
            if sub.is_dir() and classify(sub, memo) == "branch":
                lines.append(f"## {title}")
                lines.append(totals_line(sub, memo))
                lines.append("")
                lines += branch_table(sub, memo, ROOT)  # база = ROOT для корневого README
                lines.append("")
        return lines
    lines.append(totals_line(d, memo))
    lines.append("")
    lines += branch_table(d, memo, d)  # база = d для обычных контейнеров
    lines += tasks_table(d, memo, d)   # база = d для обычных контейнеров
    return lines


def render_block(lines: list[str]) -> str:
    body = "\n".join(lines).rstrip() or " "
    return f"{START}\n{body}\n{END}\n"


def update_readme(d: Path, memo: dict, is_root: bool, report: dict, write: bool) -> str | None:
    """Возвращает 'created' | 'updated' | 'skip' | None (None — уже актуален)."""
    readme = d / "README.md"
    block = render_block(block_for(d, memo, is_root))
    if readme.is_file():
        old = readme.read_text(encoding="utf-8", errors="replace")
        if START not in old or END not in old:
            report["skip"].append(d)
            return "skip"
        pre = old.split(START, 1)[0]
        post = old.split(END, 1)[1]
        # block уже заканчивается END\n; нормализуем стыки, чтобы второй
        # запуск не вносил изменений
        new = pre + block.rstrip("\n") + "\n" + post.lstrip("\n")
        if new == old:
            return None
        if write:
            readme.write_text(new, encoding="utf-8")
        return "updated"
    new = f"# {d.name}\n\n{block}"
    if write:
        readme.write_text(new, encoding="utf-8")
    return "created"


def run(write: bool) -> int:
    memo: dict[Path, str] = {}
    report = {"created": [], "updated": [], "skip": []}

    stack = [ROOT]
    while stack:
        cur = stack.pop()
        if classify(cur, memo) != "branch":
            continue
        status = update_readme(cur, memo, cur == ROOT, report, write)
        if status in ("created", "updated"):
            report[status].append(cur)
        # детей обходим всегда: пропуск README родителя не отменяет индексы детей
        stack.extend(subdirs(cur))

    rel = lambda p: str(p.relative_to(ROOT))
    show = lambda d: "README.md (корень)" if d == ROOT else f"{rel(d)}/README.md"

    if write:
        print(f"создано: {len(report['created'])} · обновлено: {len(report['updated'])}")
        for d in report["skip"]:
            print(f"пропущен (нет маркеров {START}...{END}): {show(d)}")
            print("  — это ручной README: добавь маркеры или оставь как есть")
        return 0

    # --check: created/updated означают «текст отличается», т.е. индекс устарел
    stale = sorted(report["created"] + report["updated"])
    for d in report["skip"]:
        print(f"не ведётся (нет маркеров {START}): {show(d)}")
    if stale:
        for d in stale:
            print(f"индекс устарел: {show(d)}")
        print(f"итого устаревших: {len(stale)} — запусти ./tools/index.py")
        return 1
    return 0


def main() -> None:
    if "--check" in sys.argv[1:]:
        sys.exit(run(write=False))
    if len(sys.argv) > 1 and sys.argv[1] not in ("--check",):
        print(__doc__)
        sys.exit(1)
    sys.exit(run(write=True))


if __name__ == "__main__":
    main()
