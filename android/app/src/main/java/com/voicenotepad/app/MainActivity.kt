package com.voicenotepad.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.voicenotepad.app.ui.App
import com.voicenotepad.app.ui.AppViewModel
import com.voicenotepad.app.ui.theme.VoiceNotepadTheme

class MainActivity : ComponentActivity() {

    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            VoiceNotepadTheme {
                App(vm)
            }
        }
    }
}
