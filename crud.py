from sqlalchemy.orm import Session
from sqlalchemy import func
import models
import schemas
import security

def get_user(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def create_user(db: Session, user_create: schemas.UserCreate):
    hashed_pw = security.get_password_hash(user_create.password)
    db_user = models.User(username=user_create.username, hashed_password=hashed_pw, role=user_create.role)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

# --- Задание 1: Логика CRUD (INSERT, SELECT, UPDATE, DELETE) ---

def create_student(db: Session, student: schemas.StudentCreate):
    db_student = models.StudentRecord(**student.dict())
    db.add(db_student)
    db.commit()
    db.refresh(db_student)
    return db_student

def get_student(db: Session, student_id: int):
    return db.query(models.StudentRecord).filter(models.StudentRecord.id == student_id).first()

def get_all_students(db: Session):
    return db.query(models.StudentRecord).all()

def update_student(db: Session, student_id: int, student_data: schemas.StudentUpdate):
    db_student = get_student(db, student_id)
    if db_student:
        for key, value in student_data.dict().items():
            setattr(db_student, key, value)
        db.commit()
        db.refresh(db_student)
    return db_student

def delete_student(db: Session, student_id: int):
    db_student = get_student(db, student_id)
    if db_student:
        db.delete(db_student)
        db.commit()
    return db_student


# --- Задание 3: Логика получения списков ---

def get_students_by_faculty(db: Session, faculty: str):
    return db.query(models.StudentRecord).filter(models.StudentRecord.faculty == faculty).all()

def get_unique_courses(db: Session):
    courses = db.query(models.StudentRecord.course).distinct().all()
    return [course[0] for course in courses]

def get_failing_students(db: Session, course: str):
    return db.query(models.StudentRecord).filter(
        models.StudentRecord.course == course,
        models.StudentRecord.grade < 30
    ).all()


# --- Задание 4: Логика получения среднего балла ---

def get_average_grade_by_faculty(db: Session, faculty: str):
    result = db.query(func.avg(models.StudentRecord.grade)).filter(models.StudentRecord.faculty == faculty).scalar()
    return round(result, 2) if result else 0.0