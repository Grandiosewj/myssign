package com.miyoushe.autosign

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import com.miyoushe.autosign.core.ActivityTask
import com.miyoushe.autosign.core.Cookie
import com.miyoushe.autosign.core.Games
import com.miyoushe.autosign.core.Http
import com.miyoushe.autosign.core.QrLogin
import com.miyoushe.autosign.core.Runner
import com.miyoushe.autosign.core.Scheduler
import com.miyoushe.autosign.core.SignTask
import com.miyoushe.autosign.core.SmsLogin
import com.miyoushe.autosign.core.Storage
import com.miyoushe.autosign.core.TaskCancelled
import java.util.concurrent.atomic.AtomicBoolean

class MainActivity : AppCompatActivity() {

    private lateinit var storage: Storage
    private val gameChecks = mutableMapOf<String, CheckBox>()
    private lateinit var bbsEnabled: CheckBox
    private lateinit var bbsSign: CheckBox
    private lateinit var bbsView: CheckBox
    private lateinit var bbsUpvote: CheckBox
    private lateinit var bbsShare: CheckBox
    private lateinit var accountSpinner: Spinner
    private lateinit var forumSpinner: Spinner
    private lateinit var themeSpinner: Spinner
    private lateinit var runBtn: Button
    private lateinit var resultView: TextView
    private lateinit var logView: TextView
    private lateinit var root: LinearLayout
    private lateinit var header: TextView
    private var running = AtomicBoolean(false)

    private val THEMES = listOf(
        Triple("mys", "米游社·天空蓝", intArrayOf(0xFF3F7BF6.toInt(), 0xFFF5F6FA.toInt(), 0xFF34495E.toInt())),
        Triple("genshin", "原神·璃月金", intArrayOf(0xFFD3A34C.toInt(), 0xFFFAF6EC.toInt(), 0xFF4A4032.toInt())),
        Triple("starrail", "星穹铁道·星际蓝", intArrayOf(0xFF3A5F9E.toInt(), 0xFFF1F4F9.toInt(), 0xFF2B3A55.toInt())),
        Triple("honkai3", "崩坏3·绯红焰", intArrayOf(0xFFE0533A.toInt(), 0xFFFDF3F1.toInt(), 0xFF4A2E2E.toInt())),
        Triple("tears", "未定事件簿·蔷薇紫", intArrayOf(0xFF8E4F9E.toInt(), 0xFFF8F2FA.toInt(), 0xFF43304D.toInt())),
        Triple("zzz", "绝区零·荧光夜", intArrayOf(0xFF00D4B8.toInt(), 0xFF101519.toInt(), 0xFFD8E0E7.toInt())),
    )

    @SuppressLint("SetTextI18n")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        storage = Storage(getSharedPreferences("mysign", Context.MODE_PRIVATE))

        val scroll = ScrollView(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(28, 24, 28, 40)
        }
        scroll.addView(root)
        setContentView(scroll)

        header = TextView(this).apply {
            text = "米游社自动签到 v1.0.0"
            setTextColor(Color.WHITE)
            textSize = 20f
            gravity = Gravity.CENTER
            setPadding(0, 18, 0, 18)
        }
        root.addView(header)

