package com.aidiary.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.aidiary.app.ui.App
import com.aidiary.app.ui.AppViewModel
import com.aidiary.app.ui.theme.VoiceNotepadTheme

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
