package com.calendaralarm.app.data

import android.content.Context
import android.content.SharedPreferences
import com.calendaralarm.app.ai.GeminiModelFetcher
import com.calendaralarm.app.ai.GeminiModelInfo

class SettingsStore(context: Context) {
    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences("calendar_alarm_settings", Context.MODE_PRIVATE)

    var geminiApiKey: String
        get() = prefs.getString(KEY_GEMINI_API_KEY, "") ?: ""
        set(value) = prefs.edit().putString(KEY_GEMINI_API_KEY, value.trim()).apply()

    var geminiModel: String
        get() = prefs.getString(KEY_GEMINI_MODEL, DEFAULT_MODEL) ?: DEFAULT_MODEL
        set(value) = prefs.edit().putString(KEY_GEMINI_MODEL, value.trim().ifEmpty { DEFAULT_MODEL }).apply()

    var autoUpgradeModel: Boolean
        get() = prefs.getBoolean(KEY_AUTO_UPGRADE_MODEL, true)
        set(value) = prefs.edit().putBoolean(KEY_AUTO_UPGRADE_MODEL, value).apply()

    var cachedModels: List<GeminiModelInfo>
        get() = GeminiModelFetcher.fromJson(prefs.getString(KEY_CACHED_MODELS, null))
        set(value) = prefs.edit().putString(KEY_CACHED_MODELS, GeminiModelFetcher.toJson(value)).apply()

    var lastModelCheckMillis: Long
        get() = prefs.getLong(KEY_LAST_MODEL_CHECK, 0L)
        set(value) = prefs.edit().putLong(KEY_LAST_MODEL_CHECK, value).apply()

    var defaultSnoozeMinutes: Int
        get() = prefs.getInt(KEY_DEFAULT_SNOOZE, 10)
        set(value) = prefs.edit().putInt(KEY_DEFAULT_SNOOZE, value.coerceIn(1, 60)).apply()

    var defaultVibrate: Boolean
        get() = prefs.getBoolean(KEY_DEFAULT_VIBRATE, true)
        set(value) = prefs.edit().putBoolean(KEY_DEFAULT_VIBRATE, value).apply()

    companion object {
        private const val KEY_GEMINI_API_KEY = "gemini_api_key"
        private const val KEY_GEMINI_MODEL = "gemini_model"
        private const val KEY_AUTO_UPGRADE_MODEL = "auto_upgrade_model"
        private const val KEY_CACHED_MODELS = "cached_models"
        private const val KEY_LAST_MODEL_CHECK = "last_model_check"
        private const val KEY_DEFAULT_SNOOZE = "default_snooze"
        private const val KEY_DEFAULT_VIBRATE = "default_vibrate"
        const val DEFAULT_MODEL = "gemini-flash-latest"
    }
}
