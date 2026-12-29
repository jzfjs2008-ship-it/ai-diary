package com.voicenotepad.app.ui

import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.voicenotepad.app.data.Entry

/** 应用入口：顶栏（标题+搜索）、底部导航（月历/当日）、内容区。 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun App(vm: AppViewModel) {
    var tab by rememberSaveable { mutableStateOf(0) }
    val month by vm.month.collectAsState()
    val selected by vm.selectedDate.collectAsState()
    val recorded by vm.recordedDays.collectAsState()
    val entries by vm.entries.collectAsState()
    val recording by vm.recording.collectAsState()
    val elapsed by vm.recordingElapsed.collectAsState()
    val status by vm.status.collectAsState()
    val query by vm.searchQuery.collectAsState()
    val results by vm.searchResults.collectAsState()

    var hasMic by remember { mutableStateOf(false) }
    val micLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted -> hasMic = granted }

    fun record() {
        if (hasMic) vm.toggleRecord()
        else micLauncher.launch(Manifest.permission.RECORD_AUDIO)
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("语音记事本") },
                actions = {
                    OutlinedTextField(
                        value = query,
                        onValueChange = { vm.setSearch(it) },
                        placeholder = { Text("搜索…") },
                        singleLine = true,
                        modifier = Modifier.width(190.dp)
                    )
                }
            )
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == 0, onClick = { tab = 0 },
                    icon = { Text("📅") }, label = { Text("月历") }
                )
                NavigationBarItem(
                    selected = tab == 1, onClick = { tab = 1 },
                    icon = { Text("📝") }, label = { Text("当日") }
                )
            }
        }
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when {
                query.isNotBlank() -> SearchResults(results)
                tab == 0 -> MonthScreen(month, selected, recorded, vm::selectDate, vm::prevMonth, vm::nextMonth)
                else -> DayScreen(selected, entries, recording, elapsed, status, ::record, vm::addText, vm::deleteEntry)
            }
        }
    }
}

@Composable
private fun SearchResults(results: List<Entry>) {
    if (results.isEmpty()) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { Text("无匹配结果") }
        return
    }
    LazyColumn(
        Modifier.fillMaxSize().padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(results, key = { it.id }) { e ->
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(10.dp)) {
                    Text(e.entryDate, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                    Text(e.transcript ?: "", style = MaterialTheme.typography.bodyMedium)
                    if (!e.tags.isNullOrBlank()) {
                        Text(e.tags, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.secondary)
                    }
                }
            }
        }
    }
}
