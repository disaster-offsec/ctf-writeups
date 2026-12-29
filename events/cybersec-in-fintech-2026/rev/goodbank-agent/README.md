# CTF365 — Агент мониторинга GoodBank

| | |
|---|---|
| **Платформа / Событие** | cybersec-in-fintech-2026 |
| **Категория** | reverse-engineering (Windows PE, шеллкод) |
| **Сложность** | medium |
| **Статус** | done |
| **Дата решения** | 2026-12-16 |
| **Ссылка на таск** | — (задание «Агент мониторинга GoodBank», файл `GoodBank_Monitor.zip`, пароль `top_secret_and_not_infected`) |

## TL;DR

«Корпоративный агент мониторинга» — инжектор с маскировкой под легитимный софт банка. Строки XOR-0x5A, TEA-ключ живёт в реестре (`HKCU\Software\GoodBank\UpdateKey`), 0x1000 байт шеллкода из `.data` патчатся ключом и внедряются в `svchost.exe` (`CreateRemoteThread`). Шеллкод снимает два слоя шифрования (TEA → RC4 `GoodBank_RC4_Key`), перебирает процессы, находит банковский клиент по `MD5("ibank2.exe")` из условия и RC4-расшифровывает 37-байтный блоб **именем целевого процесса**. Флаг:

```text
CTF365{pr0ceSS_h0ll0w1ng_@nd_d2crYpt}
```

![Цепочка атаки](fig01.png)

## Recon

Что лежало в архиве и что было видно до всякой статики:

- Один файл `GoodBank_Monitor.exe`, 512 КБ, из них ~370 КБ — ресурсы (7 иконок). Задание давало MD5 **`ibank2.exe`**, а не дроппера — уже намёк, что хеш относится к *цели* наблюдения.
- В описании: «не устанавливали обновлений», «странная активность **в моменты платежей**» → триггер привязан к процессу банковского клиента.
- Никакой сети в импортах — вывод-секрет куда-то пишется локально (реестр?) или хранится внутри.

Гигиена: всё делаю на изолированной виртуалке без сети; exe не запускаю, работаю только статикой (Ghidra, PE-bear, HxD, CyberChef) и эмуляцией на бумаге.

## Steps

### 1. Распаковка и сверка хешей

```bash
7z x -ptop_secret_and_not_infected GoodBank_Monitor.zip
certutil -hashfile GoodBank_Monitor.exe MD5     # Windows
md5sum GoodBank_Monitor.exe                     # Linux
```

Результат:

```text
MD5 GoodBank_Monitor.exe = eedf9e97e9207fbb67a688ae84a31c33   ← не b93157ce…!
```

MD5 из задания (`b93157ce490f0e3ee0b3bf94e33f3ff9`) — это MD5 **`ibank2.exe`**, программы интернет-банкинга. Дроппер с ним не совпадает и не должен: он ищет *другой* процесс по этому хешу (увидим ниже, буквально).

### 2. PE-bear: маскировка и «криминальный» набор импортов

GUI: открыть exe → вкладки **General / Sections / Imports**.

![PE-bear](fig02.png)

Что видно без единой строки кода:

- **Маскировка**: подпись «GoodBank Financial Technologies CJSC», версия `2.4.1.108`, описание «GoodBank Corporate Endpoint Monitor Agent», 7 иконок. Всё честно лежит в ресурсах и манифесте — это НЕ валидная подпись Authenticode, просто строка в VERSION_INFO.
- **Импорты**: `CreateToolhelp32Snapshot`, `Process32FirstW/NextW`, `OpenProcess`, `VirtualAllocEx`, `WriteProcessMemory`, `CreateRemoteThread` — классический набор инжектора; плюс реестр (`RegOpenKeyExA/RegCreateKeyExA/RegQueryValueExA/RegSetValueExA`) — куда-то пишет состояние.
- **Секции**: `.data` с энтропией 5.89 при размере 7168 — внутри есть плотный неслучайный блоб (потом окажется 0x1000 байт шеллкода по VA `0x14001DA30`).

