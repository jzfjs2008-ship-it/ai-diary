#!/usr/bin/env bash
# 一键构建安卓 APK（Windows Git Bash）。
# 前置：Android Studio zip 已解压到 D:/work/android-studio-extracted，
#       cmdline-tools.zip 与 gradle.zip 已下载到 D:/work。
set -e

ROOT=/d/work
AS_DIR="$ROOT/android-studio-extracted/android-studio"
# 注意：Android Studio 自带的 jbr 是 JDK 25，Kotlin 2.1 无法解析，
# 改用独立下载的 Temurin JDK 21（AGP 8.9 / Kotlin 2.1 官方支持）。
JBR="$ROOT/jdk-21.0.13.1+2"
ANDROID_HOME="$ROOT/android-sdk"
GRADLE_DIR="$ROOT/gradle-8.11.1"
PROJ="$ROOT/voice-notepad/android"

if [ ! -d "$JBR" ]; then echo "错误：未找到 JDK $JBR，请先解压 Android Studio"; exit 1; fi
if [ ! -d "$GRADLE_DIR" ]; then echo "错误：未找到 Gradle $GRADLE_DIR，请先解压 gradle.zip"; exit 1; fi

export JAVA_HOME="$JBR"
export ANDROID_HOME="$ANDROID_HOME"
export PATH="$JAVA_HOME/bin:$PATH"

# 1) 准备 cmdline-tools（解压 zip 到 android-sdk/cmdline-tools/latest）
CT_ZIP="$ROOT/cmdline-tools.zip"
if [ ! -d "$ANDROID_HOME/cmdline-tools/latest" ]; then
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  unzip -q -o "$CT_ZIP" -d "$ANDROID_HOME/cmdline-tools/tmp"
  mv "$ANDROID_HOME/cmdline-tools/tmp/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
  rmdir "$ANDROID_HOME/cmdline-tools/tmp" 2>/dev/null || true
fi

SDKMGR="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager.bat"
echo "== 安装 SDK 组件 =="
yes | "$SDKMGR" --sdk_root="$ANDROID_HOME" \
  "platform-tools" "platforms;android-35" "build-tools;35.0.0"

# 2) 用 Gradle 构建 debug APK
echo "== Gradle assembleDebug =="
cd "$PROJ"
"$GRADLE_DIR/bin/gradle.bat" assembleDebug --no-daemon

echo "BUILD_DONE 产物见 app/build/outputs/apk/debug/"
