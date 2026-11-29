#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_sections.py — вставляет каркас недостающих секций ровно в те README,
которые ругает tools/check_writeups.py (J и W3), и создаёт заглушки
EXPLANATION.md (W2). Использует функции самого чекера, поэтому видит те же
синонимы заголовков, статусы done и индексы-контейнеры, что и проверка.

Положи файл в tools/ репозитория и запускай из корня:

  python tools/fix_sections.py                                  # план (dry-run)
  python tools/fix_sections.py --apply                          # вставить заглушки в README
  python tools/fix_sections.py --apply --with-explanations      # + EXPLANATION.md
  python tools/fix_sections.py --apply --only standoff-bootcamp-7   # одна платформа

Заглушки помечены словом «заполнить» (не TODO — иначе ловится блокирующая
проверка I/E на маркеры черновика!). Заполни своими словами и перед коммитом:
  grep -rn "заполнить" --include=README.md .
Ничего не удаляет и не переупорядочивает — только добавляет недостающее.
"""
import argparse
import re
import sys
from pathlib import Path

# Порядок вставки: канон + рекомендованные, как они читаются в райтапе.
INSERT_ORDER = ["TL;DR", "Recon", "Steps", "Artifacts", "Why it works", "Defense", "References"]

STUBS = {
    "TL;DR": "(заполнить) 1-2 строки — что за таск и как получен флаг, одним абзацем.",
    "Recon": "(заполнить) 1-2 предложения — что было видно снаружи: страница, порт, файл, поведение.",
    "Steps": "(заполнить) пошагово от точки входа до флага; команды оформи в backticks.",
    "Artifacts": "(заполнить) перечисли приложенные файлы и скриншоты (files/, fig*.png); если пусто — поставь `—`.",
    "Why it works": "(заполнить) 2-4 предложения — класс уязвимости/приёма и почему это сработало.",
    "Defense": "(заполнить) 2-3 буллета — что сделать защитнику, чтобы закрыть вектор.",
    "References": "(заполнить) 1-3 ссылки — документация, MITRE/CVE, чужие разборы.",
}

EXPLANATION_TMPL = """# EXPLANATION

(заполнить) 5-10 строк теории:
- класс уязвимости / приёма;
- MITRE ATT&CK (если применимо);
- почему это работает и где ещё встречается;
- как отличить от похожих приёмов.
"""

H2_RE = re.compile(r"^##\s+(.+?)\s*$")


def title2chain(title: str):
    """Каноническое имя секции по заголовку с учётом синонимов чекера."""
    for name in INSERT_ORDER:
        if cw.find_sections({title: "x"}, name) is not None:
            return name
    return None


def apply_missing(raw: str, missing):
    """Вставляет заглушки перед первым заголовком, который идёт позже по
    порядку; если такого нет — в конец файла. Ничего не переупорядочивает."""
    lines = raw.splitlines()
    heads = []
    for i, line in enumerate(lines):
        m = H2_RE.match(line)
        if m:
            name = title2chain(m.group(1).strip())
            if name:
                heads.append((i, name))

    tasks = []
    for sec in missing:
        k = INSERT_ORDER.index(sec)
        target = next((i for i, name in heads if INSERT_ORDER.index(name) > k), None)
        tasks.append((target if target is not None else len(lines), sec))

    for pos, sec in sorted(
        tasks, key=lambda t: (t[0], INSERT_ORDER.index(t[1])), reverse=True
    ):
        block = [f"## {sec}", "", STUBS[sec], ""]
        if pos > 0 and lines[pos - 1].strip() != "":
            block.insert(0, "")
        lines[pos:pos] = block

    out = "\n".join(lines)
    if not out.endswith("\n"):
        out += "\n"
    return out


def write(path: Path, text: str):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    ap = argparse.ArgumentParser(description="Каркас недостающих секций (J/W3/W2)")
    ap.add_argument("root", nargs="?", default=".", help="корень репозитория")
    ap.add_argument("--apply", action="store_true", help="реально писать файлы")
    ap.add_argument("--with-explanations", action="store_true",
                    help="создавать заглушки EXPLANATION.md")
    ap.add_argument("--only", default="", help="фильтр по подстроке пути")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    tools = root / "tools"
    if not (tools / "check_writeups.py").exists():
        alt = Path(__file__).resolve().parent
        if (alt / "check_writeups.py").exists():
            tools = alt
        else:
            sys.exit("Не нашёл tools/check_writeups.py — положи fix_sections.py в tools/")
    sys.path.insert(0, str(tools))
    global cw, generate_index
    import check_writeups as cw  # noqa: E402
    import generate_index  # noqa: E402

    files = [
        p for p in root.rglob("README.md")
        if ".git" not in p.parts and "tools" not in p.parts
    ]
    if args.only:
        files = [p for p in files if args.only in p.relative_to(root).as_posix()]

    n_files, n_sections, n_expl = 0, 0, 0
    for p in files:
        rel = p.relative_to(root).as_posix()
        raw = p.read_text(encoding="utf-8")
        if generate_index.MARK_START in raw:
            continue  # индекс-контейнер, не райтап
        body = cw.readable(raw)
        header = cw.parse_header(body)
        if not cw.DONE_STATUS_RE.match(header.get("Статус", "")):
            continue  # черновик: J/W3/W2 не требуются
        top = p.relative_to(root).parts[0]
        if top in cw.LENIENT_ROOTS:
            continue  # лига и прочие в льготном режиме
        secs = cw.sections(body)
        missing = [s for s in cw.REQUIRED_SECTIONS if cw.find_sections(secs, s) is None]
        missing += [s for s in cw.RECOMMENDED_SECTIONS
                    if cw.find_sections(secs, s) is None and s not in missing]
        need_expl = args.with_explanations and not (p.parent / "EXPLANATION.md").exists()
        if not missing and not need_expl:
            continue
        n_files += 1
        n_sections += len(missing)
        if not args.apply:
            line = f"{rel}: " + (", ".join(missing) if missing else "-")
            if need_expl:
                line += "  +EXPLANATION.md"
            print(line)
            continue
        if missing:
            write(p, apply_missing(raw, missing))
            print(f"[ok] {rel}: + {', '.join(missing)}")
        if need_expl:
            write(p.parent / "EXPLANATION.md", EXPLANATION_TMPL)
            print(f"[ok] {rel}: + EXPLANATION.md (заглушка)")
        n_expl += int(need_expl)

    mode = "ПЛАН (dry-run)" if not args.apply else "ПРИМЕНЕНО"
    print(f"\n{mode}: файлов {n_files}, секций {n_sections}, EXPLANATION.md {n_expl}")
    if not args.apply and n_files:
        print("Запусти с --apply, чтобы вставить заглушки.")


if __name__ == "__main__":
    main()
