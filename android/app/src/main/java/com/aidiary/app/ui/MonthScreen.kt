package com.aidiary.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import java.time.YearMonth

/** 月历视图：有记录的日子高亮，无记录灰显；显示当月统计。 */
@Composable
fun MonthScreen(
    month: YearMonth,
    selectedDate: String,
    recordedDays: Set<String>,
    onSelectDate: (String) -> Unit,
    onPrevMonth: () -> Unit,
    onNextMonth: () -> Unit,
) {
    Column(Modifier.fillMaxSize().padding(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            FilledTonalButton(onClick = onPrevMonth) { Text("‹ 上月") }
            Spacer(Modifier.width(8.dp))
            Text(
                "${month.year} 年 ${month.monthValue} 月",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.weight(1f)
            )
            FilledTonalButton(onClick = onNextMonth) { Text("下月 ›") }
        }

        Spacer(Modifier.height(12.dp))

        val daysInMonth = month.lengthOfMonth()
        val startOffset = month.atDay(1).dayOfWeek.value % 7
        var dayNum = 0 - startOffset

        val cols = 7
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            while (dayNum <= daysInMonth) {
                val rowStart = dayNum - (dayNum % cols) + 1
                Row(Modifier.weight(1f).fillMaxWidth()) {
                    for (col in 0 until cols) {
                        val d = rowStart + col
                        val inMonth = d in 1..daysInMonth
                        if (inMonth) {
                            val dateStr = "${month.year.toString().padStart(4, '0')}-${month.monthValue.toString().padStart(2, '0')}-${d.toString().padStart(2, '0')}"
                            val hasRec = dateStr in recordedDays
                            val isSelected = dateStr == selectedDate
                            Box(
                                Modifier
                                    .weight(1f)
                                    .padding(2.dp)
                                    .let {
                                        if (isSelected) {
                                            androidx.compose.foundation.layout.padding(it, 0.dp)
                                        } else it
                                    }
                            ) {
                                Text(
                                    text = d.toString(),
                                    style = if (hasRec) MaterialTheme.typography.titleMedium else MaterialTheme.typography.bodyMedium,
                                    color = when {
                                        isSelected -> MaterialTheme.colorScheme.primary
                                        hasRec -> MaterialTheme.colorScheme.secondary
                                        else -> MaterialTheme.colorScheme.onSurface
                                    },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .let {
                                            androidx.compose.foundation.layout.padding(it, 0.dp)
                                        },
                                    maxLines = 1
                                )
                            }
                        } else {
                            Box(Modifier.weight(1f))
                        }
                    }
                }
                dayNum += cols
            }
        }

        Spacer(Modifier.height(8.dp))
        Text(
            "本月记录 ${recordedDays.filter { it.startsWith(month.toString() + "-") }.size} 天",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.tertiary
        )
    }
}
