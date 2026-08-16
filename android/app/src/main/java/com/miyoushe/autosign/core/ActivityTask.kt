package com.miyoushe.autosign.core

import org.json.JSONObject
import java.time.LocalDate

/** 活动打卡：配置驱动（assets/activities.json，与桌面版一致）。 */
object ActivityTask {

    data class ActivityDef(val id: String, val name: String, val enabled: Boolean,
                           val url: String, val method: String, val ds: String,
                           val params: Map<String, String>, val body: Map<String, Any?>,
                           val headers: Map<String, String>, val okCodes: Set<Int>)

    fun load(jsonText: String): List<ActivityDef> {
        val root = JSONObject(jsonText)
        val arr = root.optJSONArray("activities") ?: return emptyList()
        val out = mutableListOf<ActivityDef>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            val params = mutableMapOf<String, String>()
            o.optJSONObject("params")?.let { p ->
                p.keys().forEach { k -> params[k] = p.optString(k) }
            }
            val body = mutableMapOf<String, Any?>()
            o.optJSONObject("body")?.let { b ->
                b.keys().forEach { k -> body[k] = b.opt(k) }
            }
            val headers = mutableMapOf<String, String>()
            o.optJSONObject("headers")?.let { hd ->
                hd.keys().forEach { k -> headers[k] = hd.optString(k) }
            }
            val ok = mutableSetOf<Int>()
            o.optJSONArray("ok_retcodes")?.let { c ->
                for (j in 0 until c.length()) ok.add(c.optInt(j))
            }
            out.add(ActivityDef(o.optString("id"), o.optString("name"),
                o.optBoolean("enabled", false), o.optString("url"),
                o.optString("method", "GET"), o.optString("ds", "none"),
                params, body, headers, ok))
        }
        return out
    }

    private fun sub(text: String): String =
        text.replace("{date}", LocalDate.now().toString())

    fun run(cookie: String, defs: List<ActivityDef>,
            log: (String) -> Unit): List<TaskResult> {
        val results = mutableListOf<TaskResult>()
        for (act in defs) {
            if (!act.enabled) continue
            try {
                val url = sub(act.url)
                val params = act.params.mapValues { sub(it.value) }
                val body = act.body.mapValues { (_, v) ->
                    if (v is String) sub(v) else v
                }
                val bodyJson = if (act.method.uppercase() == "POST") Ds.dumps(body) else null
                val headers = mutableMapOf(
                    "User-Agent" to (if (act.ds.contains("android")) Games.UA_APP
                                     else Games.UA_WEB),
                    "Cookie" to cookie)
                headers.putAll(act.headers.mapValues { sub(it.value) })
                val dsValue = when (act.ds) {
                    "web_lk2" -> Ds.dsOld(Ds.SALT_LK2)
                    "android" -> Ds.dsOld(Ds.SALT_ANDROID)
                    "android_new" -> Ds.dsNew(Ds.SALT_ANDROID_NEW, bodyJson ?: "")
                    "web_new" -> Ds.dsNew(Ds.SALT_ANDROID_NEW, bodyJson ?: "",
                                          params.entries.joinToString("&") { "${it.key}=${it.value}" })
                    else -> null
                }
                if (dsValue != null) headers["DS"] = dsValue
                val resp = Http.request(act.method.uppercase(), url, headers,
                                        bodyJson, params, allowRetry = false)
                val rc = resp.json.retcode()
                val okCodes = if (act.okCodes.isEmpty()) setOf(0) else act.okCodes
                if (rc in okCodes) {
                    results.add(TaskResult(act.name, "success", resp.json.message().ifEmpty { "完成" }))
                } else {
                    results.add(TaskResult(act.name, "warn",
                        "retcode=$rc ${resp.json.message()}"))
                    log("活动「${act.name}」: retcode=$rc ${resp.json.message()}")
                }
            } catch (e: TaskCancelled) { throw e
            } catch (e: Exception) {
                results.add(TaskResult(act.name, "error", "异常: ${e.message}"))
            }
        }
        return results
    }
}
