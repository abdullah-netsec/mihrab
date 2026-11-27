package com.mihrab.app.data

import android.content.Context
import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.PRAYER_NAMES
import com.mihrab.app.model.defaultAdjustments
import com.mihrab.app.model.defaultIqamaMinutes
import org.json.JSONObject

class ConfigStore(private val store: KeyValueStore) {
    constructor(context: Context) : this(SharedPrefsKeyValueStore(context, "mihrab_config"))

    private val configKey = "config_v1"

    fun hasSavedConfig(): Boolean = store.getString(configKey) != null

    fun load(): MihrabConfig {
        val raw = store.getString(configKey) ?: return MihrabConfig()
        return try {
            val obj = JSONObject(raw)
            val iqamaObj = obj.optJSONObject("iqama_minutes")
            val iqama = defaultIqamaMinutes().toMutableMap()
            if (iqamaObj != null) {
                for (name in PRAYER_NAMES) {
                    if (iqamaObj.has(name)) {
                        iqama[name] = iqamaObj.optInt(name, iqama.getValue(name)).coerceAtLeast(0)
                    }
                }
            }

            val adjObj = obj.optJSONObject("adjustments")
            val adj = defaultAdjustments().toMutableMap()
            if (adjObj != null) {
                for (name in DISPLAY_NAMES) {
                    if (adjObj.has(name)) {
                        adj[name] = adjObj.optInt(name, 0)
                    }
                }
            }

            MihrabConfig(
                city = obj.optString("city", "Riyadh"),
                country = obj.optString("country", "Saudi Arabia"),
                lat = obj.optDouble("lat", 24.7136),
                lon = obj.optDouble("lon", 46.6753),
                method = obj.optString("method", "umm_al_qura"),
                madhhab = obj.optString("madhhab", "standard"),
                useAladhanApi = obj.optBoolean("use_aladhan_api", true),
                iqamaMinutes = iqama,
                adjustments = adj,
                beepIntervalSec = obj.optDouble("beep_interval_sec", 3.0).coerceAtLeast(1.0),
                missedIqamaGraceMinutes = obj.optInt("missed_iqama_grace_minutes", 5).coerceAtLeast(1),
                autoLocation = obj.optBoolean("auto_location", true),
                theme = obj.optString("theme", "misty_sage"),
                radioVolume = obj.optInt("radio_volume", 75).coerceIn(0, 100),
                radioMuted = obj.optBoolean("radio_muted", false),
            )
        } catch (_: Exception) {
            MihrabConfig()
        }
    }

    fun save(config: MihrabConfig) {
        val iqamaObj = JSONObject()
        config.iqamaMinutes.forEach { (k, v) -> iqamaObj.put(k, v) }
        val adjObj = JSONObject()
        config.adjustments.forEach { (k, v) -> adjObj.put(k, v) }

        val root = JSONObject()
            .put("city", config.city)
            .put("country", config.country)
            .put("lat", config.lat)
            .put("lon", config.lon)
            .put("method", config.method)
            .put("madhhab", config.madhhab)
            .put("use_aladhan_api", config.useAladhanApi)
            .put("iqama_minutes", iqamaObj)
            .put("adjustments", adjObj)
            .put("beep_interval_sec", config.beepIntervalSec)
            .put("missed_iqama_grace_minutes", config.missedIqamaGraceMinutes)
            .put("auto_location", config.autoLocation)
            .put("theme", config.theme)
            .put("radio_volume", config.radioVolume)
            .put("radio_muted", config.radioMuted)

        store.putString(configKey, root.toString())
    }
}
