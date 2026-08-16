# 米游社自动签到助手（Miyoushe_Autosign）

Windows 桌面应用：**扫码/手机号登录米游社**，自动完成**游戏每日签到**与
**米游币社区任务**（打卡 / 浏览 / 点赞 / 分享），并提供**配置驱动的活动
打卡框架**。

![平台](https://img.shields.io/badge/平台-Windows%2010%2F11-blue)
![语言](https://img.shields.io/badge/Python-3.11%2B-3776ab)
![许可](https://img.shields.io/badge/License-MIT-green)
![版本](https://img.shields.io/badge/版本-v1.3.4-3f7bf6)

## ✨ 功能特性

- **游戏每日签到**：原神 / 崩坏：星穹铁道 / 崩坏3 / 未定事件簿 / 绝区零
  （自动识别账号下所有角色，领取当日奖励并显示奖励内容）
- **社区打卡**：原神-酒馆 / 星穹-候车室 / 崩坏3-甲板 / 绝区零-咖啡馆，
  依次自动打卡入账米游币
- **米游币任务**：浏览帖子 / 点赞 / 分享（可选「全部版块」遍历五个讨论区）
- **双登录方式**：
  - 米游社 App **扫码登录**（官方通行证通道，v2 凭证，负责游戏签到）
  - **手机验证码登录**（官方短信通道，取得 stoken，负责社区打卡）
  - 同一账号的凭证**运行时自动合并互补**，两种方式各登录一次即可全功能
- **活动打卡框架**：JSON 配置驱动（`resources/activities.json`），
  官方新增活动只需改配置、无需改代码
- **自动化体验**：每日定时执行、开机自启、托盘常驻、多账号依次执行；
  任务卡顿可点「终止」（优雅取消 + 8 秒强杀兜底）
- **主题系统**：6 套米哈游游戏风格主题（配色 + 程序化游戏背景 + 游戏风
  字体三合一），支持自定义配色与自定义背景图
- **安全**：Cookie 使用 Windows DPAPI 加密存储于本机，无任何第三方服务器
- **命令行版**：`MysSign-cli.exe` 可配合 Windows 任务计划使用

## 📸 界面截图

| 任务页（米游社主题） | 任务页（星穹铁道主题） | 外观页（绝区零主题） |
|:---:|:---:|:---:|
| ![任务页](docs/screenshots/01-任务页.png) | ![星穹](docs/screenshots/03-任务页-星穹.png) | ![外观](docs/screenshots/02-外观-绝区零.png) |

## 🚀 快速开始

### 方式一：安装包（推荐）

1. 在 [Releases](../../releases) 下载 `米游社签到助手-Setup-*.exe` 安装；
2. 启动后点 **「扫码登录」**（米游社 App 扫一扫确认）+ **「手机号登录」**
   （收验证码登录）各做一次；
3. 勾选要签到的游戏与任务，点 **「立即执行」**；在「定时设置」开启每日自动执行。

详细图文说明见 [docs/03-用户使用手册.md](docs/03-用户使用手册.md)。

### 方式二：从源码运行

```powershell
git clone <本仓库地址>
cd Miyoushe_Autosign
pip install -r requirements.txt

# 运行测试（无需真实账号，全程走本地 Mock 服务器）
python -m unittest discover -s src/tests -t src

# 启动 GUI（或双击 启动助手.bat）
$env:PYTHONPATH = "src"
python -m myssign
```

### 方式三：命令行

```powershell
python -m myssign qrlogin                       # 扫码登录
python -m myssign smscode 13800138000           # 发送短信验证码
python -m myssign smslogin 13800138000 123456   # 验证码登录
python -m myssign run --account 主账号          # 立即执行全部任务
python -m myssign validate "完整Cookie"         # 校验 Cookie
```

## 🛠 构建安装包

```powershell
# 依赖：pip install pyinstaller pillow rsa requests PySide6 qrcode + Inno Setup 6
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
# 产物：dist\MysSign\MysSign.exe、dist\MysSign-cli\MysSign-cli.exe、
#       dist\米游社签到助手-Setup-<版本>.exe
```

## 📁 项目结构

```
├── src/myssign/            # 源码
│   ├── core/               # 基础层：DS签名/客户端/设备指纹/登录(扫码+短信)/配置
│   ├── tasks/              # 任务层：游戏签到/米游币任务/活动打卡
│   ├── themes.py           # 主题系统（调色板+字体+背景风格）
│   ├── backgrounds.py      # 程序化游戏背景绘制
│   ├── app.py              # GUI（PySide6）
│   └── cli.py              # 命令行
├── src/tests/              # 单元测试 + Mock 服务器端到端测试（53 项）
├── docs/                   # 设计方案 / API 手册 / 用户手册 / 更新日志 / 截图
├── packaging/              # 图标生成 / PyInstaller / Inno Setup 脚本
└── dist/                   # 构建产物（不入库，随 Release 发布）
```

## 📖 文档

- [设计方案](docs/01-设计方案.md) —— 架构 / 技术选型 / 安全 / 风控 / 终止与主题设计
- [API 接口手册](docs/02-API接口手册.md) —— 全部接口 / DS 签名 / 错误码
- [用户使用手册](docs/03-用户使用手册.md) —— 安装 / 登录 / 使用 / 常见问题
- [更新日志](docs/CHANGELOG.md) —— 每个版本的改动记录

## ⚠️ 免责声明

- 本工具仅自动领取**你本人账号**的登录奖励，不修改游戏数据，不在社区自动发帖/评论；
- 自动化行为可能违反米哈游《用户协议》，存在账号被风控限制的**理论风险**，
  请自行评估后使用；因使用本工具造成的任何损失开发者不承担责任；
- 项目仅供学习交流，接口随官方调整可能失效，届时请更新
  `resources/games.json` / `activities.json` 中的参数；
- 米哈游旗下游戏名称、米游社/米游姬等商标与形象归米哈游所有；本项目的
  图标为原创简化 Q 版致敬造型，内置字体为开源字体「得意黑 Smiley Sans」
  （OFL 协议）。

## 🙏 参考与致谢

接口实现细节交叉验证自以下开源项目：

- [Genshin-bots/gsuid_core](https://github.com/Genshin-bots/gsuid_core)
- [y1ndan/genshinhelper2](https://github.com/y1ndan/genshinhelper2)
- [tuotuooo/AutoLiver](https://github.com/tuotuooo/AutoLiver)
- [starudream/miyoushe-task](https://github.com/starudream/miyoushe-task)
- [UIGF-org/mihoyo-api-collect](https://github.com/DrAugus/mihoyo-api-collect)
- 字体：[atelier-anchor/smiley-sans（得意黑）](https://github.com/atelier-anchor/smiley-sans)

## 📄 许可证

[MIT](LICENSE)
