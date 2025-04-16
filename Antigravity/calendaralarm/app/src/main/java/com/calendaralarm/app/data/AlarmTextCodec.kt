package com.calendaralarm.app.data

import java.time.LocalDate
import java.time.LocalTime

data class ParsedAlarmLine(
    val lineNumber: Int,
    val rawLine: String,
    val alarm: CalendarAlarmEntity?,
    val error: String? = null
)

object AlarmTextCodec {

    const val GEMINI_PROMPT_TEMPLATE = """請幫我把以下行程或截圖轉換成「日曆鬧鐘」批次匯入格式：
每行一個鬧鐘，嚴格使用格式（24小時制）：
年-月-日-時-分 標題 | 備註 | 重複規則

範例：
2026-12-25-08-30 搭高鐵 | 台北車站南下
2027-01-05-09-00 繳房租 | 轉帳給房東 | 每月

規則：
1. 日期與時間務必用 YYYY-MM-DD-HH-mm（24小時制）
2. 重複規則選填：不重複 / 每天 / 每週 / 每月 / 每年（預設不重複可省略）
3. 只輸出上述格式的純文字行，不要加程式碼框或其他多餘說明。"""

    // Matches:
    //   2026-12-25-08-30 [rest...]
    //   2026-12-25 08:30 [rest...]
    //   2026/12/25-08-30 [rest...]
    //   2026/12/25 08:30 [rest...]
    // Also strips optional leading markdown bullets like "- ", "* ", "1. "
    private val LINE_REGEX = Regex(
        """^\s*(?:[-*•]\s+|\d+\.\s+)?(\d{4})[-/](\d{1,2})[-/](\d{1,2})[-T\s](\d{1,2})[-:](\d{1,2})(?:\s+(.*))?$"""
    )

    fun parseLines(
        text: String,
        defaultVibrate: Boolean,
        defaultSnooze: Int
    ): List<ParsedAlarmLine> {
        val results = mutableListOf<ParsedAlarmLine>()
        text.lines().forEachIndexed { idx, raw ->
            val trimmed = raw.trim()
            if (trimmed.isEmpty() || trimmed.startsWith("#") || trimmed.startsWith("```")) {
                return@forEachIndexed
            }
            val match = LINE_REGEX.matchEntire(trimmed)
            if (match == null) {
                results.add(
                    ParsedAlarmLine(
                        lineNumber = idx + 1,
                        rawLine = trimmed,
                        alarm = null,
                        error = "格式不符，請使用 年-月-日-時-分 標題（例如 2026-12-25-08-30 搭高鐵）"
                    )
                )
                return@forEachIndexed
            }

            try {
                val year = match.groupValues[1].toInt()
                val month = match.groupValues[2].toInt()
                val day = match.groupValues[3].toInt()
                val hour = match.groupValues[4].toInt()
                val minute = match.groupValues[5].toInt()
                val rest = match.groupValues[6].trim()

                // Validate real calendar date & 24h time
                val date = LocalDate.of(year, month, day)
                val time = LocalTime.of(hour, minute)

                val segments = if (rest.isBlank()) emptyList() else rest.split("|").map { it.trim() }
                val title = segments.getOrNull(0).orEmpty().ifBlank { "日曆鬧鐘" }
                var notes = ""
                var repeat = RepeatType.NONE

                when (segments.size) {
                    2 -> {
                        val maybeRepeat = parseRepeatKeyword(segments[1])
                        if (maybeRepeat != null) {
                            repeat = maybeRepeat
                        } else {
                            notes = segments[1]
                        }
                    }
                    in 3..Int.MAX_VALUE -> {
                        notes = segments[1]
                        repeat = parseRepeatKeyword(segments[2]) ?: RepeatType.NONE
                    }
                }

                results.add(
                    ParsedAlarmLine(
                        lineNumber = idx + 1,
                        rawLine = trimmed,
                        alarm = CalendarAlarmEntity(
                            title = title,
                            notes = notes,
                            year = date.year,
                            month = date.monthValue,
                            dayOfMonth = date.dayOfMonth,
                            hour = time.hour,
                            minute = time.minute,
                            isEnabled = true,
                            repeatType = repeat,
                            vibrate = defaultVibrate,
                            snoozeMinutes = defaultSnooze
                        )
                    )
                )
            } catch (e: Exception) {
                results.add(
                    ParsedAlarmLine(
                        lineNumber = idx + 1,
                        rawLine = trimmed,
                        alarm = null,
                        error = "無效的日期或時間（${e.message ?: "請檢查月/日/時/分範圍"}）"
                    )
                )
            }
        }
        return results
    }

    fun exportToText(alarms: List<CalendarAlarmEntity>): String {
        return alarms.joinToString("\n") { a ->
            val ts = "%04d-%02d-%02d-%02d-%02d".format(a.year, a.month, a.dayOfMonth, a.hour, a.minute)
            val sb = StringBuilder("$ts ${a.title}")
            if (a.notes.isNotBlank() || a.repeatType != RepeatType.NONE) {
                sb.append(" | ${a.notes}")
            }
            if (a.repeatType != RepeatType.NONE) {
                sb.append(" | ${a.repeatType.label}")
            }
            sb.toString()
        }
    }

    private fun parseRepeatKeyword(raw: String): RepeatType? {
        return when (raw.trim().lowercase()) {
            "不重複", "無", "none" -> RepeatType.NONE
            "每天", "每日", "daily" -> RepeatType.DAILY
            "每週", "每周", "weekly" -> RepeatType.WEEKLY
            "每月", "monthly" -> RepeatType.MONTHLY
            "每年", "yearly" -> RepeatType.YEARLY
            else -> null
        }
    }
}
