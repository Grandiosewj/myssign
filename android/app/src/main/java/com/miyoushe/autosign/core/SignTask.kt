package com.miyoushe.autosign.core

import org.json.JSONObject

/** 游戏每日签到任务（与桌面版 tasks/games.py 对齐）。 */
object SignTask {

    data class Role(val uid: String, val region: String, val nickname: String)

    private val DEAD = setOf(10035, 5003, 10041, 1034)

    fun roles(cookie: String, game: GameDef): List<Role> {
        val resp = Http.get(Games.BINDING,
            headers = mapOf("User-Agent" to Games.UA_WEB,
                            "Referer" to "https://webstatic.mihoyo.com/",
                            "Cookie" to cookie),
            params = mapOf("game_biz" to game.biz, "lang" to "zh-cn"))
        if (resp.json.retcode() != 0)
            throw ApiException("获取${game.name}角色失败: ${resp.json.message()}")
        val list = resp.json.dataObj()?.optJSONArray("list") ?: return emptyList()
        val out = mutableListOf<Role>()
        for (i in 0 until list.length()) {
            val o = list.optJSONObject(i) ?: continue
            out.add(Role(o.optString("game_uid"), o.optString("region"),
                         o.optString("nickname")))
        }
        return out
    }

    fun signInfo(cookie: String, game: GameDef, uid: String, region: String): JSONObject {
        val headers = mutableMapOf("User-Agent" to Games.UA_WEB,
                                   "Referer" to "https://webstatic.mihoyo.com/",
                                   "Cookie" to cookie)
        if (game.signgame.isNotEmpty()) headers["x-rpc-signgame"] = game.signgame
        val resp = Http.get(game.base + game.infoPath, headers,
            params = mapOf("act_id" to game.actId, "lang" to "zh-cn",
                           "region" to region, "uid" to uid))
        if (resp.json.retcode() != 0)
            throw ApiException("查询${game.name}签到信息失败: ${resp.json.message()}")
        return resp.json.dataObj() ?: JSONObject()
    }

    fun rewards(game: GameDef): List<JSONObject> {
        val resp = Http.get(game.base + game.homePath,
            headers = mapOf("User-Agent" to Games.UA_WEB),
            params = mapOf("act_id" to game.actId, "lang" to "zh-cn"))
        val arr = resp.json.dataObj()?.optJSONArray("awards") ?: return emptyList()
        return (0 until arr.length()).mapNotNull { arr.optJSONObject(it) }
    }

    fun sign(cookie: String, game: GameDef, uid: String, region: String,
             deviceId: String, deviceFp: String): JSONObject {
        val body = Ds.dumps(mapOf("act_id" to game.actId, "region" to region,
                                  "uid" to uid, "lang" to "zh-cn"))
        val url = game.base + game.signPath
        val headers = mutableMapOf(
            "User-Agent" to Games.UA_WEB,
            "x-rpc-app_version" to "2.102.1",
            "x-rpc-client_type" to "5",
            "X-Requested-With" to "com.mihoyo.hyperion",
            "Referer" to "https://webstatic.mihoyo.com/",
            "Origin" to "https://webstatic.mihoyo.com/",
            "Content-Type" to "application/json",
            "x-rpc-device_id" to deviceId,
            "x-rpc-device_fp" to deviceFp,
            "DS" to Ds.dsOld(Ds.SALT_LK2),
            "Cookie" to cookie,
        )
        if (game.signgame.isNotEmpty()) headers["x-rpc-signgame"] = game.signgame
        var resp = Http.post(url, body, headers, allowRetry = false)
        // 风控死码：换极简头重试一次
        if (resp.json.retcode() in DEAD) {
            val min = mutableMapOf("Content-Type" to "application/json", "Cookie" to cookie)
            if (game.signgame.isNotEmpty()) min["x-rpc-signgame"] = game.signgame
            resp = Http.post(url, body, min, allowRetry = false)
        }
        return resp.json
    }

    fun run(cookie: String, enabled: Set<String>,
            log: (String) -> Unit): List<TaskResult> {
        val results = mutableListOf<TaskResult>()
        val deviceId = java.util.UUID.randomUUID().toString().lowercase()
        val deviceFp = (1..13).joinToString("") {
            "0123456789abcdef".random().toString()
        }
        for (game in Games.ALL) {
            if (game.key !in enabled) continue
            try {
                val roles = roles(cookie, game)
                if (roles.isEmpty()) {
                    results.add(TaskResult("${game.name}签到", "skip", "未绑定角色"))
                    continue
                }
                for (role in roles) {
                    val task = "${game.name}签到 (${role.nickname})"
                    val info = signInfo(cookie, game, role.uid, role.region)
                    val isSign = info.optBoolean("is_sign", false)
                    val total = info.optInt("total_sign_day", 0)
                    if (isSign) {
                        results.add(TaskResult(task, "skip", "今日已签到（累计 $total 天）"))
                        continue
                    }
                    val resp = sign(cookie, game, role.uid, role.region, deviceId, deviceFp)
                    val rc = resp.retcode()
                    val data = resp.dataObj()
                    if (data != null && data.optString("gt").isNotEmpty()) {
                        results.add(TaskResult(task, "error", "触发风控验证码，请先手动签到一次"))
                        continue
                    }
                    if (rc == 0 || rc == -5003) {
                        val newTotal = total + if (rc == 0) 1 else 0
                        var detail = "签到成功，累计 $newTotal 天"
                        if (rc == 0) {
                            val aw = rewards(game)
                            if (aw.isNotEmpty() && newTotal > 0) {
                                val r = aw[minOf(newTotal, aw.size) - 1]
                                detail += "，奖励：${r.optString("name")}×${r.opt("cnt")}"
                            }
                        }
                        results.add(TaskResult(task, "success", detail))
                    } else {
                        results.add(TaskResult(task, "error",
                                               "签到失败: retcode=$rc ${resp.message()}"))
                    }
                }
            } catch (e: TaskCancelled) { throw e
            } catch (e: Exception) {
                log("${game.name}签到异常: ${e.message}")
                results.add(TaskResult("${game.name}签到", "error", "异常: ${e.message}"))
            }
        }
        return results
    }
}
