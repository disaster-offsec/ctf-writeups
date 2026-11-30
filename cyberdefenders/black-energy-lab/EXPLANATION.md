# BlackEnergy Lab: теория (EXPLANATION.md)

## What is it

**Rootkit + Process Injection + DLL Hijacking** — это класс угроз, при котором malware получает контроль над системой на уровне ядра (kernel-mode rootkit) и пользовательского режима (инъекция в легитимные процессы). 

Rootkit — это программа, которая **скрывает своё присутствие** от пользователя и средств защиты, перехватывая системные вызовы ядра (SSDT-хуки, IRP-хуки, callback'и). Process injection — техника внедрения вредоносного кода в адресное пространство легитимного процесса (в данном случае `svchost.exe`), чтобы маскировать свою активность под системный процесс. DLL hijacking — подмена легитимной DLL (`msxml3.dll`) на вредоносную (`msxml3r.dll`) через манипуляции с порядком поиска библиотек.

BlackEnergy — конкретное семейство malware, которое эволюционировало от IRC-ботнета (2007) до модульного кибероружия, использованного в атаках на энергосистему Украины в 2015-2016 годах (операция Sandworm/Prowl).

## How it works

Условия, при которых атака возможна, формулируются через «чему доверяет система»:

1. **Ядро доверяет загруженным драйверам.** Windows XP не требовала цифровой подписи драйверов. Malware устанавливает свой драйвер (`str.sys`) через `CreateService` + `StartService` — и получает полный контроль над kernel.

2. **Диспетчер памяти разрешает RWX.** Вызов `NtAllocateVirtualMemory(..., PAGE_EXECUTE_READWRITE)` успешен для любого процесса с достаточными правами. Без HVCI/VBS это легальный syscall.

3. **Загрузчик DLL доверяет именам файлов.** Если в директории приложения или системной директории лежит файл с именем, похожим на легитимную DLL (`msxml3r.dll` vs `msxml3.dll`), загрузчик может подхватить его вместо оригинала.

4. **Пользовательские антивирусы работают в ring-3.** Kernel-mode rootkit перехватывает `NtQuerySystemInformation`, `NtQueryDirectoryFile`, `NtEnumerateKey` — и антивирус просто не видит процессы, файлы, ключи реестра, связанные с malware.

Пример уязвимой последовательности (псевдокод BlackEnergy):

```c
// 1. Установка rootkit-драйвера
CreateService("str", "C:\\WINDOWS\\system32\\drivers\\str.sys", SERVICE_KERNEL_DRIVER);
StartService("str");  // теперь мы в kernel-mode

// 2. Хук SSDT для скрытия
HookSSDT(NtQuerySystemInformation, MyNtQuerySystemInformation);
// MyNtQuerySystemInformation фильтрует PID rootkit.exe из списков

// 3. Инъекция в svchost.exe
HANDLE hProc = OpenProcess(PROCESS_ALL_ACCESS, FALSE, 880);  // svchost
void* base = VirtualAllocEx(hProc, NULL, 0x9000, MEM_COMMIT|MEM_RESERVE,
                            PAGE_EXECUTE_READWRITE);
WriteProcessMemory(hProc, base, pe_payload, pe_size, NULL);
CreateRemoteThread(hProc, NULL, 0, (LPTHREAD_START_ROUTINE)base, NULL, 0, NULL);

// 4. DLL hijacking — кладём msxml3r.dll рядом с svchost
CopyFile("msxml3r.dll", "C:\\WINDOWS\\system32\\msxml3r.dll", FALSE);
// При следующей загрузке msxml3.dll загрузчик подхватит нашу версию
```

## Impact

- **Полный компромат хоста.** Kernel-mode rootkit = абсолютный контроль. Malware может: читать/писать любую память, перехватывать сетевой трафик, скрывать себя от всех пользовательских средств, отключать антивирусы, кейлоггерить, делать скриншоты.
- **Персистентность через драйвер.** Драйвер загружается при каждой загрузке системы через Service Control Manager. Удалить его без знания имени службы и пути к файлу крайне сложно.
- **C2-канал через DLL.** `msxml3r.dll` реализует логику связи с C2-сервером: приём команд, exfiltration данных, загрузка дополнительных модулей (DDoS, file theft, encryption).
- **Скрытность.** Rootkit перехватывает `NtQuerySystemInformation` — диспетчер задач, `tasklist`, `pslist` (без `psscan`) не видят `rootkit.exe`. Перехватывает `NtQueryDirectoryFile` — проводник и `dir` не видят файлы malware.
- **Цепочка с другими техниками:** T1014 (Rootkit) → T1055 (Process Injection) → T1574.001 (DLL Search Order Hijacking) → T1547.006 (Boot/Logon Autostart: Kernel Modules) → T1071 (C2) → T1486 (Data Encrypted for Impact, если используется модуль шифрования).

В контексте реальных атак BlackEnergy (Украина 2015-2016): malware использовался для **отключения энергосистемы** — через SCADA-системы (ICS) операторы не могли управлять распределением электроэнергии, что привело к отключению света для ~230 000 человек.

## Defenses

1. **Driver Signature Enforcement + Secure Boot (первая линия).** DSE требует, чтобы каждый kernel-mode драйвер был подписан сертификатом, доверенным Microsoft. Secure Boot проверяет подпись загрузчика и ядра до передачи управления. BlackEnergy `str.sys` не имеет валидной подписи — на современной Windows он не загрузится. Работает на уровне firmware/hypervisor, malware не может это отключить из ring-3.

2. **PatchGuard (KPP) (вторая линия).** Мониторит критические структуры ядра (SSDT, IDT, GDT, kernel callback tables) и вызывает BSOD (`CRITICAL_STRUCTURE_CORRUPTION`) при их модификации. Rootkit-хуки `NtQuerySystemInformation` будут обнаружены. Менее надёжен, чем DSE, потому что существуют техники обхода PatchGuard (например, через прямую модификацию памяти без использования официальных API, или через уязвимости в самом PatchGuard).

3. **HVCI + VBS (третья линия).** Аппаратная защита: даже если malware получил RWX-регион, HVCI проверяет подпись каждой страницы перед исполнением. Неподписанный MZ-пейлоад в `svchost.exe` не запустится — `STATUS_INVALID_IMAGE_HASH`. Работает на уровне hypervisor.

4. **WDAC в enforce-режиме (четвёртая линия).** Запрещает запуск бинарников из пользовательских путей и неподписанных DLL. Менее надёжна, потому что обходится через script-based атаки (PowerShell, mshta, wscript) — но в данном кейсе malware использует `.exe` и `.dll`, так что WDAC сработает.

5. **EDR с kernel-callback (пятая линия).** CrowdStrike/SentinelOne/Defender используют `PsSetCreateProcessNotifyRoutine`, `ObRegisterCallbacks` — эти callback'и регистрируются на уровне ядра и не могут быть unhook'нуты из ring-3. Даже если rootkit перехватывает SSDT, EDR-колбэки продолжают работать.

6. **Сетевые меры по умолчанию.** Windows Firewall с outbound-правилами, SmartScreen для неизвестных бинарников, Defender Network Protection блокирует соединение с known-bad IP из threat-intel.

## Why defenses break

Классы bypass'ов, которые использует malware этого типа:

- **Bypass 1: RWX без HVCI.** Если на хосте не включён VBS/HVCI (по умолчанию выключен на многих рабочих станциях, особенно legacy), `PAGE_EXECUTE_READWRITE` работает штатно. Malware этим пользуется — выделяет RWX, грузит пейлоад, исполняет. Обход: включить HVCI.

- **Bypass 2: DLL sideloading через имя.** WDAC может блокировать запуск из `AppData\Local\Temp`, но если malware кладёт `msxml3r.dll` в `C:\WINDOWS\system32\` (требуются права администратора), WDAC не срабатывает — путь легитимный. Обход: WDAC с rule для конкретных DLL-имён (block `msxml3r.dll` по hash).

- **Bypass 3: Kernel rootkit на Windows XP.** На Windows XP нет ни DSE, ни PatchGuard, ни HVCI. Драйвер `str.sys` загружается без ограничений, хукает SSDT, скрывает всё. Обход: миграция на современную Windows с включёнными защитами.

- **Bypass 4: Unhooking EDR.** Malware может перезаписать хуки EDR в `ntdll.dll` (техника Hell's Gate / Halo's Gate), чтобы `NtAllocateVirtualMemory` с RWX не триггерил алерт. Обход: EDR с kernel-callback (ObRegisterCallbacks, PsSetCreateProcessNotifyRoutine) — их нельзя unhook'нуть из ring-3.

- **Bypass 5: Rootkit скрывает сетевые соединения.** Драйвер `str.sys` перехватывает `NtDeviceIoControlFile` для `AFD.sys` (Ancillary Function Driver for WinSock) — `netscan`/`netstat` не видят C2-соединения. Обход: сетевой мониторинг на уровне switch/span port, а не на хосте.

- **Bypass 6: Process hollowing вместо простой инъекции.** Более продвинутые версии BlackEnergy используют process hollowing: создают `svchost.exe` в suspended state, вырезают его код через `NtUnmapViewOfSection`, инжектят свой пейлоад,.resume. Для `pslist` процесс выглядит легитимно, но код полностью заменён. Обход: `ldrmodules` + `malfind` + `hollowprocesses` plugin.

## References

- [Volatility 3 Documentation](https://volatility3.readthedocs.io/en/latest/)
- [Microsoft: Driver Signature Enforcement](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/driver-signing)
- [Microsoft: Kernel Patch Protection](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/kernel-patch-protection)
- [Microsoft: Virtualization-Based Security (VBS) and HVCI](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-vbs)
- [Microsoft: Windows Defender Application Control (WDAC)](https://learn.microsoft.com/en-us/windows/security/threat-protection/windows-defender-application-control/wdac)
- [MITRE ATT&CK — T1014 Rootkit](https://attack.mitre.org/techniques/T1014/)
- [MITRE ATT&CK — T1055 Process Injection](https://attack.mitre.org/techniques/T1055/)
- [MITRE ATT&CK — T1574.001 Hijack Execution Flow: DLL Search Order Hijacking](https://attack.mitre.org/techniques/T1574/001/)
- [MITRE ATT&CK — T1547.006 Boot or Logon Autostart Execution: Kernel Modules and Extensions](https://attack.mitre.org/techniques/T1547/006/)
- [ESET: BlackEnergy — From Botnet to Cyberweapon](https://www.welivesecurity.com/2014/10/08/blackenergy-sshdoor-attacks-against-ukrainian-media-and-energy-industry/)
- [Dragos: BlackEnergy2 — Analysis of the Malware Used in the Ukraine Attack](https://dragos.com/blog/industry-news/blackenergy2-analysis/)
- [Hell's Gate: Direct Syscalls & Unhooking](https://github.com/am0nsec/HellsGate)
- [CyberDefenders — BlackEnergy Lab](https://cyberdefenders.org/blueteam-ctf-challenges/blackenergy/)
- [Sysmon Event IDs reference](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon)
