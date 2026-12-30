# infra

| | |
|---|---|
| **Платформа / Событие** | Standoff Bootcamp 7 |
| **Категория** | infra |
| **Сложность** | easy |
| **Статус** | done |
| **Дата решения** | 2026-11-21 |
| **Ссылка на таск** | [task](https://hackbase.standoff365.com/battle/7/risk/441) |

## TL;DR

Доступ к веб-почте Outlook (`https://10.124.1.203`, IIS) получен перебором пар логин/пароль в Burp Intruder (`Cluster bomb`): две пары с длиной ответа `1684` прошли аутентификацию, во входящих одной из них — флаг `0d272110-676e-4320-9ee1-5ed979699f01`.

## Description

Получите доступ к эл. почте любого сотрудника компании и отправьте письмо на адрес `getmailflag@edu.stf`.

`spray.txt`:
```text
password
anna
dancer
qwerty
12345678
omgpop
peanut
alexander
summer
ricardo
```

# Solution

В прошлом задании мы уже находили DNS службу `10.124.1.240#53`, 
а также мы знаем как выглядит почта `x@edu.stf`,
следовательно мы можем обратиться к DNS-серверу, чтобы узнать
IP-адрес почтового сервера `mail.edu.stf`:

```bash
nslookup mail.edu.stf 10.124.1.240
Server:         10.124.1.240
Address:        10.124.1.240#53

Name:   mail.edu.stf
Address: 10.124.1.203
```

Но могли и так сделать:
```bash
dig @10.124.1.240 edu.stf MX

; <<>> DiG 9.20.29-1~deb13u1-Debian <<>> @10.124.1.240 edu.stf MX
; (1 server found)
;; global options: +cmd
;; Got answer:
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 2144
;; flags: qr aa rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 2

;; OPT PSEUDOSECTION:
; EDNS: version: 0, flags:; udp: 1232
; COOKIE: c99645ce26069f05010000006add151da83658305ec75397 (good)
;; QUESTION SECTION:
;edu.stf.                       IN      MX

;; ANSWER SECTION:
edu.stf.                604800  IN      MX      10 mail.edu.stf.

;; ADDITIONAL SECTION:
mail.edu.stf.           604800  IN      A       10.124.1.203

;; Query time: 388 msec
;; SERVER: 10.124.1.240#53(10.124.1.240) (UDP)
;; WHEN: Sat Oct 24 20:29:21 UTC 2026
;; MSG SIZE  rcvd: 101
```

> Второй подход лучше тем, что мы не гадаем какое доменное имя у почтового сервиса

Раз мы нашли ip-address давайте просканируем его:
```bash
nmap -sV -p 80,443,8080,8443,25,143,993 10.124.1.203
Starting Nmap 7.95 ( https://nmap.org ) at 2026-10-24 20:34 UTC
Nmap scan report for 10.124.1.203
Host is up (0.088s latency).

PORT     STATE    SERVICE    VERSION
25/tcp   filtered smtp
80/tcp   filtered http
143/tcp  filtered imap
443/tcp  open     ssl/http   Microsoft IIS httpd 10.0
993/tcp  filtered imaps
8080/tcp filtered http-proxy
8443/tcp filtered https-alt
Service Info: OS: Windows; CPE: cpe:/o:microsoft:windows

Service detection performed. Please report any incorrect results at https://nmap.org/submit/ .
Nmap done: 1 IP address (1 host up) scanned in 23.30 seconds
```

На единственном открытом порту увидим форму `Outlook`:
![fig1.png](fig1.png)

Отключаем `intercept`.
Теперь перейдем к подбору пары логина и пароля через `Burp Suite Intruder`

Тут в типе атаки указываем `Cluster bomb attack` и брутим 2 параметра:
- логин, полученный на этапе внешней разведки
- пароль, список паролей нам предоставили в начале, а так могли использовать `seclists`

![fig2.png](fig2.png)

Запускаем атаку и видим следующее:

![fig3.png](fig3.png)

Из всех запросов у двоих наибольшая длина в `response`: `1684`.
Видимо эти пары прошли аутентификацию. 

Заходим в аккаунты и во входящих одного из аккаунтов увидим флаг: `0d272110-676e-4320-9ee1-5ed979699f01`

![fig4.png](fig4.png)

## Recon

Из предыдущих задач известно, что DNS-сервер `10.124.1.240` отвечает на запросы, а почта сотрудников имеет вид `x@edu.stf`. Через DNS найден почтовый сервер `mail.edu.stf` → `10.124.1.203`; сканирование показало единственный открытый порт `443/tcp` (Microsoft IIS 10.0) с формой входа Outlook, остальные почтовые порты (`25`, `143`, `993` и др.) отфильтрованы.

## Steps

1. Определить почтовый сервер через DNS: `dig @10.124.1.240 edu.stf MX` → `mail.edu.stf` → `10.124.1.203` (аналогично работает `nslookup mail.edu.stf 10.124.1.240`).
2. Сканирование почтового сервера: `nmap -sV -p 80,443,8080,8443,25,143,993 10.124.1.203` — открыт только `443/tcp` (Microsoft IIS 10.0, Windows).
3. На `https://10.124.1.203` — форма входа Outlook; отключить `intercept` в Burp Suite.
4. Подготовить списки для перебора: логины сотрудников из внешней разведки и пароли из `spray.txt` (либо `seclists`).
5. Burp Suite Intruder, тип атаки `Cluster bomb` — перебор двух позиций: логин × пароль.
6. Отфильтровать результаты по длине ответа: у двух пар длина `1684` — они прошли аутентификацию.
7. Войти в оба аккаунта; во входящих одного из них находится флаг.

## Artifacts

- `spray.txt` — список паролей, выданный в условии задачи.
- `targets.txt` — список целей внешнего периметра (составлен на этапе разведки).
- `fig1.png` — форма входа Outlook на `https://10.124.1.203`.
- `fig2.png` — настройка атаки `Cluster bomb` в Burp Intruder.
- `fig3.png` — результаты перебора с отличающейся длиной ответа.
- `fig4.png` — письмо с флагом во входящих.

## Why it works

Класс атаки — перебор учётных данных (brute force) против формы веб-почты: количество попыток входа не ограничивается, учётные записи не блокируются после серии неудач, MFA не требуется. Атака `Cluster bomb` подбирает комбинации логин/пароль независимо по двум позициям, а детерминированная длина ответа (`1684` против остальных) позволяет надёжно выделять успешные попытки. Список паролей при этом слабый и распространённый, поэтому перебор сходится за минуты.

## Defense

- Ввести ограничение частоты попыток входа и временную блокировку учётных записей/источников при серии неудач.
- Включить MFA для доступа к веб-почте и запретить распространённые пароли политикой паролей.
- Алертить на аномалии аутентификации: множество неудачных попыток с одного источника и перебор по нескольким учётным записям.

## References

- Документация Burp Intruder (PortSwigger): https://portswigger.net/burp/documentation/desktop/tools/intruder
