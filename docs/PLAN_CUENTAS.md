# Plan: una persona, una cuenta (vincular formas de entrar y unir cuentas duplicadas)

Estado: **propuesta, por aprobar** (2026-12-20).

## Qué pasó

Una amiga entró a la app de iPhone con Apple; Apple le dio un correo oculto (`…@privaterelay.appleid.com`).
La liga del grupo se abrió en Safari (no había deep links; se arregla aparte), ahí entró con su correo real, y como
para la base son dos correos distintos se creó una segunda cuenta. Las dos se unieron al grupo.

Hoy una cuenta tiene **un** correo (`usuarios.correo`) y, opcionales, `google_sub` y `apple_sub`. Google ya se puede
«ligar» desde Mis datos (`/entrar/google?ligar=1`). Apple y un segundo correo, no. Y no hay forma de unir dos cuentas.

## Reglas que no se rompen

1. **El sistema nunca adivina.** Dos cuentas solo se tratan como de la misma persona si **en el mismo momento** esa
   persona demuestra que controla las dos: tiene sesión en una y entra con la otra (código a su correo, o Google/Apple
   de esa otra). Nunca por nombre, parecido del correo, mismo teléfono, misma IP o lo que diga alguien.
2. **No se borra nada.** Unir no borra filas. La cuenta absorbida queda marcada (`fusionada_en`), sin poder entrar,
   con sus filas intactas; todo lo que se mueve queda anotado para poder deshacerlo.
3. **Después de unir, todo entra a la misma cuenta**: el correo de Apple, el correo real, Google y Apple llevan a la
   cuenta que se quedó, en la app y en la web.
4. **Una sola cuenta se queda con sus datos; los datos no se mezclan.** Mezclar actividades, planes, InBody, viajes
   de dos cuentas es donde se equivocaría (duplicados, planes encimados), así que no se hace:
   - si solo una tiene datos, se queda esa, sola, sin preguntar (en cuál tengas sesión no importa);
   - si las dos tienen datos, **la persona escoge** cuál se queda, viendo un resumen de cada una (km, actividades,
     plan, grupos). La otra no se borra: queda guardada, sin poder entrar, y se puede recuperar deshaciendo;
   - si ninguna tiene datos, la más vieja.
   Pedro no revisa nada a mano.
5. «Tiene datos» se decide con una **lista blanca** de tablas que no cuentan (sesiones, dispositivos, push, uso,
   consentimientos, códigos, membresías de grupo y sus tramos de viaje recién abiertos, perfil/foto). Cualquier otra
   tabla con filas = tiene datos. Una prueba enumera todas las tablas con llave a `usuarios` y falla si alguna no está
   clasificada, para que una tabla nueva no se escape.
6. Nunca se une una cuenta suspendida, borrada, de admin o de prueba (`.test`) con una real.

## Fases (un commit cada una)

### C1: varios correos por cuenta (sin pantallas)
- Tabla `correos_cuenta` (`usuario_id`, `correo` único, `verificado_en`), migración `0064`.
- **Una sola** función busca una cuenta por correo (`auth.buscar_por_correo`) y mira el correo principal y los
  extra; las 16 consultas que hoy comparan `Usuario.correo ==` pasan por ella. Crear cuenta o agregar un correo
  revisa los dos lugares (sin carreras: único en la tabla + revisión dentro de la misma transacción).
- Entrar con un correo extra = entrar a esa cuenta. Avisos y códigos van al correo con el que pediste el código;
  lo demás, al principal.
- Descarga y borrado de cuenta (`web/cuenta.py`) incluyen la tabla nueva.

### C2: «Formas de entrar» en Mis datos
- Lista: correo principal, correos extra, Google, Apple.
- **Agregar correo**: escribes el correo → código a ese correo → al ponerlo queda agregado. Si ese correo ya es de
  otra cuenta, no se agrega: te lleva a C4 (unir), nunca lo «roba».
- **Correo principal**: si el principal es de Apple oculto y agregas uno real, se ofrece hacerlo principal.
- Quitar una forma de entrar: siempre debe quedar al menos una.

