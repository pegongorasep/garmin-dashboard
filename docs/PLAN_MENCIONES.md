# Menciones en el chat del grupo (2026-12-18) — M1 a M3 hechas (v283)

Pendiente: menú `@` en el chat chico (hoy solo resalta; `/api/grupos` no trae `miembros`).

Pedro: «que en el chat se pueda etiquetar a alguien del grupo, como en WhatsApp».

## Qué gana la gente
Hoy cada mensaje ya avisa a todos los del grupo, menos a quien silenció el chat. La mención sirve para lo que eso no cubre:
**a quien mencionan le llega aviso aunque haya silenciado el chat** («Pedro te mencionó en Corredores»), y en el mensaje su
nombre se ve resaltado. Así se puede silenciar un grupo platicador sin perderse lo que es para ti.

## Decisiones (propuestas; Pedro confirma)
1. La mención **atraviesa el silencio** del chat. No atraviesa: tener el chat abierto (< 30 s), haber apagado el interruptor
   «Menciones» en `/notificaciones`, ni una cuenta borrada.
2. Interruptor propio en `/notificaciones`: tipo nuevo `mencion` en `push.TIPOS` (encendido por defecto). Quien apaga «Chat»
   sigue recibiendo menciones; quien apaga «Menciones» recibe ese mensaje como aviso normal del chat (si no lo silenció).
3. Un mensaje con mención manda a esa persona **un solo aviso** (el de mención, no además el del chat), con `tag` propio
   (`mencion-<grupo>-<mensaje>`) para que el siguiente mensaje del chat no lo tape.
4. Sin `@todos`, sin menciones en comentarios del feed, sin lista de «tus menciones». Quedan para después si se piden.
5. Solo se menciona a miembros del grupo (pausados incluidos). Máximo 10 menciones por mensaje; las de más quedan como texto.

## Cómo se guarda (sin migración)
- El texto guarda la mención como ficha `@{<id>}` (ej. `@{12} ¿corres el sábado?`). El nombre se pone **al leer**, así sobrevive
  a cambios de nombre y sale en el idioma de quien mira. Cuenta borrada o id que ya no es del grupo: «@alguien».
- El servidor valida al recibir: una ficha de alguien que no es miembro se guarda como texto normal (sin `{}`).
- Python arma lo que se pinta: `_json` manda `texto` ya con nombres y `menciones: [[inicio, fin, esTu], ...]` (posiciones en
  el texto armado). El JS solo resalta esos tramos. Igual en `ultimos` (chat chico) y en el texto del aviso push.
- Los 500 caracteres cuentan sobre el texto con fichas (lo que se guarda).

## Cómo se escribe
- En la caja del chat (grande y chico), al teclear `@` al inicio o tras un espacio sale `DS.menuChico` pegado a la caja con los
  miembros del grupo (foto chica + nombre de pila), filtrado por lo que sigue al `@`; flechas/Enter o tocar lo elige; Escape
  o espacio sin coincidencia lo cierra. La lista de miembros viene en `GET /api/grupos/<id>/chat` (`miembros`: id, nombre, foto).
- Al elegir, la caja muestra `@Majo ` (texto plano) y el JS recuerda el par nombre↔id; al enviar cambia `@Majo` por `@{id}`.
  Si la persona borra o edita el nombre, deja de ser mención (se manda como texto).
- Altura fija: el menú flota (`position: fixed`), no empuja nada; el resaltado es color/fondo, nunca negrita.

## Fases (una por commit)
- **M1 servidor**: fichas en `chat.py` (validar al recibir, armar al leer con `menciones`), `avisos.chat_mensaje` separa
  mencionados (aviso propio, atraviesa silencio, `tag` propio), tipo `mencion` en `push.TIPOS` e interruptor en
  `/notificaciones`, textos i18n (`notif.mencion_x`, `notif.tipo.mencion`...), `miembros` en el GET. Pruebas en
  `tests/test_web_chat.py`: ficha válida/ inválida/ de no miembro, silenciado recibe la mención, apagado no, una sola push,
  cuenta borrada = «@alguien», descarga de cuenta legible.
- **M2 sitio**: menú `@` en `chatCaja` (grande y chico), resaltado en `burbujaChat` y en la fila del chat chico (el tuyo más
  notorio), muestra en `/diseno`, `VERSION` de `sw.js`, `tests/test_pantallas_node.py`.
- **M3 cierre**: `DETALLE_MODULOS.md`, este plan marcado como hecho, despliegue y `stable` no se mueve (no toca archivos del tubo).

## Para revisar en el teléfono
Mencionar a alguien con el chat silenciado y ver que le llega; que el menú no tape la caja con el teclado abierto.
