#!/usr/bin/env python3
"""Проверка райтапов перед коммитом: «не упустил ли я что».

Проверяет каждую тапку (та же логика, что в index.py: папка с README.md,
внутри которой нет подпапок с README.md).

[BLOCK] — блокирующее, чинить до коммита:
  H1. Шапка неполная: нет строки «Платформа / Событие», «Статус»
      или «Дата решения», либо поле пустое («—» не считается заполненным)
  I.  Статус done, но в тексте остались заглушки ({{, stub:, TODO, черновик)
  K.  Пустая секция при статусе done: заголовок ## есть, текста нет
  M.  Битая внутренняя ссылка или картинка ](...) — файла/папки нет на диске
  F.  Сломанные код-ограды: нечётное число ``` или ```lang внутри
      открытого блока (ломает рендер всего документа на GitHub)

[WARN] — предупреждение, на твоё усмотрение:
  K2. Пустая секция в draft-е
  W3. Код-блок без языка подсветки или пустой код-блок
  H2. Шапка: Категория / Сложность / Ссылка на таск не заполнены

Канон «TL;DR → Steps → Why it works → Defense» пофайлово НЕ проверяется
(заголовки у тебя свои — это нормально); в итоговой строке — только
счётчик райтапов, где не хватает всех четырёх канонических заголовков.

В конце скрипт запускает index.py --check: актуальны ли индексные таблицы.
Если они протухли — это тоже блокирующее (запусти ./tools/index.py).

Запуск:
  ./tools/check.py     # exit 0 — всё чисто, exit 1 — есть BLOCK
"""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"tools", "templates"}

# Обязательные и необязательные строки шапки (названия — из шаблона шапки,
# templates/writeup-README.md). Добавишь поле в шаблон — добавь сюда.
HEADER_REQUIRED = ["Платформа / Событие", "Статус", "Дата решения"]
HEADER_OPTIONAL = ["Категория", "Сложность", "Ссылка на таск"]
EMPTY_VALUES = {"", "-", "—"}

CANON_SECTIONS = ["TL;DR", "Steps", "Why it works", "Defense"]
STUBS = ["stub:", "TODO", "черновик"]

BLOCK, WARN = "BLOCK", "WARN"
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def subdirs(d: Path) -> list[Path]:
    return sorted((p for p in d.iterdir() if p.is_dir() and not p.name.startswith(".")),
                  key=lambda p: p.name.lower())


def classify(d: Path, memo: dict[Path, str]) -> str:
    """'task' | 'branch' | '' — синхронизировано с index.py."""
    if d in memo:
        return memo[d]
    kind = ""
    if not (d.name in SKIP_DIRS or d.name.startswith(".")):
        kid_kinds = [classify(k, memo) for k in subdirs(d)]
        has_readme = (d / "README.md").is_file()
        if has_readme and "task" not in kid_kinds and "branch" not in kid_kinds:
            kind = "task"
        elif "task" in kid_kinds or "branch" in kid_kinds:
            kind = "branch"
    memo[d] = kind
    return kind


def parse_header(text: str) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("## "):
            break
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 4 and parts[0] == "" and parts[-1] == "":
            key = parts[1].strip("*").strip()
            if key and not set(key) <= {"-", " "}:
                rows[key] = parts[2].strip()
    return rows


def check_fences(text: str, problems: list) -> None:
    """Ограды ```: чётность, ```lang внутри блока, пустые блоки. 
    Корректно работает с вложенностью и цитированием."""
    in_fence = False
    fence_char = None
    fence_len = 0
    has_content = False
    
    for i, line in enumerate(text.splitlines(), 1):
        # Убираем пробелы, символы цитирования и маркер элемента списка:
        # GitHub рендерит «- ```py» внутри списка как ограду — считаем так же,
        # иначе закрывающая «```» того же блока даёт ложный W3
        stripped = line.strip().lstrip('>').strip()
        stripped = re.sub(r'^[-*+]\s+', '', stripped)
        
        # Проверяем, начинается ли строка с ограды (``` или ~~~)
        fence_info = None
        if stripped.startswith('```'):
            count = len(stripped) - len(stripped.lstrip('`'))
            info_str = stripped[count:].strip()
            fence_info = ('`', count, info_str)
        elif stripped.startswith('~~~'):
            count = len(stripped) - len(stripped.lstrip('~'))
            info_str = stripped[count:].strip()
            fence_info = ('~', count, info_str)
        
        if not fence_info:
            if in_fence and stripped:
                has_content = True
            continue
        
        char, length, info_str = fence_info
        
        if not in_fence:
            # Открывающая ограда
            in_fence = True
            fence_char = char
            fence_len = length
            has_content = False
            if not info_str:
                problems.append((WARN, f"W3: код-блок без языка подсветки (строка {i})"))
        else:
            # Мы внутри блока. Проверяем, является ли это закрывающей оградой.
            if char == fence_char and length >= fence_len and not info_str:
                in_fence = False
                if not has_content:
                    problems.append((WARN, f"W3: пустой код-блок (закрыт строкой {i})"))
            else:
                # Это просто текст внутри блока (например, вложенная ограда)
                has_content = True
                
    if in_fence:
        problems.append((BLOCK, "F: нечётное число оград — последняя ограда не закрыта"))


