# Plan: listos para las tiendas (reportar y bloquear, Apple) y la suscripción futura — 2026-12-19

Por qué: Apple (guía 1.2) y Google Play piden que una app con contenido de usuarios (chat, fotos, feed) deje reportar
contenido y bloquear personas, y que se acepten unas reglas de uso. Apple además pide «Iniciar sesión con Apple» si hay
entrada con Google, y borrar la cuenta desde la app. Cada fase = un commit; Sonnet ejecuta, Opus revisa y publica.

## Decisiones de Pedro (2026-12-19)

1. Los reportes le llegan solo al admin (Pedro), con aviso; se atienden en `/admin` (Apple pide actuar en < 24 h).
2. Bloquear esconde **todo** de esa persona: mensajes, fotos, actividades del feed, su monito en los mapas del grupo; no
   te puede mencionar. A ella no le llega nada. Se deshace en Ajustes.
3. Un mensaje reportado se esconde solo para quien lo reportó; el resto del grupo lo sigue viendo hasta que el admin decida.

## Fases

**M1. Reportar** (`web/moderation/`): «Reportar» en el menú de un mensaje o foto del chat, de un comentario del feed y en
el perfil de una persona; motivo (ofensivo, spam, otro + nota opcional). Tabla de reportes; el contenido reportado se
esconde para quien reportó. Aviso push/correo al admin. `/admin/reportes`: ver el contenido, borrar el mensaje, sacar
del grupo, suspender la cuenta, descartar. Borrado y descarga de cuenta incluyen lo nuevo.

**M2. Bloquear**: «Bloquear» en el perfil de una persona; tabla de bloqueos; un solo filtro en Python que usan chat,
fotos, feed, comentarios, menciones, mapas y avisos del grupo. Lista para desbloquear en Ajustes.

**M3. Reglas de uso**: página de reglas (es/en, cero tolerancia a contenido ofensivo), aceptación en el registro y una
sola vez para quien ya tiene cuenta.

**R1. Cuenta para los revisores** (Pedro, 2026-12-19): Apple y Google piden una cuenta con la que el revisor entre y vea
la app funcionando. Un «mundo de demostración» en producción, separado de la gente real: la cuenta del revisor y unas
4 personas inventadas, todas de prueba, en un grupo propio con chat, fotos, viaje del grupo, plan, corridas y premios
(se reusan `cuentas_prueba` y `datos_prueba`). Entrar sin correo real: esa única cuenta acepta un código fijo guardado
solo como hash (Secret Manager), que se escribe en el formulario de la tienda; nadie más puede usarlo. El mundo de
demostración nunca se mezcla con grupos, mapas, rankings ni `/admin/uso` de la gente real, y se puede reiniciar desde
`/admin` (los datos se mueven solos con la fecha para que siempre haya «esta semana»). Va antes de mandar a revisión.

**R1, cómo se arma (hecho en código `web/demo_mundo.py`; lo de abajo lo corre Pedro).**
La cuenta del revisor es `REVISOR_CORREO` (elige una dirección que termine en `.test`, p. ej. `revisor@revisor.test`; si no termina
en `.test` la función se apaga sola) y entra con un código fijo cuyo hash es `REVISOR_CODIGO_HASH`. Las 4 personas inventadas son
`ana|beto|carla|dani@demo.test`. Todo está en inglés (los revisores lo leen así).

1. Elige un código largo (16+ caracteres) y saca solo su hash. No se muestra al teclear y solo imprime el hash:
   `python3 -c "import getpass,hashlib;print(hashlib.sha256(getpass.getpass('Código: ').strip().encode()).hexdigest())"`
   Guarda el código en tu gestor de contraseñas (lo vas a pegar en los formularios de las tiendas); el hash no es secreto fuerte, pero tampoco va al repo ni al chat.
2. Secret Manager (pega el hash con `--data-file=-`, sin comillas ni salto de línea extra):
   `printf '%s' '<hash>' | gcloud secrets create REVISOR_CODIGO_HASH --data-file=- --project <proyecto>`
   `gcloud secrets add-iam-policy-binding REVISOR_CODIGO_HASH --member serviceAccount:servidor-web@<proyecto>.iam.gserviceaccount.com --role roles/secretmanager.secretAccessor --project <proyecto>`
