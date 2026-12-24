# Plan: niveles de rutas y viajes de grupo por persona

Acordado con Pedro el 2026-12-24. **Se construye en local; no se publica hasta que Pedro lo diga.**

## Problema

- Un viaje de grupo mide lo mismo con 2 que con 6 personas: seis lo acaban en días, dos tardan meses.
- Las rutas tienen distancias reales, todas distintas; las largas personales toman 6–9 meses.
- Los grupos no tienen rutas cortas.

## Reglas

1. **Siete niveles iguales en Yucatán y Holanda** (km corriendo; caminando = la tabla de abajo, no un cálculo al vuelo):

   | Nivel | Personal | Grupo, por persona | Caminando personal | Caminando grupo, por persona | Yucatán | Holanda |
   |---|---|---|---|---|---|---|
   | 1 | 30 | 30 | 8 | 8 | progreso | keukenhof |
   | 2 | 40 | 40 | 10 | 10 | izamal | kinderdijk |
   | 3 | 50 | 50 | 12 | 12 | chichen | amsterdam |
   | 4 | 60 | 60 | 15 | 15 | campeche | giethoorn |
   | 5 | 80 | 80 | 20 | 20 | cancun | maastricht |
   | 6 | 100 | 100 | 25 | 25 | bacalar | groninga |
   | 7 (la larga) | 200 | 120 | 50 | 30 | vuelta | vuelta_holanda |

   Mismos ids de ruta y de lugar, mismas paradas, puestas en proporción (como ya hace la versión caminata).
   Toda ruta de la escalera existe en personal y en grupo.
2. **Viaje de grupo = km por persona × integrantes del grupo al empezar** (todos los miembros, activos o no; mínimo 1).
   Se **fija al empezar**: entrar, salir o sacar a alguien no mueve el viaje en curso; aplica al siguiente. Todos los km
   suman, también los de quien entró después.
3. Al iniciar un viaje de grupo se elige caminar o correr (ya existe); eso decide los km por persona.
4. **Desbloqueo personal**: niveles 1 y 2 abiertos; terminar una ruta de nivel N abre N+1 y N+2, en todas las zonas de la
   escalera. Lo ya terminado antes de este cambio cuenta. Cerrada se ve en gris: «Termina una ruta de nivel N para
   abrirla» y, en 6 y 7, además «o hazla en grupo».
5. **Desbloqueo de grupo**: niveles 1 a 3 abiertos; terminar un viaje de nivel N abre N+1 y N+2. Cuenta el historial del
   grupo, no el de sus miembros. Los grupos que ya existen cuentan lo que ya terminaron.
6. **Camino Primitivo**: en personal no cambia nada (sus seis rutas y distancias reales, todas abiertas, fuera de la
   escalera y del desbloqueo; terminar una no abre niveles). En grupo, su ruta de grupo vale 100 km por persona
   (25 caminando) y está siempre abierta.
7. `MAX_MIEMBROS` sigue en 6.

## Lo que no se toca

- Viajes en curso (personales y de grupo): siguen con la distancia con la que empezaron hasta llegar.
- Sellos, lugares, mascotas y premios ya ganados. Los premios van por puntos (rutas/lugares), no por km.
- Apps nativas y archivos de `stable`: la web decide todo.

## Pantalla

- Lista de rutas con nivel y km. En grupo, antes de confirmar: «400 km: 100 km por cada una de las 4 personas».
- Elegir no cambia alturas (regla de altura fija). Textos en `i18n/es.yaml` y `en.yaml`.

## Ritmos de referencia (para pruebas)

Corriendo 6 / 10 / 20 km por semana (bajo, normal, alto); caminando 3 / 5 / 8.
Toda combinación de la escalera (grupos de 1 a 6, mezclas de ritmos, sin inactivos) llega entre 1 semana y 5 meses a
ritmo normal o alto; a ritmo bajo, hasta 8 meses solo en la larga personal.

## Fases (un commit local por fase)

- **F1 Motor**: niveles y km en `viaje/*.yaml`, paradas en proporción, km de caminata por tabla; viaje de grupo por
  integrantes fijo al empezar (guardar los km del viaje al crearlo; los viajes viejos conservan los suyos).
  `tests/test_rutas_reglas.py` y `docs/PLAN_RUTAS_CAMINATA.md` al día.
- **F2 Web y pantallas**: grupo elige cualquier nivel abierto; línea que explica la cuenta; rutas en gris.
- **F3 Desbloqueo**: personal y de grupo, contando lo ya terminado.
- **F4 Prueba de números**: la simulación numérica (grupos de 1–6, mezclas de ritmos) como prueba fija.
- Después: simulación de uso corta (7–10 días) con varios grupos, gente en dos o tres grupos, entradas y salidas a medio
  viaje, alguien que nunca registra, desbloqueo, y registro por la app.