### 3. Строки: обфускация снимается одной операцией XOR

`strings -n 8` / FLOSS дают только системные строки и одну содержательную: `%SystemRoot%\System32\svchost.exe`. Ни одного «GoodBank», ни одного ключа — значит, строки обфусцированы.

![HxD + XOR](fig03.png)

Человеческий путь (без Ghidra): в HxD рядом с `svchost.exe` (офсет `0x18FC0`) бросается в глаза блок байт в диапазоне `0x09–0x74` с характерной структурой по 8–16 байт. Копирую блок в CyberChef и перебираю **XOR** с однобайтовым ключом `0x00–0xFF`; на `0x5A` всё читается:

```text
файл-офсет 0x19000 = VA 0x140019C00   (RVA 0x19C00; .rdata: RVA 0x12000, raw 0x11400)

0x140019C00, 16 байт → "GoodBank_RC4_Key"
0x140019C10, 11 байт → "svchost.exe"
0x140019C20,  9 байт → "UpdateKey"
0x140019C30, 17 байт → "Software\GoodBank"
```

Сразу три зацепки: RC4-ключ, имя хост-процесса и путь в реестре. Значение `UpdateKey` — вероятно, 16-байтовый ключ шифрования, который «живёт» в реестре.

### 4. Ghidra: декодер строк — весь секрет в одной константе

Ghidra → Import File → анализ по умолчанию. Открываю `FUN_140001490` (она и есть main: из неё все вызовы Reg*/инъекции). Оттуда видны четыре вызова `FUN_1400011c0` с адресами `.rdata` и длинами 0x10/0xB/9/0x11 — совпадают с длинами найденных строк.

![Ghidra: декодер](fig04.png)

Декомпилятор после типизации:

```c
void FUN_1400011c0(std::string *out, byte *src, int len) {
    for (int i = 0; i < len; i++)
        *out += src[i] ^ 0x5a;   // 1400012F5: XOR r15b, 0x5a
}
```

Один байт ключа на все строки. Тут же подписываю адреса: `DAT_140019c00 = "GoodBank_RC4_Key"`, `DAT_140019c10 = "svchost.exe"`, `DAT_140019c20 = "UpdateKey"`, `DAT_140019c30 = "Software\GoodBank"`.

### 5. Ghidra: main — ключ из реестра и «мусорная» математика

![Ghidra: main](fig05.png)

Логика `FUN_140001490`, сокращённо:

```c
if (RegOpenKeyExA(HKCU, "Software\\GoodBank", 0, KEY_READ|KEY_WRITE, &h) == 0) {
    size = 16;
    if (RegQueryValueExA(h, "UpdateKey", 0, &type, teaKey, &size) == 0)
        goto inject;                    // ключ уже есть — просто читаем
    RegCloseKey(h);
}
// значения нет → «персональный» ключ от имени юзера и времени:
h = 0x1337BEEF;                          // GetUserNameA + GetSystemTime, цикл:
                                         //   h = (wMilliseconds << (i%5)) ^ c ^ h*0x1f
teaKey[0] = (h*0x539 ^ h*0x539) + 0x11223344;      // = 0x11223344  всегда
teaKey[1] = ((h<<3) & ~(h<<3)) ^ 0x55667788;       // = 0x55667788  всегда
teaKey[2] = 0x99AABBCC;
teaKey[3] = 0x12345678*(~h|h) - 0x0FDCAA88;        // = 0xDDEEFF00  всегда
RegCreateKeyExA(HKCU, "Software\\GoodBank", ..., KEY_WRITE, ...);
RegSetValueExA(h, "UpdateKey", 0, REG_BINARY, teaKey, 16);
inject:
memcpy(sc, DAT_14001da30, 0x1000);       // шеллкод из .data
*(u32*)(sc+0x12) = teaKey[0];  *(u32*)(sc+0x20) = teaKey[1];
*(u32*)(sc+0x29) = teaKey[2];  *(u32*)(sc+0x30) = teaKey[3];   // вместо 0xDEADBEEF
```

