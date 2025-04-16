package com.calendaralarm.app.data

enum class RepeatType(val label: String) {
    NONE("不重複"),
    DAILY("每天"),
    WEEKLY("每週"),
    MONTHLY("每月"),
    YEARLY("每年");

    companion object {
        fun fromString(value: String?): RepeatType {
            return entries.firstOrNull { it.name.equals(value?.trim(), ignoreCase = true) } ?: NONE
        }
    }
}
