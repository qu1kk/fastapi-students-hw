from pydantic import BaseModel

class StudentBase(BaseModel):
    last_name: str
    first_name: str
    faculty: str
    course: str
    grade: int

class StudentCreate(StudentBase):
    pass

class StudentUpdate(StudentBase):
    pass

class StudentResponse(StudentBase):
    id: int

    class Config:
        orm_mode = True # Для совместимости с SQLAlchemy