import sqlalchemy.orm
from .db_session import SqlAlchemyBase


class Category(SqlAlchemyBase):
    __tablename__ = "category"

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    name = sqlalchemy.Column(sqlalchemy.String, nullable=False)
    game_id = sqlalchemy.Column(sqlalchemy.Integer, nullable=False)

    recs = sqlalchemy.orm.relationship("Record", back_populates="category_rel")
