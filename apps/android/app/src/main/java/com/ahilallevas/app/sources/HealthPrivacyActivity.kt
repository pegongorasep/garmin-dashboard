package com.ahilallevas.app.sources

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.BuildConfig
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
import com.ahilallevas.app.TemaApp

/**
 * Health Connect opens this (`ACTION_SHOW_PERMISSIONS_RATIONALE`, and the `VIEW_PERMISSION_USAGE` alias on Android 14+)
 * from its permission dialog: what we read, why, and the link to the privacy notice (Google Play requires it).
 */
class HealthPrivacyActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.barras(this)
        setContent { BarrasDelTema(this); Screen() }
    }

    private fun openPrivacy() {
        try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(BuildConfig.BASE_URL.trimEnd('/') + PRIVACY_PATH))) } catch (e: ActivityNotFoundException) { /* no browser */ }
    }

    @androidx.compose.runtime.Composable
    private fun Screen() {
        Column(
            Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(stringResource(R.string.fuentes_priv_titulo), color = Paleta.tinta, fontSize = 24.sp, fontWeight = FontWeight.Bold)
            Text(stringResource(R.string.fuentes_priv_leemos), color = Paleta.tinta2, fontSize = 15.sp)
            Text(stringResource(R.string.fuentes_priv_para), color = Paleta.tinta2, fontSize = 15.sp)
            Text(stringResource(R.string.fuentes_priv_control), color = Paleta.tinta2, fontSize = 15.sp)
            Button(
                onClick = { openPrivacy() },
                modifier = Modifier.fillMaxWidth().height(52.dp),
                colors = ButtonDefaults.buttonColors(containerColor = Paleta.acento, contentColor = Paleta.sobreAcento),
            ) { Text(stringResource(R.string.fuentes_priv_liga), fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
            OutlinedButton(onClick = { finish() }, Modifier.fillMaxWidth().height(48.dp)) { Text(stringResource(R.string.fuentes_priv_cerrar), color = Paleta.tinta) }
        }
    }

    companion object {
        /** The privacy notice page of the web (public). */
        const val PRIVACY_PATH = "/privacidad"
    }
}
