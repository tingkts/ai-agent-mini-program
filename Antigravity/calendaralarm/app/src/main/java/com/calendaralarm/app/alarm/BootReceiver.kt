package com.calendaralarm.app.alarm

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.calendaralarm.app.data.AppDatabase
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class BootReceiver : BroadcastReceiver() {

    override fun onReceive(context: Context, intent: Intent) {
        val pendingResult = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val dao = AppDatabase.getInstance(context).alarmDao()
                val enabledAlarms = dao.getEnabledAlarms()
                AlarmScheduler(context).rescheduleAll(enabledAlarms)
            } finally {
                pendingResult.finish()
            }
        }
    }
}
