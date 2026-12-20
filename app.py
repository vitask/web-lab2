import hashlib
import re

from flask import Flask, jsonify, redirect, render_template, request
from flasgger import Swagger, swag_from

import utils

app = Flask(__name__)
app.json.ensure_ascii = False

VERIFY_TOKEN = 'TUSUR-SKALENKO-20261220-6AEADF57'

app.config["SWAGGER"] = {"specs_route": "/docs/", "uiversion": 3}
Swagger(app, template={"info": {"title": "Журнал успеваемости", "version": "1.0"}})

utils.init_db()


def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.split('\n')]
    lines = [line for line in lines if line]
    lines = [re.sub(r'\s+', ' ', line) for line in lines]

    return '\n'.join(lines)


@app.after_request
def add_verify_hash(response):
    if (request.method == 'GET'
            and request.path.startswith('/api/')
            and response.status_code == 200
            and VERIFY_TOKEN in response.get_data(as_text=True)):
        body = response.get_data(as_text=True)
        normalized = normalize_text(body)

        response.headers['X-Verify-Hash'] = hashlib.sha256(
            normalized.encode('utf-8')
        ).hexdigest()

    return response


# Пример для POST и PUT в Swagger UI.
example = {"name": "Соколова Мария Олеговна", "group_name": "ИТ-23",
           "subject": "Базы данных", "semester": 4, "hours": 144, "grade": 5}
body = {"name": "student", "in": "body", "required": True,
        "schema": {"type": "object", "example": example}}
number_param = {"name": "number", "in": "path", "type": "integer", "required": True}


@app.errorhandler(400)
@app.errorhandler(404)
def error(e):
    if request.path.startswith("/api/"):
        return jsonify(error=e.description), e.code
    return render_template("index.html", error=e.description), e.code


def sorting():
    return request.args.get("sort", "id"), request.args.get("order", "asc")


@app.get("/")
def index():
    key, order = sorting()
    rows = utils.records(key, order)
    return render_template("index.html", rows=rows, stats=utils.statistics(rows),
                           fields=utils.fields, key=key, order=order)


@app.route("/add", methods=["GET", "POST"])
@app.route("/edit/<int(max=2147483647):number>", methods=["GET", "POST"])
def form(number=None):
    if request.method == "POST":
        data = request.form.to_dict()
        for key in utils.limits:
            data[key] = request.form.get(key, type=int)
        utils.save(data, number)
        return redirect("/")
    data = utils.find(number) if number is not None else {}
    return render_template("index.html", data=data, number=number, fields=utils.fields,
                           limits=utils.limits, keys=utils.columns)


@app.post("/delete/<int(max=2147483647):number>")
def delete(number):
    utils.remove(number)
    return redirect("/")


# Методы API возвращают те же данные, что и страницы журнала.
@app.get("/api/students")
@swag_from({"parameters": [
    {"name": "sort", "in": "query", "type": "string", "enum": list(utils.fields)},
    {"name": "order", "in": "query", "type": "string", "enum": ["asc", "desc"]}],
    "responses": {200: {"description": "Список записей"}}})
def students():
    """Получить записи с сортировкой"""
    return utils.records(*sorting())


@app.get("/api/students/stats")
def stats():
    """Вычислить минимум, максимум и среднее
    ---
    responses:
      200:
        description: Статистика по числовым полям
    """
    return utils.statistics(utils.records("id", "asc"))


@app.post("/api/students")
@swag_from({"parameters": [body], "responses": {201: {"description": "Создано"}}})
def create():
    """Добавить результат"""
    return utils.save(request.get_json(silent=True)), 201


item = "/api/students/<int(max=2147483647):number>"


@app.get(item)
@swag_from({"parameters": [number_param], "responses": {200: {"description": "Запись"}}})
def get_one(number):
    """Найти запись по ID"""
    return utils.find(number)


@app.put(item)
@swag_from({"parameters": [number_param, body],
            "responses": {200: {"description": "Изменено"}}})
def update(number):
    """Изменить все поля записи"""
    return utils.save(request.get_json(silent=True), number)


@app.patch(item)
@swag_from({
    "parameters": [number_param, {
        "name": "changes",
        "in": "body",
        "required": True,
        "schema": {
            "type": "object",
            "example": {"grade": 5}
        }
    }],
    "responses": {
        200: {"description": "Обновлённая запись"},
        400: {"description": "Неверные поля или значения"},
        404: {"description": "Запись не найдена"}
    }
})
def patch_student(number):
    """Изменить отдельные поля записи"""
    return utils.patch(number, request.get_json(silent=True))


@app.delete(item)
@swag_from({"parameters": [number_param], "responses": {200: {"description": "Удалено"}}})
def delete_one(number):
    """Удалить по ID"""
    utils.remove(number)
    return {"deleted": number}


if __name__ == "__main__":
    app.run(port=5002)
