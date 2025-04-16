package com.calendaralarm.app.data

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "chat_messages")
data class ChatMessageEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val isUser: Boolean,
    val text: String,
    val imagePath: String? = null,
    val createdAlarmId: Long? = null,
    val alarmSummary: String? = null,
    val timestamp: Long = System.currentTimeMillis()
)
