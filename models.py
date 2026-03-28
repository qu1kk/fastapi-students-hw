from sqlalchemy import Column, Integer, String
from database import Base

class StudentRecord(Base):
    __tablename__ = "student_records"

    id = Column(Integer, primary_key=True, index=True)
    last_name = Column(String, index=True)      # Фамилия
    first_name = Column(String)                 # Имя
    faculty = Column(String, index=True)        # Факультет
    course = Column(String, index=True)         # Курс (Предмет)
    grade = Column(Integer)                     # Оценка