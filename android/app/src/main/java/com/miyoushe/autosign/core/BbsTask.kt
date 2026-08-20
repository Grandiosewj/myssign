package com.miyoushe.autosign.core

import org.json.JSONObject
import java.util.UUID

/** 米游币社区任务（与桌面版 tasks/bbs.py 对齐，含「全部版块」）。 */
object BbsTask {
    private const val BASE = "https://bbs-api.miyoushe.com"
    private const val WEB_VERSION = "2.102.1"
    private val ALL_FORUMS = listOf(26, 52, 1, 37, 57)
    private val MISSIONS = mapOf(58 to "打卡", 59 to "浏览帖子", 60 to "点赞帖子", 61 to "分享帖子")

    private fun webHeaders(cookie: String, deviceId: String, deviceFp: String) =
        mapOf("User-Agent" to Games.UA_WEB,
              "Referer" to "https://www.miyoushe.com/",
              "x-rpc-client_type" to "5",
              "x-rpc-app_version" to WEB_VERSION,
              "x-rpc-device_id" to deviceId,
              "x-rpc-device_fp" to deviceFp,
              "DS" to Ds.dsOld(Ds.SALT_LK2),
              "Cookie" to cookie)

    private fun androidHeaders(cookie: String, body: String) =
        mapOf("User-Agent" to Games.UA_APP,
              "Referer" to "https://app.mihoyo.com",
              "x-rpc-channel" to "miyousheluodi",
              "x-rpc-client_type" to "2",
              "x-rpc-app_version" to "2.36.1",
              "x-rpc-device_id" to UUID.nameUUIDFromBytes(cookie.toByteArray())
                  .toString().replace("-", "").uppercase(),
              "DS" to Ds.dsNew(Ds.SALT_ANDROID_NEW, body),
              "Cookie" to cookie)

