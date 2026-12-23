package com.ahilallevas.app.sources

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.lifecycle.lifecycleScope
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
import com.ahilallevas.app.TemaApp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** What the screen shows of the stored sync state (read from [PrefsSyncStore]). */
data class ConnectSnapshot(
    val connectedAt: Instant?,
    val lastSuccess: Instant?,
    val lastError: String?,
    val origins: List<String>,
) {
    companion object {
        fun of(store: SyncStore) = ConnectSnapshot(
            store.connectedAt,
            listOfNotNull(store.lastSuccess, store.sleepLastSuccess).maxOrNull(),
            store.lastError ?: store.sleepError,
            store.origins,
        )
    }
}

/**
 * «Connect your watch» (docs/PLAN_FUENTES.md, F4b): the permission checklist (one button for all, or one by one; a
 * local test read shows what arrives), and the sync status. Opened by `AhiApp.conectarReloj()` and by the
 * first-start offer ([EXTRA_OFFER]).
 */
class ConnectActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    private var availability by mutableStateOf(HcAvailability.UNAVAILABLE)
    private var connected by mutableStateOf(false)
    private var granted by mutableStateOf<Set<String>>(emptySet())
    private var snapshot by mutableStateOf(ConnectSnapshot(null, null, null, emptyList()))
    private var permissionMissing by mutableStateOf(false)
    /** First-start offer: the person said «yes, connect it» (false = the question is showing). */
    private var wantsConnect by mutableStateOf(false)
    private var connecting by mutableStateOf(false)
    private var connectFailed by mutableStateOf(false)
    private var offer = false
    /** What the pending request asked for, and whether it was the «Give all» button. */
    private var asked: Set<String> = emptySet()
    private var askedAll = false
    /** First start: the checklist stays on screen until «Done». */
    private var reviewing by mutableStateOf(false)
    private var testRead by mutableStateOf<TestRead?>(null)
    private var readJob: Job? = null

    private val requestPermissions =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { result -> onPermissions(result) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.barras(this)
        offer = intent.getBooleanExtra(EXTRA_OFFER, false)
        if (offer) PrefsSyncStore(applicationContext).offered = true   // an offer is shown once, whatever the person does
        setContent { BarrasDelTema(this); Screen() }
    }

    override fun onResume() {
        super.onResume()
        refresh()   // coming back from Health Connect's settings or the Play Store
    }

    private fun refresh() {
        availability = HcAvailability.of(Sources.status(this))
        connected = Sources.isConnected(this)
        Sources.reportPermissions(this)   // also after every permission request and on return from Health Connect
        snapshot = ConnectSnapshot.of(PrefsSyncStore(applicationContext))
        readJob?.cancel()
        if (availability != HcAvailability.AVAILABLE) {
            granted = emptySet()
            testRead = null
            return
        }
        readJob = lifecycleScope.launch {
            granted = readGranted()
            testRead = withContext(Dispatchers.IO) {
                TestRead.run(HealthConnectSource(applicationContext), granted, Instant.now(), ZoneId.systemDefault())
            }
        }
    }

    private suspend fun readGranted(): Set<String> = try {
        HealthConnectSource(applicationContext).granted()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        emptySet()
    }

    private fun ask(missing: Set<String>, all: Boolean = false) {
        testRead = null   // what is about to be granted has not been read yet
        asked = missing
        askedAll = all
        connectFailed = false
        if (offer) reviewing = true
        requestPermissions.launch(missing)
    }

    /** The result only covers what was asked: read the real set again, then connect or sync with whatever is there. */
    private fun onPermissions(result: Set<String>) {
        lifecycleScope.launch {
            val now = readGranted() + result
            granted = now
            val nothingGiven = ConnectModel.shouldOpenSettings(asked, result)
            if (Sources.isConnected(this@ConnectActivity)) {
                permissionMissing = false
                if (nothingGiven) openHealthConnectSettings() else Sources.onAppOpen(this@ConnectActivity)
            } else if (ConnectModel.shouldConnect(now)) {
                permissionMissing = false
                connect()
            } else if (askedAll) {
                permissionMissing = true
                if (offer) wantsConnect = ConnectModel.wantsConnectAfter(now, wantsConnect)   // denied: back to the question
            } else if (nothingGiven) {
                openHealthConnectSettings()
            }
            refresh()
        }
    }

    private fun connect() {
        connecting = true
        connectFailed = false
        if (offer) reviewing = true
        lifecycleScope.launch {
            val ok = withContext(Dispatchers.IO) { Sources.connectWithKey(applicationContext) }
            connecting = false
            if (!ok) { connectFailed = true; wantsConnect = false }   // offline or signed out: back to the question
            refresh()
        }
    }

    private fun openPlayStore() {
        val id = HEALTH_CONNECT_PACKAGE
        val market = Uri.parse("market://details?id=$id&url=healthconnect%3A%2F%2Fonboarding")
        val web = Uri.parse("https://play.google.com/store/apps/details?id=$id")
        for (uri in listOf(market, web)) {
            try { startActivity(Intent(Intent.ACTION_VIEW, uri)); return } catch (e: ActivityNotFoundException) { /* next */ }
        }
    }

    /** Health Connect's page for this app (permissions, incl. «read in the background»); the general settings if that page is missing. */
    private fun openHealthConnectSettings() {
        val manage = Intent(
            if (Build.VERSION.SDK_INT >= 34) "android.health.connect.action.MANAGE_HEALTH_PERMISSIONS" else "androidx.health.ACTION_MANAGE_HEALTH_PERMISSIONS",
        ).putExtra(Intent.EXTRA_PACKAGE_NAME, packageName)
        for (i in listOf(manage, Intent(HealthConnectClient.ACTION_HEALTH_CONNECT_SETTINGS))) {
            try { startActivity(i); return } catch (e: ActivityNotFoundException) { /* next */ }
        }
    }

    private fun openGarmin() {
        packageManager.getLaunchIntentForPackage(GARMIN_CONNECT_PACKAGE)?.let { startActivity(it) }
    }

    private fun disconnect() {
        val key = Sources.currentKey(this)
        Sources.disconnect(this)
        refresh()
        val c = applicationContext
        lifecycleScope.launch { withContext(Dispatchers.IO) { Sources.revokeKey(c, key) } }   // best effort
    }

    @Composable
    private fun Screen() {
        // The sync runs in the background: refresh the numbers while the screen is open.
        LaunchedEffect(Unit) {
            while (true) {
                delay(5_000)
                snapshot = ConnectSnapshot.of(PrefsSyncStore(applicationContext))
            }
        }
        val step = ConnectModel.step(availability, connected, granted)
        val offerScreen = if (offer) ConnectModel.offerScreen(if (reviewing) ConnectStep.INTRO else step, wantsConnect) else OfferScreen.STEPS
        if (offerScreen != OfferScreen.STEPS) {
            Column(
                Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                if (offerScreen == OfferScreen.QUESTION) Question() else Done()
            }
            return
        }
        Column(
            Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(stringResource(R.string.fuentes_titulo), color = Paleta.tinta, fontSize = 26.sp, fontWeight = FontWeight.Bold)
            when (step) {
                ConnectStep.UNSUPPORTED -> Body(stringResource(R.string.fuentes_sin_soporte))
                ConnectStep.INSTALL -> {
                    Body(stringResource(R.string.fuentes_instalar_texto))
                    Primary(stringResource(R.string.fuentes_instalar)) { openPlayStore() }
                }
                ConnectStep.INTRO, ConnectStep.NEEDS_BACKGROUND, ConnectStep.CONNECTED -> {
                    Checklist(step)
                    if (step != ConnectStep.INTRO) Status()
                    Help()
                }
            }
            if (offer && step == ConnectStep.INTRO) {
                TextButton(onClick = { wantsConnect = false }, Modifier.fillMaxWidth()) { Text(stringResource(R.string.fuentes_ahora_no), color = Paleta.tinta2) }
            }
        }
    }

    /** «¿Tienes un reloj inteligente?» (first start only). */
    @Composable
    private fun Question() {
        Spacer(Modifier.height(24.dp))
        Text(stringResource(R.string.fuentes_pregunta_t), color = Paleta.tinta, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Body(stringResource(R.string.fuentes_pregunta_texto))
        if (permissionMissing) Text(stringResource(R.string.fuentes_permiso_falta), color = Paleta.error, fontSize = 15.sp)
        if (connectFailed) Text(stringResource(R.string.fuentes_err_conectar), color = Paleta.error, fontSize = 15.sp)
        Primary(stringResource(R.string.fuentes_si_conectar)) { connectFailed = false; wantsConnect = true }
        OutlinedButton(onClick = { if (ConnectModel.noWatch(PrefsSyncStore(applicationContext))) finish() }, Modifier.fillMaxWidth().height(52.dp)) {
            Text(stringResource(R.string.fuentes_no_tengo), color = Paleta.tinta, fontSize = 16.sp)
        }
    }

    /** Connected (first start): what comes next is the app. */
    @Composable
    private fun Done() {
        Spacer(Modifier.height(24.dp))
        Text(stringResource(R.string.fuentes_listo_t), color = Paleta.tinta, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Body(stringResource(R.string.fuentes_listo_texto))
        Primary(stringResource(R.string.fuentes_seguir)) { finish() }
    }

    @Composable
    private fun Status() {
        val now = Instant.now()
        val s = snapshot
        Card {
            Text(stringResource(R.string.fuentes_estado_t), color = Paleta.acento, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            s.connectedAt?.let { Body(stringResource(R.string.fuentes_desde, DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).format(it.atZone(ZoneId.systemDefault())))) }
            Body(s.lastSuccess?.let { stringResource(R.string.fuentes_ultima, agoText(ConnectModel.ago(now, it))) } ?: stringResource(R.string.fuentes_ultima_nunca))
            ConnectModel.errorKind(s.lastError)?.let { Text(stringResource(R.string.fuentes_error, errorText(it)), color = Paleta.error, fontSize = 15.sp) }
            Body(
                if (s.origins.isEmpty()) stringResource(R.string.fuentes_apps_ninguna)
                else stringResource(R.string.fuentes_apps, s.origins.joinToString(", ") { ConnectModel.appLabel(it) }),
            )
            OutlinedButton(onClick = { disconnect() }, Modifier.fillMaxWidth().height(48.dp)) { Text(stringResource(R.string.fuentes_desconectar), color = Paleta.tinta) }
            Text(stringResource(R.string.fuentes_desconectar_nota), color = Paleta.tinta2, fontSize = 13.sp)
        }
    }

    /** «Give all», one row per permission group, and «Done». Nothing is all or nothing: what was given works. */
    @Composable
    private fun Checklist(step: ConnectStep) {
        Body(stringResource(R.string.fuentes_elige))
        if (permissionMissing) Text(stringResource(R.string.fuentes_permiso_falta), color = Paleta.error, fontSize = 15.sp)
        if (connectFailed) Text(stringResource(R.string.fuentes_err_conectar), color = Paleta.error, fontSize = 15.sp)
        val top = ConnectModel.topButton(connected, granted)
        val label = when {
            connecting -> R.string.fuentes_conectando
            top == TopButton.GIVE_ALL -> R.string.fuentes_dar_todos
            top == TopButton.CONNECT -> R.string.fuentes_conectar
            else -> R.string.fuentes_ya_todos
        }
        Primary(stringResource(label), enabled = !connecting && top != TopButton.ALL_GIVEN) {
            if (top == TopButton.CONNECT) connect() else ask(Permissions.ALL - granted, all = true)
        }
        Text(stringResource(R.string.fuentes_recomendado), Modifier.fillMaxWidth(), color = Paleta.tinta2, fontSize = 13.sp, textAlign = TextAlign.Center)
        Column(Modifier.fillMaxWidth()) {
            for (group in PermissionGroup.entries) {
                HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
                ChecklistRow(group)
            }
        }
        if (step == ConnectStep.INTRO) Text(stringResource(R.string.fuentes_leemos_solo), color = Paleta.tinta2, fontSize = 13.sp)
        else {
            OutlinedButton(onClick = { if (offer && step == ConnectStep.CONNECTED) reviewing = false else finish() }, Modifier.fillMaxWidth().height(48.dp)) {
                Text(stringResource(R.string.fuentes_hecho), color = Paleta.tinta, fontSize = 15.sp)
            }
            Text(stringResource(R.string.fuentes_cambiar), Modifier.fillMaxWidth(), color = Paleta.tinta2, fontSize = 13.sp, textAlign = TextAlign.Center)
        }
    }

    /** Same height in every state: the second line always takes two lines and the button keeps its place when hidden. */
    @Composable
    private fun ChecklistRow(group: PermissionGroup) {
        val state = PermissionChecklist.rowState(group, granted, testRead)
        val given = state.mark != RowMark.NOT_GIVEN
        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
            Mark(state.mark)
            Column(Modifier.weight(1f)) {
                Text(stringResource(groupName(group)), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(
                    if (given) resultText(group, state) else stringResource(groupWhy(group)),
                    color = if (state.mark.isFound) Paleta.acento else Paleta.tinta2,
                    fontSize = 13.sp, lineHeight = 17.sp, minLines = 2, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
            }
            OutlinedButton(
                onClick = { ask(group.missing(granted)) },
                enabled = !given,
                border = BorderStroke(1.dp, Paleta.acento),
                contentPadding = PaddingValues(horizontal = 12.dp),
                modifier = if (given) Modifier.alpha(0f).clearAndSetSemantics {} else Modifier,
            ) { Text(stringResource(R.string.fuentes_dar_permiso), color = Paleta.acento, fontSize = 13.sp) }
        }
    }

    @Composable
    private fun Mark(mark: RowMark) {
        val done = mark.isFound
        val shape = if (done) Modifier.background(Paleta.acento, CircleShape) else Modifier.border(2.dp, Paleta.tinta2, CircleShape)
        Box(Modifier.size(30.dp).then(shape), contentAlignment = Alignment.Center) {
            val sign = when (mark) {
                RowMark.FOUND, RowMark.FOUND_RESTING -> "✓"
                RowMark.NO_DATA, RowMark.NOT_SHARED -> "–"
                RowMark.NOT_GIVEN, RowMark.READING -> ""
            }
            Text(sign, color = if (done) Paleta.sobreAcento else Paleta.tinta2, fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
    }

    @Composable
    private fun resultText(group: PermissionGroup, state: RowState): String = when (state.mark) {
        RowMark.NOT_GIVEN -> ""
        RowMark.READING -> stringResource(R.string.fuentes_revisando)
        RowMark.NO_DATA -> stringResource(R.string.fuentes_sin_datos)
        RowMark.NOT_SHARED -> stringResource(R.string.fuentes_no_comparte)
        RowMark.FOUND_RESTING -> pluralStringResource(R.plurals.fuentes_hay_reposo, state.count, state.count)
        RowMark.FOUND -> when (group) {
            PermissionGroup.WORKOUTS -> pluralStringResource(R.plurals.fuentes_hay_entrenos, state.count, state.count)
            PermissionGroup.HEART_RATE -> pluralStringResource(R.plurals.fuentes_hay_pulso, state.total, state.count, state.total)
            PermissionGroup.SLEEP -> pluralStringResource(R.plurals.fuentes_hay_noches, state.count, state.count)
            PermissionGroup.HRV -> pluralStringResource(R.plurals.fuentes_hay_hrv, state.count, state.count)
            PermissionGroup.BACKGROUND -> stringResource(R.string.fuentes_activado)
        }
    }

    private fun groupName(group: PermissionGroup): Int = when (group) {
        PermissionGroup.WORKOUTS -> R.string.fuentes_grupo_entrenos
        PermissionGroup.HEART_RATE -> R.string.fuentes_grupo_pulso
        PermissionGroup.SLEEP -> R.string.fuentes_grupo_sueno
        PermissionGroup.HRV -> R.string.fuentes_grupo_hrv
        PermissionGroup.BACKGROUND -> R.string.fuentes_grupo_fondo
    }

    private fun groupWhy(group: PermissionGroup): Int = when (group) {
        PermissionGroup.WORKOUTS -> R.string.fuentes_porque_entrenos
        PermissionGroup.HEART_RATE -> R.string.fuentes_porque_pulso
        PermissionGroup.SLEEP -> R.string.fuentes_porque_sueno
        PermissionGroup.HRV -> R.string.fuentes_porque_hrv
        PermissionGroup.BACKGROUND -> R.string.fuentes_porque_fondo
    }

    /** «Your workouts do not show up?»: closed by default. */
    @Composable
    private fun Help() {
        var open by remember { mutableStateOf(false) }
        Card {
            Row(Modifier.fillMaxWidth().clickable { open = !open }.padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(R.string.fuentes_ayuda_t), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(if (open) "−" else "+", color = Paleta.acento, fontSize = 18.sp)
            }
            if (open) {
                HelpItem(R.string.fuentes_ayuda_samsung_t, R.string.fuentes_ayuda_samsung)
                HelpItem(R.string.fuentes_ayuda_pixel_t, R.string.fuentes_ayuda_pixel)
                HelpItem(R.string.fuentes_ayuda_garmin_t, R.string.fuentes_ayuda_garmin)
                OutlinedButton(onClick = { openHealthConnectSettings() }, Modifier.fillMaxWidth().height(48.dp)) {
                    Text(stringResource(R.string.fuentes_ayuda_hc_boton), color = Paleta.tinta)
                }
                if (packageManager.getLaunchIntentForPackage(GARMIN_CONNECT_PACKAGE) != null) {
                    OutlinedButton(onClick = { openGarmin() }, Modifier.fillMaxWidth().height(48.dp)) {
                        Text(stringResource(R.string.fuentes_ayuda_garmin_boton), color = Paleta.tinta)
                    }
                }
            }
        }
    }

    @Composable
    private fun HelpItem(title: Int, text: Int) {
        Text(stringResource(title), color = Paleta.tinta, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        Body(stringResource(text))
    }

    @Composable
    private fun agoText(a: Ago): String = when (a.unit) {
        Ago.Unit.NOW -> stringResource(R.string.fuentes_hace_ahora)
        Ago.Unit.MINUTES -> stringResource(R.string.fuentes_hace_min, a.n.toInt())
        Ago.Unit.HOURS -> stringResource(R.string.fuentes_hace_h, a.n.toInt())
        Ago.Unit.DAYS -> stringResource(R.string.fuentes_hace_d, a.n.toInt())
    }

    @Composable
    private fun errorText(k: ErrorKind): String = stringResource(
        when (k) {
            ErrorKind.NO_PERMISSION -> R.string.fuentes_err_permiso
            ErrorKind.HEALTH_CONNECT -> R.string.fuentes_err_hc
            ErrorKind.NETWORK -> R.string.fuentes_err_red
            ErrorKind.SESSION -> R.string.fuentes_err_sesion
            ErrorKind.LIMIT -> R.string.fuentes_err_limite
            ErrorKind.SERVER -> R.string.fuentes_err_servidor
            ErrorKind.REJECTED -> R.string.fuentes_err_rechazado
            ErrorKind.OTHER -> R.string.fuentes_err_otro
        },
    )

    @Composable
    private fun Body(text: String) = Text(text, color = Paleta.tinta2, fontSize = 15.sp)

    @Composable
    private fun Primary(text: String, enabled: Boolean = true, onClick: () -> Unit) = Button(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth().height(52.dp),
        colors = ButtonDefaults.buttonColors(containerColor = Paleta.acento, contentColor = Paleta.sobreAcento),
    ) { Text(text, fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }

    @Composable
    private fun Card(content: @Composable () -> Unit) = Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Paleta.superficie).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) { content() }

    companion object {
        const val EXTRA_OFFER = "offer"
        const val HEALTH_CONNECT_PACKAGE = "com.google.android.apps.healthdata"
        const val GARMIN_CONNECT_PACKAGE = "com.garmin.android.apps.connectmobile"

        fun intent(context: Context, offer: Boolean = false): Intent =
            Intent(context, ConnectActivity::class.java).putExtra(EXTRA_OFFER, offer)
    }
}
