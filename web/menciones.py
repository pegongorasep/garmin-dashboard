"""Menciones del chat (docs/PLAN_MENCIONES.md). Lógica sin rutas.

El texto guardado lleva fichas `@{<id>}`; el nombre se pone al leer (`armar`), así sale en el idioma de quien mira y sobrevive a
cambios de nombre. Una ficha solo vale si es de un miembro del grupo (y hasta `MAX` por mensaje); si no, queda como texto `@<id>`.
Las posiciones de `armar` son índices UTF-16 (los de `String.slice` de JS), no de caracteres de Python."""
import re

from sqlalchemy import select

from dashboard import i18n

from .modelos import MiembroGrupo, Usuario

MAX = 10
FICHA = re.compile(r"@\{(\d{1,12})\}")


def pila(u: Usuario) -> str:
    """Nombre de pila tal como se ve en el chat."""
    return (u.nombre or "").split()[0] if (u.nombre or "").strip() else (u.apodo or u.correo.split("@")[0])


def ids_de(texto: str | None) -> set[int]:
    return {int(i) for i in FICHA.findall(texto or "")}


def nombres(db, gid: int, ids) -> dict[int, str]:
    """{id: nombre de pila} de los miembros vivos del grupo entre `ids` (los demás no salen: «alguien»)."""
    ids = set(ids)
    if not ids:
        return {}
    q = (select(Usuario).join(MiembroGrupo, MiembroGrupo.usuario_id == Usuario.id)
         .where(MiembroGrupo.grupo_id == gid, Usuario.id.in_(ids), Usuario.borrado.is_(None)))
    return {u.id: pila(u) for u in db.scalars(q)}


def validar(db, gid: int, texto: str, excluir=()) -> tuple[str, list[int]]:
    """(texto a guardar, ids mencionados): las fichas de no miembros, de las personas en `excluir` (bloqueos), o de más de `MAX`,
    quedan como `@<id>` sin llaves."""
    vivos = set(nombres(db, gid, ids_de(texto) - set(excluir)))
    mencionados: list[int] = []

    def cambia(m):
        uid = int(m.group(1))
        if uid in vivos and (uid in mencionados or len(mencionados) < MAX):
            if uid not in mencionados:
                mencionados.append(uid)
            return m.group(0)
        return f"@{uid}"
    return FICHA.sub(cambia, texto), mencionados


def armar(texto: str | None, noms: dict[int, str], idioma: str, yo: int | None = None) -> tuple[str | None, list[list]]:
    """(texto con `@Nombre`, [[inicio, fin, esTu], ...]) con índices UTF-16; id sin nombre en `noms` = «@alguien»."""
    if not texto:
        return texto, []
    alguien = i18n.t("menciones.alguien", idioma)
    salida, tramos, pos, u16 = [], [], 0, 0
    for m in FICHA.finditer(texto):
        antes = texto[pos:m.start()]
        salida.append(antes)
        u16 += len(antes.encode("utf-16-le")) // 2
        uid = int(m.group(1))
        nombre = "@" + noms.get(uid, alguien)
        largo = len(nombre.encode("utf-16-le")) // 2
        tramos.append([u16, u16 + largo, uid == yo])
        salida.append(nombre)
        u16 += largo
        pos = m.end()
    salida.append(texto[pos:])
    return "".join(salida), tramos


def legible(db, gid: int, texto: str | None, idioma: str) -> str | None:
    """El texto con nombres en vez de fichas (push, descarga de cuenta)."""
    return armar(texto, nombres(db, gid, ids_de(texto)), idioma)[0] if texto else texto
