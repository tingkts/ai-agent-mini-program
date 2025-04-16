package com.calendaralarm.app.alarm

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import com.calendaralarm.app.MainActivity
import com.calendaralarm.app.data.CalendarAlarmEntity

class AlarmScheduler(private val context: Context) {

    private val alarmManager = context.getSystemService(AlarmManager::class.java)

    fun canScheduleExactAlarms(): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            alarmManager?.canScheduleExactAlarms() == true
        } else {
            true
        }
    }

    fun schedule(alarm: CalendarAlarmEntity): Boolean {
        if (!alarm.isEnabled) {
            cancel(alarm.id)
            return false
        }
        val triggerAtMillis = alarm.toTriggerMillis()
        if (triggerAtMillis <= System.currentTimeMillis()) {
            return false
        }

        val pendingIntent = buildAlarmPendingIntent(
            requestCode = alarm.id.toInt(),
            alarmId = alarm.id,
            title = alarm.title,
            notes = alarm.notes,
            vibrate = alarm.vibrate,
            ringtoneUri = alarm.ringtoneUri,
            snoozeMinutes = alarm.snoozeMinutes,
            isSnooze = false
        )

        scheduleExactAlarmClock(triggerAtMillis, pendingIntent)
        return true
    }

    fun scheduleSnooze(
        alarmId: Long,
        title: String,
        notes: String,
        vibrate: Boolean,
        ringtoneUri: String?,
        snoozeMinutes: Int
    ) {
        val triggerAtMillis = System.currentTimeMillis() + snoozeMinutes * 60_000L
        val snoozeRequestCode = (alarmId.toInt() xor 0x5A5A5A)
        val pendingIntent = buildAlarmPendingIntent(
            requestCode = snoozeRequestCode,
            alarmId = alarmId,
            title = "$title (貪睡)",
            notes = notes,
            vibrate = vibrate,
            ringtoneUri = ringtoneUri,
            snoozeMinutes = snoozeMinutes,
            isSnooze = true
        )
        scheduleExactAlarmClock(triggerAtMillis, pendingIntent)
    }

    fun cancel(alarmId: Long) {
        val intent = Intent(context, AlarmReceiver::class.java)
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            alarmId.toInt(),
            intent,
            PendingIntent.FLAG_NO_CREATE or PendingIntent.FLAG_IMMUTABLE
        )
        if (pendingIntent != null) {
            alarmManager?.cancel(pendingIntent)
            pendingIntent.cancel()
        }
    }

    fun rescheduleAll(alarms: List<CalendarAlarmEntity>) {
        val now = System.currentTimeMillis()
        alarms.filter { it.isEnabled && it.toTriggerMillis() > now }.forEach { schedule(it) }
    }

    private fun scheduleExactAlarmClock(triggerAtMillis: Long, pendingIntent: PendingIntent) {
        val showIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val showPendingIntent = PendingIntent.getActivity(
            context,
            0,
            showIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val info = AlarmManager.AlarmClockInfo(triggerAtMillis, showPendingIntent)
        try {
            alarmManager?.setAlarmClock(info, pendingIntent)
        } catch (_: SecurityException) {
            // Fallback when exact alarm permission is revoked by user
            alarmManager?.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMillis, pendingIntent)
        }
    }

    private fun buildAlarmPendingIntent(
        requestCode: Int,
        alarmId: Long,
        title: String,
        notes: String,
        vibrate: Boolean,
        ringtoneUri: String?,
        snoozeMinutes: Int,
        isSnooze: Boolean
    ): PendingIntent {
        val intent = Intent(context, AlarmReceiver::class.java).apply {
            putExtra(EXTRA_ALARM_ID, alarmId)
            putExtra(EXTRA_TITLE, title)
            putExtra(EXTRA_NOTES, notes)
            putExtra(EXTRA_VIBRATE, vibrate)
            putExtra(EXTRA_RINGTONE_URI, ringtoneUri)
            putExtra(EXTRA_SNOOZE_MINUTES, snoozeMinutes)
            putExtra(EXTRA_IS_SNOOZE, isSnooze)
        }
        return PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    companion object {
        const val EXTRA_ALARM_ID = "extra_alarm_id"
        const val EXTRA_TITLE = "extra_title"
        const val EXTRA_NOTES = "extra_notes"
        const val EXTRA_VIBRATE = "extra_vibrate"
        const val EXTRA_RINGTONE_URI = "extra_ringtone_uri"
        const val EXTRA_SNOOZE_MINUTES = "extra_snooze_minutes"
        const val EXTRA_IS_SNOOZE = "extra_is_snooze"
    }
}
