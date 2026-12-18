package com.ahilallevas.app

import android.content.Context

/** Último token FCM que el servidor ya conoce (para borrarlo al cerrar sesión) y si ya se pidió el permiso. */
class AlmacenPush(contexto: Context) {
    private val prefs = contexto.getSharedPreferences("push", Context.MODE_PRIVATE)

    var tokenRegistrado: String?
        get() = prefs.getString("token", null)
        set(v) { prefs.edit().apply { if (v == null) remove("token") else putString("token", v) }.apply() }

    var permisoPedido: Boolean
        get() = prefs.getBoolean("permiso_pedido", false)
        set(v) { prefs.edit().putBoolean("permiso_pedido", v).apply() }
}
