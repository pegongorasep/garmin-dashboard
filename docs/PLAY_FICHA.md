# Ficha de Google Play (valores para copiar y pegar)

Para Pedro. Paquete: `com.ahilallevas.app`. Gráficos en `apps/android/play/` (se regeneran con `.venv/bin/python scripts/iconos_pwa.py --variant play`).
Cuentas: **el registro es abierto** (`web/entrada.py`: `entrar` crea la cuenta si el correo no existe; `docs/REQUISITOS_NATIVA.md` sección 2). `AGENTS.md` aún dice «solo por invitación»: está desactualizado. Por eso la ficha no dice «por invitación».

## 1. Ficha de la tienda

Regla de redacción (decisión de Pedro): la ficha **no vende la app como app de Garmin**. Va primero la salida con GPS, luego el plan, Tu viaje y los grupos. Garmin aparece una sola vez, al final, como fuente opcional, sin logo y con la aclaración de que no hay afiliación.

**Nombre** (máx. 30): `Ahí la Llevas` (13 caracteres, igual en es y en).

**Descripción corta** (máx. 80)
- es-419 (75): `Camina o corre con GPS, plan de entrenamiento, tu viaje virtual y tu grupo.`
- en-US (72): `Walk or run with GPS, a training plan, a virtual journey and your group.`

**Descripción completa** (máx. 4000)

es-419 (1620 caracteres):

```
Ahí la Llevas te acompaña a caminar y correr: registra tu salida con GPS, sigue un plan de entrenamiento hecho para ti, avanza en un viaje virtual por el mundo y entrena con tu grupo.

QUÉ PUEDES HACER
• Salir a caminar o correr: registra tu salida con GPS, con mapa, tiempo, distancia y ritmo en vivo, aunque apagues la pantalla. La ruta es solo tuya.
• Plan de entrenamiento: un plan semanal hecho para ti (para empezar a correr, mejorar o llegar a una carrera), con las sesiones de la semana y cómo vas.
• Tu viaje: cada kilómetro que haces avanza a tu monito por una ruta real por el mundo, con ciudades, estampas y un pasaporte.
• Grupos y chat: crea o únete a un grupo privado con amigas y amigos, vean quién entrenó, reaccionen y platiquen en el chat (con fotos).
• Tu progreso: tus actividades, carga y recuperación explicadas en palabras llanas, y tus mediciones de composición corporal (InBody).
• Aprende: lecturas cortas sobre entrenamiento, descanso y progreso.
• Avisos: recordatorios discretos de tu semana, que puedes apagar cuando quieras.

TU PRIVACIDAD
Tus datos son tuyos. En los grupos solo se comparte lo que tú decides, la ruta del GPS nunca se muestra a nadie más y puedes borrar tu cuenta y todos tus datos cuando quieras.

CÓMO EMPEZAR
Crea tu cuenta con tu correo (te mandamos un código) o con Google, y listo. No necesitas ningún reloj: registras tus salidas con la app o a mano. También puedes traer tus datos de Garmin Connect, si usas un reloj Garmin.

Ahí la Llevas no está afiliada a Garmin. Garmin y Garmin Connect son marcas de sus respectivos dueños.

Ahí la llevas: un paso a la vez.
```

en-US (1585 caracteres):

```
Ahí la Llevas goes with you on walks and runs: record your outing with GPS, follow a training plan made for you, move along a virtual journey around the world and train with your group.

WHAT YOU CAN DO
• Go for a walk or run: record your outing with GPS, with a map and live time, distance and pace, even with the screen off. The route is yours alone.
• Training plan: a weekly plan made for you (to start running, improve, or reach a race), with this week's sessions and how you are doing.
• Your journey: every kilometer moves your little runner along a real route around the world, with cities, stamps and a passport.
• Groups and chat: create or join a private group with friends, see who trained, react and chat (with photos).
• Your progress: your activities, load and recovery explained in plain words, and your body composition measurements (InBody).
• Learn: short readings about training, rest and progress.
• Reminders: discreet reminders about your week, which you can turn off any time.

YOUR PRIVACY
Your data is yours. Groups only see what you choose to share, your GPS route is never shown to anyone else, and you can delete your account and all your data whenever you want.

HOW TO START
Create your account with your email (we send you a code) or with Google, and you are in. You do not need a watch: record outings with the app or by hand. You can also bring in your Garmin Connect data, if you use a Garmin watch.

Ahí la Llevas is not affiliated with Garmin. Garmin and Garmin Connect are trademarks of their respective owners.

Ahí la llevas: one step at a time.
```

**Notas de la versión 1** (máx. 500)
- es-419 (106): `Primera versión: salidas con GPS, plan de entrenamiento, Tu viaje con tu monito, grupos con chat y avisos.`
- en-US (112): `First release: GPS outings, training plan, Your journey with your little runner, groups with chat and reminders.`

**Gráficos**: ícono `apps/android/play/icon-512.png`, gráfico de funciones `apps/android/play/feature-1024x500.png` (solo logo, sin texto: no hay fuente en el generador). Las capturas de pantalla las tomas tú.

