package com.ahilallevas.app

import android.app.Dialog
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Color as AColor
import android.net.Uri
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.compose.ui.graphics.toArgb
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Checks for a newer build on start and on every return to the foreground (at most every 10 minutes); shows the prompt over everything. */
class UpdatePromptUi(private val activity: ComponentActivity) : DefaultLifecycleObserver {
    private var last: Long? = null
    private var info: UpdateInfo? = null
    private var dialog: Dialog? = null
    private val prefs = activity.getSharedPreferences("update_prompt", Context.MODE_PRIVATE)

    override fun onStart(owner: LifecycleOwner) {
        if (dialog?.isShowing == true) return
        val now = System.currentTimeMillis()
        if (!UpdatePrompt.shouldCheck(now, last)) return
        last = now
        activity.lifecycleScope.launch {
            val response = withContext(Dispatchers.IO) {
                try {
                    TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME))
                        .enviar("GET", UpdatePrompt.requestUrl(BuildConfig.BASE_URL, BuildConfig.VERSION_CODE), null)
                } catch (e: Exception) {
                    null   // offline: never block
                }
            } ?: return@launch
            info = UpdatePrompt.parse(response)
            if (response.codigo == 200) com.ahilallevas.app.sources.Sources.rescanFromVersion(activity, response.cuerpo)
            show()
        }
    }

    override fun onStop(owner: LifecycleOwner) {
        dialog?.dismiss()
        dialog = null
    }

    private fun show() {
        if (activity.isFinishing || activity.isDestroyed) return
        when (UpdatePrompt.visible(info, prefs.getInt(KEY_DISMISSED, 0))) {
            UpdateAction.NONE -> Unit
            UpdateAction.FORCED -> showForced()
            UpdateAction.OPTIONAL -> showOptional()
        }
    }

    private fun showOptional() {
        dialog = android.app.AlertDialog.Builder(activity)
            .setTitle(R.string.update_title)
            .setPositiveButton(R.string.update_action) { _, _ -> openStore() }
            .setNegativeButton(R.string.update_later) { _, _ -> dismissed() }
            .setOnCancelListener { dismissed() }
            .show()
    }

    private fun dismissed() {
        info?.let { prefs.edit().putInt(KEY_DISMISSED, it.build).apply() }
    }

    /** Full screen, not cancelable: Back does nothing. */
    private fun showForced() {
        val pad = (24 * activity.resources.displayMetrics.density).toInt()
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(pad, pad, pad, pad)
            setBackgroundColor(Paleta.fondo.toArgb())
        }
        box.addView(TextView(activity).apply {
            setText(R.string.update_title); textSize = 22f; gravity = Gravity.CENTER; setTextColor(Paleta.tinta.toArgb())
        })
        box.addView(TextView(activity).apply {
            setText(R.string.update_forced_body); textSize = 16f; gravity = Gravity.CENTER; setTextColor(Paleta.tinta2.toArgb())
            setPadding(0, pad / 2, 0, pad)
        })
        box.addView(Button(activity).apply { setText(R.string.update_action); setOnClickListener { openStore() } })
        dialog = Dialog(activity, android.R.style.Theme_Material_NoActionBar_Fullscreen).apply {
            setContentView(box, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            setCancelable(false)
            setCanceledOnTouchOutside(false)
            window?.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(AColor.TRANSPARENT))
            show()
        }
    }

    private fun openStore() {
        try {
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(UpdatePrompt.MARKET_URL)))
        } catch (e: ActivityNotFoundException) {
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(UpdatePrompt.PLAY_URL)))
        }
    }

    private companion object { const val KEY_DISMISSED = "dismissed_build" }
}
