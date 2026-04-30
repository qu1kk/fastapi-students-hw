from fastapi import FastAPI, Depends, APIRouter, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import csv
import io
import crud, models, schemas, security
from database import engine, get_db
import jwt
from jwt.exceptions import InvalidTokenError
from fastapi import BackgroundTasks # Добавлено
from typing import List # Добавлено
from fastapi_cache import FastAPICache # Для Redis
from fastapi_cache.backends.redis import RedisBackend # Для Redis
from fastapi_cache.decorator import cache # Для Redis
from redis import asyncio as aioredis # Для Redis
from database import engine, get_db, SessionLocal

# Создаем таблицы в БД при запуске
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Students DB Homework")

@app.on_event("startup")
async def startup():
    redis = aioredis.from_url("redis://localhost:6379", encoding="utf8", decode_responses=True)
    FastAPICache.init(RedisBackend(redis), prefix="fastapi-cache")

# --- ЛОГИКА АВТОРИЗАЦИИ ---
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, security.SECRET_KEY, algorithms=[security.ALGORITHM])
        username: str = payload.get("sub")
        if username is None: raise HTTPException(status_code=401)
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="Неверный токен")
    
    user = crud.get_user(db, username)
    if user is None: raise HTTPException(status_code=401)
    return user

auth_router = APIRouter(prefix="/auth", tags=["auth"])

@auth_router.post("/register")
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user(db, user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
        
    return crud.create_user(db, user)

@auth_router.post("/login", response_model=schemas.Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = crud.get_user(db, form.username)
    if not user or not security.verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Неверные данные")
    token = security.create_access_token({"sub": user.username})
    return {"access_token": token, "token_type": "bearer"}

app.include_router(auth_router)

# --- ЭНДПОИНТЫ (ДОБАВЛЕНА ЗАЩИТА dependencies=[Depends(get_current_user)]) ---

# Сама функция, которая будет работать в фоне
def import_csv_background_task(file_path: str):
    db = SessionLocal() 
    try:
        with open(file_path, mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                student_data = schemas.StudentCreate(
                    last_name=row["Фамилия"],
                    first_name=row["Имя"],
                    faculty=row["Факультет"],
                    course=row["Курс"],
                    grade=int(row["Оценка"])
                )
                crud.create_student(db=db, student=student_data)
    except Exception as e:
        print(f"Ошибка фонового импорта: {e}")
    finally:
        db.close()

# Эндпоинт, который просто принимает путь и отдает задачу в фон
@app.post("/import-csv/", dependencies=[Depends(get_current_user)])
def import_students_from_csv(file_path: str, background_tasks: BackgroundTasks):
    background_tasks.add_task(import_csv_background_task, file_path)
    return {"message": f"Процесс импорта из файла '{file_path}' запущен в фоновом режиме."}

# Функция для фонового удаления
def bulk_delete_background_task(student_ids: List[int]):
    db = SessionLocal()
    try:
        for student_id in student_ids:
            crud.delete_student(db, student_id)
    except Exception as e:
        print(f"Ошибка фонового удаления: {e}")
    finally:
        db.close()

# Эндпоинт для массового удаления
@app.post("/students/bulk-delete/", dependencies=[Depends(get_current_user)])
def bulk_delete_students(student_ids: List[int], background_tasks: BackgroundTasks):
    background_tasks.add_task(bulk_delete_background_task, student_ids)
    return {"message": f"Процесс удаления {len(student_ids)} записей запущен в фоновом режиме."}

@app.post("/students/", response_model=schemas.StudentResponse, dependencies=[Depends(get_current_user)])
def create_student_endpoint(student: schemas.StudentCreate, db: Session = Depends(get_db)):
    return crud.create_student(db=db, student=student)

@app.get("/students/", response_model=list[schemas.StudentResponse], dependencies=[Depends(get_current_user)])
@cache(expire=60)
def read_all_students(db: Session = Depends(get_db)):
    return crud.get_all_students(db)

@app.put("/students/{student_id}", response_model=schemas.StudentResponse, dependencies=[Depends(get_current_user)])
def update_student_endpoint(student_id: int, student: schemas.StudentUpdate, db: Session = Depends(get_db)):
    updated = crud.update_student(db, student_id, student)
    if not updated: raise HTTPException(status_code=404, detail="Студент не найден")
    return updated

@app.delete("/students/{student_id}", dependencies=[Depends(get_current_user)])
def delete_student_endpoint(student_id: int, db: Session = Depends(get_db)):
    deleted = crud.delete_student(db, student_id)
    if not deleted: raise HTTPException(status_code=404, detail="Студент не найден")
    return {"message": "Студент удален"}

@app.get("/students/faculty/{faculty}", response_model=list[schemas.StudentResponse], dependencies=[Depends(get_current_user)])
@cache(expire=60)
def get_by_faculty(faculty: str, db: Session = Depends(get_db)):
    return crud.get_students_by_faculty(db, faculty)

@app.get("/courses/unique/", dependencies=[Depends(get_current_user)])
@cache(expire=60)
def get_unique_courses(db: Session = Depends(get_db)):
    return {"unique_courses": crud.get_unique_courses(db)}

@app.get("/students/failing/{course}", response_model=list[schemas.StudentResponse], dependencies=[Depends(get_current_user)])
@cache(expire=60)
def get_failing_students(course: str, db: Session = Depends(get_db)):
    return crud.get_failing_students(db, course)

@app.get("/faculty/{faculty}/average-grade", dependencies=[Depends(get_current_user)])
@cache(expire=60)
def get_average_grade(faculty: str, db: Session = Depends(get_db)):
    avg_grade = crud.get_average_grade_by_faculty(db, faculty)
    return {"faculty": faculty, "average_grade": avg_grade}

@app.get("/export-csv/", dependencies=[Depends(get_current_user)])
def export_students_to_csv(db: Session = Depends(get_db)):
    students = crud.get_all_students(db)
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["Фамилия", "Имя", "Факультет", "Курс", "Оценка"])
    for s in students:
        writer.writerow([s.last_name, s.first_name, s.faculty, s.course, s.grade])
    response = StreamingResponse(iter([stream.getvalue()]), media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=export_students.csv"
    return response