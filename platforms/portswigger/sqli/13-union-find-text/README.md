# Lab: SQL injection UNION attack, finding a column containing text


| | |
|---|---|
| **Платформа / Событие** | portswigger/sqli |
| **Категория** | web |
| **Сложность** | PRACTITIONER |
| **Статус** | done |
| **Дата решения** | 09.12.2026 |
| **Ссылка на таск** | https://portswigger.net/web-security/sql-injection/union-attacks/lab-find-column-containing-text |

## TL;DR

SQL-инъекция через `UNION` в параметре `category`
(endpoint `/filter`): ввод конкатенируется в запрос без разделения кода и данных,
поэтому апостроф закрывает литерал, а хвост исполняется как SQL.

Путь: 
1. `ORDER BY` -> число столбцов (3)
2. `UNION SELECT` с текстовым маркером → находим столбец, который рендерит строку (он же выведет данные).

Фикс: параметризованные запросы.

## Recon

Ничего особенного, базовая лаба на `sqli` внутри `url`: 

`https://<ID>.web-security-academy.net/filter?category=Gifts`


## Steps

### 1. Проверка на SQLI

Делаем простейший запрос на проверку `sqli`:

payload: `' OR 1=1-- - `

И видим:
![fig1.png](fig1.png)

Запрос обработан как ни в чем не бывало.

### 2. Определение числа столбцов в запросе. Подготовка к `UNION ATTACK`

Замечаем, что вывело таблицу из 3 полей, убедимся, что их ровно 3:

payload: `' ORDER BY 3-- -`

![fig2.png](fig2.png)

Для 3 все сработало, осталось убедиться, что их ровно 3:

payload: `' ORDER BY 4-- -`

![fig3.png](fig3.png)

Получили ошибку, значит столбцов ровно 3.

### 3. Атака

Теперь нужно определить в каком столбце можно выводить текстовое значение:

Есть разные подходы:
1. Перебор `NULL` и `<CODE>`:
   В итоге найдем такое:
   payload: `Gifts' UNION SELECT NULL, 'CODE', NULL--`
2. Используем вот такой payload: `Gifts' UNION ALL SELECT '0','1','1234'--`
   А затем 'глазками' определяем где текст:
   ![fig4.png](fig4.png)

   > `ALL` здесь нужен, чтобы в случае подобной записи, наша тоже вывелась. 
   > Она позволяет вывести дубликаты, ибо сам по себе `UNION` режет дубли
   > но мы могли юзать: `' UNION SELECT '0','1','1234'--` и не беспокоится про `ALL`

Затем пишем финальный пейлоад и получаем решенную лабу:

payload-1: `Gifts' UNION SELECT NULL, '<CODE>', NULL--`

payload-2: `' UNION ALL SELECT '0','<CODE>','1234'--`

![final.png](final.png)

## Why it works

Ментальная модель: **сервер не различает код и данные**.

Запрос собирается строкой вида `SELECT name, description, price FROM products WHERE category = '<ввод>'`.

Всё, что пользователь ввёл после закрытия апострофа, — уже не данные, а синтаксис SQL.

Поэтому `' OR 1=1--` превращается в тавтологию и выводит все строки, а `UNION SELECT ...` приклеивает к результату ещё одну строку, которую приложение честно рендерит как карточку товара.

`UNION` работает по правилу совпадения: одинаковое число столбцов в обеих частях и совместимые типы. Отсюда два приёма:

- **NULL в не-текстовых колонках** — `NULL` приводится к любому типу,
  поэтому подставляется туда, где лежит `price` (число) или другой скаляр, и запрос не падает на несовпадении типов.
- **строка в текстовой колонке** — туда можно положить маркер (`<CODE>`, потом `password`),
  и он выедет на страницу.

Лаба ровно про это: найти *какая* из трёх колонок текстовая, чтобы знать, в какую позицию подставлять данные для извлечения.

## Defense

Основной и единственный правильный механизм — **разделение кода и данных через prepared statements / параметризованные запросы**, где `category` уходит как *значение*, а не как часть SQL-строки:

- Java: `PreparedStatement` с `?` и `setString(1, category)`.
- Python: `cursor.execute("SELECT ... WHERE category = %s", (category,))` (psycopg2 / mysql-connector).
- PHP: PDO `prepare` + `bindValue`, либо `?`-плейсхолдер.

Плюс defense-in-depth (не заменяет параметризацию):
- **Белый список значений.**\
  Категории конечны (`Gifts`, `Food & Drink`, `Lifestyle`, `Toys & Games`, `Clothing...`). 
  Это отсекает инъекцию на уровне логики.

- **Минимальные привилегии БД-пользователя.**\
  Сервису каталога не нужен доступ к таблице `users` — read-only на нужные таблицы,
  без `DROP`/`GRANT`. Тогда даже успешная инъекция не вынесет пароли.

- **Экранирование**\
  (например, `mysql_real_escape_string`) — хрупкий костыль,
  зависит от кодировки и контекста;
  > использовать только если параметризация невозможна, и то как временную меру.

Ключевая формулировка: дыра не потому что "не валидировали ввод",
а потому что ввод *стал синтаксисом*.
Лечится не проверкой на `'`, а тем, чтобы **ввод никогда не попадал в SQL-строку**.


## Artifacts

- `fig1.png` ... `final.png` — скриншоты по шагам (тавтология → `ORDER BY 3` → `ORDER BY 4` = 500 → `UNION` с маркерами → solved).


## References

- [PortSwigger: SQL injection UNION attack, finding a column containing text](https://portswigger.net/web-security/sql-injection/union-attacks/lab-find-column-containing-text)
- [PortSwigger: SQL injection UNION attacks (теория)](https://portswigger.net/web-security/sql-injection/union-attacks)
- [PortSwigger: SQL injection cheat sheet](https://portswigger.net/web-security/sql-injection/cheat-sheet)
- [OWASP: SQL Injection](https://owasp.org/www-community/attacks/SQL_Injection)
- [OWASP: SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
- [CWE-89: SQL Injection](https://cwe.mitre.org/data/definitions/89.html)
- [CWE-74: Injection](https://cwe.mitre.org/data/definitions/74.html)
