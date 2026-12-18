package com.ahilallevas.app

import android.content.Context
import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.collectAsState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import kotlinx.coroutines.delay

/** Pure text pieces of the "outing in progress" strip shown above the web. */
object FranjaSalida {
    /** Fixed strip height (the web below it shifts down by exactly this much). */
    const val ALTO_DP = 40

    fun tiempo(estado: EstadoSalida, ahoraMs: Long): String = FormatoSalida.tiempo(estado.tiempoActivoMs(ahoraMs))

    fun km(metros: Double): String = String.format(Locale.US, "%.1f", metros / 1000.0)

    /** True while an outing exists and is not finished (running, paused or recoverable). */
    fun hayEnCurso(vivo: SalidaActiva?, pendiente: EstadoSalida?): Boolean =
        (vivo != null && !vivo.estado.terminada) || (vivo == null && pendiente != null && !pendiente.terminada)
}

/** Snapshot of an outing that is on disk but not running (process died): static numbers. */
class SalidaPendiente(val estado: EstadoSalida, val distanciaM: Double)

@Composable
fun FranjaSalidaVista(pendiente: SalidaPendiente?, alToque: () -> Unit) {
    val vivo by SalidaCurso.enCurso.collectAsState()
    val v = vivo
    if (!FranjaSalida.hayEnCurso(v, pendiente?.estado)) return
    var ahora by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            ahora = System.currentTimeMillis()
            delay(1_000)
        }
    }
    val estado: EstadoSalida
    val metros: Double
    if (v != null) {
        val vista by v.vista.collectAsState()
        estado = vista.estado
        metros = vista.distanciaM
    } else {
        estado = pendiente!!.estado
        metros = pendiente.distanciaM
    }
    Box(
        Modifier.fillMaxWidth().height(FranjaSalida.ALTO_DP.dp).background(Color(0xFF1A2532)).clickable(onClick = alToque)
            .padding(horizontal = 16.dp),
        contentAlignment = Alignment.CenterStart,
    ) {
        Text(
            stringResource(R.string.franja_salida, FranjaSalida.tiempo(estado, ahora), FranjaSalida.km(metros)),
            color = Color(0xFF52CFC2), fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
            maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
    }
}
