package com.calendaralarm.app.data

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface AlarmDao {
    @Query("SELECT * FROM calendar_alarms ORDER BY year ASC, month ASC, dayOfMonth ASC, hour ASC, minute ASC")
    fun observeAllAlarms(): Flow<List<CalendarAlarmEntity>>

    @Query("SELECT * FROM calendar_alarms ORDER BY year ASC, month ASC, dayOfMonth ASC, hour ASC, minute ASC")
    suspend fun getAllAlarms(): List<CalendarAlarmEntity>

    @Query("SELECT * FROM calendar_alarms WHERE isEnabled = 1")
    suspend fun getEnabledAlarms(): List<CalendarAlarmEntity>

    @Query("SELECT * FROM calendar_alarms WHERE id = :id LIMIT 1")
    suspend fun getAlarmById(id: Long): CalendarAlarmEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(alarm: CalendarAlarmEntity): Long

    @Update
    suspend fun update(alarm: CalendarAlarmEntity)

    @Delete
    suspend fun delete(alarm: CalendarAlarmEntity)

    @Query("DELETE FROM calendar_alarms WHERE id = :id")
    suspend fun deleteById(id: Long)
}
