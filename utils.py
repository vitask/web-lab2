import os
import sqlite3
from pathlib import Path

from flask import abort

path = os.getenv("DATABASE_PATH") or Path(__file__).with_name("students.db")
fields = {"id": "ID", "name": "ФИО студента", "group_name": "Группа",
          "subject": "Дисциплина", "semester": "Семестр", "hours": "Часы",
          "grade": "Оценка"}
limits = {"semester": (1, 12), "hours": (1, 10000), "grade": (2, 5)}
columns = list(fields)[1:]


def query(sql, params=()):
    # Открываем базу на время одного запроса и возвращаем строки как словари.
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        with db:
            return [dict(row) for row in db.execute(sql, params)]
    finally:
        db.close()


def init_db():
    # Начальные записи нужны только при создании таблицы.
    if not query("SELECT name FROM sqlite_master WHERE name='students'"):
        query("""CREATE TABLE students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, group_name TEXT NOT NULL, subject TEXT NOT NULL,
            semester INTEGER NOT NULL, hours INTEGER NOT NULL, grade INTEGER NOT NULL
        )""")
        query("""INSERT INTO students (name, group_name, subject, semester, hours, grade)
            VALUES ('Орлов Илья Сергеевич', 'ИТ-21', 'Программирование', 3, 144, 5),
                   ('Белова Анна Олеговна', 'ИТ-22', 'Математика', 2, 108, 4),
                   ('Зуев Павел Игоревич', 'ИТ-21', 'Физика', 3, 72, 3),
                   ('Орлов Илья Сергеевич', 'ИТ-21', 'Физика', 2, 108, 4)""")


def records(key, order):
    if key not in fields or order not in ("asc", "desc"):
        abort(400, "Проверьте параметры сортировки")
    rows = query("SELECT * FROM students ORDER BY id")

    # Русские строки сравниваем без учёта регистра.
    def value(row):
        item = row[key]
        return item.casefold() if isinstance(item, str) else item

    return sorted(rows, key=value, reverse=order == "desc")


def statistics(rows):
    result = {}
    for key in ("id", "semester", "hours", "grade"):
        values = [row[key] for row in rows]
        result[key] = {
            "minimum": min(values, default=None),
            "maximum": max(values, default=None),
            "average": sum(values) / len(values) if values else None
        }
    return result


def first(rows):
    if not rows:
        abort(404, "Запись не найдена")
    return rows[0]


def validate(data):
    for key, value in data.items():
        if key in limits:
            low, high = limits[key]

            if type(value) is not int or not low <= value <= high:
                abort(400, f"{fields[key]} — целое число от {low} до {high}")
        else:
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
                abort(400, fields[key] + " — от 1 до 100 символов")

            data[key] = value.strip()


def patch(number, data):
    if not isinstance(data, dict) or not data:
        abort(400, "Передайте хотя бы одно поле записи")

    if not set(data).issubset(columns):
        abort(400, "Нельзя менять ID или добавлять неизвестные поля")

    validate(data)

    # Формируем запрос только для переданных полей.
    keys = [key for key in columns if key in data]
    changes = ", ".join(key + "=?" for key in keys)
    values = [data[key] for key in keys]

    sql = f"UPDATE students SET {changes} WHERE id=? RETURNING *"

    return first(query(sql, values + [number]))


def save(data, number=None):
    if not isinstance(data, dict) or set(data) != set(columns):
        abort(400, "Нужно заполнить шесть полей без ID")

    validate(data)

    if number is None:
        return query("""INSERT INTO students
            (name, group_name, subject, semester, hours, grade)
            VALUES (:name, :group_name, :subject, :semester, :hours, :grade)
            RETURNING *""", data)[0]

    data["id"] = number

    return first(query("""UPDATE students SET name=:name, group_name=:group_name,
        subject=:subject, semester=:semester, hours=:hours, grade=:grade
        WHERE id=:id RETURNING *""", data))


def find(number):
    return first(query("SELECT * FROM students WHERE id=?", (number,)))


def remove(number):
    first(query("DELETE FROM students WHERE id=? RETURNING id", (number,)))
