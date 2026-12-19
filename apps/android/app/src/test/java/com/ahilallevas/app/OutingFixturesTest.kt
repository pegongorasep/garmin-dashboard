package com.ahilallevas.app

import java.nio.file.Files
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Runs every shared GPS fixture (apps/shared/gps_fixtures) through the live outing (`SalidaActiva`) with a fake
 * clock and compares what the screen would show at `now_ms` with the `expected` block of the file.
 *
 * Record mode (`GPS_FIXTURES_RECORD=1 ./gradlew testDebugUnitTest`) rewrites the `expected` blocks from the
 * current behavior instead of comparing; the diff of the JSON files is then the review.
 */
class OutingFixturesTest {
    private val startMs = 1_700_000_000_000L

    @Test fun everyFixtureMatchesItsExpectedResult() {
        val fixtures = GpsFixtureFiles.loadAll()
        assertTrue("fixtures not found in ${GpsFixtureFiles.folder()}", fixtures.size >= 9)
        val failures = ArrayList<String>()
        for (fixture in fixtures) {
            val actual = observe(fixture)
            if (GpsFixtureFiles.recording) {
                GpsFixtureFiles.record(fixture, actual)
                continue
            }
            val expected = fixture.expected
            if (expected == null) {
                failures.add("${fixture.name}: no expected block recorded")
                continue
            }
            val difference = GpsFixtureFiles.difference(expected, actual)
            if (difference != null) failures.add("${fixture.name}: $difference")
        }
        assertTrue(failures.joinToString("\n"), failures.isEmpty())
    }

    private fun observe(fixture: GpsFixture): FixtureResult {
        var clockMs = startMs
        val folder = CarpetaSalida(Files.createTempDirectory("fixture").toFile())
        var state = EstadoSalida("fixture", startMs, "UTC")
        folder.guardarEstado(state)
        var outing = SalidaActiva(folder, state, emptyList(), { clockMs })
        for (event in fixture.events) {
            clockMs = startMs + event.tMs
            when (event.type) {
                "fix" -> outing.punto(PuntoGps(event.tMs, event.lat, event.lon, event.accuracyM, event.altM))
                "pause" -> outing.pausar()
                "resume" -> outing.seguir()
                "restart" -> {
                    // The same steps as the app coming back after the process died.
                    val points = folder.leerPuntos()
                    val lastMs = outing.estado.inicioMs + (if (points.isEmpty()) 0L else points[points.size - 1].tMs)
                    state = outing.estado.recuperar(lastMs, clockMs)
                    folder.guardarEstado(state)
                    outing = SalidaActiva(folder, state, points, { clockMs })
                }
                else -> throw IllegalArgumentException("unknown event type ${event.type}")
            }
        }
        clockMs = startMs + fixture.nowMs
        return resultOf(outing, clockMs)
    }

    private fun resultOf(outing: SalidaActiva, nowMs: Long): FixtureResult {
        val view = outing.vista.value
        val paused = view.estado.pausado
        val gait = when (Marchas.de(paused, view.ritmoRealSKm, view.ultimoMovMs, nowMs)) {
            Marcha.QUIETO -> "still"
            Marcha.CAMINA -> "walk"
            Marcha.CORRE -> "run"
        }
        val status = MapaSalida.senal(
            view.ultimaPrecisionM.takeIf { view.ultimoFixMs > 0L },
            if (view.ultimoFixMs > 0L) nowMs - view.ultimoFixMs else null,
        )
        val statusName = when (status) {
            SenalGps.BUENA -> "good"
            SenalGps.DEBIL -> "weak"
            SenalGps.SIN_SENAL -> "none"
        }
        val levels = MapaSalida.niveles(Caminito.suavizar(outing.vivo.trazoCopia()))
        val segmentKinds = ArrayList<String>()
        for (level in levels) segmentKinds.add(if (level == MapaSalida.GAP) "gap" else "moving")
        val splits = ArrayList<Long>()
        for (km in outing.vivo.kms) splits.add(km.ms)
        return FixtureResult(
            distanceM = outing.vivo.distanciaM,
            movingMs = outing.vivo.movimientoMs,
            elapsedMs = view.estado.tiempoActivoMs(nowMs),
            splitsMs = splits,
            avgPaceSKm = outing.vivo.ritmoPromedio(),
            currentPaceSKm = Ritmos.actual(view.ritmoSKm, paused, view.ultimoMovMs, nowMs),
            gait = gait,
            gpsStatus = statusName,
            trailKinds = GpsFixtureFiles.runsOf(segmentKinds),
        )
    }
}
