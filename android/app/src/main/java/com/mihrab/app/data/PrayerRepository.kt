package com.mihrab.app.data

import android.content.Context
import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.GeoLocationResult
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.findMethodSpec
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

class PrayerRepository(private val store: KeyValueStore) {
    constructor(context: Context) : this(SharedPrefsKeyValueStore(context, "mihrab_cache"))

    private val cacheKey = "schedule_cache_v1"

    private fun loadCache(): JSONObject {
        val raw = store.getString(cacheKey) ?: return JSONObject()
        return try {
            JSONObject(raw)
        } catch (_: Exception) {
            JSONObject()
        }
    }

    private fun saveCache(cache: JSONObject) {
        while (cache.length() > 14) {
            val firstKey = cache.keys().next()
            cache.remove(firstKey)
        }
        store.putString(cacheKey, cache.toString())
    }

    fun clearCache() {
        store.putString(cacheKey, "{}")
    }

    suspend fun getSchedule(
        date: LocalDate,
        config: MihrabConfig,
        zone: ZoneId = ZoneId.systemDefault(),
        forceRefresh: Boolean = false,
    ): DayPrayerSchedule = withContext(Dispatchers.IO) {
        val tzOffsetHours = ZonedDateTime.now(zone).offset.totalSeconds / 3600.0
        val key = String.format(
            Locale.US,
            "%s|%.4f|%.4f|%s|%s",
            date.toString(),
            config.lat,
            config.lon,
            config.method,
            config.madhhab,
        )

        var baseTimes: Map<String, ZonedDateTime>? = null
        var hijriStr = ""
        var source = "Astronomical"

        val cache = loadCache()
        if (config.useAladhanApi && !forceRefresh && cache.has(key)) {
            val entry = cache.optJSONObject(key)
            val timesObj = entry?.optJSONObject("times")
            if (entry != null && timesObj != null) {
                try {
                    val parsed = LinkedHashMap<String, ZonedDateTime>()
                    for (name in DISPLAY_NAMES) {
                        parsed[name] = ZonedDateTime.parse(timesObj.getString(name))
                    }
                    baseTimes = parsed
                    hijriStr = entry.optString("hijri", "")
                    source = entry.optString("source", "Aladhan API (Cached)")
                } catch (_: Exception) {
                    baseTimes = null
                }
            }
        }

        if (baseTimes == null && config.useAladhanApi) {
            val fetched = fetchAladhanTimes(date, config.lat, config.lon, config.method, config.madhhab, zone)
            if (fetched != null) {
                baseTimes = fetched.first
                hijriStr = fetched.second
                source = "Aladhan API"

                val timesJson = JSONObject()
                for ((k, v) in baseTimes) {
                    timesJson.put(k, v.toString())
                }
                val entryJson = JSONObject()
                    .put("times", timesJson)
                    .put("hijri", hijriStr)
                    .put("source", "Aladhan API (Cached)")
                cache.put(key, entryJson)
                saveCache(cache)
            }
        }

        if (baseTimes == null) {
            baseTimes = PrayerCalculator.calculateAstronomicalTimes(
                date = date,
                lat = config.lat,
                lon = config.lon,
                tzOffsetHours = tzOffsetHours,
                methodKey = config.method,
                asrMadhhab = config.madhhab,
                zone = zone,
            )
            source = "Astronomical (Offline)"
        }

        PrayerCalculator.buildScheduleFromBaseTimes(
            date = date,
            baseTimes = baseTimes,
            config = config,
            hijriDate = hijriStr,
            source = source,
        )
    }

