package com.mihrab.app.data

import com.mihrab.app.model.BroadcastStation
import com.mihrab.app.model.MAKKAH_QURAN_RADIO_URL
import com.mihrab.app.model.RIYADH_QURAN_RADIO_URL

object BroadcastDirectory {
    private data class StationRule(
        val key: String,
        val name: String,
        val url: String,
        val countries: Set<String>,
        val cityMatches: Set<String>,
        val liveAdhanCities: Set<String>,
    )

    private val rules = listOf(
        StationRule(
            key = "makkah",
            name = "Makkah \u00b7 Holy Quran Radio",
            url = MAKKAH_QURAN_RADIO_URL,
            countries = emptySet(),
            cityMatches = setOf("makkah", "mecca", "\u0645\u0643\u0629", "jeddah", "\u062c\u062f\u0629", "taif", "madinah", "medina", "\u0627\u0644\u0645\u062f\u064a\u0646\u0629"),
            liveAdhanCities = setOf("makkah", "mecca", "\u0645\u0643\u0629"),
        ),
        StationRule(
            key = "riyadh",
            name = "Riyadh \u00b7 Holy Quran Radio",
            url = RIYADH_QURAN_RADIO_URL,
            countries = setOf("saudi arabia", "sa", "ksa", "\u0627\u0644\u0633\u0639\u0648\u062f\u064a\u0629", "\u0627\u0644\u0645\u0645\u0644\u0643\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0627\u0644\u0633\u0639\u0648\u062f\u064a\u0629"),
            cityMatches = setOf("riyadh", "ar riyad", "\u0627\u0644\u0631\u064a\u0627\u0636", "diriyah", "al kharj"),
            liveAdhanCities = setOf("riyadh", "ar riyad", "\u0627\u0644\u0631\u064a\u0627\u0636", "diriyah", "al kharj"),
        ),
        StationRule(
            key = "cairo",
            name = "Cairo \u00b7 Holy Quran Radio",
            url = "https://stream.radiojar.com/8s5u5tpdtwzuv",
            countries = setOf("egypt", "eg", "\u0645\u0635\u0631"),
            cityMatches = setOf("cairo", "al qahirah", "giza", "\u0627\u0644\u0642\u0627\u0647\u0631\u0629", "\u0627\u0644\u062c\u064a\u0632\u0629", "helwan", "new cairo", "6th of october", "alexandria"),
            liveAdhanCities = setOf("cairo", "al qahirah", "giza", "\u0627\u0644\u0642\u0627\u0647\u0631\u0629", "\u0627\u0644\u062c\u064a\u0632\u0629", "helwan", "new cairo", "6th of october"),
        ),
        StationRule(
            key = "sharjah",
            name = "Sharjah \u00b7 Holy Quran Radio",
            url = "https://l3.itworkscdn.net/smcquranlive/quranradiolive/icecast.audio",
            countries = setOf("united arab emirates", "uae", "ae", "\u0627\u0644\u0625\u0645\u0627\u0631\u0627\u062a"),
            cityMatches = setOf("sharjah", "dubai", "abu dhabi", "ajman", "umm al quwain", "\u0627\u0644\u0634\u0627\u0631\u0642\u0629", "\u062f\u0628\u064a", "\u0639\u062c\u0645\u0627\u0646"),
            liveAdhanCities = setOf("sharjah", "dubai", "ajman", "umm al quwain", "\u0627\u0644\u0634\u0627\u0631\u0642\u0629", "\u062f\u0628\u064a", "\u0639\u062c\u0645\u0627\u0646"),
        ),
        StationRule(
            key = "algiers",
            name = "Algiers \u00b7 Holy Quran Radio",
            url = "https://webradio1.tda.dz:8001/Coran_64K.mp3",
            countries = setOf("algeria", "dz", "\u0627\u0644\u062c\u0632\u0627\u0626\u0631"),
            cityMatches = setOf("algiers", "alger", "\u0627\u0644\u062c\u0632\u0627\u0626\u0631"),
            liveAdhanCities = setOf("algiers", "alger", "\u0627\u0644\u062c\u0632\u0627\u0626\u0631"),
        ),
        StationRule(
            key = "islamabad",
            name = "Islamabad \u00b7 Soutul Quran Radio",
            url = "https://whmsonic.radio.gov.pk:7002/stream?type=http&nocache=12",
            countries = setOf("pakistan", "pk"),
            cityMatches = setOf("islamabad", "rawalpindi", "lahore", "karachi"),
            liveAdhanCities = setOf("islamabad", "rawalpindi"),
        ),
        StationRule(
            key = "turkey",
            name = "Turkey \u00b7 Radyo Kuran",
            url = "https://anadolu.liderhost.com.tr:8555/stream",
            countries = setOf("turkey", "t\u00fcrkiye", "turkiye", "tr"),
            cityMatches = setOf("istanbul", "ankara", "bursa", "izmir", "konya"),
            liveAdhanCities = setOf("istanbul", "ankara", "bursa", "izmir"),
        ),
    )

    fun resolveStation(city: String, country: String = ""): BroadcastStation {
        val cityL = city.trim().lowercase()
        val countryL = country.trim().lowercase()

        if (cityL.isNotEmpty()) {
            for (rule in rules) {
                if (cityL in rule.cityMatches || cityL in rule.liveAdhanCities) {
                    return BroadcastStation(
                        key = rule.key,
                        name = rule.name,
                        url = rule.url,
                        supportsLiveAdhan = cityL in rule.liveAdhanCities,
                    )
                }
            }
        }

        if (countryL.isNotEmpty()) {
            for (rule in rules) {
                if (countryL in rule.countries) {
                    return BroadcastStation(
                        key = rule.key,
                        name = rule.name,
                        url = rule.url,
                        supportsLiveAdhan = cityL.isNotEmpty() && cityL in rule.liveAdhanCities,
                    )
                }
            }
        }

        return BroadcastStation(
            key = "makkah",
            name = "Makkah \u00b7 Holy Quran Radio",
            url = MAKKAH_QURAN_RADIO_URL,
            supportsLiveAdhan = false,
        )
    }

    fun recommendedMethodForCountry(country: String): String {
        return when (country.trim().lowercase()) {
            "saudi arabia", "sa", "ksa", "\u0627\u0644\u0633\u0639\u0648\u062f\u064a\u0629", "\u0627\u0644\u0645\u0645\u0644\u0643\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629 \u0627\u0644\u0633\u0639\u0648\u062f\u064a\u0629" -> "umm_al_qura"
            "egypt", "eg", "\u0645\u0635\u0631" -> "egyptian"
            "united arab emirates", "uae", "ae", "\u0627\u0644\u0625\u0645\u0627\u0631\u0627\u062a" -> "dubai"
            "kuwait", "kw", "\u0627\u0644\u0643\u0648\u064a\u062a" -> "kuwait"
            "qatar", "qa", "\u0642\u0637\u0631" -> "qatar"
            "turkey", "t\u00fcrkiye", "turkiye", "tr" -> "turkey"
            "singapore", "sg" -> "singapore"
            "pakistan", "pk", "india", "in", "bangladesh", "bd", "afghanistan", "af" -> "karachi"
            "united states", "united states of america", "usa", "us", "canada", "ca" -> "isna"
            else -> "mwl"
        }
    }
}