### C3: Apple sin duplicar (app de iPhone)
- La primera vez que alguien entra con Apple y su `sub` no tiene cuenta, antes de crear una nueva la app pregunta
  «¿Ya tienes cuenta en Ahí la Llevas?». Sí → escribe su correo → código → el Apple queda ligado a esa cuenta.
  No → cuenta nueva, como hoy. (`/api/app/apple` responde «nuevo» con un permiso temporal de un solo uso.)
- En la app, «Formas de entrar» también ofrece «Agregar Apple» (inicio de sesión nativo de Apple).
- Necesita build nuevo de TestFlight.

### C3b: «Entrar con Apple» en la web (CONSTRUIDO; falta configurar Apple)
- Botón en `/entrar` y en «Formas de entrar» (ligar). Mismo flujo que Google: `/entrar/apple` → Apple →
  `/entrar/apple/vuelta`; el `sub` de Apple es el mismo que en la app, así que cae en la misma cuenta.
- Apple regresa con un POST desde su dominio (`form_post`): la cookie del estado va con `SameSite=None; Secure` solo
  en esa ruta, y la ruta valida estado + nonce en lugar del CSRF normal. Se verifica el `id_token` (firma, `aud` =
  Services ID, `nonce`); no hace falta llave `.p8` porque no canjeamos el código.
- Cómo se resolvió el POST de otro sitio: `POST /entrar/apple/vuelta` (única ruta sin CSRF; lee la cookie de estado
  `SameSite=None; Secure; HttpOnly`, `path=/entrar/apple`) verifica y guarda un boleto de 2 min, un solo uso, ligado al
  estado (tabla `boletos_apple`, migración 0067) y redirige 303 a `GET /entrar/apple/fin?t=…`, donde sí llega la cookie
  de sesión Lax: ahí se entra, se liga (`apple_sub`) o, si el Apple es de otra cuenta, se manda a `/cuenta/unir/<id>`.
  Código: `web/apple_web.py`. Sin `APPLE_SERVICES_ID` no hay botón y las rutas mandan a `/entrar`.
- **Pedro, para activarlo**: (1) Apple Developer › Identifiers › nuevo **Services ID** `com.ahilallevas.web`; (2) activar Sign in with Apple,
  Configure: dominio `ahilallevas.com`, return URL `https://ahilallevas.com/entrar/apple/vuelta`, el App ID principal es el de la app;
  (3) en GitHub, variable del repo `APPLE_SERVICES_ID=com.ahilallevas.web` (Settings › Variables; `web.yml` la pasa a Cloud Run, no es
  secreto ni hace falta llave .p8) y un deploy. Pasos de Pedro en Apple Developer (≈10 min): crear un **Services ID** (p. ej. `com.ahilallevas.web`), activar
  Sign in with Apple con dominio `ahilallevas.com` y regreso `https://ahilallevas.com/entrar/apple/vuelta`.
- **Correos ocultos de Apple**: para que los códigos y avisos lleguen a `…@privaterelay.appleid.com`, el dominio que
  manda (Resend) se registra en Apple Developer › Sign in with Apple for Email Communication. Hoy no está: a quien
  entró con Apple oculto probablemente no le llega ningún correo nuestro.

### C4: unir dos cuentas
- En «Formas de entrar»: «¿Tienes otra cuenta? Únela». Demuestras la otra (código a su correo, o Google/Apple).
- La web muestra antes qué va a pasar: cuál se queda, qué se mueve, en qué grupos quedas.
- Al confirmar, en una transacción:
  - la cuenta vacía queda `fusionada_en = <la otra>`, sus sesiones se cierran;
  - sus correos, `google_sub`/`apple_sub` y dispositivos (push) pasan a la que se queda;
  - sus grupos: si la que se queda ya está, la vacía sale; si no, entra en su lugar (si cabe);
  - se guarda una fila en `fusiones` (quién, cuándo, cómo se demostró, qué se movió).
- `web.cli deshacer-fusion <id>` lo regresa todo con esa fila.

