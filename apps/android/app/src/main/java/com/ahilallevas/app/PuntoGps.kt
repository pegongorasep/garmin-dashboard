package com.ahilallevas.app

/** Un punto de GPS tal como lo guarda la app en disco. `tMs` es relativo al inicio de la salida. */
data class PuntoGps(val tMs: Long, val lat: Double, val lon: Double, val precision: Double, val alt: Double?)
