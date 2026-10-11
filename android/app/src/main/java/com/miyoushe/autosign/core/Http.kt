package com.miyoushe.autosign.core

import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class ApiException(message: String) : Exception(message)

/** 任务被用户终止。 */
class TaskCancelled : Exception("任务已被用户终止")

/** HTTP 客户端：请求、重试、Cookie 提取（与桌面版 client.py 对齐）。 */
object Http {
    val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    val JSON = "application/json; charset=utf-8".toMediaType()

    data class Resp(val json: JSONObject, val cookies: Map<String, String>,
                    val headers: Map<String, String>)

    @Volatile
    var cancelEvent: java.util.concurrent.atomic.AtomicBoolean? = null

    private fun checkCancel() {
        if (cancelEvent?.get() == true) throw TaskCancelled()
    }

    fun request(
        method: String,
        url: String,
        headers: Map<String, String> = emptyMap(),
        bodyJson: String? = null,
        params: Map<String, String> = emptyMap(),
        allowRetry: Boolean = true,
    ): Resp {
        checkCancel()
        val builder = url.toHttpUrl().newBuilder()
        params.forEach { (k, v) -> builder.addQueryParameter(k, v) }
        val rb = Request.Builder().url(builder.build())
        headers.forEach { (k, v) -> rb.header(k, v) }
        when (method.uppercase()) {
            "GET" -> rb.get()
            "POST" -> rb.post((bodyJson ?: "").toRequestBody(JSON))
            else -> throw IllegalArgumentException(method)
        }
        var last: Exception? = null
        val attempts = if (allowRetry) 3 else 1
        repeat(attempts) { i ->
            checkCancel()
            try {
                client.newCall(rb.build()).execute().use { resp ->
                    val body = resp.body?.string() ?: ""
                    if (resp.code >= 400) throw ApiException("HTTP ${resp.code}")
                    val json = try { JSONObject(body) } catch (e: Exception) {
                        throw ApiException("响应不是 JSON: ${body.take(200)}")
                    }
                    val cookies = mutableMapOf<String, String>()
                    resp.headers("Set-Cookie").forEach { sc ->
                        val part = sc.substringBefore(';').trim()
                        val idx = part.indexOf('=')
                        if (idx > 0) cookies[part.substring(0, idx)] = part.substring(idx + 1)
                    }
                    val respHeaders = mutableMapOf<String, String>()
                    resp.headers.names().forEach { n ->
                        resp.header(n)?.let { respHeaders[n.lowercase()] = it }
                    }
                    return Resp(json, cookies, respHeaders)
                }
            } catch (e: ApiException) {
                last = e
                if (i < attempts - 1) Thread.sleep(2000)
            } catch (e: java.io.IOException) {
                last = e
                if (i < attempts - 1) Thread.sleep(2000)
            }
        }
        throw ApiException("请求失败: ${last?.message}")
    }

    fun get(url: String, headers: Map<String, String> = emptyMap(),
            params: Map<String, String> = emptyMap()) =
        request("GET", url, headers, null, params)

    fun post(url: String, bodyJson: String, headers: Map<String, String>,
             params: Map<String, String> = emptyMap(), allowRetry: Boolean = true) =
        request("POST", url, headers, bodyJson, params, allowRetry)
}

fun JSONObject.retcode(): Int = optInt("retcode", optInt("code", 0))
fun JSONObject.message(): String = optString("message", "")
fun JSONObject.dataObj(): JSONObject? = optJSONObject("data")