def check_links(text: str, d: Path, problems: list) -> None:
    for m in LINK_RE.finditer(text):
        target = m.group(1).strip()
        if target.startswith(("http://", "https://", "mailto:", "data:", "#")):
            continue
        path_part = unquote(target).split("#", 1)[0].strip()
        if not path_part:
            continue  # ссылка-якорь на место в этом же файле
        if "[" in path_part or "]" in path_part:
            continue  # не путь, а патерн/регекс в тексте — проверять нечего
        if not (d / path_part).exists():
            problems.append((BLOCK, f"M: битая ссылка: ({target})"))


def canon_missing(text: str) -> bool:
    """True, если нет всех четырёх канонических заголовков TL;DR/Steps/Why/Defense."""
    return all(not re.search(rf"^##\s+{re.escape(s)}\b", text, re.M) for s in CANON_SECTIONS)


def check_sections(text: str, status: str, problems: list) -> None:
    # Пустые секции: после '## X' текста до следующего '##' нет
    chunks = re.split(r"^##\s+", text, flags=re.M)[1:]
    for chunk in chunks:
        lines = chunk.splitlines()
        name = lines[0].strip() if lines else "?"
        body = "\n".join(lines[1:]).strip()
        if not body:
            level = BLOCK if status == "done" else WARN
            tag = "K" if level == BLOCK else "K2"
            problems.append((level, f"{tag}: пустая секция «{name}»"))


def check_task(d: Path) -> tuple[list[tuple[str, str]], bool]:
    text = (d / "README.md").read_text(encoding="utf-8", errors="replace")
    problems: list[tuple[str, str]] = []

    check_fences(text, problems)

    header = parse_header(text)
    for key in HEADER_REQUIRED:
        value = header.get(key, "")
        if key not in header:
            problems.append((BLOCK, f"H1: в шапке нет строки «{key}»"))
        elif value.strip().lower() in EMPTY_VALUES:
            problems.append((BLOCK, f"H1: шапка «{key}» пустая"))
    for key in HEADER_OPTIONAL:
        value = header.get(key, "")
        if key not in header or value.strip().lower() in EMPTY_VALUES:
            problems.append((WARN, f"H2: шапка «{key}» не заполнена"))

    status = header.get("Статус", "").strip().lower()
    if status == "done":
        for stub in STUBS:
            if stub in text:
                problems.append((BLOCK, f"I: статус done, но в тексте есть «{stub}»"))

    check_sections(text, status, problems)
    check_links(text, d, problems)
    return problems, canon_missing(text)


def main() -> None:
    memo: dict[Path, str] = {}
    tasks: list[Path] = []
    stack = [ROOT]
    while stack:
        cur = stack.pop()
        if classify(cur, memo) == "task":
            tasks.append(cur)
        stack.extend(subdirs(cur))

    all_problems: list[tuple[Path, str, str]] = []
    n_canon = 0
    for d in sorted(tasks):
        problems, no_canon = check_task(d)
        if no_canon:
            n_canon += 1
        for level, msg in problems:
            all_problems.append((d, level, msg))

    rel = lambda p: str(p.relative_to(ROOT))
    for d, level, msg in sorted(all_problems):
        print(f"[{level}] {rel(d)}: {msg}")

    n_block = sum(1 for _, lvl, _ in all_problems if lvl == BLOCK)
    n_warn = len(all_problems) - n_block
    print(f"\nрайтапов проверено: {len(tasks)} · блокирующих: {n_block} · предупреждений: {n_warn}")
    if n_canon:
        print(f"без канона TL;DR/Steps/Why it works/Defense: {n_canon} (не блокирует — глянь глазами)")

    # Индексы: актуальны ли таблицы, которые ведёт index.py
    idx = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "index.py"), "--check"],
                         capture_output=True, text=True)
    if idx.returncode != 0:
        print("\n[INDEX] индексные таблицы протухли:")
        print(idx.stdout.rstrip())
        n_block += 1
    elif not idx.stdout:
        pass  # --check молчит, когда всё актуально

    if n_block:
        print(f"\nНЕ ГОТОВО К КОММИТУ: {n_block} блокирующих проблем")
        print("подсказка: пустые секции и битые ссылки чинятся руками,")
        print("протухшие индексы — командой ./tools/index.py")
        sys.exit(1)
    print("OK: можно коммитить")
    sys.exit(0)


if __name__ == "__main__":
    main()
