# Apple: lo que hace Pedro cuando la cuenta esté activa

Todo en el navegador; Claude hace el resto (Xcode, subir versiones). Nunca pegues llaves ni contraseñas en el chat.

1. **Revisar que esté activa**: developer.apple.com/account → Membership dice «Active». Anota el **Team ID** (10 letras y
   números; ese sí me lo puedes pasar).
2. **Identificador de la app**: Certificates, Identifiers & Profiles → Identifiers → «+» → App IDs → App →
   Bundle ID explícito `com.ahilallevas.app`. Marca: **HealthKit** (y «Background Delivery»), **Push Notifications**,
   **Sign in with Apple**, **Associated Domains**.
3. **Xcode**: Xcode → Settings → Accounts → «+» → tu Apple ID (para que Xcode firme e instale en tu iPhone).
4. **Tu iPhone**: Ajustes → Privacidad y seguridad → Modo de desarrollador → activarlo (se reinicia). Conéctalo a la
   Mac con cable una vez.
5. **App Store Connect** (appstoreconnect.apple.com) → Apps → «+» → Nueva app: iOS, nombre «Ahí la Llevas», idioma
   español (México), bundle `com.ahilallevas.app`, SKU `ahilallevas`.
6. **Llave para notificaciones** (APNs): Keys → «+» → marca Apple Push Notifications service → descarga el `.p8`
   (se baja una sola vez). Guárdalo fuera del repo; lo subimos a Secret Manager juntos, sin pasar por el chat.
7. **TestFlight**: cuando suba la primera versión, App Store Connect → TestFlight → Internal Testing → agrégate tú.
   Para tu amiga: External Testing → grupo nuevo → su correo (Apple revisa esa primera versión, ~1 día).

Antes de mandar a revisión de la tienda (lo prepara Claude): reportar y bloquear, reglas de uso, Iniciar sesión con
Apple, borrar cuenta desde la app, etiquetas de privacidad, cuenta de prueba para el revisor, capturas y textos.
