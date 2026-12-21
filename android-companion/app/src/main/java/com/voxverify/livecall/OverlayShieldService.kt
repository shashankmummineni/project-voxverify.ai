package com.voxverify.livecall

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.graphics.PixelFormat
import android.os.Build
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.app.NotificationCompat

/**
 * Foreground overlay service hosting the draggable semi-transparent LiveCall Shield icon.
 * Strictly requires explicit SYSTEM_ALERT_WINDOW permission and displays a persistent notification.
 * Never bypasses Android privacy indicators or WhatsApp/FLAG_SECURE protections.
 */
class OverlayShieldService : Service() {

    private var windowManager: WindowManager? = null
    private var overlayView: View? = null
    private var panelContainer: LinearLayout? = null
    private var statusText: TextView? = null
    private var currentState: LiveRiskState = LiveRiskState.GREY
    private var isPaused: Boolean = false

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        startForeground(NOTIF_ID, buildNotification("Monitoring active (GREY — awaiting frames)"))
        attachOverlay()
    }

    private fun attachOverlay() {
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            else
                @Suppress("DEPRECATION") WindowManager.LayoutParams.TYPE_PHONE,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = 24
            y = 220
        }

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.END
        }

        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setBackgroundColor(0xE60E1117.toInt())
            setPadding(28, 24, 28, 24)
        }
        statusText = TextView(this).apply {
            setTextColor(0xFFFFFFFF.toInt())
            textSize = 12f
            text = "LiveCall Shield: ${currentState.name}\n${currentState.summary}"
        }
        panel.addView(statusText)
        panelContainer = panel

        val shieldBtn = ImageButton(this).apply {
            setImageResource(android.R.drawable.ic_lock_idle_lock)
            setBackgroundColor(0xCC111827.toInt())
            contentDescription = "Toggle LiveCall Shield security panel"
            alpha = 0.88f
            setOnClickListener {
                panel.visibility = if (panel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
            }
        }

        var initialX = 0
        var initialY = 0
        var initialTouchX = 0f
        var initialTouchY = 0f
        shieldBtn.setOnTouchListener { v, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    initialX = params.x
                    initialY = params.y
                    initialTouchX = event.rawX
                    initialTouchY = event.rawY
                    false
                }
                MotionEvent.ACTION_MOVE -> {
                    params.x = initialX + (initialTouchX - event.rawX).toInt()
                    params.y = initialY + (event.rawY - initialTouchY).toInt()
                    windowManager?.updateViewLayout(root, params)
                    true
                }
                else -> false
            }
        }

        root.addView(panel)
        root.addView(shieldBtn)
        overlayView = root
        windowManager?.addView(root, params)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_PAUSE -> {
                isPaused = true
                updateRiskState(LiveRiskState.GREY, "Paused by user")
            }
            ACTION_RESUME -> {
                isPaused = false
                updateRiskState(LiveRiskState.GREY, "Resumed — awaiting frames")
            }
            ACTION_STOP -> {
                stopSelf()
            }
            ACTION_UPDATE_RISK -> {
                val stateName = intent.getStringExtra(EXTRA_RISK_STATE) ?: "GREY"
                val detail = intent.getStringExtra(EXTRA_DETAIL) ?: ""
                val state = runCatching { LiveRiskState.valueOf(stateName) }.getOrDefault(LiveRiskState.GREY)
                if (!isPaused) updateRiskState(state, detail)
            }
        }
        return START_NOT_STICKY
    }

    private fun updateRiskState(state: LiveRiskState, detail: String) {
        currentState = state
        statusText?.text = "LiveCall Shield: ${state.name}\n${detail.ifBlank { state.summary }}"
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        nm.notify(NOTIF_ID, buildNotification("${state.name}: ${state.summary}"))
    }

    private fun buildNotification(text: String): Notification {
        val stopIntent = Intent(this, OverlayShieldService::class.java).apply { action = ACTION_STOP }
        val stopPending = PendingIntent.getService(
            this, 0, stopIntent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("VoxVerifyAI LiveCall Shield")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.ic_lock_idle_lock)
            .setOngoing(true)
            .addAction(0, "Stop", stopPending)
            .build()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID, "LiveCall Shield Monitoring", NotificationManager.IMPORTANCE_LOW
            )
            (getSystemService(NOTIFICATION_SERVICE) as NotificationManager).createNotificationChannel(channel)
        }
    }

    override fun onDestroy() {
        overlayView?.let { windowManager?.removeView(it) }
        overlayView = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        const val CHANNEL_ID = "voxverify_livecall_channel"
        const val NOTIF_ID = 3001
        const val ACTION_PAUSE = "com.voxverify.livecall.PAUSE"
        const val ACTION_RESUME = "com.voxverify.livecall.RESUME"
        const val ACTION_STOP = "com.voxverify.livecall.STOP"
        const val ACTION_UPDATE_RISK = "com.voxverify.livecall.UPDATE_RISK"
        const val EXTRA_RISK_STATE = "risk_state"
        const val EXTRA_DETAIL = "detail"
    }
}

enum class LiveRiskState(val summary: String) {
    GREEN("No significant manipulation indicators detected."),
    YELLOW("Suspicious or inconclusive signals — verify carefully."),
    RED("Strong manipulation indicators — verify via trusted channel."),
    GREY("Not monitoring / awaiting usable media."),
}