**Ключевой момент задания** — блок с `GetUserNameA`/`GetSystemTime`. Выглядит как «ключ зависит от пользователя и времени», но алгебра сворачивается в константы: `x ^ x = 0`, `(x<<3) & ~(x<<3) = 0`, `~h | h = 0xFFFFFFFF`. Проверяется руками в калькуляторе Windows (Hex, Dword). Значит **TEA-ключ один на все машины**:

```text
11223344 55667788 99AABBCC DDEEFF00
```

Дальше main ищет живой `svchost.exe` через Toolhelp32 (`OpenProcess(0x42A, FALSE, pid)`, где `0x42A` = `PROCESS_CREATE_THREAD|QUERY_INFORMATION|VM_OPERATION|VM_WRITE`); не находит — создаёт своего (`CreateProcessA` с `CREATE_NO_WINDOW`, путь через `ExpandEnvironmentStringsA`). Инъекция каноничная:

```c
VirtualAllocEx(h, NULL, 0x1000, MEM_COMMIT|MEM_RESERVE, PAGE_EXECUTE_READWRITE)
WriteProcessMemory(h, remote, sc, 0x1000, &written)   // проверка written == 0x1000
CreateRemoteThread(h, NULL, 0, remote, NULL, 0, NULL) // старт с начала шеллкода
```

### 6. Извлечение шеллкода из .data

Смещение в файле считаю по секциям из PE-bear:

```text
VA 0x14001DA30 − ImageBase 0x140000000 = RVA 0x1DA30
.data: VA 0x1D000, raw 0x1BA00  →  файл-офсет = 0x1DA30 − 0x1D000 + 0x1BA00 = 0x1C430
```

HxD: `Search → Goto: 1C430`, выделить `0x1000` байт, `Edit → Copy as → hex`, сохранить как `shellcode.bin` (в Ghidra то же самое: окно Bytes → правый клик → Copy/Export).

### 7. Ghidra над сырым шеллкодом: узнаём TEA по константам

Ghidra → File → Import File → `shellcode.bin` как **raw binary**, язык `x86:LE:64:default`, base `0x0`. На первом же экране — знакомые `0xDEADBEEF` по смещениям `+0x12/+0x20/+0x29/+0x30` (те самые патчи ключа) и цикл:

![Шеллкод, слой TEA](fig06.png)

Опознание «на глаз»: `sum₀ = 0xC6EF3720` и `-Δ = 0x61C88647` — это `32·0x9E3779B9` и `-0x9E3779B9`, золотое сечение δ из **TEA** (Wheeler & Needham, 1994). 32 раунда, пары DWORD, 4-DWORD ключ на стеке. Это TEA-дешифровка `448 блоков × 8 байт = 0xE00` по смещению `+0x200`, затем `jmp r8` на расшифрованное.

Готовой операции TEA в CyberChef нет, поэтому единственный «скриптовый» момент ручного пути — 15 строк в консоли Python (обычный REPL-калькулятор, не эксплойт):

```python
import struct
blob = open('shellcode.bin','rb').read()
key  = [0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00]   # реестр UpdateKey
M, D = 0xFFFFFFFF, 0x9E3779B9
out  = b''
for i in range(0x1C0):
    v0, v1 = struct.unpack_from('<II', blob, 0x200 + i*8)
    s = (D*32) & M
    for _ in range(32):
        v1 = (v1 - ((((v0<<4)&M) ^ (v0>>5)) + v0 ^ ((s + key[(s>>11)&3]) & M))) & M
        s  = (s - D) & M
        v0 = (v0 - ((((v1<<4)&M) ^ (v1>>5)) + v1 ^ ((s + key[s&3]) & M))) & M
    out += struct.pack('<II', v0, v1)
open('payload_dec.bin','wb').write(out)    # валидный x64-код
```

### 8. Слой 2 — RC4, и это уже делается в CyberChef

