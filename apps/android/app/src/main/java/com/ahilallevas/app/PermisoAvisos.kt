package com.ahilallevas.app

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// Colores de diseno/tokens.json (tema oscuro), como en Entrada.kt.
private val Fondo get() = Paleta.fondo
private val Tinta get() = Paleta.tinta
private val Tinta2 get() = Paleta.tinta2
private val Acento get() = Paleta.acento

/** Pantalla (no diálogo) que explica el permiso de notificaciones antes de pedirlo al sistema. */
@Composable
fun PermisoAvisos(alPermitir: () -> Unit, alAhoraNo: () -> Unit) {
    Column(
        Modifier.fillMaxSize().background(Fondo).systemBarsPadding().padding(horizontal = 24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Image(painterResource(R.drawable.ic_splash), contentDescription = null, modifier = Modifier.size(96.dp))
        Spacer(Modifier.height(16.dp))
        Text(
            stringResource(R.string.push_permiso_titulo),
            color = Tinta, fontSize = 24.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(12.dp))
        Text(stringResource(R.string.push_permiso_texto), color = Tinta2, fontSize = 15.sp, textAlign = TextAlign.Center)
        Spacer(Modifier.height(24.dp))
        Button(
            onClick = alPermitir,
            modifier = Modifier.fillMaxWidth().height(52.dp),
            colors = ButtonDefaults.buttonColors(containerColor = Acento, contentColor = Paleta.sobreAcento),
        ) { Text(stringResource(R.string.push_permiso_si), fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = alAhoraNo) { Text(stringResource(R.string.push_permiso_no), color = Tinta2) }
    }
}
