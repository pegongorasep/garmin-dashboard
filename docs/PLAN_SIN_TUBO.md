# Plan: quitar el tubo — 2026-12-21

Decidido el 2026-12-20 (los datos llegan solo por las apps nativas y el repo se vuelve privado) y confirmado por Pedro
el 2026-12-21 («el tubo lo podemos quitar de una vez»). Es la fase F7 de `docs/PLAN_FUENTES.md`, ya sin esperar.

Qué es «el tubo»: el repo de GitHub de cada persona (creado de `plantilla_v5/`) que corre `motor.yml@stable`, baja sus
datos de Garmin y los sube a `POST /api/tubo/*`; más la GitHub App y las pantallas que lo conectan (`/bienvenida`,
`web/conexion.py`, `web/onboarding.py`, `web/sincronizar.py`).

## Lo que NO se quita

- **El tubo de Pedro** (`deploy.yml` → `motor.yml` → `/api/tubo/*`): es su fuente de datos de Garmin (sueño, VFC,
  recuperación: lo que usa Entreno y que Health Connect no trae). Se queda, restringido a su repo.
- `reloj.py` y `/reloj`: no dependen del tubo.
- Los datos de Garmin que ya subió cada quien (`datos_garmin`): se conservan; solo dejan de llegar nuevos.

## Preguntas para Pedro antes de S2

1. **¿Quién más sigue usando el tubo?** S0 lo cuenta. Si hay personas con tubo activo y sin la app conectada, al
   quitarlo dejan de recibir corridas. ¿Les avisamos con un aviso en la app («conecta tu reloj desde la app») y
   esperamos N días, o se corta de una?
2. ¿Tu propio tubo se queda como dice arriba (recomendado), o también te pasas a Health Connect y pierdes sueño/VFC?

## Fases

**S0. Contar (solo mirar)** — comando nuevo `ahi-cli tubo-reporte` (Cloud Run Job): cuántas cuentas tienen `repo_id` o
`gh_instalacion`; cuántas subieron algo por el tubo en los últimos 14 días; de esas, cuántas ya tienen también datos de
la app. Solo imprime cuentas (números), nunca nombres ni correos. Con su prueba.

**S1. Congelar** — nadie nuevo puede conectar un tubo: se quitan las entradas a `/bienvenida`/conexión con GitHub para
quien no lo tiene (F4c ya escondió casi todo; revisar que no quede ninguna). Quien lo tiene sigue igual.

**S2. Avisar y cortar a los demás** (según la respuesta 1) — aviso a quienes dependen del tubo; pasado el plazo,
`/api/tubo/*` solo acepta el repo de Pedro (lista fija de `repo_id` en la configuración; los demás reciben 410 con un
mensaje claro en el log de su Action).

**S3. Borrar** — pantallas y código de conexión (`conexion.py`, `onboarding.py`, lo del tubo en `sincronizar.py`,
`primer_inicio.py`, plantillas y textos i18n), `plantilla_v5/`, la receta y la etiqueta `stable` de CLAUDE.md/AGENTS.md
(`motor.yml` pasa a ser un archivo más, que solo usa `deploy.yml`). Migración: `gh_instalacion` y `repo_id` de los
demás a NULL. `vulture` sobre `web/` para lo que quedó huérfano. Pruebas del tubo: se quedan las de Pedro y la de
privacidad (lista blanca), se borran las de conexión. Fuera del código, lo hace Pedro con guía: borrar la GitHub App y
sus secretos en Secret Manager.

**S4. Minutos de Actions y repo privado** — antes de volver privado el repo, los recortes ya acordados (privado = 3,000
min/mes; hoy se gastan ~4,000): 1–2 máquinas de prueba en vez de 7, deploy sin correr pruebas (ya corren en la Mac),
caché de Docker, avisos solo a las horas que importan. Revisar que nada público dependa del repo (ligas a archivos,
Pages, la landing). Al final Pedro lo cambia a privado en GitHub; es reversible.

Cada fase = un commit; S1–S3 se publican juntas. S2 y el paso a privado solo con el «va» de Pedro en ese momento.
