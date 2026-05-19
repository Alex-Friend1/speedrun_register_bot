import sqlalchemy.orm
from .db_session import SqlAlchemyBase


class Record(SqlAlchemyBase):
    __tablename__ = "recs"

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    category_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("category.id"), nullable=False)
    game_id = sqlalchemy.Column(sqlalchemy.Integer, sqlalchemy.ForeignKey("game.id"), nullable=False)
    time = sqlalchemy.Column(sqlalchemy.String, nullable=True)
    info = sqlalchemy.Column(sqlalchemy.Text, nullable=True)
    person_id = sqlalchemy.Column(sqlalchemy.BigInteger, sqlalchemy.ForeignKey("person.id"), nullable=False)
    video_id = sqlalchemy.Column(sqlalchemy.String, nullable=True)
    approved = sqlalchemy.Column(sqlalchemy.Integer, default=0)

    person = sqlalchemy.orm.relationship("Person", back_populates="recs")
    category_rel = sqlalchemy.orm.relationship("Category", back_populates="recs")
    game_rel = sqlalchemy.orm.relationship("Game", back_populates="recs")
    admin_checks = sqlalchemy.orm.relationship("AdminRecsCheck", back_populates="record")
