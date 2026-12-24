package com.ahilallevas.app

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.res.painterResource
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// Colores de diseno/tokens.json (tema oscuro).
private val Fondo get() = Paleta.fondo
private val Superficie get() = Paleta.superficie
private val Tinta get() = Paleta.tinta
private val Tinta2 get() = Paleta.tinta2
private val Acento get() = Paleta.acento
private val Error get() = Paleta.error

private enum class Paso { INICIO, CORREO, CODIGO }

private enum class Falla { RED, TIEMPO, SERVIDOR, CODIGO, LIMITE, CORREO, GOOGLE }

/** Which action is waiting for the server: its button shows the spinner. */
private enum class Accion { NINGUNA, GOOGLE, MANDAR, ENTRAR, REENVIAR }

/** Lo que la pantalla necesita del exterior; la Activity lo arma. */
class EntradaAcciones(
    val api: ApiApp,
    val idioma: String,
    val googleDisponible: Boolean,
    val pedirGoogle: suspend (nonce: String) -> GoogleResultado,
    val alEntrar: (Sesion) -> Unit,
    /** The sign-in would create an account: open the site's «¿Es tu primera vez?» page (path from the server). */
    val alNueva: (String, CookieRegistro) -> Unit,
)

@Composable
fun Entrada(acc: EntradaAcciones) {
    val scope = rememberCoroutineScope()
    var paso by remember { mutableStateOf(Paso.INICIO) }
    var correo by remember { mutableStateOf("") }
    var codigo by remember { mutableStateOf("") }
    var falla by remember { mutableStateOf<Falla?>(null) }
    var ocupado by remember { mutableStateOf(false) }
    var enCurso by remember { mutableStateOf(Accion.NINGUNA) }
    var reenviado by remember { mutableStateOf(false) }

    fun <T> trabajar(accion: Accion, bloque: suspend () -> T, fin: (T) -> Unit) {
        if (ocupado) return
        ocupado = true
        enCurso = accion
        falla = null
        scope.launch {
            val r = bloque()
            ocupado = false
            enCurso = Accion.NINGUNA
            fin(r)
        }
    }

    suspend fun <T> enIo(f: () -> T): T = withContext(Dispatchers.IO) { f() }

    fun resultadoSesion(r: Resultado<Entrada>, malo: Falla) {
        when (r) {
            is Resultado.Ok -> when (val e = r.valor) {
                is Entrada.Con -> acc.alEntrar(e.sesion)
                is Entrada.Nueva -> acc.alNueva(e.url, e.cookie)
            }
            Resultado.Invalido -> falla = malo
            Resultado.Limite -> falla = Falla.LIMITE
            Resultado.Red -> falla = Falla.RED
            Resultado.Tiempo -> falla = Falla.TIEMPO
            Resultado.Servidor -> falla = Falla.SERVIDOR
        }
    }

    fun entrarConGoogle() = trabajar(Accion.GOOGLE, {
        when (val n = enIo { acc.api.nonce() }) {
            is Resultado.Ok -> when (val g = acc.pedirGoogle(n.valor)) {
                is GoogleResultado.Token -> enIo { acc.api.google(g.idToken, n.valor) }
                GoogleResultado.Cancelado -> null
                GoogleResultado.Falla -> Resultado.Invalido
            }
            Resultado.Limite -> Resultado.Limite
            Resultado.Tiempo -> Resultado.Tiempo
            Resultado.Servidor -> Resultado.Servidor
            else -> Resultado.Red
        }
    }) { r -> if (r != null) resultadoSesion(r, Falla.GOOGLE) }

    fun pedirCodigo(accion: Accion, alTerminar: () -> Unit) {
        val c = correo.trim()
        if (!Inicio.correoValido(c)) {
            falla = Falla.CORREO
            return
        }
        trabajar(accion, { enIo { acc.api.pedirCodigo(c, acc.idioma) } }) { r ->
            when (r) {
                is Resultado.Ok -> alTerminar()
                Resultado.Limite -> falla = Falla.LIMITE
                Resultado.Tiempo -> falla = Falla.TIEMPO
                Resultado.Servidor -> falla = Falla.SERVIDOR
                else -> falla = Falla.RED
            }
        }
    }

    fun enviarCodigo() {
        if (codigo.length != 6) {
            falla = Falla.CODIGO
            return
        }
        trabajar(Accion.ENTRAR, { enIo { acc.api.entrar(correo.trim(), codigo) } }) { r -> resultadoSesion(r, Falla.CODIGO) }
    }

    Column(
        Modifier.fillMaxSize().background(Fondo).systemBarsPadding().imePadding()
            .verticalScroll(rememberScrollState()).padding(horizontal = 28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Spacer(Modifier.height(32.dp))
        Logo(Modifier.size(88.dp))
        Spacer(Modifier.height(12.dp))
        Text(stringResource(R.string.app_name), color = Tinta, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(32.dp))

        when (paso) {
            Paso.INICIO -> {
                if (acc.googleDisponible) {
                    BotonLleno(stringResource(R.string.entrada_google), !ocupado, enCurso == Accion.GOOGLE) { entrarConGoogle() }
                    Spacer(Modifier.height(12.dp))
                    BotonBorde(stringResource(R.string.entrada_correo), !ocupado) { paso = Paso.CORREO }
                } else {
                    BotonLleno(stringResource(R.string.entrada_correo), !ocupado) { paso = Paso.CORREO }
                }
            }
            Paso.CORREO -> {
                Text(stringResource(R.string.entrada_correo_titulo), color = Tinta, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(16.dp))
                Campo(correo, { correo = it; falla = null }, stringResource(R.string.entrada_correo_campo),
                    KeyboardType.Email, TextAlign.Start)
                Spacer(Modifier.height(16.dp))
                BotonLleno(stringResource(R.string.entrada_mandar_codigo), !ocupado, enCurso == Accion.MANDAR) {
                    pedirCodigo(Accion.MANDAR) { paso = Paso.CODIGO; codigo = ""; reenviado = false }
                }
                TextButton(onClick = { paso = Paso.INICIO; falla = null }) {
                    Text(stringResource(R.string.entrada_volver), color = Tinta2)
                }
            }
            Paso.CODIGO -> {
                Text(stringResource(R.string.entrada_codigo_titulo), color = Tinta, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(8.dp))
                Text(stringResource(R.string.entrada_codigo_aviso, correo.trim()), color = Tinta2,
                    fontSize = 14.sp, textAlign = TextAlign.Center)
                Spacer(Modifier.height(16.dp))
                Campo(codigo, { codigo = Inicio.soloCodigo(it); falla = null },
                    stringResource(R.string.entrada_codigo_campo), KeyboardType.NumberPassword, TextAlign.Center)
                Spacer(Modifier.height(16.dp))
                BotonLleno(stringResource(R.string.entrada_entrar), !ocupado, enCurso == Accion.ENTRAR) { enviarCodigo() }
                TextButton(onClick = { pedirCodigo(Accion.REENVIAR) { reenviado = true } }, enabled = !ocupado) {
                    if (enCurso == Accion.REENVIAR) CircularProgressIndicator(Modifier.size(18.dp), color = Acento, strokeWidth = 2.dp)
                    else Text(stringResource(if (reenviado) R.string.entrada_reenviado else R.string.entrada_reenviar), color = Acento)
                }
                TextButton(onClick = { paso = Paso.CORREO; falla = null }) {
                    Text(stringResource(R.string.entrada_cambiar_correo), color = Tinta2)
                }
            }
        }

        falla?.let {
            Spacer(Modifier.height(12.dp))
            Text(stringResource(textoDe(it)), color = Error, fontSize = 14.sp, textAlign = TextAlign.Center)
        }
        Spacer(Modifier.height(32.dp))
    }
}

private fun textoDe(f: Falla) = when (f) {
    Falla.RED -> R.string.entrada_error_red
    Falla.TIEMPO -> R.string.entrada_error_tiempo
    Falla.SERVIDOR -> R.string.entrada_error_servidor
    Falla.CODIGO -> R.string.entrada_error_codigo
    Falla.LIMITE -> R.string.entrada_error_limite
    Falla.CORREO -> R.string.entrada_error_correo
    Falla.GOOGLE -> R.string.entrada_error_google
}

@Composable
private fun BotonLleno(texto: String, activo: Boolean, enCurso: Boolean = false, alTocar: () -> Unit) {
    Button(
        onClick = alTocar, enabled = activo,
        modifier = Modifier.fillMaxWidth().height(52.dp),
        colors = ButtonDefaults.buttonColors(containerColor = Acento, contentColor = Paleta.sobreAcento,
            disabledContainerColor = Superficie, disabledContentColor = Tinta2),
    ) {
        // Same fixed height: the spinner replaces the label, nothing moves.
        if (enCurso) CircularProgressIndicator(Modifier.size(22.dp), color = Tinta2, strokeWidth = 2.dp)
        else Text(texto, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
    }
}

@Composable
private fun BotonBorde(texto: String, activo: Boolean, alTocar: () -> Unit) {
    OutlinedButton(
        onClick = alTocar, enabled = activo,
        modifier = Modifier.fillMaxWidth().height(52.dp),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = Tinta),
    ) { Text(texto, fontSize = 16.sp) }
}

@Composable
private fun Campo(valor: String, alCambiar: (String) -> Unit, etiqueta: String, teclado: KeyboardType, alinear: TextAlign) {
    OutlinedTextField(
        value = valor, onValueChange = alCambiar, singleLine = true,
        label = { Text(etiqueta) },
        modifier = Modifier.fillMaxWidth(),
        keyboardOptions = KeyboardOptions(keyboardType = teclado),
        textStyle = androidx.compose.ui.text.TextStyle(color = Tinta, fontSize = 20.sp, textAlign = alinear,
            letterSpacing = if (teclado == KeyboardType.NumberPassword) 6.sp else 0.sp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Acento, unfocusedBorderColor = Tinta2,
            focusedLabelColor = Acento, unfocusedLabelColor = Tinta2, cursorColor = Acento,
            focusedContainerColor = Superficie, unfocusedContainerColor = Superficie,
        ),
    )
}

/**
 * The brand mark: the generated splash monito (`ic_splash`, scripts/iconos_pwa.py) on the brand tile, so its dark halo
 * blends in on both themes. Same as the app icon, not a hand-drawn copy.
 */
@Composable
private fun Logo(modifier: Modifier) {
    Box(modifier.clip(RoundedCornerShape(22.dp)).background(colorResource(R.color.marca_fondo)), contentAlignment = Alignment.Center) {
        Image(painterResource(R.drawable.ic_splash), contentDescription = null, modifier = Modifier.fillMaxSize().scale(1.3f))
    }
}
