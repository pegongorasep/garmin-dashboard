  // ══ Dos cuerpos y vestuario (docs/PLAN_VESTUARIO.md 6a–6d) ══
  // `monito` (el cabezón de siempre, Hoy/mapa/grupo) y `figura` (cabeza chica, cuello, brazos y piernas largos: «Mi monito»; 5 cabezas de alto).
  // Los dos comparten el catálogo de cosas: cada cosa se dibuja una vez en el marco de su parte del cuerpo (ver vest_helpers) y cada cuerpo dice dónde está cada marco.
  const REDUCIDO = !!(typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches);   // sin movimiento secundario
  const CAPAS = ["atras", "brazo", "medio", "frente", "arriba"];   // brazo: lo que va en el brazo de atrás (pulsera), encima de él y debajo del torso
  const ORDEN = ["espalda", "torso", "hombros", "cintura", "pecho", "cuello", "pies", "muneca", "cabeza", "mano"];   // en este orden se pintan las cosas puestas
  const MINI = new Set(["cabeza", "espalda", "hombros", "torso"]);   // nivel mini (mapa, pelotón apretado): solo lo que se lee de lejos
/*@HELPERS@*/
  const PIEZAS = {
/*@PIEZAS@*/
  };
  /** La ranura de una cosa; una mejora usa la de su base. */
  const ranuraDe = (id) => { const p = PIEZAS[id]; return !p ? null : p.sobre ? ranuraDe(p.sobre) : p.r; };
  // Regiones fijas: una caja por ranura, en el marco de su parte. Una cosa solo se dibuja dentro de la de su ranura (una mejora, dentro de la de su base).
  // Frente (x >= -6.6) y espalda (x <= -6.6) del tronco no se enciman. Lo que no cuenta: las capas sobre el cuerpo (torso, hombros) y el brazo (mano, muñeca), que en cada pose cruza el tronco.
  const REGIONES = {
    cabeza: { marco: "cabeza", caja: () => [-19, -28, 19, -9.5] },
    cuello: { marco: "cuello", caja: () => [-6.6, -3.6, 8, 3.4] },
    pecho: { marco: "tronco", caja: () => [-1.5, 3.6, 8.5, 8] },
    cintura: { marco: "tronco", caja: (d) => [-6.6, d.L - 2.4, 11.5, d.L + 5] },
    espalda: { marco: "tronco", caja: (d) => [-19.6, -4, -6.6, d.L + 8] },
    hombros: { marco: "tronco", caja: (d) => [-12.5, -7.5, 9, d.L + 8] },
    torso: { marco: "tronco", caja: (d) => [-7.2, -6.8, 7.2, d.L + 6.8] },
    muneca: { marco: "muneca", caja: () => [-3, -5.2, 4.5, 5.2] },
    mano: { marco: "mano", caja: (d) => [-4, -18, 8, d.suelo + 1.5] },
    pies: { marco: ["pie0", "pie1"], caja: () => [-9, -8.4, 12, 6] },
  };
  const SIN_CONTAR = (a, b) => a === "torso" || b === "torso" || a === "hombros" || b === "hombros" || a === "mano" || b === "mano" || a === "muneca" || b === "muneca";
