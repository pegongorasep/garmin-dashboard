"""What a reporter no longer sees. Decided here, in Python, for chat and feed responses; hidden only for the reporter."""
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..modelos import Reporte


@dataclass
class Hidden:
    chat: set[int] = field(default_factory=set)       # chat message ids (reported as message or photo)
    comments: set[int] = field(default_factory=set)   # feed comment ids
    people: set[int] = field(default_factory=set)     # reported people: nothing of theirs shows up

    def message(self, m) -> bool:
        return m.id in self.chat or (m.autor_id is not None and m.autor_id in self.people)

    def comment(self, c) -> bool:
        return c.id in self.comments or c.autor_id in self.people


def hidden_for(db: Session, user_id: int) -> Hidden:
    out = Hidden()
    for tipo, objetivo in db.execute(select(Reporte.tipo, Reporte.objetivo_id).where(Reporte.reportante_id == user_id)):
        if tipo in ("chat_mensaje", "chat_foto"):
            out.chat.add(objetivo)
        elif tipo == "comentario":
            out.comments.add(objetivo)
        elif tipo == "persona":
            out.people.add(objetivo)
    return out
