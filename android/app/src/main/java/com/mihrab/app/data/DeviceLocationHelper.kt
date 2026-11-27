package com.mihrab.app.data

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Address
import android.location.Geocoder
import android.location.Location
import android.location.LocationManager
import android.os.Build
import androidx.core.content.ContextCompat
import com.mihrab.app.model.GeoLocationResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.nio.charset.StandardCharsets
import java.util.Locale
import kotlin.coroutines.resume

object DeviceLocationHelper {
    fun hasLocationPermission(context: Context): Boolean {
        val coarse = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION,
        ) == PackageManager.PERMISSION_GRANTED
        val fine = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_FINE_LOCATION,
        ) == PackageManager.PERMISSION_GRANTED
        return coarse || fine
    }

    @SuppressLint("MissingPermission")
    suspend fun detectLocation(
        context: Context,
        repository: PrayerRepository,
    ): GeoLocationResult? {
        if (hasLocationPermission(context)) {
            val best = withContext(Dispatchers.IO) { getBestLastKnownLocation(context) }
            if (best != null) {
                val rev = reverseGeocode(context, best.latitude, best.longitude)
                if (rev != null) {
                    return GeoLocationResult(
                        city = rev.first,
                        country = rev.second,
                        lat = best.latitude,
                        lon = best.longitude,
                    )
                }
                return GeoLocationResult(
                    city = "",
                    country = "",
                    lat = best.latitude,
                    lon = best.longitude,
                )
            }
        }
        return repository.autodetectLocation()
    }

    @SuppressLint("MissingPermission")
    private fun getBestLastKnownLocation(context: Context): Location? {
        val lm = context.getSystemService(LocationManager::class.java) ?: return null
        val providers = listOf(
            LocationManager.NETWORK_PROVIDER,
            LocationManager.GPS_PROVIDER,
            LocationManager.PASSIVE_PROVIDER,
        )
        var best: Location? = null
        for (provider in providers) {
            try {
                val loc = lm.getLastKnownLocation(provider) ?: continue
                if (best == null || loc.time > best.time) {
                    best = loc
                }
            } catch (_: Exception) {
            }
        }
        return best
    }

    private suspend fun reverseGeocode(
        context: Context,
        lat: Double,
        lon: Double,
    ): Pair<String, String>? {
        val androidRes = reverseGeocodeWithAndroid(context, lat, lon)
        if (androidRes != null) return androidRes
        return reverseGeocodeNominatim(lat, lon)
    }

    @Suppress("DEPRECATION")
    private suspend fun reverseGeocodeWithAndroid(
        context: Context,
        lat: Double,
        lon: Double,
    ): Pair<String, String>? {
        if (!Geocoder.isPresent()) return null
        val geocoder = Geocoder(context, Locale.ENGLISH)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            withTimeoutOrNull(4500L) {
                suspendCancellableCoroutine { cont ->
                    try {
                        geocoder.getFromLocation(
                            lat,
                            lon,
                            1,
                            object : Geocoder.GeocodeListener {
                                override fun onGeocode(addresses: MutableList<Address>) {
                                    val addr = addresses.firstOrNull()
                                    val city = addr?.locality ?: addr?.subAdminArea ?: addr?.adminArea ?: ""
                                    val country = addr?.countryName.orEmpty()
                                    if (cont.isActive) {
                                        cont.resume(if (city.isNotBlank() || country.isNotBlank()) city to country else null)
                                    }
                                }

                                override fun onError(errorMessage: String?) {
                                    if (cont.isActive) cont.resume(null)
                                }
                            },
                        )
                    } catch (_: Exception) {
                        if (cont.isActive) cont.resume(null)
                    }
                }
            }
        } else {
            withContext(Dispatchers.IO) {
                try {
                    val addr = geocoder.getFromLocation(lat, lon, 1)?.firstOrNull()
                    val city = addr?.locality ?: addr?.subAdminArea ?: addr?.adminArea ?: ""
                    val country = addr?.countryName.orEmpty()
                    if (city.isNotBlank() || country.isNotBlank()) city to country else null
                } catch (_: Exception) {
                    null
                }
            }
        }
    }

    private suspend fun reverseGeocodeNominatim(
        lat: Double,
        lon: Double,
    ): Pair<String, String>? = withContext(Dispatchers.IO) {
        var conn: HttpURLConnection? = null
        try {
            val url = String.format(
                Locale.US,
                "https://nominatim.openstreetmap.org/reverse?lat=%.6f&lon=%.6f&format=jsonv2&accept-language=en",
                lat,
                lon,
            )
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 5000
                readTimeout = 5000
                setRequestProperty("User-Agent", "Mihrab/1.0 (Android)")
            }
            if (conn.responseCode !in 200..299) return@withContext null
            val raw = conn.inputStream.bufferedReader(StandardCharsets.UTF_8).use { it.readText() }
            val obj = JSONObject(raw)
            val addr = obj.optJSONObject("address") ?: return@withContext null
            val city = addr.optString("city")
                .ifBlank { addr.optString("town") }
                .ifBlank { addr.optString("village") }
                .ifBlank { addr.optString("municipality") }
                .ifBlank { addr.optString("state") }
            val country = addr.optString("country")
            if (city.isNotBlank() || country.isNotBlank()) city to country else null
        } catch (_: Exception) {
            null
        } finally {
            conn?.disconnect()
        }
    }
}