**URLs**: política de privacidad `https://ahilallevas.com/privacidad`; borrar cuenta `https://ahilallevas.com/borrar-cuenta` (la crea otro agente; verifica que cargue antes de enviar). Sitio: `https://ahilallevas.com`.

## 2. Seguridad de los datos (Data safety)

Preguntas generales: ¿recopila o comparte datos? **Sí**. ¿Todos los datos se cifran en tránsito? **Sí** (HTTPS; `usesCleartextTraffic="false"` en el manifiesto). ¿Ofrece forma de pedir que se borren? **Sí**: borrar cuenta dentro de la app/web (`web/cuenta.py: borrar_cuenta`) y la URL `/borrar-cuenta`. No hay anuncios ni SDK de analítica de terceros (en `apps/android/gradle/libs.versions.toml` solo hay Firebase Messaging, Maps, Location y Credentials).

Regla usada: «Recopilado» = sale del dispositivo hacia nuestro servidor. «Compartido» = se entrega a un tercero que no actúa en nuestro nombre; los proveedores que procesan por nosotros (Google Cloud, Neon, Resend, Firebase, Anthropic) **no cuentan como compartir** en Play. Los compañeros de grupo ven datos dentro de la app, pero eso es función de la cuenta, no «compartir con terceros»: se marca No.

| Tipo de dato (categoría Play) | Recopilado | Compartido | Obligatorio / opcional | Finalidad | Evidencia |
|---|---|---|---|---|---|
| Ubicación precisa | Sí | No | Opcional (solo si usas «Salir») | Funcionalidad de la app | `ServicioSalida.kt`, `POST /api/app/salida`, `web/salidas.py` (`rutas_salida`; la ruta solo la ve su dueña). Solo mientras dura la salida; sin ubicación en segundo plano |
| Ubicación aproximada | No (el permiso `ACCESS_COARSE_LOCATION` se pide junto al fino, pero lo que se guarda es el trazo preciso) | No | n/a | n/a | `SalidaActivity.kt:251` |
| Nombre | Sí | No | Obligatorio (para la cuenta; se muestra a tu grupo) | Funcionalidad, administración de la cuenta | `web/modelos.py: Usuario.nombre` |
| Correo electrónico | Sí | No | Obligatorio | Administración de la cuenta, comunicaciones (código de entrada, avisos) | `web/modelos.py: Usuario.correo`, `web/correo.py` |
| Fotos | Sí | No | Opcional (foto de perfil y fotos del chat) | Funcionalidad | `web/modelos.py: FotoPerfil`; `web/fotos_chat.py` (se recodifican, sin EXIF/GPS; bucket privado, solo miembros del grupo) |
| Información de salud (frecuencia cardiaca, etc.) | Sí | No | Opcional (si conectas Garmin) | Funcionalidad de la app | `dashboard/paquete.py` (lista blanca), `web/tubo.py`, tabla `datos_garmin`; la FC por segundo nunca sale en `data.json` |
| Información de condición física (actividades, ejercicio, InBody: peso, grasa, músculo) | Sí | No | Opcional | Funcionalidad de la app | `web/datos.py`, `web/cuerpo_importar.py`, `web/modelos.py: LecturaInbody`. Si subes foto/PDF de InBody, se lee con la API de Anthropic (`web/inbody_haiku.py`): proveedor que procesa por nosotros |
| Mensajes (otros mensajes dentro de la app) | Sí | No | Opcional (solo si usas el chat) | Funcionalidad | `web/chat.py`, `ChatMensaje`; solo miembros del grupo |
| Interacciones con la app | Sí | No | Obligatorio (no se puede apagar) | Analítica (solo conteos propios) | `web/uso.py`: contadores diarios por persona (aperturas, pantallas, toques de notificación), sin hora, IP ni texto. Recomendación: marcarlo como recopilado (están ligados a la cuenta); el costo de marcarlo es cero |
| ID de dispositivo u otros ID | Sí | No | Obligatorio para recibir avisos push (opcional en la práctica: sin permiso de notificaciones no sirve) | Funcionalidad (notificaciones) | `web/app_nativa.py: /api/app/dispositivo` guarda el token FCM en `dispositivos` |
| Registros de fallos / diagnóstico | No (sin Crashlytics) | No | n/a | n/a | `libs.versions.toml` |
| Datos financieros, contactos, calendario, historial web, audio, archivos | No | n/a | n/a | n/a | Sin código que los toque |

Notas para el formulario: ubicación y salud son datos sensibles, así que en «¿Se procesan de forma efímera?» contesta **No** (se guardan). «¿Los datos están cifrados en tránsito?» **Sí**. Por cada tipo, en «Solicitud de borrado» queda la misma URL.
Verificado: `web/cuenta.py` borra `Dispositivo` (token FCM), `UsoDiario` y `RutaSalida` al borrar la cuenta.

## 3. Clasificación de contenido (IARC) y público