        // ---- 账号区 ----
        section("账号")
        val accRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        accountSpinner = Spinner(this).apply { layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f) }
        accRow.addView(accountSpinner)
        accRow.addView(btn("添加Cookie") { showCookieDialog() })
        accRow.addView(btn("扫码") { showQrDialog() })
        root.addView(accRow)
        val accRow2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        accRow2.addView(btn("手机号登录") { showSmsDialog() })
        accRow2.addView(btn("重命名") { showRenameDialog() })
        accRow2.addView(btn("删除") { showDeleteDialog() })
        root.addView(accRow2)

        // ---- 游戏签到 ----
        section("游戏每日签到")
        val gamesBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        for (g in Games.ALL) {
            val cb = CheckBox(this).apply { text = g.name; isChecked = true }
            gameChecks[g.key] = cb
            gamesBox.addView(cb)
        }
        root.addView(gamesBox)

        // ---- 米游币任务 ----
        section("米游币社区任务")
        bbsEnabled = CheckBox(this).apply { text = "启用米游币任务"; isChecked = true }
        root.addView(bbsEnabled)
        val bbsRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        bbsSign = CheckBox(this).apply { text = "打卡"; isChecked = true }
        bbsView = CheckBox(this).apply { text = "浏览"; isChecked = true }
        bbsUpvote = CheckBox(this).apply { text = "点赞"; isChecked = true }
        bbsShare = CheckBox(this).apply { text = "分享"; isChecked = true }
        bbsRow.addView(bbsSign); bbsRow.addView(bbsView)
        bbsRow.addView(bbsUpvote); bbsRow.addView(bbsShare)
        root.addView(bbsRow)
        val forumRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        forumRow.addView(label("任务版块："))
        forumSpinner = Spinner(this).apply {
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        forumRow.addView(forumSpinner)
        root.addView(forumRow)

        // ---- 外观 ----
        section("外观主题")
        val themeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        themeRow.addView(label("主题："))
        themeSpinner = Spinner(this).apply { layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f) }
        themeRow.addView(themeSpinner)
        root.addView(themeRow)

        // ---- 定时 ----
        section("每日定时")
        val schedCb = CheckBox(this).apply { text = "启用每日定时执行（时间取下方输入）" }
        val timeEdit = EditText(this).apply {
            hint = "07:30"; setSingleLine(true); textSize = 16f
        }
        schedCb.setOnCheckedChangeListener { _, checked ->
            storage.setScheduled(checked)
            if (checked) Scheduler.schedule(this, storage.dailyTime())
            else Scheduler.cancel(this)
            if (checked) requestNotifyPermission()
        }
        root.addView(schedCb)
        root.addView(timeEdit)
        timeEdit.setOnFocusChangeListener { _, has ->
            if (!has) {
                val v = timeEdit.text.toString()
                if (Regex("""\d{1,2}:\d{2}""").matches(v)) {
                    storage.setDailyTime(v)
                    if (storage.scheduled()) Scheduler.schedule(this, v)
                }
            }
        }

        // ---- 执行 ----
        runBtn = Button(this).apply {
            text = "立即执行"
            setTextColor(Color.WHITE)
            textSize = 17f
            setOnClickListener { if (running.get()) stopRun() else startRun() }
        }
        root.addView(runBtn, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            topMargin = 20
        })
        resultView = TextView(this).apply { text = "结果："; textSize = 14f; setPadding(0, 14, 0, 0) }
        root.addView(resultView)
        logView = TextView(this).apply {
            text = "日志：\n"; textSize = 12f; typeface = android.graphics.Typeface.MONOSPACE
            setPadding(0, 10, 0, 0)
        }
        root.addView(logView)

        section("免责声明")
        root.addView(TextView(this).apply {
            text = "本工具仅自动领取本人账号的登录奖励，自动化可能违反米哈游用户协议，" +
                   "请自行评估风险后使用。Cookie 仅保存在本机。"
            textSize = 12f; setTextColor(0xFF7F8C9B.toInt())
        })

        loadValues()
    }

    // ------------------------------------------------------------------
    private fun section(title: String) {
        root.addView(TextView(this).apply {
            text = title
            textSize = 16f
            setTypeface(typeface, android.graphics.Typeface.BOLD)
            setPadding(0, 22, 0, 8)
        })
    }

    private fun label(text: String) = TextView(this).apply {
        this.text = text; textSize = 15f; gravity = Gravity.CENTER_VERTICAL
    }

    private fun btn(text: String, onClick: () -> Unit) = Button(this).apply {
        this.text = text
        textSize = 14f
        setOnClickListener { onClick() }
    }

    private fun loadValues() {
        // 账号
        val names = storage.accounts().map { it.name }.toMutableList()
        if (names.isEmpty()) names.add(0, "（无账号，请先登录）")
        accountSpinner.adapter = ArrayAdapter(this,
            android.R.layout.simple_spinner_dropdown_item, names)
        // 游戏勾选
        val enabled = storage.enabledGames()
        gameChecks.forEach { (k, cb) -> cb.isChecked = k in enabled }
        // bbs
        bbsEnabled.isChecked = storage.bool(Storage.KEY_BBS)
        bbsSign.isChecked = storage.bool(Storage.KEY_SIGN)
        bbsView.isChecked = storage.bool(Storage.KEY_VIEW)
        bbsUpvote.isChecked = storage.bool(Storage.KEY_UPVOTE)
        bbsShare.isChecked = storage.bool(Storage.KEY_SHARE)
        // 版块
        val forums = listOf("全部版块" to 0, "原神" to 26, "崩坏：星穹铁道" to 52,
                            "崩坏3" to 1, "未定事件簿" to 37, "绝区零" to 57)
        forumSpinner.adapter = ArrayAdapter(this,
            android.R.layout.simple_spinner_dropdown_item, forums.map { it.first })
        val fid = storage.forumId()
        forumSpinner.setSelection(forums.indexOfFirst { it.second == fid }.coerceAtLeast(0))
        // 主题
        themeSpinner.adapter = ArrayAdapter(this,
            android.R.layout.simple_spinner_dropdown_item, THEMES.map { it.second })
        val th = storage.theme()
        themeSpinner.setSelection(THEMES.indexOfFirst { it.first == th }.coerceAtLeast(0))
        themeSpinner.onItemSelectedListener = object :
            android.widget.AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: android.widget.AdapterView<*>?,
                                        view: android.view.View?, pos: Int, id: Long) {
                val key = THEMES[pos].first
                storage.setTheme(key)
                applyTheme()
            }
            override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
        }
        applyTheme()
    }

    private fun applyTheme() {
        val th = storage.theme()
        val colors = (THEMES.find { it.first == th } ?: THEMES[0]).third
        root.setBackgroundColor(colors[1])
        header.setBackgroundColor(colors[0])
        runBtn.setBackgroundColor(colors[0])
        resultView.setTextColor(colors[2])
        logView.setTextColor(colors[2])
        gameChecks.values.forEach { it.setTextColor(colors[2]) }
        listOf(bbsEnabled, bbsSign, bbsView, bbsUpvote, bbsShare)
            .forEach { it.setTextColor(colors[2]) }
    }

    // ------------------------------------------------------------------
    private fun log(msg: String) {
        runOnUiThread { logView.append("$msg\n") }
    }

    private fun startRun() {
        val name = accountSpinner.selectedItem?.toString() ?: ""
        val accounts = if (name.startsWith("（")) storage.accounts()
                       else storage.accounts().filter { it.name == name }
        if (accounts.isEmpty()) {
            Toast.makeText(this, "请先添加账号（扫码/手机号/粘贴Cookie）", Toast.LENGTH_LONG).show()
            return
        }
        storage.enabledGames()
        val gamesSet = gameChecks.filterValues { it.isChecked }.keys
        storage.setEnabledGames(gamesSet)
        storage.setBool(Storage.KEY_BBS, bbsEnabled.isChecked)
        storage.setBool(Storage.KEY_SIGN, bbsSign.isChecked)
        storage.setBool(Storage.KEY_VIEW, bbsView.isChecked)
        storage.setBool(Storage.KEY_UPVOTE, bbsUpvote.isChecked)
        storage.setBool(Storage.KEY_SHARE, bbsShare.isChecked)
        storage.setForumId((forumSpinner.selectedItemPosition
            .let { listOf(0, 26, 52, 1, 37, 57)[it] }))

        running.set(true)
        Http.cancelEvent = AtomicBoolean(false)
        runBtn.text = "终止"
        runBtn.setBackgroundColor(0xFFE74C3C.toInt())
        resultView.text = "执行中…"
        logView.text = "日志：\n"

        val activities = try {
            ActivityTask.load(assets.open("activities.json").bufferedReader().use { it.readText() })
        } catch (e: Exception) { emptyList() }

        Thread {
            val allCookies = storage.allCookies()
            val results = mutableListOf<com.miyoushe.autosign.core.TaskResult>()
            try {
                for (acc in accounts) {
                    log("===== 开始账号「${acc.name}」 =====")
                    val merged = Cookie.mergeSameUid(acc.cookie, allCookies)
                    results.addAll(Runner.run(merged, allCookies, gamesSet,
                        bbsEnabled.isChecked, storage.forumId(),
                        bbsSign.isChecked, bbsView.isChecked,
                        bbsUpvote.isChecked, bbsShare.isChecked,
                        activities, ::log))
                    storage.setLastRun(acc.name)
                    if (Http.cancelEvent?.get() == true) break
                }
            } catch (e: TaskCancelled) {
                log("任务已被用户终止")
            } catch (e: Exception) {
                log("执行异常: ${e.message}")
            }
            val summary = Runner.summarize(results)
            runOnUiThread {
                resultView.text = results.joinToString("\n") {
                    val icon = when (it.status) {
                        "success" -> "✓"; "skip" -> "·"; else -> "✗"
                    }
                    "$icon ${it.task}: ${it.detail}"
                } + "\n$summary"
                running.set(false)
                Http.cancelEvent = null
                runBtn.text = "立即执行"
                applyTheme()
            }
        }.start()
    }

    private fun stopRun() {
        Http.cancelEvent?.set(true)
        runBtn.isEnabled = false
        runBtn.text = "正在终止…"
        Thread {
            Thread.sleep(8000)
            runOnUiThread {
                if (running.get()) {
                    // 请求取消超时：仅提示（OkHttp 有超时兜底，线程会自行结束）
                    Toast.makeText(this, "任务将在当前请求结束后停止", Toast.LENGTH_SHORT).show()
                }
            }
        }.start()
        // 线程结束后由 startRun 的 finally 恢复按钮
    }

    // ------------------------------------------------------------------ 登录对话框
    private fun showCookieDialog() {
        val edit = EditText(this).apply {
            hint = "粘贴米游社 Cookie（含 cookie_token 或 stoken）"
            setSingleLine(false); minLines = 3
        }
        AlertDialog.Builder(this)
            .setTitle("添加账号（粘贴 Cookie）")
            .setView(edit)
            .setPositiveButton("保存") { _, _ ->
                val cookie = edit.text.toString().trim()
                if (!Cookie.hasLogin(cookie)) {
                    Toast.makeText(this, "Cookie 缺少登录字段", Toast.LENGTH_LONG).show()
                    return@setPositiveButton
                }
                showNameDialog { name -> storage.saveAccount(name, cookie); loadValues()
                    Toast.makeText(this, "已保存账号「$name」", Toast.LENGTH_SHORT).show() }
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun showNameDialog(onOk: (String) -> Unit) {
        val edit = EditText(this).apply { hint = "账号名称（如：主账号）" }
        AlertDialog.Builder(this)
            .setTitle("账号名称")
            .setView(edit)
            .setPositiveButton("确定") { _, _ ->
                val n = edit.text.toString().trim()
                if (n.isEmpty()) Toast.makeText(this, "名称不能为空", Toast.LENGTH_SHORT).show()
                else onOk(n)
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun showRenameDialog() {
        val old = accountSpinner.selectedItem?.toString() ?: ""
        if (old.startsWith("（")) {
            Toast.makeText(this, "请先选择账号", Toast.LENGTH_SHORT).show(); return
        }
        val edit = EditText(this).apply { setText(old) }
        AlertDialog.Builder(this)
            .setTitle("重命名账号")
            .setView(edit)
            .setPositiveButton("确定") { _, _ ->
                val n = edit.text.toString().trim()
                if (n.isEmpty() || n == old) return@setPositiveButton
                if (storage.renameAccount(old, n)) { loadValues()
                    Toast.makeText(this, "已重命名", Toast.LENGTH_SHORT).show()
                } else Toast.makeText(this, "名称已存在", Toast.LENGTH_SHORT).show()
            }
            .setNegativeButton("取消", null).show()
    }

    private fun showDeleteDialog() {
        val name = accountSpinner.selectedItem?.toString() ?: ""
        if (name.startsWith("（")) {
            Toast.makeText(this, "请先选择账号", Toast.LENGTH_SHORT).show(); return
        }
        AlertDialog.Builder(this)
            .setTitle("删除账号")
            .setMessage("确定删除账号「$name」？")
            .setPositiveButton("删除") { _, _ ->
                storage.removeAccount(name); loadValues()
            }
            .setNegativeButton("取消", null).show()
    }

    // ------------------------------------------------------------------ 扫码登录
    private fun showQrDialog() {
        val deviceId = java.util.UUID.randomUUID().toString().replace("-", "")
        val image = ImageView(this).apply {
            setPadding(24, 24, 24, 24)
            layoutParams = LinearLayout.LayoutParams(600, 600)
        }
        val status = TextView(this).apply { text = "正在获取二维码…"; textSize = 15f }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            addView(image); addView(status)
        }
        val dialog = AlertDialog.Builder(this)
            .setTitle("扫码登录米游社")
            .setView(box)
            .setNegativeButton("关闭", null)
            .create()
        dialog.show()
        val stop = AtomicBoolean(false)
        dialog.setOnDismissListener { stop.set(true) }

        var ticket = ""
        fun refreshQr() {
            Thread {
                if (stop.get()) return@Thread
                try {
                    val (url, tk) = QrLogin.create(deviceId)
                    ticket = tk
                    val bm = encodeQr(url, 520)
                    runOnUiThread { image.setImageBitmap(bm); status.text = "请用米游社 App 扫一扫，并在手机上确认" }
                } catch (e: Exception) {
                    runOnUiThread { status.text = "二维码获取失败：${e.message}" }
                }
            }.start()
        }
        refreshQr()

        Thread {
            var last = ""
            while (!stop.get()) {
                if (ticket.isEmpty()) { Thread.sleep(1000); continue }
                try {
                    val (stat, cookies) = QrLogin.query(deviceId, ticket)
                    runOnUiThread {
                        status.text = when (stat) {
                            "Init" -> "等待扫码…"
                            "Scanned" -> "已扫码，请在手机上确认登录"
                            "Expired" -> "二维码已过期，正在刷新…"
                            else -> "登录确认成功，正在保存…"
                        }
                    }
                    when (stat) {
                        "Expired" -> { ticket = ""; refreshQr() }
                        "Confirmed" -> {
                            if (cookies.isNotEmpty()) {
                                val cookie = QrLogin.buildWebCookie(cookies)
                                stop.set(true)
                                runOnUiThread {
                                    dialog.dismiss()
                                    showNameDialog { n ->
                                        storage.saveAccount(n, cookie); loadValues()
                                        Toast.makeText(this@MainActivity,
                                            "扫码登录成功，已保存「$n」", Toast.LENGTH_LONG).show()
                                    }
                                }
                            }
                        }
                        else -> {}
                    }
                } catch (e: Exception) {
                    runOnUiThread { status.text = "网络异常：${e.message}" }
                }
                Thread.sleep(2000)
            }
        }.start()
    }

    private fun encodeQr(text: String, size: Int): Bitmap {
        val hints = mapOf(EncodeHintType.MARGIN to 1)
        val matrix = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, size, size, hints)
        val bm = Bitmap.createBitmap(size, size, Bitmap.Config.RGB_565)
        for (x in 0 until size) for (y in 0 until size) {
            bm.setPixel(x, y, if (matrix[x, y]) Color.BLACK else Color.WHITE)
        }
        return bm
    }

    // ------------------------------------------------------------------ 手机号登录
    private fun showSmsDialog() {
        val phone = EditText(this).apply { hint = "绑定米哈游通行证的手机号"; setSingleLine(true) }
        val code = EditText(this).apply { hint = "短信验证码"; setSingleLine(true) }
        val status = TextView(this).apply { textSize = 13f }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(phone); addView(code); addView(status)
        }
        lateinit var dialog: AlertDialog
        dialog = AlertDialog.Builder(this)
            .setTitle("手机号登录（可打通社区打卡）")
            .setView(box)
            .setNegativeButton("关闭", null)
            .setPositiveButton("登录") { _, _ ->
                val p = phone.text.toString().trim()
                val c = code.text.toString().trim()
                if (p.length != 11 || c.length < 4) {
                    Toast.makeText(this, "请填写手机号与验证码", Toast.LENGTH_SHORT).show()
                    return@setPositiveButton
                }
                val deviceId = java.util.UUID.randomUUID().toString().replace("-", "")
                Thread {
                    try {
                        val cookie = SmsLogin.buildCookie(p, c, deviceId)
                        runOnUiThread {
                            dialog.dismiss()
                            showNameDialog { n ->
                                storage.saveAccount(n, cookie); loadValues()
                                Toast.makeText(this@MainActivity,
                                    "登录成功，已保存「$n」（含 stoken）", Toast.LENGTH_LONG).show()
                            }
                        }
                    } catch (e: Exception) {
                        runOnUiThread { status.text = "登录失败：${e.message}" }
                    }
                }.start()
            }
            .setNeutralButton("发送验证码") { _, _ ->
                val p = phone.text.toString().trim()
                if (p.length != 11) {
                    Toast.makeText(this, "请先输入 11 位手机号", Toast.LENGTH_SHORT).show()
                    return@setNeutralButton
                }
                val deviceId = java.util.UUID.randomUUID().toString().replace("-", "")
                Thread {
                    val (ok, msg) = SmsLogin.sendCode(p, deviceId)
                    runOnUiThread { status.text = msg }
                }.start()
            }
            .create()
        dialog.show()
    }

    // ------------------------------------------------------------------
    private fun requestNotifyPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this,
                android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this,
                arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 101)
        }
    }
}
