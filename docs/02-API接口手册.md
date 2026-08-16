# 米游社自动签到助手 —— API 接口手册

> 接口细节以 2025 年仍维护的开源实现（gsuid_core / genshinhelper2 /
> AutoLiver）交叉验证为准。官方接口无公开文档且会调整，若失效请先检查
> `games.json` 中的 act_id 与路径。

---

## 1. 通用约定

### 1.1 域名

| 用途 | 域名 |
|---|---|
| 游戏签到 / 角色绑定 | `https://api-takumi.mihoyo.com` |
| 米游币任务 | `https://bbs-api.mihoyo.com` |
| 设备指纹 | `https://public-data-api.mihoyo.com` |
| Cookie 换发 | `https://passport-api.mihoyo.com` |

### 1.2 响应结构

```json
{"retcode": 0, "message": "OK", "data": {...}}
```

`retcode=0` 为成功；`retcode=-5003` 表示"今日已签到"。

---

## 2. DS 签名算法

DS 头格式 `"{t},{r},{md5}"`。

### 2.1 盐值表

| 盐值 | 客户端 | 式样 | 用途（本项目） |
|---|---|---|---|
| `yBh10ikxtLPoIhgwgPZSv5dmfaOTSJ6a` (LK2) | 米游社 Web | 旧式 | 游戏签到 POST |
| `lX8m5VO5at5JG7hR8hzqFwzyL5aB1tYo` (K2) | 米游社 Web | 旧式 | 备用 |
| `YVEIkzDFNHLeKXLxzqCA9TzxCpWwbIbk` | 旧版 Web | 旧式 | 旧 bbs_sign_reward（保留） |
| `n0KjuIrKgLHh08LWSCYP0WXlVXaYvV64` | Android | 旧式 | 米游币任务查询类接口 |
| `t0qEgfub6cvueAPgR5m9aQWWVciEer7v` | Android | 新式(带 body) | 米游社打卡 signIn |
| `xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs` | Web | 新式(带 body) | record 系（保留） |
| `QVu5OdwEWxkq9ygpYBgDprR5tI471HWQ` | 米游社 App 2.81.1 | 旧式 | 扫码登录 / 令牌接口（DS1） |
| `6cqshh5dhw73bzxn20oexa9k516chk7s` | 国际服 | 旧式 | HoYoLAB（预留） |

### 2.2 算法

```
旧式:  md5("salt={salt}&t={t}&r={r}")                       r = 6位随机字符
新式:  md5("salt={salt}&t={t}&r={r}&b={body_json}&q={query}") r = 100001~200000 随机数
```

> 注意：body 的 JSON 序列化必须与 Android 端一致——Python `json.dumps`
> 默认分隔符（含空格）恰好与上游一致，**不要**改成 `separators=(',',':')`。

### 2.3 伪代码

```python
import hashlib, json, random, string, time

def ds_old(salt):
    t = str(int(time.time()))
    r = "".join(random.sample(string.ascii_lowercase + string.digits, 6))
    c = hashlib.md5(f"salt={salt}&t={t}&r={r}".encode()).hexdigest()
    return f"{t},{r},{c}"

def ds_new(salt, body=None, query=""):
    t = str(int(time.time()))
    r = str(random.randint(100001, 200000))
    b = json.dumps(body) if body else ""
    c = hashlib.md5(f"salt={salt}&t={t}&r={r}&b={b}&q={query}".encode()).hexdigest()
    return f"{t},{r},{c}"
```

---

## 3. 游戏每日签到（F1）

### 3.1 游戏参数表（国服）

| 游戏 | game_biz | act_id | region | signgame | 签到路径 |
|---|---|---|---|---|---|
| 原神 | hk4e_cn | e202311201442471 | cn_gf01 | hk4e | /event/luna/sign |
| 星穹铁道 | hkrpg_cn | e202304121516551 | prod_gf_cn | （空） | /event/luna/sign |
| 崩坏3 | bh3_cn | e202306201626331 | pc01 | （空） | /event/luna/sign |
| 未定事件簿 | nxx_cn | e202202251749321 | cn_prod_gf01 | （空） | /event/luna/sign |
| 绝区零 | nap_cn | e202406242138391 | prod_gf_cn | zzz | /event/luna/zzz/sign |

### 3.2 角色列表（获取 UID/区服）

```
GET /binding/api/getUserGameRolesByCookie?game_biz={game_biz}&lang=zh-cn
Host: api-takumi.mihoyo.com
Cookie: {account_id=...; cookie_token=...; ltoken=...; ...}
User-Agent: Mozilla/5.0 (Linux; Android 13; PHK110 ...) miHoYoBBS/2.102.1
Referer: https://webstatic.mihoyo.com/
```

响应：`data.list[]`，每项含 `game_uid` / `region` / `nickname` / `level`。

### 3.3 查询签到状态

```
GET /event/luna/info?act_id={act_id}&lang=zh-cn&region={region}&uid={uid}
    （绝区零: /event/luna/zzz/info）
Cookie: ...
x-rpc-signgame: {signgame}   # 可为空
```