    private fun httpGetString(urlString: String, timeoutMs: Int = 5000): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlString).openConnection() as HttpURLConnection).apply {
                connectTimeout = timeoutMs
                readTimeout = timeoutMs
                setRequestProperty("User-Agent", "Mihrab/1.0 (Android)")
            }
            if (conn.responseCode !in 200..299) return null
            conn.inputStream.bufferedReader(StandardCharsets.UTF_8).use { it.readText() }
        } catch (_: Exception) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    fun fetchAladhanTimes(
        date: LocalDate,
        lat: Double,
        lon: Double,
        methodKey: String,
        asrMadhhab: String,
        zone: ZoneId,
    ): Pair<Map<String, ZonedDateTime>, String>? {
        val method = findMethodSpec(methodKey)
        val school = if (asrMadhhab.equals("hanafi", ignoreCase = true)) 1 else 0
        val dateStr = date.format(DateTimeFormatter.ofPattern("dd-MM-yyyy", Locale.US))
        val url = String.format(
            Locale.US,
            "https://api.aladhan.com/v1/timings/%s?latitude=%.6f&longitude=%.6f&method=%d&school=%d",
            dateStr,
            lat,
            lon,
            method.aladhanId,
            school,
        )
        val raw = httpGetString(url, 5500) ?: return null
        return try {
            val payload = JSONObject(raw)
            if (payload.optInt("code") != 200) return null
            val data = payload.getJSONObject("data")
            val timings = data.getJSONObject("timings")
            val parsed = LinkedHashMap<String, ZonedDateTime>()
            for (name in DISPLAY_NAMES) {
                val rawVal = timings.optString(name, "")
                val hhmm = rawVal.split(" ").firstOrNull()?.trim().orEmpty()
                val parts = hhmm.split(":")
                if (parts.size != 2) return null
                parsed[name] = date.atTime(parts[0].toInt(), parts[1].toInt()).atZone(zone)
            }
            val hijri = data.optJSONObject("date")?.optJSONObject("hijri")
            var hijriStr = ""
            if (hijri != null) {
                val day = hijri.optString("day", "")
                val month = hijri.optJSONObject("month")?.optString("en", "").orEmpty()
                val year = hijri.optString("year", "")
                if (day.isNotBlank() && month.isNotBlank() && year.isNotBlank()) {
                    hijriStr = "$day $month $year AH"
                }
            }
            parsed to hijriStr
        } catch (_: Exception) {
            null
        }
    }

    suspend fun geocodeCity(city: String, country: String): GeoLocationResult? = withContext(Dispatchers.IO) {
        val q = listOf(city.trim(), country.trim()).filter { it.isNotEmpty() }.joinToString(", ")
        if (q.isEmpty()) return@withContext null
        val encoded = URLEncoder.encode(q, "UTF-8")
        val raw = httpGetString("https://nominatim.openstreetmap.org/search?q=$encoded&format=json&limit=1", 6000)
            ?: return@withContext null
        try {
            val arr = JSONArray(raw)
            if (arr.length() == 0) return@withContext null
            val item = arr.getJSONObject(0)
            GeoLocationResult(
                city = city.trim(),
                country = country.trim(),
                lat = item.getString("lat").toDouble(),
                lon = item.getString("lon").toDouble(),
                displayName = item.optString("display_name", q),
            )
        } catch (_: Exception) {
            null
        }
    }

    suspend fun autodetectLocation(): GeoLocationResult? = withContext(Dispatchers.IO) {
        val rawWho = httpGetString("https://ipwho.is/", 4500)
        if (rawWho != null) {
            try {
                val obj = JSONObject(rawWho)
                if (obj.optBoolean("success", false)) {
                    return@withContext GeoLocationResult(
                        city = obj.optString("city", ""),
                        country = obj.optString("country", ""),
                        lat = obj.getDouble("latitude"),
                        lon = obj.getDouble("longitude"),
                    )
                }
            } catch (_: Exception) {
            }
        }
        val rawIpApi = httpGetString("https://ipapi.co/json/", 4500)
        if (rawIpApi != null) {
            try {
                val obj = JSONObject(rawIpApi)
                if (obj.has("latitude") && obj.has("longitude")) {
                    return@withContext GeoLocationResult(
                        city = obj.optString("city", ""),
                        country = obj.optString("country_name", ""),
                        lat = obj.getDouble("latitude"),
                        lon = obj.getDouble("longitude"),
                    )
                }
            } catch (_: Exception) {
            }
        }
        null
    }
}