    fun missionsState(cookie: String, h: Map<String, String>): Pair<Map<Int, Boolean>, Int> {
        val resp = Http.get("$BASE/apihub/api/getUserMissionsState", h)
        if (resp.json.retcode() != 0)
            throw ApiException("获取任务状态失败: ${resp.json.message()}")
        val data = resp.json.dataObj() ?: JSONObject()
        val done = mutableMapOf<Int, Boolean>()
        data.optJSONArray("states")?.let { arr ->
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                done[o.optInt("mission_id")] = o.optBoolean("is_get_award")
            }
        }
        return done to data.optInt("total_points")
    }

    fun thresholds(cookie: String, h: Map<String, String>): Map<Int, Int> {
        val resp = Http.get("$BASE/apihub/api/getMissions", h)
        val data = resp.json.dataObj() ?: JSONObject()
        val out = mutableMapOf<Int, Int>()
        for (key in listOf("missions", "more_missions")) {
            data.optJSONArray(key)?.let { arr ->
                for (i in 0 until arr.length()) {
                    val o = arr.optJSONObject(i) ?: continue
                    out[o.optInt("id")] = o.optInt("threshold")
                }
            }
        }
        return out
    }

    /** stoken 认证 Cookie（打卡用，手机号登录可得）。 */
    private fun stokenCookie(cookie: String): String {
        val d = Cookie.parse(cookie)
        val stoken = d["stoken"] ?: d["stoken_v2"] ?: return ""
        val uid = d["stuid"] ?: d["stuid_v2"] ?: d["account_id"] ?: return ""
        val mid = d["mid"]
        return if (mid.isNullOrEmpty()) "stuid=$uid;stoken=$stoken"
               else "stuid=$uid;mid=$mid;stoken=$stoken"
    }

    fun signIn(cookie: String, gids: String): JSONObject {
        val body = Ds.dumps(mapOf("gids" to gids))
        val auth = stokenCookie(cookie).ifEmpty { cookie }
        val headers = androidHeaders(cookie, body).toMutableMap()
        headers["Cookie"] = auth
        return Http.post("$BASE/apihub/app/api/signIn", body, headers,
                         allowRetry = false).json
    }

    private fun posts(cookie: String, h: Map<String, String>, forum: Int,
                      count: Int): List<Pair<String, String>> {
        val resp = Http.get("$BASE/painter/wapi/getRecentForumPostList", h,
            params = mapOf("forum_id" to forum.toString(), "is_hot" to "false",
                           "page_size" to count.toString(), "sort_type" to "1"))
        val list = resp.json.dataObj()?.optJSONArray("list") ?: return emptyList()
        val out = mutableListOf<Pair<String, String>>()
        for (i in 0 until list.length()) {
            val p = list.optJSONObject(i)?.optJSONObject("post") ?: continue
            val id = p.optString("post_id")
            if (id.isNotEmpty()) out.add(id to p.optString("subject").take(20))
        }
        return out
    }

    private fun view(cookie: String, h: Map<String, String>, postId: String): JSONObject =
        Http.get("$BASE/post/wapi/getPostFull", h,
                 params = mapOf("post_id" to postId)).json

    private fun upvote(cookie: String, h: Map<String, String>, postId: String): JSONObject =
        Http.post("$BASE/apihub/api/upvotePost",
                  Ds.dumps(mapOf("post_id" to postId, "is_cancel" to false)),
                  h, allowRetry = false).json

    private fun share(cookie: String, h: Map<String, String>, postId: String): JSONObject =
        Http.get("$BASE/apihub/api/getShareConf", h,
                 params = mapOf("entity_type" to "1", "entity_id" to postId)).json

    fun run(cookie: String, enabledGames: Set<String>, forumId: Int,
            doSign: Boolean, doView: Boolean, doUpvote: Boolean, doShare: Boolean,
            log: (String) -> Unit): List<TaskResult> {
        val results = mutableListOf<TaskResult>()
        val deviceId = UUID.randomUUID().toString().lowercase()
        val deviceFp = (1..13).joinToString("") { "0123456789abcdef".random().toString() }
        val h = webHeaders(cookie, deviceId, deviceFp)
        val (done, before) = missionsState(cookie, h)
        val thr = thresholds(cookie, h)

        // 58 打卡：每日任务只需成功一次，官方对 signIn 有单日配额，
        // 每次执行仅尝试一次（第一个启用游戏），避免耗尽配额触发 1034。
        if (doSign && done[58] != true) {
            val gidsList = Games.ALL.filter { it.key in enabledGames }
                .map { it.gids }.distinct()
            if (gidsList.isNotEmpty()) {
                val firstGid = gidsList[0]
                try {
                    val resp = signIn(cookie, firstGid)
                    when (resp.retcode()) {
                        0 -> log("打卡成功 (gids=$firstGid)")
                        -5003, -500 -> log("打卡今日已完成")
                        1034 -> {
                            log("打卡受频率/风控限制(1034)")
                            results.add(TaskResult("打卡", "warn",
                                "受频率/风控限制(1034)：今日可能已打卡或操作次数已达上限，" +
                                "建议明日再试或前往米游社 App 手动打卡"))
                        }
                        else -> {
                            log("打卡尝试失败: retcode=${resp.retcode()} ${resp.message()}")
                            results.add(TaskResult("打卡", "warn",
                                "需要 stoken 登录态（请用手机号登录一次）"))
                        }
                    }
                } catch (e: Exception) {
                    log("打卡异常: ${e.message}")
                }
            }
        } else {
            log("米游社打卡今日已完成")
        }

        // 59/60/61 帖子任务
        val needPosts = (doView && done[59] != true) || (doUpvote && done[60] != true) ||
                        (doShare && done[61] != true)
        val all = mutableListOf<Pair<String, String>>()
        if (needPosts) {
            val forums = if (forumId == 0) ALL_FORUMS else listOf(forumId)
            val seen = mutableSetOf<String>()
            for (fid in forums) {
                try {
                    val got = posts(cookie, h, fid, if (forumId == 0) 6 else 20)
                    got.forEach { if (seen.add(it.first)) all.add(it) }
                    if (forumId == 0) log("已获取版块 $fid 的帖子 (${got.size} 篇)")
                } catch (e: Exception) { log("版块 $fid 帖子获取失败: ${e.message}") }
                if (forumId == 0 && all.size >= 24) break
            }
            if (all.isEmpty()) results.add(TaskResult("帖子列表", "warn", "未获取到帖子"))
        }

        if (doView && done[59] != true && all.isNotEmpty()) {
            val n = thr[59] ?: 3
            var ok = 0
            all.take(n).forEach { (id, _) ->
                try { if (view(cookie, h, id).retcode() == 0) ok++ } catch (_: Exception) {}
            }
            log("浏览帖子 $ok/$n")
        }
        if (doUpvote && done[60] != true && all.isNotEmpty()) {
            val n = thr[60] ?: 5
            var ok = 0
            all.take(n).forEach { (id, _) ->
                try { if (upvote(cookie, h, id).retcode() == 0) ok++ } catch (_: Exception) {}
            }
            log("点赞帖子 $ok/$n")
        }
        if (doShare && done[61] != true && all.isNotEmpty()) {
            try {
                val r = share(cookie, h, all[0].first)
                log("分享帖子: retcode=${r.retcode()}")
            } catch (e: Exception) { results.add(TaskResult("分享帖子", "warn", e.message ?: "")) }
        }

        // 汇总
        try {
            val (finalDone, after) = missionsState(cookie, h)
            val parts = MISSIONS.map { (mid, label) ->
                "$label${if (finalDone[mid] == true) "✓" else "✗"}"
            }
            val status = if (MISSIONS.keys.all { finalDone[it] == true }) "success" else "warn"
            results.add(TaskResult("米游币社区任务", status,
                parts.joinToString("，") + "；米游币 $before→$after (+${after - before})"))
        } catch (e: Exception) {
            results.add(TaskResult("米游币社区任务", "warn", "状态汇总失败: ${e.message}"))
        }
        return results
    }
}
