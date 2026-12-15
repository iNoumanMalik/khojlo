package com.khojlo.khojlo

import android.os.Build
import android.os.Bundle
import android.window.SplashScreenView
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var firstFrameShown = false
    private val waitingForFirstFrame = mutableListOf<MethodChannel.Result>()

    // Android 12+ draws its own launch screen (the ink shop tile) and fades it out as soon
    // as the activity draws, which is before Flutter's first frame is on screen: the tile
    // would blink out and back in. It is held here until Flutter is showing its own
    // identical tile (SplashOverlay), then dropped without the fade.
    private var launchScreen: SplashScreenView? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            splashScreen.setOnExitAnimationListener { view ->
                if (firstFrameShown) {
                    view.remove()
                } else {
                    launchScreen = view
                    // Never keep the app behind it if Flutter can't report its first frame.
                    view.postDelayed({ releaseLaunchScreen() }, 10_000)
                }
            }
        }
        super.onCreate(savedInstanceState)
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        // The launch animation starts once its first frame is on screen: the native
        // launch screen stays up until then, which can be well after Flutter built it.
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "khojlo/launch")
            .setMethodCallHandler { call, result ->
                when {
                    call.method != "firstFrameShown" -> result.notImplemented()
                    firstFrameShown -> result.success(null)
                    else -> waitingForFirstFrame.add(result)
                }
            }
    }

    override fun onFlutterUiDisplayed() {
        super.onFlutterUiDisplayed()
        firstFrameShown = true
        releaseLaunchScreen()
        waitingForFirstFrame.forEach { it.success(null) }
        waitingForFirstFrame.clear()
    }

    private fun releaseLaunchScreen() {
        launchScreen?.remove()
        launchScreen = null
    }
}
