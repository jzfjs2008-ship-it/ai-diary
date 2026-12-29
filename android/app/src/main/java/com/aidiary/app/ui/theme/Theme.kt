package com.aidiary.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val LightColors = lightColorScheme(
    primary = Color(0xFF1F6FB2),
    secondary = Color(0xFF2E9E5B),
    tertiary = Color(0xFF667085),
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF4DA3FF),
    secondary = Color(0xFF4ADE80),
    tertiary = Color(0xFF98A2B3),
)

@Composable
fun VoiceNotepadTheme(dark: Boolean = false, content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (dark) DarkColors else LightColors,
        content = content
    )
}
