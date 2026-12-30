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

- **Полный контроль над каждой захваченной машиной.** PsExec исполняет команду от имени `SYSTEM` на целевом хосте (службы запускаются под LocalSystem).
- **Эскалация и распространение по домену.** Одна украденная локальная админ-учётка превращается в цепочку: `SALES-PC` к `MARKETING-PC` и далее. В реальном инциденте это путь к Domain Controller и к `krbtgt`.
- **Exfiltration и разрушение.** Через PsExec атакующий запускает любые утилиты: сбор хешей (`procdump lsass`), шифрование (ransomware), удаление бэкапов, отключение EDR.
- **Цепочки с другими классами:**
  - Credential access (T1003, LSASS dump) к PsExec с украденным хешем.
  - Kerberoasting и AS-REP roasting к получению пароля к PsExec.
  - Pass-the-Hash и Pass-the-Ticket к PsExec без plaintext-пароля.
  - Ransomware deployment к PsExec как «доставщику» на каждую машину.

## Defenses

1. **Основная защита — LAPS и сегментация SMB.** Разные локальные админ-пароли на каждой машине ломают повторное использование credentials, а блокировка входящего 445 с пользовательских сегментов лишает PsExec транспорта. Это два независимых барьера, и оба должны быть включены.
2. **SMB Signing и EPA (расширенная защита аутентификации).** Обязательное подписание SMB и EPA для RPC-каналов делают pass-the-hash и relay бесполезными — PsExec не сможет авторизоваться украденным NTLM-хешем.
3. **AppLocker и WDAC (вторая линия).** Запрет исполнения `PSEXESVC.exe` и любого бинарника, записанного в `C:\Windows` вне доверенных источников. Менее надёжна, чем LAPS, потому что обходится через script-based атаки (PowerShell, WMI, `mshta`), но в чистом PsExec-сценарии срабатывает.
4. **Мониторинг (третья линия).** Sysmon Event ID 13 и Security 4697 (создание службы) и 5140/5145 (доступ к ADMIN$ и IPC$) — алерт на паттерн «TREE_CONNECT ADMIN$ — CREATE PSEXESVC.exe — CreateService». Это ловит PsExec даже если бинарник подписан.
5. **По умолчанию в современных Windows:** SMB signing по умолчанию включён на клиентах (но не обязателен на серверах до Windows 11 и Server 2022, где его можно сделать обязательным); `ADMIN$` и `IPC$` доступны только аутентифицированным админам; PsExec не блокируется ОС — это ответственность политик и EDR.

## Why defenses break

Классы bypass'ов — скелет задач этой категории:

- **Bypass 1: SMB signing есть, но не обязателен.** Если на целевом сервере политика «Require SMB signing» выключена (частый случай на legacy и ICS-хостах), pass-the-hash работает, и PsExec проходит аутентификацию украденным хешем без plaintext-пароля. Защита есть, но не покрывает случай «сервер не требует подпись».
- **Bypass 2: LAPS включён, но атакующий уже внутри домена.** LAPS защищает локальные админ-пароли, но если атакующий получил доменные credentials (или скомпрометировал DC), он может читать LAPS-пароли из AD через `ms-Mcs-AdmPwd` — то есть LAPS превращается в ещё один вектор, если ACL на атрибут не ограничен.
- **Bypass 3: AppLocker в audit-режиме.** Многие среды держат AppLocker в audit из-за страха сломать бизнес-процессы. Тогда `PSEXESVC.exe` просто пишется в лог, но запускается. Защита «есть», но enforce отсутствует.
- **Bypass 4: PsExec не нужен — есть WMI и WinRM и SCCM.** Если мониторинг заточен именно под `PSEXESVC.exe` и `ADMIN$`, атакующий переключается на `wmiexec` (WMI через RPC), `psexec.py`-аналоги, `Invoke-Command` (WinRM, 5985) или легитимный SCCM и Ansible. Паттерн «создание службы» остаётся, но транспорт другой — сигнатурный детект по имени файла не срабатывает.
- **Bypass 5: Token manipulation и stolen session.** Атакующий может украсть активную NTLM или Kerberos-сессию легитимного админа (через `secretsdump` или `mimikatz`) и использовать её для PsExec, не имея ни пароля, ни хеша на руках — тогда и LAPS, и парольная политика не помогают, потому что сессия валидна.

## References

- [Sysinternals PsExec](https://learn.microsoft.com/en-us/sysinternals/downloads/psexec)
- [MITRE ATT&CK — T1021.002 SMB/Windows Admin Shares](https://attack.mitre.org/techniques/T1021/002/)
- [MITRE ATT&CK — T1570 Lateral Movement](https://attack.mitre.org/techniques/T1570/)
- [MITRE ATT&CK — T1003 OS Credential Dumping](https://attack.mitre.org/techniques/T1003/)
- [Microsoft — Local Administrator Password Solution (LAPS)](https://learn.microsoft.com/en-us/security/compass/privileged-access-deployment)
- [Microsoft — SMB Signing and Extended Protection for Authentication](https://learn.microsoft.com/en-us/windows-server/storage/file-server/file-server-smb-overview)
- [Impacket — psexec.py (аналог PsExec для атак)](https://github.com/fortra/impacket/blob/master/examples/psexec.py)
- [Sysmon Event IDs reference](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon)
- [CyberDefenders — PsExec Hunt Lab](https://cyberdefenders.org/blueteam-ctf-challenges/psexec-hunt/)
