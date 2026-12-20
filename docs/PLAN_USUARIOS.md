# Plan: invitar a un grupo buscando a la persona (@usuario)

Estado: **aprobado** (2026-12-20).

## Idea

Hoy solo se invita con una liga (`invitaciones_grupo`). Queremos que lo principal sea **buscar a la persona** y mandarle
una invitación que ella acepta, como en Strava; la liga queda como segunda opción (para quien aún no tiene la app).

## Reglas

1. **Nombre de usuario único** (`@pedro.gongora`): minúsculas, números, punto y guion bajo; 3–20 caracteres; no puede
   empezar ni terminar con punto. Se crea solo con nombre y apellido (`pedro.gongora`, si está tomado `pedro.gongora2`);
   a las cuentas que ya existen se les asigna uno igual. Cada quien lo cambia en su perfil (validación en vivo
   «disponible / tomado»). Algunos reservados (`admin`, `ahilallevas`, `soporte`…).
2. **Nunca se busca por correo.** Así nadie averigua quién usa la app a partir de un correo.
3. **Buscar**: por nombre o por @usuario (prefijo), desde 2–3 letras; quien apagó «Que me encuentren por nombre» solo sale con su @usuario exacto; máximo 10 resultados con foto, nombre y @usuario.
   Primero salen las personas con las que ya compartes un grupo. No salen: quien apagó «Que me encuentren», quien te
   bloqueó o a quien bloqueaste, cuentas de prueba/demo (salvo entre ellas), cuentas borradas/unidas/suspendidas.
4. **Invitar = solicitud.** A la persona le llega un push («Pedro te invita a Corredores CDMX») y una tarjeta arriba en
   Grupos con [Unirme] [No, gracias]. Nadie entra a un grupo sin aceptar. Al aceptar aplican las mismas reglas que la
   liga (cupo de 12, máximo 5 grupos, nombre y apellido, grupo demo cerrado).
5. Quién puede invitar: los mismos que hoy pueden sacar la liga del grupo.
6. **Sin presión**: a quien invita no se le dice «rechazó»; ve «invitación enviada» y luego desaparece. Si dicen «No,
   gracias», no se puede volver a invitar a esa persona a ese grupo en 30 días. La invitación vence en 30 días.
7. **Límites contra spam**: máximo 20 invitaciones por persona al día; una pendiente por (grupo, persona).
8. **Privacidad**: en Ajustes, «Que me encuentren por nombre» (prendido por defecto). Apagado: solo entras por liga.
   El @usuario se ve en tu perfil para tus grupos.

## Fases (un commit cada una)

- **U1 · @usuario** (✅ hecho, migración 0069): columna `usuarios.usuario` única + migración que asigna uno a todas las cuentas; se crea al
  registrarse; se edita en el perfil; sale en el perfil de la persona. Unir cuentas (`fusion`) libera el de la absorbida.
- **U2 · buscar** (✅ hecho, migración 0070): `GET /api/personas/buscar?q=` (con sesión, límites por minuto), con las reglas 3 y 8; el ajuste
  «Que me encuentren».
- **U3 · invitar** (✅ hecho, migración 0071): tabla `invitaciones_persona` (grupo, de, para, estado, creada, vence); en la página del grupo,
  botón **Invitar** → buscador arriba y «o comparte una liga» abajo; push al invitado; tarjeta de pendientes en
  Grupos; aceptar/no gracias; límites. Todo en la web (las apps lo ven en su WebView; el push abre la tarjeta).
- **U4 · pulir** (✅ hecho): descarga y borrado de cuenta incluyen lo nuevo; pruebas de privacidad (bloqueos, demo, borradas);
  `/admin/uso` cuenta invitaciones mandadas y aceptadas.

## Decisiones de Pedro (2026-12-20)

- Se busca por nombre **y** por @usuario. «Que me encuentren por nombre» (prendido por defecto) solo esconde de la
  búsqueda por nombre: con el ajuste apagado, te encuentran únicamente si escriben tu @usuario **exacto**.
- Invitan los mismos que hoy pueden sacar la liga.
- El @usuario se ve en el perfil para la gente de tus grupos.
- Todo lo demás, como está arriba.
