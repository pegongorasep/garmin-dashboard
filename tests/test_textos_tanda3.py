"""Plain-words texts of simulation batch 3: what the catalog says in es and en (the same key in both)."""
from dashboard import i18n


def _ambos(clave):
    return i18n.cargar("es")[clave], i18n.cargar("en")[clave]


def test_arrival_share_says_the_rest_counts_toward_the_next_trip():
    es, en = _ambos("sitio.viaje.hoy_tu_parte_tope")
    assert "próximo viaje" in es and "next trip" in en and "{km}" in es and "{km}" in en
    es, en = _ambos("sitio.viaje.parte_incluye")
    assert "antes de empezar este viaje" in es and "just before this trip began" in en
    assert "caminaste" not in es and "walked" not in en   # runners see it too: it says «hiciste», not «caminaste»


def test_group_invitation_is_not_only_about_walking():
    for clave in ("grupos.mensaje_inv", "invita.grupo", "invita.grupo_sin_quien"):
        es, en = _ambos(clave)
        assert "caminar" not in es and "walk" not in en, clave


def test_blocked_notifications_say_what_it_means_and_what_to_do():
    es, en = _ambos("notif.estado_bloqueado")
    assert "Ajustes de tu teléfono" in es and "otros aparatos" in es
    assert "Settings" in en and "other devices" in en


def test_chat_photo_notice_says_who_sees_it_and_how_long_it_stays():
    es, en = _ambos("sitio.chat.foto_aviso")
    assert "personas de este grupo" in es and "borras el mensaje" in es
    assert "people in this group" in en and "delete the message" in en


def test_download_and_delete_descriptions_match_what_the_account_really_has():
    es, en = _ambos("datos.descargar_texto")
    assert "mensajes y reacciones del chat" in es and "no van en el ZIP" in es
    assert "chat messages and reactions" in en and "not in the ZIP" in en
    es, en = _ambos("datos.borrar_texto")
    assert "fotos que mandaste en el chat" in es and "photos you sent in the chat" in en


def test_pause_label_covers_not_being_able_to_train():
    es, en = _ambos("plan.viaje_t")
    assert es == "Voy de viaje o no podré entrenar" and "can't train" in en


def test_group_arrival_says_who_can_choose_the_next_route():
    es, en = _ambos("sitio.viaje.g_quien_elige")
    assert "Cualquiera del grupo" in es and "Anyone in the group" in en
    es, en = _ambos("notif.grupo_llegaron_x")
    assert "elegir la siguiente ruta" in es and "next route" in en
