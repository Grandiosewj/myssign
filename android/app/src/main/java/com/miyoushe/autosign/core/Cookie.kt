package com.miyoushe.autosign.core

/** Cookie 解析/拼接/脱敏（与桌面版 cookie.py 对齐）。 */
object Cookie {
    fun parse(cookie: String): Map<String, String> {
        val map = mutableMapOf<String, String>()
        cookie.split(";").forEach { part ->
            val p = part.trim()
            val idx = p.indexOf('=')
            if (idx > 0) map[p.substring(0, idx).trim()] = p.substring(idx + 1).trim()
        }
        return map
    }

    fun join(map: Map<String, String>): String =
        map.entries.joinToString("; ") { "${it.key}=${it.value}" }

    fun hasLogin(cookie: String): Boolean {
        val d = parse(cookie)
        return listOf("cookie_token", "cookie_token_v2", "ltoken", "ltoken_v2",
                      "stoken", "stoken_v2").any { d.containsKey(it) }
    }

    fun sameUid(cookie: String): String? {
        val d = parse(cookie)
        for (k in listOf("account_id", "account_id_v2", "stuid", "stuid_v2",
                         "ltuid", "ltuid_v2")) {
            d[k]?.let { return it }
        }
        return null
    }

    fun mask(cookie: String): String {
        val d = parse(cookie)
        val parts = mutableListOf<String>()
        val account = d["account_id"] ?: d["stuid"] ?: d["ltuid"]
        if (account != null) parts.add("account_id=$account")
        for (key in listOf("cookie_token", "ltoken", "stoken", "login_ticket")) {
            val v = d[key]
            if (v != null) {
                parts.add(if (v.length > 12) "$key=${v.take(4)}****${v.takeLast(4)}"
                          else "$key=****")
            }
        }
        return if (parts.isEmpty()) "(无有效登录字段)" else parts.joinToString("; ")
    }

    /** 同 UID 账号的凭证互补合并（运行时）。 */
    fun mergeSameUid(cookie: String, others: List<String>): String {
        val myUid = sameUid(cookie) ?: return cookie
        val base = parse(cookie).toMutableMap()
        for (other in others) {
            if (sameUid(other) != myUid) continue
            parse(other).forEach { (k, v) ->
                if (!base.containsKey(k) && v.isNotEmpty()) base[k] = v
            }
        }
        return join(base)
    }
}
