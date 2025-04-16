package com.calendaralarm.app

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.media.AudioAttributes
import android.os.Build
import com.calendaralarm.app.alarm.AlarmScheduler
import com.calendaralarm.app.data.AppDatabase
import com.calendaralarm.app.data.SettingsStore

class CalendarAlarmApplication : Application() {

    lateinit var database: AppDatabase
        private set

    lateinit var alarmScheduler: AlarmScheduler
        private set

    lateinit var settingsStore: SettingsStore
        private set

    override fun onCreate() {
        super.onCreate()
        database = AppDatabase.getInstance(this)
        alarmScheduler = AlarmScheduler(this)
        settingsStore = SettingsStore(this)
        createNotificationChannels()
    }

    private fun createNotificationChannels() {
        val manager = getSystemService(NotificationManager::class.java) ?: return
        val alarmChannel = NotificationChannel(
            ALARM_CHANNEL_ID,
            "日曆鬧鐘響鈴",
            NotificationManager.IMPORTANCE_HIGH
        ).apply {
            description = "指定日期時間到達時的高優先鬧鐘響鈴與全螢幕通知"
            enableVibration(false) // Handled explicitly by AlarmRingingService
            setSound(null, AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
            lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
            setBypassDnd(true)
        }
        manager.createNotificationChannel(alarmChannel)
    }

    companion object {
        const val ALARM_CHANNEL_ID = "calendar_alarm_ringing_v1"
    }
}
