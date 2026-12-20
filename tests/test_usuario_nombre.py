"""web/usuario_nombre.py: pure rules for @usernames."""
import pytest

from web import usuario_nombre as un


@pytest.mark.parametrize("crudo,esperado", [("Gómez", "gomez"), ("  @Ñandú ", "nandu"), ("PEDRO.G", "pedro.g"), (None, ""), ("@@x", "@x")])
def test_normalizar(crudo, esperado):
    assert un.normalizar(crudo) == esperado


@pytest.mark.parametrize("v,err", [
    ("pedro.gongora", None), ("a_b", None), ("abc", None), ("a" * 20, None),
    ("ab", "largo"), ("a" * 21, "largo"), ("", "largo"),
    ("Pedro", "caracteres"), ("pe dro", "caracteres"), ("pe-dro", "caracteres"), ("pedró", "caracteres"),
    (".pedro", "punto"), ("pedro.", "punto"), ("pe..dro", "punto"),
    ("admin", "reservado"), ("ahilallevas", "reservado"), ("soporte", "reservado"), ("support", "reservado"), ("revisor", "reservado"),
])
def test_validar(v, err):
    assert un.error_de(v) == err
    assert un.valido(v) is (err is None)


def test_generar_de_nombre_y_apellido():
    assert un.generar("Pedro", "Góngora", "x@y.com", lambda c: False) == "pedro.gongora"
    assert un.generar("María José", "Núñez Ruiz", None, lambda c: False) == "maria.nunez"


def test_generar_con_tomados():
    tomados = {"pedro.gongora", "pedro.gongora2"}
    assert un.generar("Pedro", "Góngora", None, tomados.__contains__) == "pedro.gongora3"


def test_generar_respeta_el_largo_con_sufijo():
    base = "a" * 12 + "." + "b" * 12
    primero = un.generar(base[:12], "b" * 12, None, lambda c: False)
    assert len(primero) <= 20 and un.valido(primero)
    segundo = un.generar(base[:12], "b" * 12, None, {primero}.__contains__)
    assert segundo != primero and len(segundo) <= 20 and segundo.endswith("2") and un.valido(segundo)


def test_generar_cae_al_correo_y_luego_a_corredor():
    assert un.generar(None, None, "Juan.Perez+z@x.com", lambda c: False) == "juan.perez"
    assert un.generar(None, None, "ab@x.com", lambda c: False) == "corredor1"
    assert un.generar(None, None, "admin@x.com", lambda c: c == "corredor1") != "admin"   # reserved local part is skipped
    assert un.generar(None, None, None, {"corredor1", "corredor2"}.__contains__) == "corredor3"


def test_es_de_correo():
    assert un.es_de_correo("juan.perez", "juan.perez@x.com")
    assert un.es_de_correo("juan.perez2", "juan.perez@x.com")
    assert not un.es_de_correo("pedro.gongora", "juan.perez@x.com")
    assert not un.es_de_correo(None, "juan.perez@x.com")
