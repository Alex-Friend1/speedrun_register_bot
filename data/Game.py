import sqlalchemy.orm
from .db_session import SqlAlchemyBase


class Game(SqlAlchemyBase):
    __tablename__ = "game"

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    name = sqlalchemy.Column(sqlalchemy.String, nullable=False)

    recs = sqlalchemy.orm.relationship("Record", back_populates="game_rel")
