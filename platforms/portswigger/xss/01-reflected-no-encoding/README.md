# Lab: Reflected XSS into HTML context with nothing encoded

| | |
|---|---|
| **Платформа / Событие** | PortSwigger Web Security Academy |
| **Категория** | xss |
| **Сложность** | APPRENTICE |
| **Статус** | done |
| **Дата решения** | 2026-11-15 |
| **Ссылка на таск** | https://portswigger.net/web-security/cross-site-scripting/reflected/lab-html-context-nothing-encoded |

level: apprentice

## Description

This lab contains a simple reflected cross-site scripting vulnerability in the search functionality.

To solve the lab, perform a cross-site scripting attack that calls the alert function.

# Solution

Payload: `<script>alert(1)</script>`

![fig.png](fig.png)
