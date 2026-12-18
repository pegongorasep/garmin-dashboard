package com.ahilallevas.app

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential

/** Resultado de pedir la cuenta de Google al sistema. */
sealed class GoogleResultado {
    data class Token(val idToken: String) : GoogleResultado()
    object Cancelado : GoogleResultado()
    object Falla : GoogleResultado()
}

object GoogleLogin {
    /** `context` debe ser la Activity (Credential Manager muestra su hoja encima). */
    suspend fun pedirToken(context: Context, clientIdWeb: String, nonce: String): GoogleResultado {
        val opcion = GetSignInWithGoogleOption.Builder(clientIdWeb).setNonce(nonce).build()
        val pedido = GetCredentialRequest.Builder().addCredentialOption(opcion).build()
        return try {
            val cred = CredentialManager.create(context).getCredential(context, pedido).credential
            if (cred is CustomCredential && cred.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                GoogleResultado.Token(GoogleIdTokenCredential.createFrom(cred.data).idToken)
            } else {
                GoogleResultado.Falla
            }
        } catch (e: GetCredentialCancellationException) {
            GoogleResultado.Cancelado
        } catch (e: androidx.credentials.exceptions.NoCredentialException) {
            GoogleResultado.Falla
        } catch (e: GetCredentialException) {
            GoogleResultado.Falla
        } catch (e: com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException) {
            GoogleResultado.Falla
        }
    }
}
