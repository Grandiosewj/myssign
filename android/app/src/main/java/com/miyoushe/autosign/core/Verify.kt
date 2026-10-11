package com.miyoushe.autosign.core

import android.app.Activity
import android.content.Intent
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * 人机验证（极验 geetest）流程：
 * 1. createVerification 获取 gt/challenge；
 * 2. WebView 加载 geetest 滑块，用户手动完成，得到 validate；
 * 3. verifyVerification 提交验证，响应头 x-rpc-challenge 即挑战凭证；
 * 4. 后续签到请求携带 x-rpc-challenge 头重试。
 * 参考 gsuid_core 的实现。
 */
object VerifyFlow {
    private const val CREATE = "https://api-takumi-record.mihoyo.com/game_record/app/card/wapi/createVerification"
    private const val VERIFY = "https://api-takumi-record.mihoyo.com/game_record/app/card/wapi/verifyVerification"

    @Volatile
    var pendingValidate: String? = null
    @Volatile
    private var latch: CountDownLatch? = null

    private fun headers(cookie: String, ds: String) = mapOf(
        "User-Agent" to Games.UA_WEB,
        "Referer" to "https://webstatic.mihoyo.com/",
        "x-rpc-app_version" to "2.102.1",
        "x-rpc-client_type" to "5",
        "x-rpc-device_id" to UUID.randomUUID().toString().lowercase(),
        "x-rpc-device_fp" to (1..13).joinToString("") { "0123456789abcdef".random().toString() },
        "DS" to ds,
        "Cookie" to cookie,
    )

    data class GtChallenge(val gt: String, val challenge: String)

    fun createChallenge(cookie: String): GtChallenge? {
        val ds = Ds.dsNew(Ds.SALT_WEB_25, query = "is_high=false")
        val resp = Http.get(CREATE, headers(cookie, ds),
                            params = mapOf("is_high" to "false"))
        val data = resp.json.dataObj() ?: return null
        val gt = data.optString("gt")
        val challenge = data.optString("challenge")
        return if (gt.isNotEmpty() && challenge.isNotEmpty()) GtChallenge(gt, challenge) else null
    }

    fun submit(cookie: String, challenge: String, validate: String): String? {
        val body = Ds.dumps(mapOf(
            "geetest_challenge" to challenge,
            "geetest_validate" to validate,
            "geetest_seccode" to "$validate|jordan",
        ))
        val ds = Ds.dsNew(Ds.SALT_WEB_25, body = body)
        val resp = Http.post(VERIFY, body, headers(cookie, ds), allowRetry = false)
        return resp.headers["x-rpc-challenge"]
    }

    /** 工作线程调用：拉起验证页等待用户完成，返回 x-rpc-challenge（超时/失败为 null）。 */
    fun runUserVerify(activity: Activity, cookie: String): String? {
        val gc = try { createChallenge(cookie) } catch (e: Exception) { null } ?: return null
        val l = CountDownLatch(1)
        latch = l
        pendingValidate = null
        activity.runOnUiThread {
            val i = Intent(activity, VerifyActivity::class.java)
                .putExtra("gt", gc.gt).putExtra("challenge", gc.challenge)
            activity.startActivity(i)
        }
        l.await(150, TimeUnit.SECONDS)
        latch = null
        val validate = pendingValidate ?: return null
        pendingValidate = null
        return try { submit(cookie, gc.challenge, validate) } catch (e: Exception) { null }
    }

    fun reportResult(validate: String?) {
        pendingValidate = validate
        latch?.countDown()
    }
}