响应：`data.is_sign`（今日是否已签）、`data.total_sign_day`（累计天数）。

### 3.4 执行签到

```
POST /event/luna/sign        （绝区零: /event/luna/zzz/sign）
Content-Type: application/json

请求体: {"act_id": "...", "region": "...", "uid": "...", "lang": "zh-cn"}

请求头（完整风控头）:
Cookie: ...
x-rpc-app_version: 2.102.1
x-rpc-client_type: 5
X-Requested-With: com.mihoyo.hyperion
x-rpc-device_id: {device_id}
x-rpc-device_fp: {device_fp}
x-rpc-signgame: {signgame}
DS: {LK2 旧式}
Referer: https://webstatic.mihoyo.com/
Origin: https://webstatic.mihoyo.com/
User-Agent: Mozilla/5.0 (Linux; Android 13; PHK110 ...) miHoYoBBS/2.102.1
```

兜底策略：若 retcode ∈ {10035, 5003, 10041, 1034}（风控死码），仅保留
`Cookie + x-rpc-signgame + Content-Type` 重试一次（AutoLiver 经验）。

响应码：

| retcode | 含义 | 处理 |
|---|---|---|
| 0 | 签到成功 | success |
| -5003 | 今日已签到 | skip |
| -100 | 未登录 / Cookie 失效 | error，提示重新获取 Cookie |
| data.gt 非空 | 触发人机验证 | error，提示手动签到一次后再用 |

### 3.5 今日奖励

```
GET /event/luna/home?act_id={act_id}&lang=zh-cn
```
响应：`data.awards[]`（按签到天数递增排列），第 N 天奖励为
`awards[累计天数-1]`。

---

## 4. 设备指纹（device_fp）

```
POST https://public-data-api.mihoyo.com/device-fp/api/getFp
Content-Type: application/json

{
  "device_id": "{16位hex}",
  "seed_id": "{uuid4}",
  "platform": "2",
  "seed_time": "{毫秒时间戳}",
  "ext_fields": "{手机环境JSON字符串}",
  "app_name": "bbs_cn",
  "bbs_device_id": "{device_id}",
  "device_fp": "{13位hex占位}"
}
```

响应：`data.code=200` 时取 `data.device_fp`（13 位十六进制）。
调用失败时用随机 13 位十六进制兜底，仍可签到（极少数情况触发新设备验证）。

---

## 5. 米游币社区任务（F2）

> 2026 年新版接口族（`bbs-api.miyoushe.com`，支持 cookie_token_v2 登录态，
> 与米游社网页版一致）。写接口强制要求 `x-rpc-device_id`、`x-rpc-device_fp`、
> `x-rpc-client_type: 5`、`x-rpc-app_version: 2.102.1`、`DS`(LK2 盐)。
> 旧的 `apihub/sapi/*` 接口族在 v2 凭证下返回 -100（登录失效），已弃用。

### 5.1 任务清单与状态

```
GET /apihub/api/getMissions          → missions[]: {id,name,threshold,points,mission_key}
GET /apihub/api/getUserMissionsState → states[]: {mission_id,is_get_award,...}, total_points
GET /apihub/api/querySignInStatus    → {is_signed}
```

每日任务：58 打卡(30)、59 浏览3帖(20)、60 点赞5帖(30)、61 分享(10)；
一次性任务：62 绑定游戏角色、64 修改个性签名。

### 5.2 任务动作

```
GET  /painter/wapi/getRecentForumPostList?forum_id=26&is_hot=false&page_size=20&sort_type=1
GET  /post/wapi/getPostFull?post_id={id}                     # 浏览（mission 59）
POST /apihub/api/upvotePost  {"post_id":"...","is_cancel":false}  # 点赞（mission 60）
GET  /apihub/api/getShareConf?entity_type=1&entity_id={id}   # 分享（mission 61）
```

### 5.3 打卡（mission 58，讨论区签到：原神-酒馆/星穹-候车室/崩坏3-甲板/绝区零-咖啡馆）

```
POST /apihub/app/api/signIn  {"gids": "<游戏ID>"}
```

- 认证：App 系接口，需要 **stoken 登录态**（手机验证码登录可取得），
  Cookie 携带 `stuid + stoken + mid`；网页 v2 凭证会被拒（-100）；
- 请求头（Android 风格）：client_type=2、x-rpc-app_version=2.36.1、
  x-rpc-channel=miyousheluodi、x-rpc-device_id=uuid3(cookie)、
  DS=Android 新式（盐 t0qEgfub…，body={"gids": gid}）；
- `gids` 游戏映射：1=崩坏3、2=原神、4=未定事件簿、6=星穹铁道、8=绝区零；
- 返回码：0 打卡成功；-5003/-500 今日已打卡；-100 登录态无效（缺 stoken）。

> 实测（2026）：手机号登录取得的 stoken_v2 可直接打卡，mission 58
> 即时入账（+30 米游币）；gids=1/2/4/6/8 依次打卡全部返回 0。

