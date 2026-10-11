package com.miyoushe.autosign.core

/** 任务编排（与桌面版 runner.py 对齐：凭证合并 + 串行执行）。 */
object Runner {

    fun run(cookie: String, allCookies: List<String>, enabledGames: Set<String>,
            doBbs: Boolean, forumId: Int,
            doSign: Boolean, doView: Boolean, doUpvote: Boolean, doShare: Boolean,
            activities: List<ActivityTask.ActivityDef>,
            log: (String) -> Unit,
            onCaptcha: ((String) -> String?)? = null): List<TaskResult> {
        val merged = Cookie.mergeSameUid(cookie, allCookies.filter { it != cookie })
        val results = mutableListOf<TaskResult>()
        log("开始游戏每日签到…")
        results.addAll(SignTask.run(merged, enabledGames, onCaptcha, log))
        if (doBbs) {
            log("开始米游币社区任务…")
            results.addAll(BbsTask.run(merged, enabledGames, forumId,
                                       doSign, doView, doUpvote, doShare, log))
        }
        results.addAll(ActivityTask.run(merged, activities, log))
        return results
    }

    fun summarize(results: List<TaskResult>): String {
        val ok = results.count { it.status == "success" }
        val skip = results.count { it.status == "skip" }
        val bad = results.size - ok - skip
        return "共 ${results.size} 项：成功 $ok，跳过 $skip，异常 $bad"
    }
}
