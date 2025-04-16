package com.calendaralarm.app.data

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.temporal.ChronoUnit

@Entity(tableName = "calendar_alarms")
data class CalendarAlarmEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val notes: String = "",
    val year: Int,
    val month: Int, // 1..12
    val dayOfMonth: Int, // 1..31
    val hour: Int, // 0..23
    val minute: Int, // 0..59
    val isEnabled: Boolean = true,
    val repeatType: RepeatType = RepeatType.NONE,
    val vibrate: Boolean = true,
    val ringtoneUri: String? = null,
    val snoozeMinutes: Int = 10,
    val createdAt: Long = System.currentTimeMillis()
) {
    fun toLocalDate(): LocalDate = LocalDate.of(year, month, dayOfMonth)

    fun toLocalTime(): LocalTime = LocalTime.of(hour, minute)

    fun toLocalDateTime(): LocalDateTime = LocalDateTime.of(year, month, dayOfMonth, hour, minute)

    fun toTriggerMillis(zoneId: ZoneId = ZoneId.systemDefault()): Long {
        return toLocalDateTime().atZone(zoneId).toInstant().toEpochMilli()
    }

    fun dDayLabel(today: LocalDate = LocalDate.now()): String {
        val days = ChronoUnit.DAYS.between(today, toLocalDate())
        return when {
            days == 0L -> "今天"
            days == 1L -> "明天"
            days == 2L -> "後天"
            days > 2L -> "D-$days"
            else -> "已過 ${-days} 天"
        }
    }

    fun nextOccurrence(): CalendarAlarmEntity? {
        val current = toLocalDateTime()
        val next = when (repeatType) {
            RepeatType.NONE -> return null
            RepeatType.DAILY -> current.plusDays(1)
            RepeatType.WEEKLY -> current.plusWeeks(1)
            RepeatType.MONTHLY -> current.plusMonths(1)
            RepeatType.YEARLY -> current.plusYears(1)
        }
        return copy(
            year = next.year,
            month = next.monthValue,
            dayOfMonth = next.dayOfMonth,
            hour = next.hour,
            minute = next.minute,
            isEnabled = true
        )
    }
}
