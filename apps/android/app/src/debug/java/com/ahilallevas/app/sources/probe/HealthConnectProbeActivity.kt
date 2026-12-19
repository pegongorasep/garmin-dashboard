package com.ahilallevas.app.sources.probe

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

/** Debug-only screen for experiment E1: ask for Health Connect permissions and show what Garmin Connect wrote. */
class HealthConnectProbeActivity : ComponentActivity() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private lateinit var output: TextView
    private var lastReport = ""

    private val permissionLauncher =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { loadReport() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pad = (16 * resources.displayMetrics.density).toInt()
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad * 2, pad, pad)
        }
        val buttons = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        buttons.addView(Button(this).apply { text = "Pedir permisos"; setOnClickListener { requestPermissions() } })
        buttons.addView(Button(this).apply { text = "Leer"; setOnClickListener { loadReport() } })
        buttons.addView(Button(this).apply { text = "Copiar"; setOnClickListener { copy() } })
        root.addView(buttons)
        output = TextView(this).apply {
            typeface = android.graphics.Typeface.MONOSPACE
            textSize = 11f
            setTextIsSelectable(true)
        }
        root.addView(ScrollView(this).apply { addView(output) }, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)
        show(statusText() ?: "Toca «Pedir permisos» y luego «Leer».")
    }

    override fun onResume() {
        super.onResume()
        if (statusText() == null) loadReport()
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    /** Null when Health Connect is ready; otherwise a clear message. */
    private fun statusText(): String? = when (HealthConnectClient.getSdkStatus(this)) {
        HealthConnectClient.SDK_AVAILABLE -> null
        HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED ->
            "Health Connect necesita actualizarse. Abre Play Store, actualiza «Health Connect» y vuelve."
        else -> "Health Connect no está instalado o no está disponible en este celular."
    }

    private fun requestPermissions() {
        val problem = statusText()
        if (problem != null) {
            show(problem)
            if (HealthConnectClient.getSdkStatus(this) == HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED) openStore()
            return
        }
        permissionLauncher.launch(HealthConnectProbe.PERMISSIONS)
    }

    private fun openStore() {
        val uri = Uri.parse("market://details?id=com.google.android.apps.healthdata")
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, uri)) }
    }

    private fun loadReport() {
        val problem = statusText()
        if (problem != null) { show(problem); return }
        show("Leyendo...")
        scope.launch {
            val text = try {
                HealthConnectProbe(HealthConnectClient.getOrCreate(this@HealthConnectProbeActivity)).report()
            } catch (e: Exception) {
                "ERROR: ${e.javaClass.simpleName}: ${e.message}"
            }
            show(text)
        }
    }

    private fun show(text: String) {
        lastReport = text
        output.text = text
    }

    private fun copy() {
        val cm = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("Health Connect report", lastReport))
        output.append("\n\n(copiado)")
    }
}
