package com.miyoushe.autosign.core

import org.json.JSONObject
import java.util.UUID

/** 米游社扫码登录（官方通行证网页通道，v2 凭证）。 */
object QrLogin {
    private const val HOST = "https://passport-api.miyoushe.com"
    private const val APP_ID = "bll8iq97cem8"

    private fun webHeaders(deviceId: String) = mapOf(
        "User-Agent" to Games.UA_DESKTOP,
        "Referer" to "https://user.mihoyo.com/",
        "Content-Type" to "application/json",
        "x-rpc-app_id" to APP_ID,
        "x-rpc-device_id" to deviceId,
        "x-rpc-client_type" to "4",
    )

    /** 生成二维码。返回 (二维码内容, ticket)。 */
    fun create(deviceId: String): Pair<String, String> {
        val resp = Http.post("$HOST/account/ma-cn-passport/web/createQRLogin", "{}",
                             webHeaders(deviceId), allowRetry = false)
        val data = resp.json.dataObj()
        val url = data?.optString("url") ?: ""
        var ticket = data?.optString("ticket") ?: ""
        if (resp.json.retcode() != 0 || url.isEmpty())
            throw ApiException("生成二维码失败: ${resp.json.message()}")
        if (ticket.isEmpty()) {
            ticket = UriUtil.queryParam(url, "tk")
        }
        if (ticket.isEmpty()) throw ApiException("二维码响应缺少 ticket")
        return url to ticket
    }

    /** 轮询状态。返回 (stat, cookies)。 */
    fun query(deviceId: String, ticket: String): Pair<String, Map<String, String>> {
        val body = Ds.dumps(mapOf("ticket" to ticket))
        val resp = Http.post("$HOST/account/ma-cn-passport/web/queryQRLoginStatus",
                             body, webHeaders(deviceId), allowRetry = false)
        val rc = resp.json.retcode()
        if (rc == -3501 || rc == -3505) return "Expired" to emptyMap()
        if (rc != 0) throw ApiException("查询扫码状态失败: $rc ${resp.json.message()}")
        val status = resp.json.dataObj()?.optString("status", "Created") ?: "Created"
        val stat = when (status) {
            "Created" -> "Init"; "Scanned" -> "Scanned"; "Confirmed" -> "Confirmed"
            else -> status
        }
        return stat to (if (stat == "Confirmed") resp.cookies else emptyMap())
    }

    private val KEEP = setOf("account_id", "account_id_v2", "cookie_token",
        "cookie_token_v2", "ltoken", "ltoken_v2", "ltuid", "ltuid_v2",
        "ltmid_v2", "stoken", "stoken_v2", "stuid", "stuid_v2", "mid",
        "login_ticket", "login_uid")

    fun buildWebCookie(cookies: Map<String, String>): String {
        val parts = mutableListOf<String>()
        cookies.entries.sortedBy { it.key }.forEach { (k, v) ->
            if (k in KEEP && v.isNotEmpty()) parts.add("$k=$v")
        }
        cookies.entries.sortedBy { it.key }.forEach { (k, v) ->
            if (k !in KEEP && (k.contains("token") || k.contains("uid") || k.contains("mid")))
                parts.add("$k=$v")
        }
        if (parts.isEmpty())
            throw ApiException("响应 Cookie 中没有可用登录字段: ${cookies.keys}")
        return parts.joinToString("; ")
    }
}

object UriUtil {
    fun queryParam(url: String, key: String): String {
        val q = url.substringAfter('?', "").substringBefore('#')
        q.split('&').forEach {
            val kv = it.split('=', limit = 2)
            if (kv.size == 2 && kv[0] == key) return kv[1]
        }
        return ""
    }
}
