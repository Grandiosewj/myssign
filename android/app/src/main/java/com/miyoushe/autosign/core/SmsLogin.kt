package com.miyoushe.autosign.core

import android.util.Base64
import org.json.JSONObject
import java.security.KeyFactory
import java.security.spec.X509EncodedKeySpec
import java.util.UUID
import javax.crypto.Cipher

/** 手机验证码登录（取得 stoken，可打通社区打卡）。 */
object SmsLogin {
    private const val SEND = "https://passport-api.mihoyo.com/account/ma-cn-verifier/verifier/createLoginCaptcha"
    private const val LOGIN = "https://passport-api.mihoyo.com/account/ma-cn-passport/app/loginByMobileCaptcha"
    private const val CTOKEN = "https://api-takumi.mihoyo.com/auth/api/getCookieAccountInfoBySToken"
    private const val LTOKEN = "https://passport-api.mihoyo.com/account/auth/api/getLTokenBySToken"
    private const val APP_ID = "bll8iq97cem8"

    private val PUBLIC_KEY = """
        -----BEGIN PUBLIC KEY-----
        MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDDvekdPMHN3AYhm/vktJT+YJr7
        cI5DcsNKqdsx5DZX0gDuWFuIjzdwButrIYPNmRJ1G8ybDIF7oDW2eEpm5sMbL9zs
        9ExXCdvqrn51qELbqj0XxtMTIpaCHFSI50PfPpTFV9Xt/hmyVwokoOXFlAEgCn+Q
        CgGs52bFoYMtyi+xEQIDAQAB
        -----END PUBLIC KEY-----
    """.trimIndent()

    fun rsaEncrypt(text: String): String {
        val keyBytes = Base64.decode(
            PUBLIC_KEY.replace("-----BEGIN PUBLIC KEY-----", "")
                      .replace("-----END PUBLIC KEY-----", "")
                      .replace("\n", ""), Base64.DEFAULT)
        val key = KeyFactory.getInstance("RSA")
            .generatePublic(X509EncodedKeySpec(keyBytes))
        val cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding")
        cipher.init(Cipher.ENCRYPT_MODE, key)
        return Base64.encodeToString(cipher.doFinal(text.toByteArray(Charsets.UTF_8)),
                                     Base64.NO_WRAP)
    }

    private fun appHeaders(deviceId: String) = mapOf(
        "User-Agent" to Games.UA_APP,
        "Referer" to "https://app.mihoyo.com",
        "x-rpc-app_version" to "2.81.1",
        "x-rpc-app_id" to APP_ID,
        "x-rpc-verify_key" to APP_ID,
        "x-rpc-client_type" to "2",
        "x-rpc-device_id" to deviceId,
        "x-rpc-device_name" to "Xiaomi 22011211C",
        "x-rpc-device_model" to "22011211C",
        "x-rpc-sys_version" to "13",
        "x-rpc-channel" to "miyousheluodi",
        "Content-Type" to "application/json",
        "DS" to Ds.dsOld(Ds.SALT_APP_QVU),
    )

    fun sendCode(phone: String, deviceId: String): Pair<Boolean, String> {
        val body = Ds.dumps(mapOf("area_code" to rsaEncrypt("+86"),
                                  "mobile" to rsaEncrypt(phone)))
        val resp = Http.post(SEND, body, appHeaders(deviceId), allowRetry = false)
        val rc = resp.json.retcode()
        if (rc == 0) {
            val cd = resp.json.dataObj()?.optInt("countdown", 0) ?: 0
            return true to "验证码已发送（约 ${cd}s 内可重发）"
        }
        if (rc == 2001 || rc == -3101) return false to "发送过于频繁，请稍后再试"
        return false to "发送失败: retcode=$rc ${resp.json.message()}"
    }

    data class LoginInfo(val stoken: String, val uid: String, val mid: String,
                         val loginTicket: String, val isV2: Boolean)

    fun login(phone: String, code: String, deviceId: String): LoginInfo {
        val body = Ds.dumps(mapOf("area_code" to rsaEncrypt("+86"),
                                  "mobile" to rsaEncrypt(phone),
                                  "action_type" to "login_by_mobile_captcha",
                                  "captcha" to code))
        val resp = Http.post(LOGIN, body, appHeaders(deviceId), allowRetry = false)
        if (resp.json.retcode() != 0)
            throw ApiException("验证码登录失败: retcode=${resp.json.retcode()} ${resp.json.message()}")
        val data = resp.json.dataObj() ?: throw ApiException("登录响应缺少数据")
        val token = data.optJSONObject("token")?.optString("token") ?: ""
        val uid = data.optJSONObject("user_info")?.optString("aid") ?: ""
        val mid = data.optJSONObject("user_info")?.optString("mid") ?: ""
        val lt = data.optString("login_ticket")
        if (token.isEmpty() || uid.isEmpty()) throw ApiException("登录响应缺少凭证")
        return LoginInfo(token, uid, mid, lt, token.startsWith("v2_"))
    }

    /** 完整登录并拼装 Cookie（stoken + cookie_token + ltoken）。 */
    fun buildCookie(phone: String, code: String, deviceId: String): String {
        val info = login(phone, code, deviceId)
        val auth = "stuid=${info.uid};stoken=${info.stoken}" +
                   (if (info.mid.isNotEmpty()) ";mid=${info.mid}" else "")

        var cookieToken = ""
        val r1 = Http.get(CTOKEN,
            headers = appHeaders(deviceId) + ("Cookie" to auth),
            params = mapOf("stoken" to info.stoken, "uid" to info.uid))
        if (r1.json.retcode() == 0) {
            cookieToken = r1.json.dataObj()?.optString("cookie_token") ?: ""
        }

        var ltoken = ""
        try {
            val r2 = Http.get(LTOKEN,
                headers = appHeaders(deviceId) + ("Cookie" to auth),
                params = mapOf("stoken" to info.stoken, "uid" to info.uid))
            if (r2.json.retcode() == 0) {
                ltoken = r2.json.dataObj()?.optString("ltoken") ?: ""
            }
        } catch (_: Exception) {}

        val stokenKey = if (info.isV2) "stoken_v2" else "stoken"
        val stuidKey = if (info.isV2) "stuid_v2" else "stuid"
        val parts = mutableListOf<String>()
        if (cookieToken.isNotEmpty()) {
            parts.add("account_id=${info.uid}"); parts.add("cookie_token=$cookieToken")
        }
        if (ltoken.isNotEmpty()) {
            parts.add("ltoken=$ltoken"); parts.add("ltuid=${info.uid}")
        }
        parts.add("$stokenKey=${info.stoken}"); parts.add("$stuidKey=${info.uid}")
        if (info.mid.isNotEmpty()) parts.add("mid=${info.mid}")
        if (info.loginTicket.isNotEmpty()) parts.add("login_ticket=${info.loginTicket}")
        if (parts.isEmpty()) throw ApiException("未能拼装出有效 Cookie")
        return parts.joinToString("; ")
    }
}
