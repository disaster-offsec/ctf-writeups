# ctf-writeups

Public practice log in offensive security: walkthroughs of labs and machines with
theory notes. Every writeup contains **what I did**, **why it worked** and
**how to defend against it**.

> Автор: **nedo-offsec** · МАИ · offensive security (pentest / red team / RE)
> Команда: SecondLayer
> GitHub: [disaster-offsec](https://github.com/disaster-offsec)

---

## Структура

```
ctf-writeups/
├── events
│   ├── <event>-<year>  # solarctf-2026, ligactf-rn-2026, kubokctf-2026...
│   └── README.md
├── platforms           # Portswigger, HTB, duckerz...
│   ├── <platform>
│   └── README.md
├── templates           # шаблоны райтапов для скриптов
└── tools               
```

<!-- INDEX:START -->
## События
done: 39/39

| Раздел | done | draft |
|---|---|---|
| [avitoctf-2026/](events/avitoctf-2026/) | 2/2 | — |
| [cybersec-in-fintech-2026/](events/cybersec-in-fintech-2026/) | 12/12 | — |
| [kubok-ctf-2026/](events/kubok-ctf-2026/) | 4/4 | — |
| [liga-ctf-r1-2026/](events/liga-ctf-r1-2026/) | 5/5 | — |
| [solarctf-2026/](events/solarctf-2026/) | 16/16 | — |

## Платформы
done: 74/74

| Раздел | done | draft |
|---|---|---|
| [cyberdefenders/](platforms/cyberdefenders/) | 4/4 | — |
| [hackthebox/](platforms/hackthebox/) | 3/3 | — |
| [picoctf-trainings/](platforms/picoctf-trainings/) | 22/22 | — |
| [portswigger/](platforms/portswigger/) | 35/35 | — |
| [standoff/](platforms/standoff/) | 10/10 | — |
<!-- INDEX:END -->
---

## Порядок

- Райтап = папка с `README.md`: **TL;DR → Steps → Why it works → Defense**.
- Коммиты: `[<класс>|<платформа>] суть`; служебные: `docs:`, `chore:`, `fix:`.

## Новый райтап

```bash
python3 tools/new_writeup.py platforms/hackthebox/machines/cohort "Cohort"
python3 tools/check.py  # exit 0 — всё чисто, exit 1 — есть BLOCK
python3 tools/index.py  # обновить индексные таблицы
```
