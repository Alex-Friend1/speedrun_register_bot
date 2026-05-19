import sqlalchemy.orm
from .db_session import SqlAlchemyBase


class Person(SqlAlchemyBase):
    __tablename__ = "person"

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    email_address = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    password = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    login = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    is_admin = sqlalchemy.Column(sqlalchemy.Integer, default=0)
    
    checks = sqlalchemy.orm.relationship("AdminRecsCheck", back_populates="admin")
    recs = sqlalchemy.orm.relationship("Record", back_populates="person")
