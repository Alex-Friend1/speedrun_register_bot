import sqlalchemy.orm
from .db_session import SqlAlchemyBase


class AdminRecsCheck(SqlAlchemyBase):
    __tablename__ = "admin_recs_check"

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    admin_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("person.id"), nullable=False)
    record_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("recs.id"), nullable=False)

    admin = sqlalchemy.orm.relationship("Person", back_populates="checks")
    record = sqlalchemy.orm.relationship("Record", back_populates="admin_checks")
