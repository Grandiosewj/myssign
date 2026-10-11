package com.miyoushe.autosign.core

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.miyoushe.autosign.R
import java.time.LocalDate

/** 后台自动签到服务：定时触发，执行全部账号任务并通知结果。 */
class AutoSignService : Service() {

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForegroundCompat()
        Thread {
            try {
                runTasks()
            } finally {
                stopSelf()
            }
        }.start()
        return START_NOT_STICKY
    }

    private fun startForegroundCompat() {
        val chId = "autosign"
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        nm.createNotificationChannel(NotificationChannel(
            chId, "自动签到", NotificationManager.IMPORTANCE_LOW))
        val n = NotificationCompat.Builder(this, chId)
            .setContentTitle("米游社自动签到")
            .setContentText("正在执行签到任务…")
            .setSmallIcon(R.mipmap.ic_launcher)
            .build()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(1, n)
        }
    }

    private fun runTasks() {
        val prefs = getSharedPreferences("mysign", Context.MODE_PRIVATE)
        val storage = Storage(prefs)
        val today = LocalDate.now().toString()
        val enabled = storage.enabledGames()
        val activities = try {
            ActivityTask.load(assets.open("activities.json")
                .bufferedReader().use { it.readText() })
        } catch (e: Exception) { emptyList() }

        val logBuf = mutableListOf<String>()
        val summary = StringBuilder()
        for (acc in storage.accounts()) {
            if (storage.lastRun(acc.name) == today) continue
            val cookie = Cookie.mergeSameUid(acc.cookie, storage.allCookies())
            try {
                val results = Runner.run(cookie, storage.allCookies(), enabled,
                    storage.bool(Storage.KEY_BBS), storage.forumId(),
                    storage.bool(Storage.KEY_SIGN), storage.bool(Storage.KEY_VIEW),
                    storage.bool(Storage.KEY_UPVOTE), storage.bool(Storage.KEY_SHARE),
                    activities, log = { logBuf.add(it) })
                storage.setLastRun(acc.name)
                summary.append("【${acc.name}】").append(Runner.summarize(results))
                    .append("\n")
                results.filter { it.status == "error" }.forEach {
                    summary.append("  ✗ ").append(it.task).append(": ")
                        .append(it.detail).append("\n")
                }
            } catch (e: Exception) {
                summary.append("【${acc.name}】异常: ").append(e.message).append("\n")
            }
        }
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val n = NotificationCompat.Builder(this, "autosign")
            .setContentTitle("米游社自动签到完成")
            .setContentText(summary.toString().ifEmpty { "没有需要执行的账号" })
            .setStyle(NotificationCompat.BigTextStyle().bigText(summary.toString()))
            .setSmallIcon(R.mipmap.ic_launcher)
            .setAutoCancel(true)
            .build()
        nm.notify(2, n)
    }
}
