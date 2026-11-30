# BlackEnergy Lab

<!-- stub: черновик-заглушка. Заполни руками или перегони из .typ: python3 tools/typ2readme.py -->

| | |
|---|---|
| **Платформа / Событие** | cyberdefenders |
| **Категория** | endpoint forensics |
| **Сложность** | easy |
| **Статус** | done |
| **Дата решения** | 30.11.2026 |
| **Ссылка на таск** | [task](https://cyberdefenders.org/blueteam-ctf-challenges/blackenergy/) |

## TL;DR

Сначала нужно было определить с чем имеем дело, затем просто изучаем процессы,
находим подозрительный процесс и изучаем глубже. В конце концов
находим и dll, который и повлиял на все.

## Recon

```bash
file CYBERDEF-567078-20230213-171333.raw
CYBERDEF-567078-20230213-171333.raw: data
```

## Steps

### Q1: Which volatility profile would be best for this machine?


```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.info
Volatility 3 Framework 2.28.2
Progress:  100.00               PDB scanning finished
Variable        Value

Kernel Base     0x804d7000
DTB     0x39000
Symbols file:///home/tetsu/.cache/volatility3/symbols/windows/ntoskrnl.pdb/47A5AC97343A4A7ABF14EFD9E9933772-2.json.xz
Is64Bit False
IsPAE   False
layer_name      0 WindowsIntel
memory_layer    1 FileLayer
KdDebuggerDataBlock     0x8054cde0
NTBuildLab      2600.xpsp.080413-2111
CSDVersion      3
KdVersionBlock  0x8054cdb8
Major/Minor     15.2600
MachineType     332
KeNumberProcessors      1
SystemTime      2023-02-13 18:29:11+00:00
NtSystemRoot    C:\WINDOWS
NtProductType   NtProductWinNt
NtMajorVersion  5
NtMinorVersion  1
PE MajorOperatingSystemVersion  5
PE MinorOperatingSystemVersion  1
PE Machine      332
PE TimeDateStamp        Sun Apr 13 19:27:39 2008
```

Может возникнуть вопрос, а что же дальше, а дальше нужно собрать ключевые пункты:
- Это винда: `Win`
- ТК здесь `NtMajorVersion 5 NtMinorVersion 1` следовательно это `NT 5.1`, а значит это
  `Windows XP`: `XP`
- `CSDVersion 3`: `SP3` (service packet 3)
- `Is64Bit False`: `x86`

Вот только почему-то подходит именно версия SP2...
Следовательно мы работаем с профилем: `WinXPSP2x86`


### Q2: How many processes were running when the image was acquired?

```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.pslist

Volatility 3 Framework 2.28.2
Progress:  100.00               PDB scanning finished
PID     PPID    ImageFileName   Offset(V)       Threads Handles SessionId       Wow64   CreateTime  ExitTime File output

4       0       System  0x89c037f8      55      245     N/A     False   N/A     N/A     Disabled
368     4       smss.exe        0x89965020      3       19      N/A     False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
592     368     csrss.exe       0x89a98da0      11      321     0       False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
616     368     winlogon.exe    0x89a88da0      18      508     0       False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
660     616     services.exe    0x89938998      15      240     0       False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
672     616     lsass.exe       0x89aa0020      21      335     0       False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
832     660     VBoxService.exe 0x89aaa3d8      9       115     0       False   2023-02-14 04:54:15.000000 UTC       N/A     Disabled
880     660     svchost.exe     0x89aab590      21      295     0       False   2023-02-13 17:54:16.000000 UTC       N/A     Disabled
968     660     svchost.exe     0x89a9f6f8      10      244     0       False   2023-02-13 17:54:17.000000 UTC       N/A     Disabled
1060    660     svchost.exe     0x89730da0      51      1072    0       False   2023-02-13 17:54:17.000000 UTC       N/A     Disabled
1108    660     svchost.exe     0x897289a8      5       78      0       False   2023-02-13 17:54:17.000000 UTC       N/A     Disabled
1156    660     svchost.exe     0x899adda0      13      192     0       False   2023-02-13 17:54:17.000000 UTC       N/A     Disabled
1484    1440    explorer.exe    0x89733938      14      489     0       False   2023-02-13 17:54:18.000000 UTC       N/A     Disabled
1608    660     spoolsv.exe     0x897075d0      10      106     0       False   2023-02-13 17:54:18.000000 UTC       N/A     Disabled
480     1060    wscntfy.exe     0x89694388      1       28      0       False   2023-02-13 17:54:30.000000 UTC       N/A     Disabled
540     660     alg.exe 0x8969d2a0      5       102     0       False   2023-02-13 17:54:30.000000 UTC       N/A     Disabled
376     1484    VBoxTray.exe    0x89982da0      13      125     0       False   2023-02-13 17:54:30.000000 UTC       N/A     Disabled
636     1484    msmsgs.exe      0x8994a020      2       157     0       False   2023-02-13 17:54:30.000000 UTC       N/A     Disabled
1880    1484    taskmgr.exe     0x89a0b2f0      0       -       0       False   2023-02-13 18:25:15.000000 UTC       2023-02-13 18:26:21.000000 UTC  Disabled
964     1484    rootkit.exe     0x899dd740      0       -       0       False   2023-02-13 18:25:26.000000 UTC       2023-02-13 18:25:26.000000 UTC  Disabled
1960    964     cmd.exe 0x89a18da0      0       -       0       False   2023-02-13 18:25:26.000000 UTC       2023-02-13 18:25:26.000000 UTC  Disabled
528     1484    notepad.exe     0x896c5020      0       -       0       False   2023-02-13 18:26:55.000000 UTC       2023-02-13 18:27:46.000000 UTC  Disabled
1432    1484    notepad.exe     0x89a0d180      0       -       0       False   2023-02-13 18:28:25.000000 UTC       2023-02-13 18:28:40.000000 UTC  Disabled
1444    1484    notepad.exe     0x899e6da0      0       -       0       False   2023-02-13 18:28:42.000000 UTC       2023-02-13 18:28:47.000000 UTC  Disabled
276     1484    DumpIt.exe      0x89a0fda0      1       25      0       False   2023-02-13 18:29:08.000000 UTC       N/A     Disabled```

Нас интересуют процессы, которые были активны, а не те которые завершились, поэтому ответ: `19`
> 18 в начале и 1 в конце

### Q3: What is the process ID of cmd.exe?

```bash
1960    964     cmd.exe 0x89a18da0      0       -       0       False   2023-02-13 18:25:26.000000 UTC       2023-02-13 18:25:26.000000 UTC  Disabled
```

Ответ: `1960`

### Q4: What is the name of the most suspicious process?

```bash
964     1484    rootkit.exe     0x899dd740      0       -       0       False   2023-02-13 18:25:26.000000 UTC       2023-02-13 18:25:26.000000 UTC  Disabled
```

Ответ: `964`

> РутКит это прога для маскировки своего присутствия


### Q5: Which process shows the highest likelihood of code injection?

```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.malfind
```


```bash
880     svchost.exe     0x980000        0x988fff        VadS    PAGE_EXECUTE_READWRITE  9       1       Disabled        MZ header
4d 5a 90 00 03 00 00 00 04 00 00 00 ff ff 00 00 MZ..............
b8 00 00 00 00 00 00 00 40 00 00 00 00 00 00 00 ........@.......
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ................
00 00 00 00 00 00 00 00 00 00 00 00 f8 00 00 00 ................
```

В отличие от остальных на странице памяти видно `MZ`, что указывает на `code injection`

### Q6: There is an odd file referenced in the recent process. Provide the full path of that file.

```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.handles --pid 880

...
880     svchost.exe     0x89af0cf0      0x340   File    0x12019f        \Device\HarddiskVolume1\WINDOWS\system32\drivers\str.sys
...
```

`\Device\HarddiskVolume1\WINDOWS\system32\drivers\str.sys`, что является `C:\WINDOWS\system32\drivers\str.sys`

Ответ: `C:\WINDOWS\system32\drivers\str.sys`

### Q7: What is the name of the injected DLL file loaded from the recent process?

```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.ldrmodules --pid 880

Pid     Process Base    InLoad  InInit  InMem   MappedPath

880     svchost.exe     0x1000000       True    False   True    \WINDOWS\system32\svchost.exe
880     svchost.exe     0x980000        False   False   False   N/A
880     svchost.exe     0x9a0000        False   False   False   \WINDOWS\system32\msxml3r.dll
```

Выше указаны самые подозрительные, а наиболее подозрительный последний тк он не связан
ни с одним из `ldr-modules`


### Q8: What is the base address of the injected DLL?

```bash
vol -f CYBERDEF-567078-20230213-171333.raw windows.malfind --pid 880
Volatility 3 Framework 2.28.2
/usr/local/lib/python3.13/dist-packages/volatility3/framework/deprecation.py:28: FutureWarning: This API (volatility3.plugins.windows.malware.malfind.Malfind.run) will be removed in the first release after 2026-06-07. This plugin has been renamed, please call volatility3.plugins.windows.malware.malfind.Malfind rather than volatility3.plugins.windows.malfind.Malfind.
  warnings.warn(

PID     Process Start VPN       End VPN Tag     Protection      CommitCharge    PrivateMemory   File output     Notes   Hexdump   Disasm
/usr/local/lib/python3.13/dist-packages/volatility3/framework/deprecation.py:105: FutureWarning: This plugin (volatility3.plugins.windows.malfind.Malfind) has been renamed and will be removed in the first release after 2026-06-07. Please ensure all method calls to this plugin are replaced with calls to volatility3.plugins.windows.malware.malfind.Malfind
  warnings.warn(

880     svchost.exe     0x980000        0x988fff        VadS    PAGE_EXECUTE_READWRITE  9       1       Disabled        MZ header
4d 5a 90 00 03 00 00 00 04 00 00 00 ff ff 00 00 MZ..............
b8 00 00 00 00 00 00 00 40 00 00 00 00 00 00 00 ........@.......
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ................
00 00 00 00 00 00 00 00 00 00 00 00 f8 00 00 00 ................
0x980000:       dec     ebp
0x980001:       pop     edx
0x980002:       nop
0x980003:       add     byte ptr [ebx], al
0x980005:       add     byte ptr [eax], al
0x980007:       add     byte ptr [eax + eax], al
0x98000a:       add     byte ptr [eax], al
```

Ответ: `0x980000`

---

## Why it works

Ментальная модель атаки BlackEnergy строится на четырёх "довериях" Windows,
которыми пользуется malware:
- Диспетчер памяти доверяет флагу VAD
- Загрузчик DLL доверяет именам файлов
- Ядро доверяет подписанным/установленным драйверам
- Пользователь доверяет тому, что видит в диспетчере задач

Цепочка эксплуатации в дампе:
```text
user запускает dropper
  -> dropper устанавливает драйвер str.sys (kernel rootkit)
  -> rootkit.exe (PID 964) общается с драйвером
  -> rootkit.exe инжектит PE-пейлоад в svchost.exe (PID 880) по адресу 0x980000
  -> svchost загружает msxml3r.dll (фейковая DLL с C2-логикой)
  -> C2-трафик идёт через msxml3r.dll, скрытый rootkit'ом от сетевых мониторов
  -> пользователь запускает DumpIt.exe (PID 276) для снятия дампа — malware уже внутри
```

## Defense

1. Kernel-mode защита (первая линия):
   **PatchGuard (KPP) + DSE (Driver Signature Enforcement).**
   > - DSE запрещает загрузку неподписанных драйверов.
   >   str.sys от BlackEnergy не имеет валидной подписи Microsoft — на современной Windows 
   >   (10/11 с включённым Secure Boot) он просто не загрузится.
   > - PatchGuard мониторит критические структуры ядра (SSDT, IDT, GDT, kernel callback'и)
   >   и вызывает BSOD при их модификации. Rootkit-хуки NtQuerySystemInformation будут обнаружены.
   > - Почему это работает: BlackEnergy v2 разработан в 2007-2010 годах под Windows XP/2003,
   >   где ни PatchGuard, ни обязательная подпись драйверов не существовали.
   
   **HVCI + VBS (Virtualization-Based Security).**
   > Аппаратно запрещает исполнение кода из страниц, не подписанных доверенным signer'ом.
   > RWX-регион с кустарным MZ-пейлоадом в `svchost.exe` не запустится — будет `STATUS_INVALID_IMAGE_HASH`.

2. User-mode защита (вторая линия)
   **WDAC (Windows Defender Application Control) в enforce-режиме.**
   > - Запрещает запуск бинарников, не входящих в whitelist. `rootkit.exe`, `msxml3r.dll` не пройдут политику.
   > - Менее надёжна, чем HVCI, потому что обходится через script-based атаки
   > (PowerShell, mshta, wscript) — но в данном кейсе malware использует `.exe` и `.dll`, так что WDAC сработает.

3. Сетевая защита
   **DNS/HTTP инспекция + блокировка известных C2.**
   > - BlackEnergy использует характерные User-Agent и URI-паттерны.
   >   Сетевые средства с threat-intel должны были заблокировать соединение с C2.
   > - Менее надёжна, потому что rootkit может перехватывать
   >   `NtDeviceIoControlFile` и скрывать сетевые соединения от `netscan/netstat`.

4. Мониторинг
   **Sysmon Event ID 1 (ProcessCreate) + ID 6 (Driver Load) + ID 7 (ImageLoaded).**
   > - Правило: алерт, если `Image` = `rootkit.exe` ИЛИ
   >   `ImageLoaded` содержит `msxml3r.dll` ИЛИ Driver Load = `str.sys`.
   > - **ETW TI (Threat Intelligence) provider** ловит `NtAllocateVirtualMemory`
   >   с `PAGE_EXECUTE_READWRITE` для процессов без подписи.

## Artifacts

Лучше брать все из ссылки таска.

---

## References

- [Volatility 3 Documentation — Windows Tutorial](https://volatility3.readthedocs.io/en/latest/getting-started-windows-tutorial.html)
- [Volatility 3 Plugin Reference](https://volatility3.readthedocs.io/en/latest/volatility3.plugins.html)
- [Microsoft: Driver Signature Enforcement (DSE)](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/driver-signing)
- [Microsoft: Kernel Patch Protection (PatchGuard)](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/kernel-patch-protection)
- [Microsoft: Virtualization-Based Security (VBS) and HVCI](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-vbs)
- [Microsoft: Windows Defender Application Control (WDAC)](https://learn.microsoft.com/en-us/windows/security/threat-protection/windows-defender-application-control/wdac)
- [MITRE ATT&CK — T1055 Process Injection](https://attack.mitre.org/techniques/T1055/)
- [MITRE ATT&CK — T1574.001 Hijack Execution Flow: DLL Search Order Hijacking](https://attack.mitre.org/techniques/T1574/001/)
- [MITRE ATT&CK — T1014 Rootkit](https://attack.mitre.org/techniques/T1014/)
- [MITRE ATT&CK — T1547.006 Boot or Logon Autostart Execution: Kernel Modules and Extensions](https://attack.mitre.org/techniques/T1547/006/)
- [ESET: BlackEnergy — From Botnet to Cyberweapon](https://www.welivesecurity.com/2014/10/08/blackenergy-sshdoor-attacks-against-ukrainian-media-and-energy-industry/)
- [Dragos: BlackEnergy2 — Analysis of the Malware Used in the Ukraine Attack](https://dragos.com/blog/industry-news/blackenergy2-analysis/)
- [CyberDefenders — BlackEnergy Lab](https://cyberdefenders.org/blueteam-ctf-challenges/blackenergy/)
- [Sysmon Event IDs reference](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon)
