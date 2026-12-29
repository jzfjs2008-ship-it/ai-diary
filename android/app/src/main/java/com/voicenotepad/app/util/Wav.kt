package com.voicenotepad.app.util

import java.io.File
import java.io.RandomAccessFile

/** 简易 16-bit 单声道 PCM WAV 写入器。 */
class WavWriter(private val file: File, private val sampleRate: Int) {
    private val raf = RandomAccessFile(file, "rw")
    private var dataBytes = 0L

    init {
        raf.setLength(0)
        writeHeader(0)
    }

    fun write(samples: ShortArray, offset: Int, count: Int) {
        val bytes = ByteArray(count * 2)
        for (i in 0 until count) {
            val v = samples[offset + i].toInt()
            bytes[i * 2] = (v and 0xff).toByte()
            bytes[i * 2 + 1] = ((v shr 8) and 0xff).toByte()
        }
        raf.write(bytes)
        dataBytes += count * 2
    }

    fun finish() {
        writeHeader(dataBytes)
        raf.close()
    }

    private fun writeHeader(dataLen: Long) {
        raf.seek(0)
        raf.writeBytes("RIFF")
        writeInt((36 + dataLen).toInt())
        raf.writeBytes("WAVE")
        raf.writeBytes("fmt ")
        writeInt(16)
        writeShort(1)          // PCM
        writeShort(1)          // mono
        writeInt(sampleRate)
        writeInt(sampleRate * 2) // byte rate
        writeShort(2)          // block align
        writeShort(16)         // bits
        raf.writeBytes("data")
        writeInt(dataLen.toInt())
    }

    private fun writeInt(v: Int) {
        raf.write(v and 0xff); raf.write((v shr 8) and 0xff)
        raf.write((v shr 16) and 0xff); raf.write((v shr 24) and 0xff)
    }

    private fun writeShort(v: Int) {
        raf.write(v and 0xff); raf.write((v shr 8) and 0xff)
    }
}
