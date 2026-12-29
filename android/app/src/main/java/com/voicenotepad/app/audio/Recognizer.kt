package com.voicenotepad.app.audio

import android.content.Context
import com.k2fsa.sherpa.onnx.OfflineModelConfig
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File

/**
 * 本地离线中文语音识别（sherpa-onnx + sense-voice 模型）。
 * 模型需放到 filesDir/models/sense-voice/（model.onnx + tokens.txt），
 * 缺失时不抛错，isReady() 返回 false，UI 提示安装。
 */
class Recognizer(context: Context) {
    private val modelDir = File(context.filesDir, "models/sense-voice")
    private val context = context.applicationContext
    private var recognizer: OfflineRecognizer? = null
    private var error: String? = null

    fun isReady(): Boolean = recognizer != null

    fun errorMessage(): String? = error

    fun modelDirPath(): String = modelDir.absolutePath

    /** 加载模型（在 IO 线程调用）。可重复调用，幂等。 */
    fun load() {
        if (recognizer != null) return
        val model = File(modelDir, "model.onnx")
        val tokens = File(modelDir, "tokens.txt")
        if (!model.exists() || !tokens.exists()) {
            error = "中文识别模型未安装，请将 sense-voice 模型放到：${modelDir.absolutePath}"
            return
        }
        try {
            val senseVoice = OfflineSenseVoiceModelConfig(
                model = model.absolutePath,
                language = "zh",
                useInverseTextNormalization = true
            )
            val modelConfig = OfflineModelConfig(senseVoice = senseVoice)
            val config = OfflineRecognizerConfig(modelConfig = modelConfig)
            recognizer = OfflineRecognizer(context.assets, config)
        } catch (e: Exception) {
            error = "模型加载失败：${e.message}"
        }
    }

    /** 识别 WAV 文件，返回文字（IO 线程调用）。 */
    suspend fun recognize(wavPath: String): String = withContext(Dispatchers.IO) {
        if (recognizer == null) load()
        val rec = recognizer ?: return@withContext ""
        val (samples, sampleRate) = readWav(wavPath)
        if (samples.isEmpty()) return@withContext ""
        val stream = rec.createStream()
        try {
            stream.acceptWaveform(samples, sampleRate)
            rec.decode(stream)
            rec.getResult(stream).text.trim()
        } catch (e: Exception) {
            error = "识别失败：${e.message}"
            ""
        } finally {
            stream.release()
        }
    }

    /** 解析 16-bit 单声道 WAV，返回（采样, 采样率）。 */
    private fun readWav(path: String): Pair<FloatArray, Int> {
        val data = File(path).readBytes()
        var i = 12
        var sampleRate = 16000
        val pcm = ByteArrayOutputStream()
        while (i < data.size - 8) {
            val id = String(data, i, 4)
            val size = leInt(data, i + 4)
            if (id == "fmt ") {
                sampleRate = leInt(data, i + 12)
            } else if (id == "data") {
                pcm.write(data, i + 8, size)
                break
            }
            i += 8 + size + (size and 1)
        }
        val bytes = pcm.toByteArray()
        val samples = FloatArray(bytes.size / 2)
        for (j in samples.indices) {
            val v = (bytes[2 * j].toInt() and 0xff) or ((bytes[2 * j + 1].toInt() and 0xff) shl 8)
            samples[j] = v.toShort() / 32768f
        }
        return Pair(samples, sampleRate)
    }

    private fun leInt(b: ByteArray, off: Int): Int =
        (b[off].toInt() and 0xff) or ((b[off + 1].toInt() and 0xff) shl 8) or
        ((b[off + 2].toInt() and 0xff) shl 16) or ((b[off + 3].toInt() and 0xff) shl 24)
}