- Categoría: **Utilidad / Salud y bienestar** (no es juego ni red social general).
- Violencia, sexo, lenguaje fuerte, drogas, apuestas: **No** a todo.
- **Comunicación entre usuarios: Sí.** Chat de grupo (texto y fotos) y comentarios/reacciones en actividades, solo dentro de grupos privados a los que la persona se une por liga.
- **Compartir ubicación con otros usuarios: No.** La ruta GPS solo la ve su dueña (`web/salidas.py`, `docs/REQUISITOS_NATIVA.md` §6); el grupo ve únicamente km y tiempo.
- **Compras digitales: No.** Contenido generado por usuarios: sí (chat y fotos); no hay moderación automática: si Play pregunta, la persona puede borrar sus mensajes y salir del grupo.
- Se comparten datos personales con otros usuarios: nombre, foto y actividades dentro del grupo (marcar «Sí» si lo pregunta).
- **Anuncios: No.**
- **Público objetivo: 18 años o más** (recomendado). El código no tiene verificación de edad ni versión infantil; con chat entre usuarios y fotos, apuntar a menores obligaría a cumplir la política de Familias.
- **Acceso a la app: restringido** (hay que iniciar sesión). Play exige instrucciones y una cuenta de prueba. **Pedro debe crearla** (no la creé): como el registro es abierto, basta una cuenta nueva con un correo o cuenta Google que controles, con el onboarding terminado y datos de ejemplo. Instrucciones a pegar: «Abrir la app, tocar Continuar con correo, escribir <correo de prueba>, usar el código de 6 dígitos que llega a ese correo (el revisor tiene el buzón en <datos>). Alternativa: Continuar con Google con la cuenta de prueba <correo> / <contraseña>.» Ojo: el código llega por correo, así que el revisor necesita acceso al buzón o a la cuenta Google.
- Declaración de apps de salud: marca **Seguimiento de actividad física / fitness**; **no** es app médica ni diagnostica (la web dice que no es consejo médico).

## 4. Permisos y declaraciones

Manifiesto (`apps/android/app/src/main/AndroidManifest.xml`):

| Permiso / servicio | ¿Declaración en Play? |
|---|---|
| `INTERNET`, `VIBRATE`, `POST_NOTIFICATIONS` | No |
| `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION` | Son ubicación en primer plano (solo con la app visible o con el servicio de la salida). **No** requieren formulario especial, pero deben coincidir con la sección de Seguridad de datos y la política de privacidad |
| `FOREGROUND_SERVICE` + `FOREGROUND_SERVICE_LOCATION` (`ServicioSalida`, `foregroundServiceType="location"`) | **Sí**: declaración de servicios en primer plano, con descripción y **video corto** |
| `ACCESS_BACKGROUND_LOCATION` | **No está declarado** y no hay que pedirlo: el servicio en primer plano basta. No lo agregues (activaría una revisión mucho más dura) |

Texto para «Servicios en primer plano → Ubicación» (en inglés, Play revisa en inglés):

> The app has a foreground service of type "location" (ServicioSalida) used only while the user is recording a walk or run. It starts only after the user taps "Start" on the outing screen and stops when the user taps "Finish" or discards the outing. It collects GPS points (about one per second) so that the app can compute distance, time, and pace and draw the route, even when the screen is off or the app is in the background. A persistent notification shows the running distance and time. No location is collected outside an active outing, and the route is visible only to the user.

Video (≤ 30 s, súbelo a YouTube como no listado): abrir la app, tocar «Salir», conceder el permiso de ubicación, ver la notificación fija con la pantalla apagada o la app en segundo plano, y tocar Terminar. Lo grabas tú (no usé emulador ni teléfono).

Declaración de ubicación precisa (en «Contenido de la app»): uso solo para la función «Salir» (registro de salida con GPS); sin ubicación en segundo plano.

## 5. Resumen de pendientes de Pedro

1. Crear la cuenta de prueba y escribir las instrucciones de acceso.
2. Grabar el video del servicio en primer plano.
3. Tomar capturas de pantalla (mínimo 2 de teléfono).
4. Confirmar que `/privacidad` menciona ubicación, fotos, salud, mensajes y FCM, y que `/borrar-cuenta` carga.

## 6. App Store (Apple) y cuenta de revisión

- Riesgo de la guía 4.2 (funcionalidad mínima, «un sitio web empaquetado»): en la ficha de Apple describe **primero lo nativo** (salida con GPS y ubicación, notificaciones, mapa y ritmo en vivo, Tu viaje, grupos y chat con fotos). Usa el mismo orden y los mismos textos de arriba; Garmin, una sola vez y al final, como fuente opcional, sin logo y con «no está afiliada a Garmin».
- La cuenta de revisión (Play y Apple) debe funcionar **sin Garmin ni GitHub**: una cuenta con datos falsos (como las de `scripts/seed_local.py`: plan, actividades, grupo con chat y fotos) para que el revisor vea todo sin conectar nada. Nunca pidas al revisor una cuenta Garmin ni vincular GitHub.
