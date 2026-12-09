#!/usr/bin/env bash
# Создаёт каркас новой лабы из шаблонов.
#
# Usage:
#   ./tools/new_writeup.sh <класс-или-событие> <NN-slug> "Название таска" [--explanation|--no-explanation]
#
# Флаги:
#   --explanation      создать EXPLANATION.md, даже если для класса он не обязателен
#   --no-explanation   не создавать, даже если событие обычно требует его
#
# По умолчанию EXPLANATION.md создаётся для CTF-событий и НЕ создаётся для
# обучающих платформ — правило зеркалит LENIENT_ROOTS из tools/check_writeups.py:
# там README самодостаточен, а в событиях без EXPLANATION ловим warning W2.
#
# Примеры:
#   ./tools/new_writeup.sh portswigger/ssrf 01-ssrf-basic "Basic SSRF against the local server"
#   ./tools/new_writeup.sh liga-ctf-r1-2026 18-task-slug "Название таска"
set -euo pipefail

POS=()
FORCE_EXPL=""
for a in "$@"; do
    case "$a" in
        --explanation)    FORCE_EXPL="yes";;
        --no-explanation) FORCE_EXPL="no";;
        *) POS+=("$a");;
    esac
done
if [ "${#POS[@]}" -ne 3 ]; then
    echo "Usage: $0 <класс> <NN-slug> \"Название\" [--explanation|--no-explanation]"
    echo "Пример: $0 portswigger/csrf 06-csrf-referrer-validation \"CSRF with Referer validation\""
    exit 1
fi

CLASS="${POS[0]}"; SLUG="${POS[1]}"; TITLE="${POS[2]}"

# Нормализация пути: понимаем и PowerShell-стиль (.\portswigger\sqli\), и обычный (portswigger/sqli).
# Без этого хвостовой \ доезжает до sed и экранирует разделитель | ->
# "unterminated `s' command" -> скрипт умирает, оставив пустой README.
CLASS="${CLASS//\\//}"            # обратные слеши -> прямые
CLASS="${CLASS#.\/}"              # снять ведущий ./
while [[ "$CLASS" == */ ]]; do CLASS="${CLASS%/}"; done   # снять хвостовые /

if [[ -z "$CLASS" || "$CLASS" == /* ]]; then
    echo "Ошибка: путь класса должен быть относительным, например portswigger/sqli"
    exit 1
fi
case "$CLASS" in
    *//*|./*|*/../*|*/./*)
        echo "Ошибка: кривые компоненты пути в '$CLASS'"; exit 1;;
esac

# Нужен ли EXPLANATION.md: обучающие платформы — нет (README самодостаточен),
# CTF-события — да. Список синхронизирован с LENIENT_ROOTS в tools/check_writeups.py.
LENIENT_ROOTS="portswigger hackthebox picoctf picoctf-trainings cyberdefenders others tryhackme vulnlab"
TOP="${CLASS%%/*}"
case " $LENIENT_ROOTS " in
    *" $TOP "*) WITH_EXPL="no";;
 *)          WITH_EXPL="yes";;
esac
if [ -n "$FORCE_EXPL" ]; then WITH_EXPL="$FORCE_EXPL"; fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="$ROOT/$CLASS/$SLUG"
TPL="$ROOT/templates"

if [ ! -d "$ROOT/$CLASS" ]; then
    echo "Папка $CLASS не существует — создаю."
    mkdir -p "$ROOT/$CLASS"
fi
if [ -e "$TARGET" ]; then
    echo "Ошибка: $TARGET уже существует."; exit 1
fi
if [ ! -s "$TPL/writeup-README.md" ]; then
    echo "Ошибка: шаблон $TPL/writeup-README.md отсутствует или пуст"; exit 1
fi
if [ "$WITH_EXPL" = "yes" ] && [ ! -s "$TPL/writeup-EXPLANATION.md" ]; then
    echo "Ошибка: шаблон $TPL/writeup-EXPLANATION.md отсутствует или пуст"; exit 1
fi

mkdir -p "$TARGET"
DATE="$(date +%d.%m.%Y)"

sed -e "s|{{TITLE}}|$TITLE|g" \
    -e "s|{{CLASS}}|$CLASS|g" \
    -e "s|{{DATE}}|$DATE|g" \
    "$TPL/writeup-README.md" > "$TARGET/README.md"

if [ "$WITH_EXPL" = "yes" ]; then
    sed -e "s|{{TITLE}}|$TITLE|g" \
        -e "s|{{CLASS}}|$CLASS|g" \
        -e "s|{{DATE}}|$DATE|g" \
        "$TPL/writeup-EXPLANATION.md" > "$TARGET/EXPLANATION.md"
fi

# Страховка: файлы обязаны быть непустыми, иначе молча получим заглушку-пустышку.
GEN=(README.md)
if [ "$WITH_EXPL" = "yes" ]; then GEN+=(EXPLANATION.md); fi
for f in "${GEN[@]}"; do
    if [ ! -s "$TARGET/$f" ]; then
        echo "Ошибка: $f получился пустым — подстановка шаблона сломалась."; exit 1
    fi
done

echo "Создано: $TARGET/README.md"
if [ "$WITH_EXPL" = "yes" ]; then
    echo "Создано: $TARGET/EXPLANATION.md"
else
    if [ "$FORCE_EXPL" = "no" ]; then
        echo "Без EXPLANATION.md — отключён флагом --no-explanation."
    else
        echo "Без EXPLANATION.md — для '$TOP' он не обязателен (README самодостаточен,"
        echo "  как решает check_writeups.py). Если всё же нужен — перезапусти с --explanation."
    fi
fi
echo ""
echo "Дальше:"
echo "  1. Заполни TL;DR, Steps, Why it works, Defense"
echo "  2. Скрины — fig1.png, fig2.png, ... рядом с README"
echo "  3. Когда райтап дописан — в шапке замени Статус draft на done,"
echo "     иначе он вечно числится черновиком в индексах"
echo "  4. python3 tools/generate_index.py   # обновить индексы"
echo "  5. git add -A && git commit -m \"[$(basename "$CLASS")] $TITLE\""
