# PsExec Hunt Lab

| | |
|---|---|
| **Платформа / Событие** | cyberdefenders |
| **Категория** | network forensics |
| **Сложность** | easy |
| **Статус** | done |
| **Дата решения** | 01.12.2026 |
| **Ссылка на таск** | [task](https://cyberdefenders.org/blueteam-ctf-challenges/psexec-hunt/) |

## TL;DR

Атакующий, уже имея доступ к хосту `10.0.0.130`, использует украденные/легитимные
админ-учётки (`ssales`) для lateral movement через **PsExec**: аутентификация по
NTLMSSP, копирование `PSEXESVC.exe` в админ-шару `ADMIN$` (`C:\Windows`), создание
службы через RPC-канал `\svcctl` и обмен командами через `IPC$`. Жертвы —
`SALES-PC` и `MARKETING-PC`. Фикс: запрет анонимного/удалённого доступа к `ADMIN$`/`IPC$`,
SMB signing, LAPS, мониторинг создания служб (Sysmon Event ID 13/4697).

## Recon

```bash
file psexec-hunt.pcapng

psexec-hunt.pcapng: pcapng capture file - version 1.0
```

## Steps

### Q1: To effectively trace the attacker's activities within our network, can you identify the IP address of the machine from which the attacker initially gained access?

Обращаемся сначала к `Statistics->Conversations->IPv4` и видим следующее:
![fig1.png](fig1.png)

Замечаем что `10.0.0.130` уж больно много пакетов отправил и получил.
Давайте посмотрим на стату по SMB:
![fig2.png](fig2.png)

Ответ: `10.0.0.130`

### Q2: To fully understand the extent of the breach, can you determine the machine's hostname to which the attacker first pivoted?

Ставим фильтр `ntlmssp.challenge.target_name` и в деталях пакета наблюдаем следующее:
![fig3.png](fig3.png)

Ответ: `SALES-PC`

### Q3: Knowing the username of the account the attacker used for authentication will give us insights into the extent of the breach. What is the username utilized by the attacker for authentication?

Я предположил что есть фильтр по кадрам аутентификации smb и нашел такой фильтр: `ip.src_host == 10.0.0.130 &&  smb2.auth_frame`

А затем просто увидел следующее в первом же пакете:
![q3.png](q3.png)

Ответ: `ssales`

### Q4: After figuring out how the attacker moved within our network, we need to know what they did on the target machine. What's the name of the service executable the attacker set up on the target?

Тут все просто, ищем файлы в `File -> Export Objects -> SMB` и находим все файлы:
![q4.png](q4.png)

Ответ: `PSEXESVC.exe`

### Q5: We need to know how the attacker installed the service on the compromised machine to understand the attacker's lateral movement tactics. This can help identify other affected systems. Which network share was used by PsExec to install the service on the target machine?

Достаточно покопаться в трафике от нашего атакера по smbtree, фильтр `ip.src_host == 10.0.0.130 &&  smb2.tree`
![q5.png](q5.png)

Ответ: `ADMIN$`

### Q6: We must identify the network share used to communicate between the two machines. Which network share did PsExec use for communication?

По информации из скрина `Q4` также находим ответ и на этот вопрос:
![q4.png](q4.png)

Ответ: `IPC$`

### Q7: Now that we have a clearer picture of the attacker's activities on the compromised machine, it's important to identify any further lateral movement. What is the hostname of the second machine the attacker targeted to pivot within our network?

Используя фильтр `ntlmssp.challenge.target_name` замечаем второй IP с которого инфа идет на IP атакующего:
`10.0.0.131`, изучая содержимое пакета находим HOST:
![q7.png](q7.png)

Ответ: `MARKETING-PC`

## Why it works

Ментальная модель: **чему именно Windows доверяет**, почему защита не сработала.

PsExec не эксплуатирует «дыру» в классическом смысле — он злоупотребляет
**легитимным доверием ядра к администратору**. Цепочка доверий:

1. **SMB-сервер доверяет аутентифицированному админу.** Как только NTLMSSP-сессия
   успешно завершена (логин `ssales` прошёл), сервер открывает админ-шары
   `ADMIN$` и `IPC$`. Это штатное поведение: админ по определению имеет право
   писать в `C:\Windows` и создавать службы.
2. **Service Control Manager (SCM) доверяет RPC-вызову `CreateService`.** PsExec
   подключается к именованному каналу `\svcctl` поверх `IPC$` и просит SCM
   зарегистрировать службу `PSEXESVC` с бинарником `C:\Windows\PSEXESVC.exe`. SCM
   не проверяет, «хороший» ли это exe — он проверяет, что у клиента есть
   `SeServiceLogonRight`/админ-права, и они есть.
3. **SMB-загрузчик доверяет имени файла.** `PSEXESVC.exe` копируется в `ADMIN$`
   как обычный файл; EDR без подписи на бинарник не блокирует запись, потому что
   это «просто файл в Windows-папке».
4. **Пользователь доверяет утилите из Sysinternals.** PsExec — официальная
   Microsoft-утилита, поэтому её трафик (SMB2 + RPC) часто попадает в whitelist
   сетевых правил как «нормальная админская активность».

Класс bypass'ов: **Living-off-the-Land (LoLBin) + abuse of legitimate admin
shares**. Никакого эксплойта нет — атакующий просто делает то, что делает любой
системный администратор, но со злой целью. Поэтому сигнатурные средства
(антивирус по хешу `PSEXESVC.exe`) часто бесполезны: бинарник легитимный и
подписанный.

## Defense

Как закрыть такую дыру правильно, а не «валидировать ввод»:

1. **Ограничить доступ к админ-шарам.** Правило файрвола/групповой политики:
   блокировать входящий SMB (445) с любых сегментов, кроме выделенных админ-
   рабочих станций. `ADMIN$`/`IPC$` не должны быть доступны с пользовательских
   машин — именно так PsExec и ходит между хостами.
2. **SMB Signing + EPA (Extended Protection for Authentication).** Включить
   обязательное подписание SMB (`Microsoft/Windows/Network/...` → Require
   signing) и EPA для RPC/HTTP. Это ломает pass-the-hash и relay-атаки, которыми
   PsExec часто поднимается с украденных хешей.
3. **LAPS (Local Administrator Password Solution).** Разные локальные пароли
   админа на каждой машине. Если `ssales`-пароль украден с одной машины, он
   перестаёт работать на `SALES-PC`/`MARKETING-PC` — цепочка lateral movement
   обрывается.
4. **AppLocker / WDAC в enforce-режиме.** Запрет исполнения `PSEXESVC.exe` и
   любого бинарника, записанного в `C:\Windows` не через MSI/SCCM. PsExec
   физически не сможет запустить свой service-binary.
5. **Мониторинг событий SCM и SMB.** Sysmon Event ID 13 (Registry SetValue на
   `HKLM\SYSTEM\CurrentControlSet\Services\*`) + Windows Security 4697
   (установка службы) + 5140/5145 (доступ к сетевой шаре) — алерт на связку
   «создание службы с бинарником в `C:\Windows`» + «TREE_CONNECT к ADMIN$».
   Именно это паттерн PsExec.
6. **Сегментация сети + NAC.** Пользовательские хосты (`SALES-PC`,
   `MARKETING-PC`) не должны иметь SMB-доступ друг к другу по умолчанию.

## Artifacts

- `psexec-hunt.pcapng` — сетевой дамп (SMB2 + NTLMSSP + RPC)
- `fig1.png` — Statistics -> Conversations -> IPv4 (всплеск трафика на `10.0.0.130`)
- `fig2.png` — Statistics -> Conversations -> SMB (подтверждение источника)
- `fig3.png` — NTLMSSP `challenge.target_name` = `SALES-PC`
- `q3.png` — `smb2.auth_frame` → username `ssales`
- `q4.png` — File -> Export Objects -> SMB -> `PSEXESVC.exe`
- `q5.png` — `smb2.tree` -> `ADMIN$`
- `q6.png` — `smb2.tree` -> `IPC$` (канал коммуникации)
- `q7.png` — второй `target_name` = `MARKETING-PC` (вторая жертва)

## References

- [Sysinternals PsExec](https://learn.microsoft.com/en-us/sysinternals/downloads/psexec)
- [MITRE ATT&CK — T1021.002 SMB/Windows Admin Shares](https://attack.mitre.org/techniques/T1021/002/)
- [MITRE ATT&CK — T1570 Lateral Movement: Remote Services](https://attack.mitre.org/techniques/T1570/)
- [MITRE ATT&CK — T1562.001 Disable or Modify Tools](https://attack.mitre.org/techniques/T1562/001/)
- [Microsoft — Local Administrator Password Solution (LAPS)](https://learn.microsoft.com/en-us/security/compass/privileged-access-deployment)
- [Microsoft — SMB Signing and Extended Protection for Authentication](https://learn.microsoft.com/en-us/windows-server/storage/file-server/file-server-smb-overview)
- [Sysmon Event IDs (13, 4697, 5140/5145)](https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon)
- [CyberDefenders — PsExec Hunt Lab](https://cyberdefenders.org/blueteam-ctf-challenges/psexec-hunt/)://owasp.org/…)