### C5: el caso de tu amiga
- `web.cli fusionar --revisar <correo A> <correo B>` (Cloud Run Job): solo dice qué tiene cada cuenta y qué haría.
- Lo ideal es que ella misma lo haga con C4 (así se cumple la regla 1). Si prefieres hacerlo tú como admin, el mismo
  comando con `--si` usa exactamente el mismo código, y queda anotado que lo hizo el admin.

## Por dónde entra la persona (sin autodetección)
> **Entrada 1: construida (C4, `web/registro_nuevo.py`).** Ligada al navegador que probó la identidad; «Ya tengo cuenta» exige probar la cuenta vieja en el mismo flujo; apps con `nuevo_ok` (docs/CONTRATO_APP.md).
1. **Al crear una cuenta** (cualquier forma: Apple, Google o correo, app o web), antes de crearla: «¿Es tu primera
   vez en Ahí la Llevas?» [Sí, soy nuevo] [Ya tengo cuenta]. «Ya tengo cuenta» → entra con lo que usaste antes →
   lo nuevo queda ligado a esa cuenta y no se crea otra. Es la que evita casi todos los duplicados.
2. **Ajustes › Formas de entrar › «Agregar otro correo o cuenta»**: un solo botón para agregar y para unir. Si lo
   que agregas está libre, se agrega; si ya es otra cuenta, «Ese correo ya tiene cuenta, ¿las unimos?» → resumen →
   (si las dos tienen datos, escoges) → listo. La persona no necesita saber qué es «unir».
- Sin autodetección: nada confiable lo permite, y avisar «parece que tienes otra cuenta» revelaría cuentas ajenas en
  teléfonos o navegadores compartidos.
- Lo de la amiga lo hace ella misma con la entrada 2 (Pedro: «cada persona lo hace, no yo»).

## Que nadie una una cuenta ajena
- Agregar un correo o unir con él **siempre** pide el código que llega **a ese correo**; con Google o Apple, entrar con
  esa cuenta en ese momento. Escribir el correo de otra persona no sirve: el código le llega a ella.
- Antes del código no se dice si ese correo ya tiene cuenta (nadie puede averiguar qué correos están registrados):
  siempre «te mandamos un código». Solo después del código sale «ya tiene cuenta, ¿las unimos?».
- El código: un solo uso, 10 minutos, pocos intentos, atado a la sesión que lo pidió y a ese correo; el correo dice
  «Alguien quiere unir esta cuenta con otra. Si no fuiste tú, ignóralo».
- Al unir, llega un correo a las dos cuentas: «Se unieron; si no fuiste tú, toca aquí» → deshace la unión (red de
  seguridad aunque algo fallara).

## Formas de entrar combinables
- Una cuenta = varias formas de entrar: los correos que quieras (tope 5), un Google, un Apple. Cualquier mezcla:
  Google en Android, Apple en iPhone, otro correo en la web; todas llevan a la misma cuenta.
- Tras crear una cuenta con Apple y correo oculto, un paso opcional: «¿Agregas un correo para entrar también desde
  la web o Android?» [Agregar correo] [Ahora no].
- Quitar una forma de entrar: siempre queda al menos una.

## Apple: correo compartido u oculto
- **Comparte su correo**: Apple lo da verificado y ya hoy se liga solo a la cuenta con ese correo; en la web entra
  con ese mismo correo. No hay duplicado.
- **Oculta su correo**: no hay forma de saber quién es; la entrada 1 lo pregunta y la 2 lo arregla después.
- En los dos casos Apple identifica a la persona con el mismo número (`sub`) en la app y en la web, aunque luego
  cambie de opinión sobre ocultar el correo.

## Decisiones de Pedro (2026-12-20)
- Al unir, el otro correo también sirve para entrar; es la misma cuenta.
- Nada de revisar casos a mano: si las dos tienen datos, la persona escoge cuál se queda.
- «Entrar con Apple» en la web va de una vez (C3b).
- Pendiente: lo de su amiga, ¿lo hace ella con C4 o Pedro con el comando de admin?
