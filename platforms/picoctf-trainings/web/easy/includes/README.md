<!-- конвертировано из includes.typ, tools/typ2readme.py -->

| | |
|---|---|
| **Платформа / Событие** | picoCTF Trainings |
| **Категория** | Web |
| **Сложность** | Easy 100 pts |
| **Статус** | done |
| **Дата решения** | 19 июля 2026 |
| **Ссылка на таск** | [task](https://learn.cylabacademy.org/library?page=1&difficulty=1&category=1&search=Includes) |

# Includes

## Задание

Can you get the flag?

## Решение

Открываем DevTools:Network:Response

style.css:
```css
body {
  background-color: lightblue;
}

/*  picoCTF{1nclu51v17y_1of2_  */
```

script.js
```javascript

function greetings()
{
  alert("This code is in a separate file!");
}

//  f7w_2of2_df589022}
```