3. Variable del repo (no es secreto; `web.yml` la pasa a la web y al Job `ahi-cli`; sin ella el despliegue no lleva nada de esto):
   `gh variable set REVISOR_CORREO --body revisor@revisor.test`
4. Despliega: `gh workflow run web.yml` y `gh run watch`. Si el secreto no existe, el despliegue falla a propósito en ese paso: créalo primero.
5. Arma el mundo (la primera vez; después se renueva solo al entrar el revisor con datos de más de 7 días, o a mano):
   `gcloud run jobs execute ahi-cli --region <región> --args="-m,web.cli,demo-reiniciar" --wait` (imprime solo «Mundo de demostración listo: 5 cuentas»).
   También sirve el botón «Reiniciar mundo de demostración» en `/admin`.
6. Prueba tú mismo en un navegador privado: entra con el correo del revisor y el código; debes ver Hoy con su semana, Grupos con «Demo Runners»
   (chat con 2 fotos y una mención, viaje por Yucatán) y el premio de baile.
7. Formularios de las tiendas (Apple «Sign-in information» y Google Play «App access»): usuario = el correo del revisor; contraseña/código = el código del paso 1.
   Texto sugerido: «Sign in with the email and the 'code' shown here: on the sign-in screen enter the email, tap send code, then type the fixed
   code above instead of an emailed one. The account is pre-filled with a demo group, chat, plan and runs. No real data. Reports, blocking and
   the rules are in Settings and in each chat/profile.» Marca «App access required» en Google.
8. Rotar el código: repite 1 y 2 (`gcloud secrets versions add`) y vuelve a desplegar. Apagarlo: borra la variable `REVISOR_CORREO` del repo y despliega
   (sin hash el código no abre nada).

Garantías (probadas en `tests/test_web_demo.py`): solo esa cuenta acepta el código (comparación de tiempo constante, 10 intentos por hora por IP, nada se escribe en el log);
la gente de `demo.test` y el revisor son cuentas `.test`, así que no reciben correo ni push y no cuentan en `/admin/uso` ni en `premios-reporte`;
nadie real comparte grupo con ellas y el grupo de demostración rechaza (404) a cualquier cuenta que no sea `.test`, aunque tenga una liga de invitación.

**A1–A3. Apple** (al final, con la cuenta pagada): Iniciar sesión con Apple (web e iOS), borrar la cuenta desde la app,
etiquetas de privacidad, cuenta de prueba para el revisor, capturas y textos de la tienda.

## Suscripción (solo diseño; no se construye aún)

Para que agregarla después sea fácil:
- **Una sola puerta**: toda pregunta «¿esto es de pago?» pasa por una función de Python (`tiene(usuario, funcion)`) y
  el `data.json` solo dice qué mostrar. Nunca se decide en el JS ni en la app.
- **Una tabla de derechos** por persona (`fuente`: apple | google | web | regalo, `vence`), que alimentan los avisos de
  las tiendas (App Store Server Notifications, Google Play RTDN) y, si se cobra en la web, el proveedor de pagos.
  La cuenta es la misma en web, Android y iPhone: se paga una vez, sirve en todas.
- Meses de prueba y «regalo» (gente de antes, familia) = filas de esa tabla, no código aparte.
- Dentro de las apps, Apple y Google exigen su cobro (15 % para desarrolladores pequeños); por decidir: precio por
  tienda, qué queda gratis (la propuesta: registrar y ver tus datos gratis; monitos, viajes y lo social de pago),
  qué pasa con quien ya usa la app.
- **Comprar en un lado, usar en todos** (Apple 3.1.3(b) «multiplatform services», Google igual): se vale si la app
  también ofrece la compra con el cobro de su tienda; no se vale, dentro de la app, decir ni ligar «más barato en la web»
  (salvo EE. UU.). Si ya pagó en otro lado, la app solo dice «Ya tienes tu suscripción». Precios distintos por tienda sí.
  En la web, la cuota fija por cobro pesa mucho a 1 USD/mes: mejor anual. Revisar las reglas de nuevo al construirla.
