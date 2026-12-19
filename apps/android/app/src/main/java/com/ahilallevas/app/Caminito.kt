package com.ahilallevas.app

import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min

/** Punto en metros locales: x al este, y al norte, con el origen en el primer punto. */
data class Metros(val x: Double, val y: Double)

/** Cuadro del caminito: centro en metros y metros que cubre su lado corto (el área libre, sin márgenes). */
data class Encuadre(val cx: Double, val cy: Double, val ladoM: Double)

/**
 * El «caminito»: lógica pura del encuadre (sin Android, probable en la JVM).
 * Mínimo 500 m en el lado corto. En vivo el zoom sube por escalones (500 m, 1 km, 2 km...) y solo se aleja;
 * el centro se recorre únicamente cuando el punto actual pasa del 80 % hacia la orilla.
 */
object Caminito {
    const val LADO_MIN_M = 500.0
    const val UMBRAL_ORILLA = 0.8
    const val AJUSTE_MAX = 0.6 // la ruta ocupa a lo sumo 60 % del cuadro antes de alejar
    const val SUAVIZADO = 5 // puntos del promedio móvil (centrado, menos en las puntas)
    private const val M_POR_GRADO = 111_195.0

    /** Escalón `k`: 500 m * 2^k. */
    fun escalonM(k: Int): Double = LADO_MIN_M * (1L shl k)

    /** Promedio móvil de `ventana` puntos (impar); en las puntas usa los que haya. */
    fun suavizar(puntos: List<PuntoGps>, ventana: Int = SUAVIZADO): List<PuntoGps> {
        if (puntos.size < 3) return puntos
        val r = ventana / 2
        return puntos.indices.map { i ->
            val lo = max(0, i - r)
            val hi = min(puntos.size - 1, i + r)
            var la = 0.0; var lo2 = 0.0
            for (j in lo..hi) { la += puntos[j].lat; lo2 += puntos[j].lon }
            val n = hi - lo + 1
            puntos[i].copy(lat = la / n, lon = lo2 / n)
        }
    }

    /** Equirectangular con el origen en el primer punto. */
    fun aMetros(puntos: List<PuntoGps>): List<Metros> {
        if (puntos.isEmpty()) return emptyList()
        val o = puntos.first()
        val k = cos(Math.toRadians(o.lat))
        return puntos.map { Metros((it.lon - o.lon) * M_POR_GRADO * k, (it.lat - o.lat) * M_POR_GRADO) }
    }

    private fun pxPorM(libreX: Double, libreY: Double, ladoM: Double) = min(libreX, libreY) / ladoM

    /** Ruta completa ajustada al cuadro, con lado corto de al menos 500 m (resumen). */
    fun ajustar(m: List<Metros>, libreX: Double, libreY: Double): Encuadre {
        if (m.isEmpty()) return Encuadre(0.0, 0.0, LADO_MIN_M)
        val ex = m.maxOf { it.x } - m.minOf { it.x }
        val ey = m.maxOf { it.y } - m.minOf { it.y }
        val corto = min(libreX, libreY)
        // metros que debe cubrir el lado corto para que quepa en ambos ejes
        val lado = max(LADO_MIN_M, max(ex * corto / max(libreX, 1.0), ey * corto / max(libreY, 1.0)))
        return Encuadre((m.maxOf { it.x } + m.minOf { it.x }) / 2, (m.maxOf { it.y } + m.minOf { it.y }) / 2, lado)
    }

    /**
     * (x, y) en px del cuadro `ancho` x `alto` con `margen`; el norte queda arriba. `offsetY` baja el cuadro dentro de
     * una pantalla más alta (la zona libre entre la tarjeta de arriba y los controles de abajo).
     */
    fun aPantalla(m: List<Metros>, e: Encuadre, ancho: Float, alto: Float, margen: Float, offsetY: Float = 0f): List<Pair<Float, Float>> {
        val s = pxPorM((ancho - 2 * margen).toDouble().coerceAtLeast(1.0), (alto - 2 * margen).toDouble().coerceAtLeast(1.0), e.ladoM)
        return m.map { ((ancho / 2 + (it.x - e.cx) * s).toFloat()) to ((offsetY + alto / 2 - (it.y - e.cy) * s).toFloat()) }
    }
}

/** Encuadre en vivo: guarda el escalón y el centro entre punto y punto. */
class EncuadreVivo {
    var escalon = 0
        private set
    private var cx = 0.0
    private var cy = 0.0
    private var iniciado = false

    val actual: Encuadre get() = Encuadre(cx, cy, Caminito.escalonM(escalon))

    fun actualizar(m: List<Metros>, libreX: Double, libreY: Double): Encuadre {
        if (m.isEmpty()) return actual
        val p = m.last()
        val primera = !iniciado
        if (primera) {
            cx = p.x; cy = p.y; iniciado = true
        }
        val corto = min(libreX, libreY)
        fun medio(lado: Double): Pair<Double, Double> { // mitad del cuadro en metros (x, y)
            val s = corto / lado
            return libreX / 2 / s to libreY / 2 / s
        }
        val (hx, hy) = medio(Caminito.escalonM(escalon))
        if (!primera && kotlin.math.abs(p.x - cx) <= Caminito.UMBRAL_ORILLA * hx &&
            kotlin.math.abs(p.y - cy) <= Caminito.UMBRAL_ORILLA * hy
        ) return actual
        val minX = m.minOf { it.x }; val maxX = m.maxOf { it.x }
        val minY = m.minOf { it.y }; val maxY = m.maxOf { it.y }
        while (true) {
            val (qx, qy) = medio(Caminito.escalonM(escalon))
            if (maxX - minX <= Caminito.AJUSTE_MAX * 2 * qx && maxY - minY <= Caminito.AJUSTE_MAX * 2 * qy) break
            escalon++
        }
        cx = (minX + maxX) / 2
        cy = (minY + maxY) / 2
        return actual
    }
}
