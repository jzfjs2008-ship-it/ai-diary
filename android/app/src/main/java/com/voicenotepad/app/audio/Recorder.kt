package com.voicenotepad.app.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import com.voicenotepad.app.util.WavWriter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.File
import kotlin.math.sqrt

/** 录音器：AudioRecord 采集 16kHz 单声道 PCM，写 WAV，含静音自动停止。 */
class Recorder(
    private val context: Context,
    private val scope: CoroutineScope,
    private val onSilence: () -> Unit,
    private val silenceMs: Int = 2000,
) {
    private val sampleRate = 16000
    private var record: AudioRecord? = null
    private var job: Job? = null
    private var wav: WavWriter? = null
    private var outFile: File? = null
    @Volatile private var lastSoundMs = 0L
    @Volatile private var startedAt = 0L

    @SuppressLint("MissingPermission")
    fun start() {
        stop()
        val dir = File(context.filesDir, "recordings").apply { mkdirs() }
        val file = File(dir, "rec_${System.currentTimeMillis()}.wav")
        val minBuf = AudioRecord.getMinBufferSize(
            sampleRate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
        )
        if (minBuf <= 0) return
        val rec = AudioRecord(
            MediaRecorder.AudioSource.MIC, sampleRate,
            AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, minBuf * 2
        )
        if (rec.state != AudioRecord.STATE_INITIALIZED) {
            rec.release(); return
        }
        record = rec
        outFile = file
        wav = WavWriter(file, sampleRate)
        startedAt = System.currentTimeMillis()
        lastSoundMs = startedAt
        rec.startRecording()
        job = scope.launch(Dispatchers.IO) {
            val buf = ShortArray(minBuf)
            while (isActive && rec.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
                val n = rec.read(buf, 0, buf.size)
                if (n > 0) {
                    wav?.write(buf, 0, n)
                    if (hasSound(buf, n)) lastSoundMs = System.currentTimeMillis()
                    if (System.currentTimeMillis() - lastSoundMs >= silenceMs) {
                        onSilence()
                        break
                    }
                }
            }
        }
    }

    private fun hasSound(buf: ShortArray, n: Int): Boolean {
        var sum = 0L
        for (i in 0 until n) {
            val v = buf[i].toInt()
            sum += v.toLong() * v
        }
        val rms = sqrt(sum.toDouble() / n)
        return rms > 800
    }

    /** 停止录音并返回 WAV 文件；过短/无效返回 null。 */
    fun stop(): File? {
        val rec = record ?: return null
        record = null
        job?.cancel(); job = null
        try { rec.stop() } catch (_: Exception) {}
        rec.release()
        val f = outFile
        try { wav?.finish() } catch (_: Exception) {}
        wav = null
        outFile = null
        // 过短录音（<300ms）视为无效
        if (f != null && f.length() < 44 + 300 * 2) { f.delete(); return null }
        return f
    }

    fun isRecording(): Boolean = record != null

    fun elapsedMs(): Long = if (record != null) System.currentTimeMillis() - startedAt else 0
}
