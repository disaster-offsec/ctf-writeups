# Redline Lab

<!-- stub: черновик-заглушка. Заполни руками или перегони из .typ: python3 tools/typ2readme.py -->

| | |
|---|---|
| **Платформа / Событие** | cyberdefenders |
| **Категория** | endpoint forensics |
| **Сложность** | easy |
| **Статус** | done |
| **Дата решения** | 29.11.2026 |
| **Ссылка на таск** | [task](https://cyberdefenders.org/blueteam-ctf-challenges/redline/) |

Пароль от архива с заданием: `cyberdefenders.org`

## TL;DR

Здесь мы сразу узнаем что имеем дело с `Windows Event Trace Log`,
а затем просто понемногу изучаем дерево процессов,
подозрительные URL, а затем и находим attacker's IP, 
а там уже и опасный endpoint атакующего

## Recon

Перед нами появляется файл: `MemoryDump.mem`

Для начала определим, что за файл: 
```bash
file MemoryDump.mem
```

```bash
MemoryDump.mem: Windows Event Trace Log
```

## Steps

### Q1: What is the name of the suspicious process?

Тк это файл винды будем использовать плагин `windows.pstree`.
> Данный плагин полезен тем, что он изображает процессы в иерархическом формате дерева,
> указывая parent-child связь среди процессов. Это удобно для определения  аномалей.

```bash
mkdir -p output
vol -f MemoryDump.mem windows.pstree > output/pstree.txt
```

> Немного про аргументы `vol`
> - `-f MemoryDump.mem` какой файл анализировать
> - `-o output` директория вывода (но здесь плагин чисто текст выводит, потому этот флаг не юзаем)
> - `windows.pstree` плагин

Будет огромная страшилка:

![первые находки](fig1.png)

`*** 5480	448	oneetx.exe	0xad818d3d6080	6	-	1	True	2023-05-21 23:03:00.000000 UTC	N/A	\Device\HarddiskVolume3\Users\Tammam\AppData\Local\Temp\c3912af058\oneetx.exe	-	-
`

Стало быть искомый файл `oneetx.exe`

> Но чем так примечательна эта запись?
> - Запуск из папки `Temp`
> - Подозрительное имя файла `oneetx.exe`
> - Родитель `svchost.exe` (PID 448)
> - Позднее время создания (`23:03:00 UTC`) 
> - Пустые поля `Handles` `Cmd Path`

### Q2: What is the child process name of the suspicious process?

```bash
5896	8844	oneetx.exe	0xad8189b41080	5	-	1	True	2023-05-21 22:30:56.000000 UTC	N/A	\Device\HarddiskVolume3\Users\Tammam\AppData\Local\Temp\c3912af058\oneetx.exe	-	-
* 7732	5896	rundll32.exe	0xad818d1912c0	1	-	1	True	2023-05-21 22:31:53.000000 UTC	N/A	\Device\HarddiskVolume3\Windows\SysWOW64\rundll32.exe	-	-
```

Стало быть искомый процесс это `rundll32.exe`

### Q3: What is the memory protection applied to the suspicious process memory region?

Тут нужен уже другой плагин: `windows.vadinfo`

```bash
vol -f MemoryDump.mem windows.vadinfo --pid 5896 > output/5896.txt
```

Получим: 
```text
Volatility 3 Framework 2.28.2

PID	Process	Offset	Start VPN	End VPN	Tag	Protection	CommitCharge	PrivateMemory	Parent	File	File output

...
5896	oneetx.exe	0xffffad818d6d5940	0x400000	0x437fff	VadS	PAGE_EXECUTE_READWRITE	56	1	0xffffad818d2c7ac0	N/A	Disabled
...
```

И того получим: `PAGE_EXECUTE_READWRITE`

Но были и другие методы защиты памяти на страницах памяти данного процесса.
Причем тут мы проверили не первый PID. 

Однако можно было и так:
```bash
vol -f MemoryDump.mem windows.malfind --pid 5896 > output/5896-susp.txt
```

Результат куда чище:
```bash
Volatility 3 Framework 2.28.2

PID	Process	Start VPN	End VPN	Tag	Protection	CommitCharge	PrivateMemory	File output	Notes	Hexdump	Disasm

5896	oneetx.exe	0x400000	0x437fff	VadS	PAGE_EXECUTE_READWRITE	56	1	Disabled	MZ header	
4d 5a 90 00 03 00 00 00 04 00 00 00 ff ff 00 00 MZ..............
b8 00 00 00 00 00 00 00 40 00 00 00 00 00 00 00 ........@.......
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ................
00 00 00 00 00 00 00 00 00 00 00 00 00 01 00 00 ................	
0x400000:	dec	ebp
0x400001:	pop	edx
0x400002:	nop	
0x400003:	add	byte ptr [ebx], al
0x400005:	add	byte ptr [eax], al
0x400007:	add	byte ptr [eax + eax], al
0x40000a:	add	byte ptr [eax], al
```

### Q4: What is the name of the process responsible for the VPN connection?

```bash
vol -f MemoryDump.mem windows.pstree > output/net-pstree.txt
```

Поискав глазками увидим:
![vpn](fig2.png)

Стало быть искомый процесс это `outline.exe`

### Q5: What is the attacker's IP address?

```bash
vol -f MemoryDump.mem windows.netscan | grep -iE "outline|oneetx|tun2socks"

0xad8189a30a20.0TCPv4   192.168.190.141n53660fin38.121.43.65    443     CLOSED  4628    tun2socks.exe   2023-05-21 22:00:25.000000 UTC
0xad818c17ada0  UDPv4   0.0.0.0 52051   *       0               4628    tun2socks.exe   2023-05-21 22:24:14.000000 UTC
0xad818de4aa20  TCPv4   10.0.85.2       55462   77.91.124.20    80      CLOSED  5896    oneetx.exe      2023-05-21 23:01:22.000000 UTC
0xad818df1d920  TCPv4   192.168.190.141 55433   38.121.43.65    443     CLOSED  4628    tun2socks.exe   2023-05-21 23:00:02.000000 UTC
0xad818e4a6900  UDPv4   0.0.0.0 0       *       0               5480    oneetx.exe      2023-05-21 22:39:47.000000 UTC
0xad818e4a6900  UDPv6   ::      0       *       0               5480    oneetx.exe      2023-05-21 22:39:47.000000 UTC
0xad818e4a9650  UDPv4   0.0.0.0 0       *       0               5480    oneetx.exe      2023-05-21 22:39:47.000000 UTC
```

Искомый: `77.91.124.20`

### Q6: What is the full URL of the PHP file that the attacker visited?

```bash
strings MemoryDump.mem | grep "77.91.124.20"

http://77.91.124.20/ E
77.91.124.20/stor
http://77.91.124.20/store/gamel
ttp://77.91.124.20/store/games/i
77.91.124.20
http://77.91.124.20/ E
http://77.91.124.20/DSC01491/
77.91.124.20
http://77.91.124.20/DSC01491/
http://77.91.124.20/store/games/index.php
77.91.124.20
77.91.124.20
77.91.124.20
77.91.124.20
77.91.124.20
http://77.91.124.20/store/games/index.php
http://77.91.124.20/store/games/index.php
```

Ответ: `http://77.91.124.20/store/games/index.php`

### Q7: What is the full path of the malicious executable?

Это мы уже обнаруживали:

```text
5896	8844	oneetx.exe	0xad8189b41080	5	-	1	True	2023-05-21 22:30:56.000000 UTC	N/A	\Device\HarddiskVolume3\Users\Tammam\AppData\Local\Temp\c3912af058\oneetx.exe	-	-
```

Ответ: `C:\Users\Tammam\AppData\Local\Temp\c3912af058\oneetx.exe`

## Why it works

Ментальная модель атаки строится на трёх «довериях», которыми пользуется malware:

1. **Windows доверяет сервисам**. Родитель `oneetx.exe` — `svchost.exe`,
   значит процесс зарегистрирован как служба.
   Системные средства (AppLocker в soft-режиме, поведенческие эвристики)
   часто whitelist-ят код, запущенный через SCM, потому что «службы — это
   нормально». Malware этим пользуется,
   чтобы пережить перезагрузку и выглядеть легитимно в `pstree`.

2. **Диспетчер памяти доверяет флагу VAD**. Регион `0x400000–0x437fff`
   помечен как `PAGE_EXECUTE_READWRITE`.
   Для Windows это валидная комбинация — она нужна JIT-компиляторам,
   .NET, некоторым DRM. Поэтому сам по себе RWX-регион не блокируется;
   детектирует его только EDR,
   который сравнивает VAD-флаги с эвристикой
   (MZ-заголовок в RWX без файла-прототипа = инъекция).

3. **Сеть доверяет HTTP на 80-м порту**.
   C2-трафик идёт по открытому HTTP (`77.91.124.20:80`), а не HTTPS.
   В корпоративной сети такой трафик часто не инспектируется глубоко,
   особенно если он замаскирован под «обычный веб-серфинг».
   Outline-VPN дополнительно шифрует весь исходящий трафик до своего шлюза,
   после чего уже C2-соединение выглядит как часть VPN-туннеля.

Цепочка эксплуатации: дроппер -> распаковка в Temp -> регистрация службы
-> выделение RWX-региона -> загрузка PE-пейлоада
(видно по MZ-заголовку в `malfind`) -> запуск через `rundll32.exe`
(living-off-the-land) -> C2 по HTTP через Outline-туннель.

## Defense

### Периметр и хост

1. **AppLocker / WDAC в enforce-режиме.** Запрет запуска `.exe`/`.dll` из `AppData\Local\Temp`, `AppData\Roaming` и пользовательских путей. WDAC предпочтительнее — он работает на уровне kernel и не обходится через token manipulation.
2. **HVCI (Hypervisor-Protected Code Integrity) + VBS.** Аппаратно запрещает исполнение кода из страниц, не подписанных доверенным signer'ом. RWX-регионы с кустарным MZ-пейлоадом просто не запустятся — будет `STATUS_INVALID_IMAGE_HASH`.
3. **EDR с memory scanning.** Современные EDR (CrowdStrike, SentinelOne, Defender for Endpoint) периодически сканируют VAD-регионы процессов на наличие RWX + MZ / shellcode-паттернов. Именно это детектирует `malfind`-класс аномалий в runtime.

### Сеть

4. **DNS/HTTP инспекция + блокировка известных C2.** `77.91.124.20` — публичный IP, должен был попасть в threat-intel feed. outbound-правило на firewall: запрет HTTP (80) для всех, кроме whitelist браузеров.
5. **Запрет пользовательских VPN.** Outline, WireGuard, OpenVPN должны быть в deny-list сетевых политик, либо работать только через корпоративный split-tunnel с инспекцией.

### Мониторинг

6. **Sysmon Event ID 1 (ProcessCreate) + ID 7 (ImageLoaded) + ID 22 (DNS).** Правило: алерт, если `Image` лежит в `Temp` И `ParentImage` = `svchost.exe` И `CommandLine` содержит `rundll32`.
7. **ETW TI (Threat Intelligence) provider.** Ловит `NtAllocateVirtualMemory` с `PAGE_EXECUTE_READWRITE` для процессов без подписи.

## Artifacts

- `fig1.png` — схема атаки
- `fig2.png` — VPN-процессы в pstree

## References

- [Volatility 3 Documentation — Windows Tutorial](https://volatility3.readthedocs.io/en/latest/getting-started-windows-tutorial.html)
- [Volatility 3 Plugin Reference — windows.malfind, windows.vadinfo, windows.netstat](https://volatility3.readthedocs.io/en/latest/volatility3.plugins.html)
- [Microsoft: Protecting Windows endpoints with WDAC and HVCI](https://learn.microsoft.com/en-us/windows/security/threat-protection/windows-defender-application-control/wdac-and-vbs)
- [MITRE ATT&CK — T1055 Process Injection](https://attack.mitre.org/techniques/T1055/)
- [MITRE ATT&CK — T1071.001 Application Layer Protocol: Web Protocols (C2 over HTTP)](https://attack.mitre.org/techniques/T1071/001/)
- [MITRE ATT&CK — T1572 Protocol Tunneling (Outline VPN)](https://attack.mitre.org/techniques/T1572/)
- [Sysmon Event IDs reference](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon)
- [CyberDefenders — Redline Lab](https://cyberdefenders.org/blueteam-ctf-challenges/redline/)