В `payload_dec.bin` первые байты собирают строку **побайтово на стеке**: `0x47 0x6F 0x6F 0x64 0x42 0x61 0x6E 0x6B 0x5F 0x52 0x43 0x34 0x5F 0x4B 0x65 0x79` → `"GoodBank_RC4_Key"`, затем вызов функции с классическими KSA/PRGA-циклами RC4 (256-байтовый S-бокс). Параметры: ключ 16 байт, данные `+0x200`, длина `0xC00`.

CyberChef: `From Hex` (hex из HxD) → **RC4**, Passphrase `GoodBank_RC4_Key`, кодировка UTF-8 → на выходе валидный x64-код → скачать как `stage2.bin`.

### 9. Stage2: PEB-walk, API по хешам и поиск ibank2.exe по MD5

![Stage2](fig07.png)

Структура читается сверху вниз:

- **PEB-walk**: `mov rax, gs:[0x60]` → `PEB->Ldr` → `InMemoryOrderModuleList`; для каждого модуля `BaseDllName` приводится к нижнему регистру и хешируется **djb2** (`h=5381; h = h*33 + c`). Сравнение с `0x7040EE75` — это `djb2("kernel32.dll")`.
- **API по хешам экспортов** (та же djb2, уже с учётом регистра — перепроверено перебором названий):

| Хеш | Функция |
|---|---|
| `0x7136FDD6` | `OpenProcess` |
| `0x3870CA07` | `CloseHandle` |
| `0x6F39E3A1` | `K32EnumProcesses` |
| `0xF0A8CF38` | `K32GetModuleBaseNameA` |

- **Цикл мониторинга**: `EnumProcesses(buf, 0x400, &n)` → до 100 PID; на каждый: `OpenProcess(0x42A, FALSE, pid)` → `K32GetModuleBaseNameA(h, NULL, name, 0x104)` → `strlwr(name)` → **MD5** (в функции видна инициализация `67452301 EFCDAB89 98BADCFE 10325476` и T-таблица `0xD76AA478`) → сравнение 16 байт с константой на стеке, которую stage2 загрузил в начале двумя `movabs`:

```text
0x3E0E0F49CE5731B9F93F3FE394BFB3E0  (little-endian)
= b9 31 57 ce 49 0f 0e 3e e0 b3 bf 94 e3 3f 3f f9
= MD5("ibank2.exe")  — ровно хеш из условия задания
```

Без `strlwr` хеш никогда бы не сошёлся — имя из `GetModuleBaseNameA` приходит как есть, а триггер считает MD5 от **строчных** `ibank2.exe`.

### 10. Финальный блоб: ключ — имя целевого процесса

Сразу после совпадения MD5 stage2 складывает на стек пять `movabs rax, imm64` (37 байт шифротекста) и дважды вызывает одну функцию `0x9AC` — RC4 с тем же S-боксом, что и в слое 2. Аргументы: `rcx = имя процесса` (то самое, в нижнем регистре!), `edx = strlen`, `r8 = блоб`, `r9d = 0x25`.

![CyberChef + финал](fig08.png)

Значит ключ RC4 — просто **`"ibank2.exe"`** (10 байт). CyberChef: `From Hex` → `RC4`, Passphrase `ibank2.exe`:

```text
вход (37 байт): 4A1614683BAFC506 17A353D2FF068810
                809E21BB1ED6C1CC A8EA974070EB1334 C3C459D5C0
выход:          CTF365{pr0ceSS_h0ll0w1ng_@nd_d2crYpt}
```

Любопытная деталь — антифорензика: после расшифровки блоб **сразу же обратно шифруется** тем же ключом (второй `CALL 0x9AC`; между ними — заглушка `0x988`, которая реально ничего не делает). Открытый текст существует в памяти ровно одну инструкцию: в дампе живого процесса флага не найдёшь.

Проверка понимания: после первого RC4-вызова в отладчике (x64dbg, бряк на возврате `0x9AC`) на стеке у `rsp+0x20` лежит читаемый флаг — динамика подтверждает статику.

## Why it works

Ментальная модель: **чему доверяли**.

