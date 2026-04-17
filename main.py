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

# Создаем таблицы в БД при запуске
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Students DB Homework")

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

@app.post("/import-csv/", dependencies=[Depends(get_current_user)])
def import_students_from_csv(db: Session = Depends(get_db)):
    try:
        with open("students.csv", mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            count = 0
            for row in reader:
                student_data = schemas.StudentCreate(
                    last_name=row["Фамилия"],
                    first_name=row["Имя"],
                    faculty=row["Факультет"],
                    course=row["Курс"],
                    grade=int(row["Оценка"])
                )
                crud.create_student(db=db, student=student_data)
                count += 1
            return {"message": f"Успешно импортировано {count} записей."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка импорта: {str(e)}")

@app.post("/students/", response_model=schemas.StudentResponse, dependencies=[Depends(get_current_user)])
def create_student_endpoint(student: schemas.StudentCreate, db: Session = Depends(get_db)):
    return crud.create_student(db=db, student=student)

@app.get("/students/", response_model=list[schemas.StudentResponse], dependencies=[Depends(get_current_user)])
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
def get_by_faculty(faculty: str, db: Session = Depends(get_db)):
    return crud.get_students_by_faculty(db, faculty)

@app.get("/courses/unique/", dependencies=[Depends(get_current_user)])
def get_unique_courses(db: Session = Depends(get_db)):
    return {"unique_courses": crud.get_unique_courses(db)}

@app.get("/students/failing/{course}", response_model=list[schemas.StudentResponse], dependencies=[Depends(get_current_user)])
def get_failing_students(course: str, db: Session = Depends(get_db)):
    return crud.get_failing_students(db, course)

@app.get("/faculty/{faculty}/average-grade", dependencies=[Depends(get_current_user)])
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