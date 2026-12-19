package com.ahilallevas.app

import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** Un km cumplido: su número (1, 2, ...) y cuánto tardó (tiempo en movimiento). */
data class ParcialKm(val numero: Int, val ms: Long)

/**
 * Detecta cada km cumplido. Se alimenta con (distancia, tiempo en movimiento) de cada punto que cuenta
 * y reparte el cruce por interpolación lineal entre el punto anterior y el actual.
 */
class MarcadorKm {
    private val _parciales = ArrayList<ParcialKm>()
    private var tUltimoMs = 0.0
    private var distAntM = 0.0
    private var movAntMs = 0.0

    val parciales: List<ParcialKm> get() = _parciales

    /** Devuelve el último km cumplido con este punto, o null si no se cumplió ninguno. */
    fun registrar(distM: Double, movMs: Long): ParcialKm? {
        var ultimo: ParcialKm? = null
        var k = _parciales.size + 1
        while (distM >= k * 1000.0 && distM > distAntM) {
            val frac = (k * 1000.0 - distAntM) / (distM - distAntM)
            val t = movAntMs + frac * (movMs - movAntMs)
            ultimo = ParcialKm(k, (t - tUltimoMs).toLong().coerceAtLeast(0))
            _parciales.add(ultimo)
            tUltimoMs = t
            k++
        }
        distAntM = distM
        movAntMs = movMs.toDouble()
        return ultimo
    }
}

object Ritmos {
    const val DIST_MIN_PROMEDIO_M = 50.0
    const val MOV_MIN_PROMEDIO_MS = 10_000L

    /** Segundos por km de toda la salida (distancia / tiempo en movimiento), o null sin dato confiable. */
    fun promedio(distanciaM: Double, movimientoMs: Long): Double? {
        if (distanciaM < DIST_MIN_PROMEDIO_M || movimientoMs < MOV_MIN_PROMEDIO_MS) return null
        return movimientoMs / 1000.0 / (distanciaM / 1000.0)
    }

    const val ACTUAL_FRESCO_MS = 10_000L
    const val ACTUAL_MAX_S_KM = 1_800.0 // slower than 30 min/km is not movement worth a number

    /**
     * Pace to show right now (seconds per km): the recent pace whenever there is movement, walking included;
     * null (shown as "–:––") when paused, with no recent points, or with no data.
     */
    fun actual(recienteSKm: Double?, pausado: Boolean, ultimoMovMs: Long, ahoraMs: Long): Double? {
        if (pausado || recienteSKm == null) return null
        if (ahoraMs - ultimoMovMs > ACTUAL_FRESCO_MS) return null
        return recienteSKm.takeIf { it <= ACTUAL_MAX_S_KM }
    }
}

enum class Marcha { QUIETO, CAMINA, CORRE }

object Marchas {
    const val SIN_PUNTOS_MS = 6_000L

    /** Quieto en pausa, sin ritmo reciente o sin puntos nuevos hace > 6 s; corre bajo 9:00 min/km. */
    fun de(pausado: Boolean, ritmoRealSKm: Double?, ultimoMovMs: Long, ahoraMs: Long): Marcha = when {
        pausado || ritmoRealSKm == null -> Marcha.QUIETO
        ahoraMs - ultimoMovMs > SIN_PUNTOS_MS -> Marcha.QUIETO
        ritmoRealSKm < SalidaEnVivo.RITMO_CORRIDA_S_KM -> Marcha.CORRE
        else -> Marcha.CAMINA
    }
}

object Lados {
    const val LEJOS_M = 8.0

    /** +1 mira a la derecha, -1 a la izquierda (este/oeste); con poco avance o sin rumbo este-oeste, `previo`. */
    fun de(m: List<Metros>, previo: Int): Int {
        if (m.size < 2) return previo
        val fin = m.last()
        val ref = m.asReversed().firstOrNull { hypot(fin.x - it.x, fin.y - it.y) >= LEJOS_M } ?: return previo
        val dx = fin.x - ref.x
        return if (abs(dx) < 1.0) previo else if (dx > 0) 1 else -1
    }

    private fun hypot(a: Double, b: Double) = kotlin.math.sqrt(a * a + b * b)
}

data class P2(val x: Float, val y: Float)

/** Huesos del monito en unidades de `site/corredor.js` (pies en el origen, y hacia abajo, mira a la derecha). */
data class Pose(
    val cadera: P2, val hombro: P2, val cabeza: P2,
    val rodillas: List<P2>, val pies: List<P2>, val codos: List<P2>, val manos: List<P2>,
)

object PoseMonito {
    const val CADERA = -18f
    const val HOMBRO = -29f
    const val INCLINA = 3f
    const val MUSLO = 9f
    const val BRAZO = 8f
    const val CABEZA_Y = -47f
    const val CABEZA_R = 15f
    const val ALTO = 65f // de los pies al tope de la cabeza (con su borde)

    private fun mas(p: P2, a: Double, l: Float) = P2(p.x + (sin(a) * l).toFloat(), p.y + (cos(a) * l).toFloat())

    /** `fase` en radianes (0..2π). Quieto: parado con brazos caídos; camina: pasos cortos; corre: largos y con rodilla. */
    fun de(marcha: Marcha, fase: Double): Pose {
        val corre = marcha == Marcha.CORRE
        val cadera = P2(0f, CADERA)
        val hombro = P2(if (corre) INCLINA else 0f, HOMBRO)
        val rodillas = ArrayList<P2>(); val pies = ArrayList<P2>(); val codos = ArrayList<P2>(); val manos = ArrayList<P2>()
        for (i in 0..1) {
            val o = if (i == 0) 0.0 else Math.PI
            val pierna: Double; val dobla: Double; val brazo: Double; val dobloBrazo: Double
            when (marcha) {
                Marcha.CORRE -> {
                    pierna = sin(fase + o) * 0.8
                    dobla = maxOf(0.0, cos(fase + o)) * 1.25 + 0.1
                    brazo = -sin(fase + o) * 0.85
                    dobloBrazo = 1.45
                }
                Marcha.CAMINA -> {
                    pierna = sin(fase + o) * 0.45
                    dobla = maxOf(0.0, cos(fase + o)) * 0.3
                    brazo = -sin(fase + o) * 0.5
                    dobloBrazo = 0.0
                }
                Marcha.QUIETO -> {
                    pierna = if (i == 0) 0.1 else -0.1
                    dobla = 0.0
                    brazo = if (i == 0) 0.15 else -0.15
                    dobloBrazo = 0.0
                }
            }
            val rodilla = mas(cadera, pierna, MUSLO)
            val pie = mas(rodilla, pierna - dobla, MUSLO)
            val codo = mas(hombro, brazo, BRAZO)
            val mano = mas(codo, brazo + dobloBrazo, BRAZO)
            rodillas.add(rodilla); pies.add(pie); codos.add(codo); manos.add(mano)
        }
        return Pose(cadera, hombro, P2(hombro.x, CABEZA_Y), rodillas, pies, codos, manos)
    }
}