- **Аналитику/пользователю** — маскировке: корпоративное имя, версия, «банковская» подпись в ресурсах, иконки. Ничто из этого не требует валидной подписи кода, а глаз проверяет именно текст.
- **ОС** — имени `svchost.exe`: инъекция в легитимный системный хост скрывает чужой код в доверенном процессе, где его не ищут.
- **Самому malware** — что `UpdateKey` в реестре никто не читает: 16-байтовый ключ лежит в `HKCU` открытым текстом, и он **одинаковый для всех установок**, потому что вся «персонализация» сворачивается в константы.
- **Триггеру** — тому, что MD5 имени процесса достаточно для «своего»: сравнение нечувствительно к регистру и не требует проверки пути/подписи, значит любой файл `ibank2.exe` (или переименованный) включает срабатывание.
- **Антифорензике** — что анализ смотрит на память/дампы: plaintext нигде не персистентен, шифротекст собирается на стеке и тут же перекрывается обратным шифрованием.
- И главное — **многослойность против «первого впечатления»**: XOR-строки → реестр → TEA → RC4 → RC4-по-имени-процесса. Каждый слой сам по себе тривиален; сложность — только в порядке, в котором их надо снимать. Задание так и подсказывает порядок: MD5 цели дан в условии, а «секрет» достаётся только после полного разбора цепочки.

## Defense

Как закрыть такой класс (конкретные механизмы, не «валидировать ввод»):

1. **Запретить саму инъекцию**: WDAC/AppLocker для бухгалтерских рабочих станций (разрешённый список приложений), у EDR — правило «user-session процесс → `VirtualAllocEx(RWX)` + `WriteProcessMemory` + `CreateRemoteThread` в `svchost.exe`/`explorer.exe`». Даже если ПО запустилось, цепочка инъекции — самый шумный и надёжный детект (MITRE ATT&CK T1055).
2. **Не верить ресурсам**: детект маскировки — имя компании в VERSION_INFO при **отсутствии/невалидности** Authenticode-подписи (T1036). Проверка подписи должна быть в политике запуска, а не «на глаз».
3. **Мониторинг реестра пользователя**: создание `REG_BINARY` на 16 байт в `HKCU\Software\<что угодно>\Update*` — нетипичное поведение для легального софта; ключ шифрования в HKCU — признак самодельной крипто-схемы.
4. **YARA-гигиена по константам**: связка `0xC6EF3720` + `0x61C88647` (TEA) рядом с RC4 KSA (`i&0xFF`-циклы) в одной секции `.data` — стабильный сигнатурный паттерн независимо от строк, которые тут обфусцированы.
5. Для владельцев банковских клиентов: процесс-наследник `svchost.exe`, запущенный из user-session процесса с `CREATE_NO_WINDOW`, — аномалия; в норме svchost порождает только svchost/service-хосты.

## Artifacts

- `solve.py` — PoC: из исходного `GoodBank_Monitor.zip` собирает флаг одной командой (proof-of-work к этому райтапу)
- `img/fig01.png ... img/fig08.png` — иллюстрации шагов
- промежуточные артефакты ручного пути: `shellcode.bin` (0x1C430, 0x1000 байт), `payload_dec.bin` (после TEA), `stage2.bin` (после RC4 `GoodBank_RC4_Key`)

## References

- [MITRE ATT&CK T1055 — Process Injection](https://attack.mitre.org/techniques/T1055/)
- [MITRE ATT&CK T1036 — Masquerading](https://attack.mitre.org/techniques/T1036/)
- [Wheeler & Needham, TEA (1994) — tiny encryption algorithm](https://en.wikipedia.org/wiki/Tiny_Encryption_Algorithm)
- [RC4 (Rivest, 1987) — описание потокового шифра](https://ru.wikipedia.org/wiki/RC4)
- [Ghidra — NSA reverse engineering framework](https://ghidra-sre.org/)
- [CyberChef — The Cyber Swiss Army Knife](https://gchq.github.io/CyberChef/)
- [djb2 hash (Bernstein)](http://www.cse.yorku.ca/~oz/hash.html)
