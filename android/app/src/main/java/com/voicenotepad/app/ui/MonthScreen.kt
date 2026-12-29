package com.voicenotepad.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.YearMonth

/** 月历视图：有记录日期高亮，选中日期实心。 */
@Composable
fun MonthScreen(
    month: YearMonth,
    selectedDate: String,
    recordedDays: Set<String>,
    onSelectDate: (String) -> Unit,
    onPrev: () -> Unit,
    onNext: () -> Unit,
) {
    val days = daysGrid(month)
    Column(Modifier.fillMaxSize().padding(8.dp)) {
        Row(
            Modifier.fillMaxWidth().padding(4.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(onClick = onPrev) { Text("◀") }
            Text("${month.year} 年 ${month.monthValue} 月", style = MaterialTheme.typography.titleMedium)
            IconButton(onClick = onNext) { Text("▶") }
        }
        Row(Modifier.fillMaxWidth()) {
            listOf("日", "一", "二", "三", "四", "五", "六").forEach {
                Text(it, Modifier.weight(1f), textAlign = TextAlign.Center, style = MaterialTheme.typography.labelMedium)
            }
        }
        Spacer(Modifier.height(4.dp))
        Column(Modifier.fillMaxWidth()) {
            days.chunked(7).forEach { week ->
                Row(Modifier.fillMaxWidth()) {
                    week.forEach { day ->
                        Box(
                            Modifier.weight(1f).aspectRatio(1f).padding(2.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            if (day != null) {
                                val dateStr = day.toString()
                                val has = dateStr in recordedDays
                                val selected = dateStr == selectedDate
                                Box(
                                    Modifier.size(40.dp).clip(CircleShape)
                                        .background(
                                            when {
                                                selected -> MaterialTheme.colorScheme.primary
                                                has -> MaterialTheme.colorScheme.primary.copy(alpha = 0.25f)
                                                else -> Color.Transparent
                                            }
                                        )
                                        .clickable { onSelectDate(dateStr) },
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text(
                                        day.dayOfMonth.toString(),
                                        color = if (selected) MaterialTheme.colorScheme.onPrimary
                                        else MaterialTheme.colorScheme.onSurface
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun daysGrid(month: YearMonth): List<LocalDate?> {
    val first = month.atDay(1)
    val offset = first.dayOfWeek.value % 7 // 周日=0
    val list = MutableList<LocalDate?>(offset) { null }
    var d = first
    while (YearMonth.from(d) == month) {
        list.add(d)
        d = d.plusDays(1)
    }
    while (list.size % 7 != 0) list.add(null)
    return list
}
