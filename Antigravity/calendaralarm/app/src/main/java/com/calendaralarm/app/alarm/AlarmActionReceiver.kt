package com.calendaralarm.app.alarm

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class AlarmActionReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        val alarmId = intent.getLongExtra(AlarmScheduler.EXTRA_ALARM_ID, -1L)
        val title = intent.getStringExtra(AlarmScheduler.EXTRA_TITLE) ?: "日曆鬧鐘"
        val notes = intent.getStringExtra(AlarmScheduler.EXTRA_NOTES) ?: ""
        val vibrate = intent.getBooleanExtra(AlarmScheduler.EXTRA_VIBRATE, true)
        val ringtoneUri = intent.getStringExtra(AlarmScheduler.EXTRA_RINGTONE_URI)
        val snoozeMinutes = intent.getIntExtra(AlarmScheduler.EXTRA_SNOOZE_MINUTES, 10)

        when (action) {
            ACTION_SNOOZE -> {
                AlarmScheduler(context).scheduleSnooze(
                    alarmId = alarmId,
                    title = title,
                    notes = notes,
                    vibrate = vibrate,
                    ringtoneUri = ringtoneUri,
                    snoozeMinutes = snoozeMinutes
                )
                context.stopService(Intent(context, AlarmRingingService::class.java))
            }
            ACTION_DISMISS -> {
                context.stopService(Intent(context, AlarmRingingService::class.java))
            }
        }
    }

    companion object {
        const val ACTION_DISMISS = "com.calendaralarm.app.ACTION_DISMISS"
        const val ACTION_SNOOZE = "com.calendaralarm.app.ACTION_SNOOZE"
    }
}