---

## 6. Cookie 换发（stoken → cookie_token）

Cookie 缺 `cookie_token` 但含 `stoken` 时自动调用：

```
GET https://passport-api.mihoyo.com/account/auth/api/getCookieAccountInfoBySToken
    ?stoken={stoken}&uid={account_id}
Cookie: stuid={account_id};stoken={stoken};mid={mid}
```

响应 `data.cookie_token` 即新凭证，拼回原 Cookie（保留 ltoken/login_ticket
等字段）后落盘。此机制让 stoken 类 Cookie 一次粘贴即可长期使用。

---

## 7. 扫码登录

### 7.1 主流程：passport 网页扫码（v2 凭证，推荐）

1. `POST https://passport-api.miyoushe.com/account/ma-cn-passport/web/createQRLogin`
   （请求头：`x-rpc-app_id: bll8iq97cem8`、`x-rpc-device_id: <uuid>`，
    `x-rpc-client_type: 4`，body 为空）
   → `data.url`（二维码内容，如 `user.mihoyo.com/login-platform/mobile.html
   ?tk=...&token_types=4#/login/qr`）、`data.ticket`
2. 用户用米游社 App 扫一扫 → 手机上确认登录
3. 轮询 `POST .../web/queryQRLoginStatus {"ticket"}`：
   `status`: Created / Scanned / Confirmed；-3501 过期、-3505 用户取消
4. 确认后从**响应头 Set-Cookie** 取得登录凭证：
   `account_id(_v2)、mid、ltoken_v2、ltuid_v2、ltmid_v2、cookie_token_v2`
   （均为 v2 世代令牌），拼成 Cookie 落盘，无 game_token 转换链。

> 说明：老版 panda 扫码（hk4e-sdk）确认后返回 `is_v2_token:true` 的 v2
> GameToken，旧兑换接口 getTokenByGameToken 返回 -5300（请升级应用版本），
> 已无法使用，故以 passport 网页扫码为主流程。

### 7.2 兼容流程：panda 扫码 + GameToken 转换链（仅 v1 令牌，已弃用）

```
POST hk4e-sdk.mihoyo.com/hk4e_cn/combo/panda/qrcode/fetch {"app_id":"8","device":uuid}
POST .../qrcode/query {"app_id","device","ticket"}   → Confirmed 时 raw={"uid","token"}
① POST api-takumi.mihoyo.com/account/ma-cn-session/app/getTokenByGameToken
   {"account_id", "game_token"} → SToken（缺 x-rpc-app_id 返回 -3005）
② GET  api-takumi.mihoyo.com/auth/api/getCookieAccountInfoBySToken
      ?stoken=..&uid=.. → cookie_token
③ GET  passport-api.mihoyo.com/account/auth/api/getLTokenBySToken
      ?stoken=..&uid=.. → ltoken
```

## 8. 手机验证码登录（SToken 取得）

打卡等 App 系接口需要 stoken，通过手机验证码登录取得：

```
① POST https://passport-api.mihoyo.com/account/ma-cn-verifier/verifier/createLoginCaptcha
   请求体: {"area_code": RSA("+86"), "mobile": RSA(手机号)}   → 发送短信验证码
   请求头: App 客户端头（app_id=bll8iq97cem8、client_type=2、DS1 盐 QVu5Odw…）

② POST https://passport-api.mihoyo.com/account/ma-cn-passport/app/loginByMobileCaptcha
   请求体: {"area_code": RSA, "mobile": RSA,
           "action_type": "login_by_mobile_captcha", "captcha": 验证码}
   响应:   data.token.token = SToken(v1/v2)、data.user_info.mid、data.login_ticket

③ 派生凭证：
   GET  api-takumi.mihoyo.com/auth/api/getCookieAccountInfoBySToken
        ?stoken=..&uid=.. （Cookie: stuid/mid/stoken） → cookie_token
   GET  passport-api.mihoyo.com/account/auth/api/getLTokenBySToken
        ?stoken=..&uid=.. → ltoken
```

RSA 公钥为米游社 App 内置公钥（PKCS1v15 加密手机号/区号，公钥见
`core/smslogin.py`）。最终 Cookie 含 stoken(+cookie_token/ltoken)，
与扫码凭证（v2 网页凭证）属同一账号时，程序运行时自动合并互补。

## 9. 常见错误码速查

| retcode | 含义 | 建议 |
|---|---|---|
| 0 | 成功 | — |
| -5003 | 已签到 | 无需处理 |
| -100 | 登录态失效 | 重新登录米游社并复制新 Cookie |
| 10001 | Cookie 校验失败 | 同上 |
| 1034 / 10035 / 10041 | 风控拦截 | 稍后重试；仍失败请手动签到一次 |
| -502 | 请求头/风控不匹配 | 检查 app_version、DS 盐值是否已更新 |
| -106 | 登录二维码已过期 | 重新生成二维码 |
| -3005 | 未传 x-rpc-app_id 请求头 | 令牌接口需携带 App 客户端头 |
