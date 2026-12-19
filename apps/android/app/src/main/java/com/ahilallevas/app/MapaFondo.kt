package com.ahilallevas.app

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.android.gms.maps.model.MapStyleOptions
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.MapProperties
import com.google.maps.android.compose.MapUiSettings
import com.google.maps.android.compose.rememberCameraPositionState

/**
 * Passive Google Maps street background of the outing map. Every map gesture is off; the camera is set
 * (no animation) on each frame from our own framing so the map and the canvas drawn on top stay aligned.
 * [bottomPad] keeps the Google logo above the navigation bar; it moves the map centre up by half of it, so the caller
 * must compensate. Invisible until tiles have rendered, so offline the dark canvas background shows.
 */
@Composable
fun MapaFondo(lat: Double, lon: Double, metrosPorDp: Double, modifier: Modifier = Modifier, bottomPad: Dp = 0.dp) {
    val ctx = LocalContext.current
    val camara = rememberCameraPositionState()
    var cargado by remember { mutableStateOf(false) }
    val recurso = Paleta.estiloMapa
    val estilo = remember(recurso) { MapStyleOptions.loadRawResourceStyle(ctx, recurso) }
    val propiedades = remember(estilo) {
        MapProperties(
            mapStyleOptions = estilo, isBuildingEnabled = false, isIndoorEnabled = false,
            isTrafficEnabled = false, isMyLocationEnabled = false,
        )
    }
    val ajustes = remember {
        MapUiSettings(
            compassEnabled = false, indoorLevelPickerEnabled = false, mapToolbarEnabled = false,
            myLocationButtonEnabled = false, rotationGesturesEnabled = false, scrollGesturesEnabled = false,
            scrollGesturesEnabledDuringRotateOrZoom = false, tiltGesturesEnabled = false,
            zoomControlsEnabled = false, zoomGesturesEnabled = false,
        )
    }
    val zoom = MapCamera.zoomFor(metrosPorDp, lat).toFloat()
    SideEffect {
        camara.move(CameraUpdateFactory.newCameraPosition(CameraPosition(LatLng(lat, lon), zoom, 0f, 0f)))
    }
    GoogleMap(
        modifier = modifier.alpha(if (cargado) 1f else 0f),
        cameraPositionState = camara,
        properties = propiedades,
        uiSettings = ajustes,
        contentPadding = PaddingValues(bottom = bottomPad),
        onMapLoaded = { cargado = true },
    )
}
