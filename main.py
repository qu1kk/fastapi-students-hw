from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import csv
import io

import models
import schemas
import crud
from database import engine, get_db

# Создаем таблицы в БД при запуске (замена Alembic для простоты ДЗ)
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Students DB Homework")

# --- Задание 2: Функция заполнения БД из файла ---
@app.post("/import-csv/")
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


# --- ЭНДПОИНТЫ ДЛЯ CRUD ---

@app.post("/students/", response_model=schemas.StudentResponse)
def create_student_endpoint(student: schemas.StudentCreate, db: Session = Depends(get_db)):
    return crud.create_student(db=db, student=student)

@app.get("/students/", response_model=list[schemas.StudentResponse])
def read_all_students(db: Session = Depends(get_db)):
    return crud.get_all_students(db)

@app.put("/students/{student_id}", response_model=schemas.StudentResponse)
def update_student_endpoint(student_id: int, student: schemas.StudentUpdate, db: Session = Depends(get_db)):
    updated = crud.update_student(db, student_id, student)
    if not updated:
        raise HTTPException(status_code=404, detail="Студент не найден")
    return updated

@app.delete("/students/{student_id}")
def delete_student_endpoint(student_id: int, db: Session = Depends(get_db)):
    deleted = crud.delete_student(db, student_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Студент не найден")
    return {"message": "Студент удален"}


# --- ЭНДПОИНТЫ ДЛЯ ЗАДАНИЙ 3 И 4 ---

# 3.1
@app.get("/students/faculty/{faculty}", response_model=list[schemas.StudentResponse])
def get_by_faculty(faculty: str, db: Session = Depends(get_db)):
    return crud.get_students_by_faculty(db, faculty)

# 3.2
@app.get("/courses/unique/")
def get_unique_courses(db: Session = Depends(get_db)):
    return {"unique_courses": crud.get_unique_courses(db)}

# 3.3
@app.get("/students/failing/{course}", response_model=list[schemas.StudentResponse])
def get_failing_students(course: str, db: Session = Depends(get_db)):
    return crud.get_failing_students(db, course)

# 4
@app.get("/faculty/{faculty}/average-grade")
def get_average_grade(faculty: str, db: Session = Depends(get_db)):
    avg_grade = crud.get_average_grade_by_faculty(db, faculty)
    return {"faculty": faculty, "average_grade": avg_grade}


# --- Задание 5 (Звездочка): Выгрузка всех данных в CSV ---
@app.get("/export-csv/")
def export_students_to_csv(db: Session = Depends(get_db)):
    students = crud.get_all_students(db)
    
    # Создаем виртуальный файл в памяти
    stream = io.StringIO()
    writer = csv.writer(stream)
    
    # Записываем заголовки
    writer.writerow(["Фамилия", "Имя", "Факультет", "Курс", "Оценка"])
    
    # Записываем данные
    for s in students:
        writer.writerow([s.last_name, s.first_name, s.faculty, s.course, s.grade])
    
    response = StreamingResponse(iter([stream.getvalue()]), media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=export_students.csv"
    return response