# PsExec Hunt Lab: теория

## What is it

**Lateral movement через PsExec / админ-шары** — это класс атак, при котором
атакующий, уже захвативший одну машину, использует встроенные механизмы
удалённого администрирования Windows (SMB + Service Control Manager), чтобы
распространиться на другие хосты в домене/сети. В отличие от эксплойтов, тут
нет уязвимости в коде — есть **злоупотребление легитимной функциональностью**:
PsExec физически делает то же, что делает системный администратор, запускающий
скрипт на удалённой машине. Поэтому детект строится не на сигнатурах, а на
аномалиях поведения (кто, откуда, к каким шарам подключается).

В лабе мы разбираем именно это: один хост-атакующий (`10.0.0.130`) с учёткой
`ssales` последовательно захватывает `SALES-PC`, а затем `MARKETING-PC`,
используя `ADMIN$` для доставки и `IPC$` для управления службой.

## How it works

Условия, при которых атака возможна, формулируются через «чему доверяет
приложение/ОС»:

1. Атакующий имеет **валидные админ-credentials** на целевой машине (украденные
   через mimikatz, pass-the-hash, или просто слабые/повторно используемые пароли
   локальных админов).
2. Целевая машина **открывает порт 445 (SMB)** для источника атаки — то есть
   сегментация не настроена.
3. **SMB-сервер доверяет NTLMSSP-сессии** и предоставляет админ-шары `ADMIN$`
   и `IPC$`.
4. **SCM доверяет RPC-вызову `CreateService`** на именованном канале `\svcctl`.

Типовая последовательность (аналог «уязвимого запроса», но на уровне SMB/RPC):

```text
# 1. Аутентификация (NTLMSSP over SMB2)
SMB2 SESSION_SETUP  user=ssales  domain=...  →  SUCCESS

# 2. Подключение к админ-шаре для доставки бинарника
SMB2 TREE_CONNECT   \\SALES-PC\ADMIN$   →  C:\Windows
SMB2 CREATE         PSEXESVC.exe  (FILE_WRITE_DATA)  →  копируем service-binary

# 3. Подключение к IPC$ для RPC-управления службами
SMB2 TREE_CONNECT   \\SALES-PC\IPC$
SMB2 CREATE         \svcctl  (named pipe, RPC bind)
  → RPC: svcctl_CreateService("PSEXESVC", "C:\Windows\PSEXESVC.exe")
  → RPC: svcctl_StartService("PSEXESVC")

# 4. Команда исполняется службой, вывод идёт через \psexecpipes на IPC$
# 5. Очистка: svcctl_DeleteService + удаление PSEXESVC.exe.org/…)
В pcap это видно как чередование smb2.tree (ADMIN$ и IPC$), smb2.auth_frame (логин), smb2.create (имена файлов и каналов) и NTLMSSP-пакетов с полем challenge.target_name, которое выдаёт hostname жертвы.
```

## Impact

- **Полный компромат хоста.** Kernel-mode rootkit = абсолютный контроль. Malware может: читать/писать любую память, перехватывать сетевой трафик, скрывать себя от всех пользовательских средств, отключать антивирусы, кейлоггерить, делать скриншоты.
- **Персистентность через драйвер.** Драйвер загружается при каждой загрузке системы через Service Control Manager. Удалить его без знания имени службы и пути к файлу крайне сложно.
- **C2-канал через DLL.** `msxml3r.dll` реализует логику связи с C2-сервером: приём команд, exfiltration данных, загрузка дополнительных модулей (DDoS, file theft, encryption).
- **Скрытность.** Rootkit перехватывает `NtQuerySystemInformation` — диспетчер задач, `tasklist`, `pslist` (без `psscan`) не видят `rootkit.exe`. Перехватывает `NtQueryDirectoryFile` — проводник и `dir` не видят файлы malware.
- **Цепочки с другими техниками:** T1014 (Rootkit), T1055 (Process Injection), T1574.001 (DLL Search Order Hijacking), T1547.006 (Boot/Logon Autostart: Kernel Modules), T1071 (C2), T1486 (Data Encrypted for Impact, если используется модуль шифрования).

В контексте реальных атак BlackEnergy (Украина 2015-2016): malware использовался для отключения энергосистемы — через SCADA-системы (ICS) операторы не могли управлять распределением электроэнергии, что привело к отключению света для ~230 000 человек.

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

- **Bypass 6: Process hollowing вместо простой инъекции.** Более продвинутые версии BlackEnergy используют process hollowing: создают `svchost.exe` в suspended state, вырезают его код через `NtUnmapViewOfSection`, инжектят свой пейлоад, resume. Для `pslist` процесс выглядит легитимно, но код полностью заменён. Обход: `ldrmodules` + `malfind` + `hollowprocesses` plugin.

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
