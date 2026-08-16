package com.miyoushe.autosign.core

/** 游戏定义与登录接口（与桌面版 games.json 一致）。 */
data class GameDef(
    val key: String, val name: String, val biz: String, val actId: String,
    val region: String, val signgame: String, val base: String,
    val signPath: String, val infoPath: String, val homePath: String,
    val gids: String,
)

object Games {
    const val BINDING = "https://api-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"
    val ALL = listOf(
        GameDef("genshin", "原神", "hk4e_cn", "e202311201442471", "cn_gf01",
                "hk4e", "https://api-takumi.mihoyo.com",
                "/event/luna/sign", "/event/luna/info", "/event/luna/home", "2"),
        GameDef("starrail", "崩坏：星穹铁道", "hkrpg_cn", "e202304121516551",
                "prod_gf_cn", "", "https://api-takumi.mihoyo.com",
                "/event/luna/sign", "/event/luna/info", "/event/luna/home", "6"),
        GameDef("honkai3", "崩坏3", "bh3_cn", "e202306201626331", "pc01", "",
                "https://api-takumi.mihoyo.com",
                "/event/luna/sign", "/event/luna/info", "/event/luna/home", "1"),
        GameDef("tears", "未定事件簿", "nxx_cn", "e202202251749321", "cn_prod_gf01",
                "", "https://api-takumi.mihoyo.com",
                "/event/luna/sign", "/event/luna/info", "/event/luna/home", "4"),
        GameDef("zzz", "绝区零", "nap_cn", "e202406242138391", "prod_gf_cn", "zzz",
                "https://api-takumi.mihoyo.com",
                "/event/luna/zzz/sign", "/event/luna/zzz/info", "/event/luna/home", "8"),
    )

    fun byKey(key: String): GameDef? = ALL.find { it.key == key }

    val UA_WEB = ("Mozilla/5.0 (Linux; Android 13; PHK110 Build/SKQ1.221119.001; wv) "
                  + "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/"
                  + "126.0.6478.133 Mobile Safari/537.36 miHoYoBBS/2.102.1")
    val UA_APP = ("Mozilla/5.0 (Linux; Android 13; 22011211C Build/TP1A.220624.014; wv) "
                  + "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/104.0.5112.97 "
                  + "Mobile Safari/537.36 miHoYoBBS/2.81.1")
    val UA_DESKTOP = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      + "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
}

/** 任务执行结果。 */
data class TaskResult(val task: String, val status: String, val detail: String)
