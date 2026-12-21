package com.ahilallevas.app

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Guarda la sesión cifrada: llave AES en Android Keystore, AES/GCM, texto en SharedPreferences. */
class AlmacenSesion(
    contexto: Context,
    nombre: String = "sesion",
    private val clave: String = "valor",
    private val alias: String = "ahi_sesion",
) {
    private val prefs = contexto.getSharedPreferences(nombre, Context.MODE_PRIVATE)

    fun leer(): String? {
        val guardado = prefs.getString(clave, null) ?: return null
        return try {
            val bytes = Base64.decode(guardado, Base64.NO_WRAP)
            val c = Cipher.getInstance(TRANSFORMACION)
            c.init(Cipher.DECRYPT_MODE, llave(), GCMParameterSpec(128, bytes.copyOfRange(0, IV)))
            String(c.doFinal(bytes, IV, bytes.size - IV), Charsets.UTF_8)
        } catch (e: Exception) {
            borrar() // llave perdida o dato dañado: se pide entrar de nuevo
            null
        }
    }

    fun guardar(valor: String) {
        val c = Cipher.getInstance(TRANSFORMACION)
        c.init(Cipher.ENCRYPT_MODE, llave())
        val cifrado = c.doFinal(valor.toByteArray(Charsets.UTF_8))
        prefs.edit().putString(clave, Base64.encodeToString(c.iv + cifrado, Base64.NO_WRAP)).apply()
    }

    fun borrar() {
        prefs.edit().remove(clave).apply()
    }

    private fun llave(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(alias, null) as? SecretKey)?.let { return it }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return gen.generateKey()
    }

    private companion object {
        const val TRANSFORMACION = "AES/GCM/NoPadding"
        const val IV = 12
    }
}
