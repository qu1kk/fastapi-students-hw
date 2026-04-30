import pytest
from fastapi.testclient import TestClient
from main import app
import uuid

# Генерируем уникальное имя пользователя
TEST_USER = f"tester_{uuid.uuid4().hex[:6]}"
TEST_PASSWORD = "testpassword123"

test_data = {"token": ""}

# ПРАВИЛЬНЫЙ ЗАПУСК КЛИЕНТА
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# ЭНДПОИНТ 1: Регистрация

def test_register_success(client):
    response = client.post(
        "/auth/register",
        json={"username": TEST_USER, "password": TEST_PASSWORD, "role": "admin"}
    )
    assert response.status_code == 200
    assert response.json()["username"] == TEST_USER

def test_register_duplicate_error(client):
    response = client.post(
        "/auth/register",
        json={"username": TEST_USER, "password": TEST_PASSWORD, "role": "admin"}
    )
    assert response.status_code == 400

# ЭНДПОИНТ 2: Авторизация

def test_login_success(client):
    response = client.post(
        "/auth/login",
        data={"username": TEST_USER, "password": TEST_PASSWORD} 
    )
    assert response.status_code == 200
    test_data["token"] = response.json()["access_token"]

def test_login_wrong_password(client):
    response = client.post(
        "/auth/login",
        data={"username": TEST_USER, "password": "wrongpassword"}
    )
    assert response.status_code == 400

# ЭНДПОИНТ 3: Получение всех студентов

def test_get_students_success(client):
    headers = {"Authorization": f"Bearer {test_data['token']}"}
    response = client.get("/students/", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_students_unauthorized(client):
    response = client.get("/students/") 
    assert response.status_code == 401

# ЭНДПОИНТ 4: Создание студента

def test_create_student_success(client):
    headers = {"Authorization": f"Bearer {test_data['token']}"}
    student_data = {
        "last_name": "Тестов",
        "first_name": "Тест",
        "faculty": "ФИИТ",
        "course": "Программирование",
        "grade": 5
    }
    response = client.post("/students/", json=student_data, headers=headers)
    assert response.status_code == 200

def test_create_student_invalid_data(client):
    headers = {"Authorization": f"Bearer {test_data['token']}"}
    student_data = {"last_name": "Тестов"} # Неполные данные
    response = client.post("/students/", json=student_data, headers=headers)
    assert response.status_code == 422 

# ЭНДПОИНТ 5: Получение по факультету

def test_get_by_faculty_success(client):
    headers = {"Authorization": f"Bearer {test_data['token']}"}
    response = client.get("/students/faculty/ФИИТ", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_by_faculty_unauthorized(client):
    response = client.get("/students/faculty/ФИИТ")
    assert response.status_code == 401