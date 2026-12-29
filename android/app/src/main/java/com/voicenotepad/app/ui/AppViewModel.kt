package com.voicenotepad.app.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.voicenotepad.app.audio.Recognizer
import com.voicenotepad.app.audio.Recorder
import com.voicenotepad.app.data.AppDatabase
import com.voicenotepad.app.data.Entry
import com.voicenotepad.app.data.EntryRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.YearMonth

/** 应用状态门面：月份/选中日期、录音与转写、增删查改、搜索。 */
class AppViewModel(app: Application) : AndroidViewModel(app) {

    private val repo = EntryRepository(AppDatabase.get(app).entryDao())
    private val recognizer = Recognizer(app)

    val month = MutableStateFlow(YearMonth.now())
    val selectedDate = MutableStateFlow(LocalDate.now().toString())
    val recordedDays = MutableStateFlow<Set<String>>(emptySet())

    val entries = selectedDate.flatMapLatest { repo.observeByDate(it) }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val recording = MutableStateFlow(false)
    val recordingElapsed = MutableStateFlow(0L)
    val status = MutableStateFlow("")

    val searchQuery = MutableStateFlow("")
    val searchResults = MutableStateFlow<List<Entry>>(emptyList())

    private var recorder: Recorder? = null
    private var elapsedJob: Job? = null

    init {
        refreshMonth()
        viewModelScope.launch { recognizer.load() }
    }

    fun refreshMonth() {
        viewModelScope.launch {
            val m = month.value
            recordedDays.value = repo.datesInMonth(m.year, m.monthValue)
        }
    }

    fun selectDate(date: String) { selectedDate.value = date }

    fun prevMonth() { month.value = month.value.minusMonths(1); refreshMonth() }

    fun nextMonth() { month.value = month.value.plusMonths(1); refreshMonth() }

    fun toggleRecord() {
        if (recording.value) finishRecord() else startRecord()
    }

    private fun startRecord() {
        val r = Recorder(
            context = getApplication(),
            scope = viewModelScope,
            onSilence = { finishRecord() }
        )
        r.start()
        if (!r.isRecording()) {
            status.value = "无法开始录音，请检查麦克风权限"
            return
        }
        recorder = r
        recording.value = true
        status.value = "录音中…"
        elapsedJob = viewModelScope.launch {
            while (recording.value) {
                recordingElapsed.value = r.elapsedMs()
                delay(200)
            }
        }
    }

    fun finishRecord() {
        val r = recorder ?: return
        recorder = null
        recording.value = false
        elapsedJob?.cancel(); elapsedJob = null
        val durationMs = r.elapsedMs()
        val file = r.stop()
        val date = selectedDate.value
        if (file == null) {
            status.value = "录音太短，已取消"
            return
        }
        status.value = "转写中…"
        viewModelScope.launch {
            val text = recognizer.recognize(file.absolutePath)
            if (text.isBlank()) {
                status.value = "未识别到内容（模型是否已安装？）"
                return@launch
            }
            repo.insert(
                Entry(
                    entryDate = date,
                    createdAt = LocalDateTime.now().toString(),
                    entryType = "voice",
                    transcript = text,
                    audioPath = file.name,
                    durationS = (durationMs / 1000.0).takeIf { it > 0 }
                )
            )
            status.value = "已保存"
            refreshMonth()
        }
    }

    fun addText(text: String, tags: String) {
        if (text.isBlank()) return
        viewModelScope.launch {
            repo.insert(
                Entry(
                    entryDate = selectedDate.value,
                    createdAt = LocalDateTime.now().toString(),
                    entryType = "text",
                    transcript = text,
                    tags = tags.ifBlank { null }
                )
            )
            status.value = "已保存文字"
            refreshMonth()
        }
    }

    fun deleteEntry(entry: Entry) {
        viewModelScope.launch {
            repo.delete(entry)
            refreshMonth()
        }
    }

    fun setSearch(q: String) {
        searchQuery.value = q
        viewModelScope.launch {
            searchResults.value = if (q.isBlank()) emptyList() else repo.search(q)
        }
    }
}
