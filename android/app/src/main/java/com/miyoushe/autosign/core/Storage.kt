package com.miyoushe.autosign.core

import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate

/** 存储：账号 / 设置（SharedPreferences）。 */
class Storage(private val prefs: android.content.SharedPreferences) {

    companion object {
        const val KEY_ACCOUNTS = "accounts"
        const val KEY_GAMES = "games"
        const val KEY_BBS = "bbs_enabled"
        const val KEY_SIGN = "bbs_sign"
        const val KEY_VIEW = "bbs_view"
        const val KEY_UPVOTE = "bbs_upvote"
        const val KEY_SHARE = "bbs_share"
        const val KEY_FORUM = "forum_id"
        const val KEY_THEME = "theme"
        const val KEY_SCHED = "scheduled"
        const val KEY_TIME = "daily_time"
    }

    data class Account(val name: String, val cookie: String)

    fun accounts(): List<Account> {
        val raw = prefs.getString(KEY_ACCOUNTS, "[]") ?: "[]"
        val arr = try { JSONArray(raw) } catch (e: Exception) { JSONArray() }
        val out = mutableListOf<Account>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            val name = o.optString("name")
            val cookie = o.optString("cookie")
            if (name.isNotEmpty() && cookie.isNotEmpty()) out.add(Account(name, cookie))
        }
        return out
    }

    fun saveAccount(name: String, cookie: String) {
        val list = accounts().toMutableList()
        val idx = list.indexOfFirst { it.name == name }
        if (idx >= 0) list[idx] = Account(name, cookie) else list.add(Account(name, cookie))
        val arr = JSONArray()
        list.forEach { arr.put(JSONObject().put("name", it.name).put("cookie", it.cookie)) }
        prefs.edit().putString(KEY_ACCOUNTS, arr.toString()).apply()
    }

    fun renameAccount(old: String, new: String): Boolean {
        val list = accounts()
        if (list.any { it.name == new }) return false
        val target = list.find { it.name == old } ?: return false
        removeAccount(old)
        saveAccount(new, target.cookie)
        return true
    }

    fun removeAccount(name: String) {
        val arr = JSONArray()
        accounts().filter { it.name != name }.forEach {
            arr.put(JSONObject().put("name", it.name).put("cookie", it.cookie))
        }
        prefs.edit().putString(KEY_ACCOUNTS, arr.toString()).apply()
    }

    fun cookieOf(name: String): String? = accounts().find { it.name == name }?.cookie

    fun allCookies(): List<String> = accounts().map { it.cookie }

    fun enabledGames(): Set<String> =
        (prefs.getString(KEY_GAMES, "genshin,starrail,honkai3,tears,zzz") ?: "")
            .split(",").filter { it.isNotBlank() }.toSet()

    fun setEnabledGames(set: Set<String>) =
        prefs.edit().putString(KEY_GAMES, set.joinToString(",")).apply()

    fun bool(key: String, def: Boolean = true) = prefs.getBoolean(key, def)
    fun setBool(key: String, v: Boolean) = prefs.edit().putBoolean(key, v).apply()
    fun forumId() = prefs.getInt(KEY_FORUM, 0)
    fun setForumId(v: Int) = prefs.edit().putInt(KEY_FORUM, v).apply()
    fun theme() = prefs.getString(KEY_THEME, "mys") ?: "mys"
    fun setTheme(v: String) = prefs.edit().putString(KEY_THEME, v).apply()
    fun scheduled() = prefs.getBoolean(KEY_SCHED, false)
    fun setScheduled(v: Boolean) = prefs.edit().putBoolean(KEY_SCHED, v).apply()
    fun dailyTime() = prefs.getString(KEY_TIME, "07:30") ?: "07:30"
    fun setDailyTime(v: String) = prefs.edit().putString(KEY_TIME, v).apply()

    fun lastRun(account: String): String =
        prefs.getString("last_$account", "") ?: ""
    fun setLastRun(account: String) =
        prefs.edit().putString("last_$account", LocalDate.now().toString()).apply()
}
