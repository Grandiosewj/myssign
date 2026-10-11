package com.miyoushe.autosign.core

import java.security.MessageDigest
import kotlin.random.Random

/** DS 动态签名（与桌面版 ds.py 字节级一致）。 */
object Ds {
    const val SALT_LK2 = "yBh10ikxtLPoIhgwgPZSv5dmfaOTSJ6a"       // Web 旧式
    const val SALT_ANDROID = "n0KjuIrKgLHh08LWSCYP0WXlVXaYvV64"   // Android 旧式
    const val SALT_ANDROID_NEW = "t0qEgfub6cvueAPgR5m9aQWWVciEer7v" // Android 带 body
    const val SALT_APP_QVU = "QVu5OdwEWxkq9ygpYBgDprR5tI471HWQ"   // 米游社 App DS1
    const val SALT_WEB_25 = "xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs"   // Web 带 body（人机验证接口）

    fun md5(s: String): String =
        MessageDigest.getInstance("MD5").digest(s.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }

    /** 旧式 DS：r 为 6 位不重复随机字符。 */
    fun dsOld(salt: String, charset: String = "abcdefghijklmnopqrstuvwxyz0123456789"): String {
        val t = (System.currentTimeMillis() / 1000).toString()
        val r = charset.toList().shuffled().take(6).joinToString("")
        return "$t,$r,${md5("salt=$salt&t=$t&r=$r")}"
    }

    /** 新式 DS：r 为 [100001,200000] 随机数，body 必须为 python json.dumps 风格。 */
    fun dsNew(salt: String, body: String = "", query: String = ""): String {
        val t = (System.currentTimeMillis() / 1000).toString()
        val r = Random.nextInt(100001, 200000).toString()
        return "$t,$r,${md5("salt=$salt&t=$t&r=$r&b=$body&q=$query")}"
    }

    /** python json.dumps 等价序列化（默认分隔符带空格，签名必须一致）。 */
    fun dumps(obj: Map<String, Any?>): String {
        val sb = StringBuilder("{")
        obj.forEach { (k, v) ->
            if (sb.length > 1) sb.append(", ")
            sb.append("\"$k\": ").append(when (v) {
                null -> "null"
                is String -> "\"" + v.replace("\\", "\\\\").replace("\"", "\\\"") + "\""
                is Boolean -> if (v) "true" else "false"
                is Number -> v.toString()
                is Map<*, *> -> dumps(v.mapKeys { it.key.toString() }.mapValues { it.value })
                is List<*> -> "[" + v.joinToString(", ") {
                    when (it) {
                        null -> "null"
                        is String -> "\"" + it + "\""
                        else -> it.toString()
                    }
                } + "]"
                else -> v.toString()
            })
        }
        return sb.append("}").toString()
    }
}
