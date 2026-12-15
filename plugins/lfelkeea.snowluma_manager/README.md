# SnowLuma 管理器

一站式管理本机的 SnowLuma：自动扫描已有的实例，显示版本、WebUI 端口和绑定的 QQ 账号；下载最新发行包到桌宠目录；一键更新旧实例（保留 `config`、`data` 和日志）；启动、停止实例并回收端口；直接打开对应实例的 WebUI 页面。

插件本身不包含 SnowLuma。下载功能从 GitHub 上仍在维护的归档仓库获取官方发行包，安装位置由你决定。

## 需要什么

- Windows 10 / 11
- 桌宠 1.4.1 或更高版本（需要右键菜单与插件设置界面）
- 完整版发行包自带 `node.exe`，不需要额外装 Node.js；轻量版需要系统里已有 Node.js 24 或更高版本

## 安装

1. 解压 `lfelkeea.snowluma_manager-1.0.1.zip`。
2. 解压得到 `lfelkeea.snowluma_manager` 文件夹，整个放进桌宠的插件目录。
   - 右键桌宠 →「插件管理」→「打开插件目录」，或手动放到 `data/plugins/`。
3. 回到插件管理，点「重新扫描」，勾选「SnowLuma 管理器」启用。
4. 右键桌宠，在「看看屏幕，说句话」下面会多出「SnowLuma 管理」；插件卡片上也有「设置」按钮，打开的也是同一个面板。

## 面板能做什么

### 扫描实例

打开面板后会自动扫描这些位置，并持续刷新运行状态：

- 面板里手动添加过的实例路径；
- 桌宠目录下的 `data/snowluma`（「下载最新版到桌宠目录」的默认位置）；
- 本机常见位置：`D:\SnowLuma`、`C:\SnowLuma`、用户目录、桌面、下载目录下的 `SnowLuma`；
- QQ 桥接插件设置里填过的 SnowLuma 路径；
- 正在运行的 SnowLuma 进程所在目录（反查得到，即使不在上面的位置里也能发现）。

判定一个目录是不是 SnowLuma 实例：里面必须有 `index.mjs`，并且至少还有 `release.json`、`launch.bat`、`package.json` 之一。随便一个 Node 项目不会被误认为 SnowLuma。

### 下载

顶部选「完整版（内置 Node.js）」或「轻量版（需要系统 Node 24+）」，点「下载最新版到桌宠目录」，发行包会下载并解压到 `data/snowluma/`。下载源可以在设置里指定，默认自动尝试直连和几个公共镜像。

发行包会先缓存在插件的 `packages/` 目录，安装完成后只保留最新一份，旧包自动清理。下载时会核对发行包附带的 `checksums.sha256`，哈希不一致的包不会被安装。

### 更新

实例卡片上出现「更新到 x.y.z」按钮时，说明有更新的版本：

1. 如果实例正在运行，会先停止它（会弹出确认框）；
2. 下载新版本并校验；
3. 把旧版本的程序文件备份到实例目录下的 `.snowluma-backup/<时间戳>/`；
4. 只替换发行包里列出的程序文件，`config/`、`data/`、`logs/`、`launch.log`、`node.exe` 原样保留——账号配置和聊天数据不会丢。

更新完成后可以从备份目录手动回滚。备份可以在设置里关掉，但不建议。

### 启动 / 停止

- 启动：用实例自带的 `node.exe`（没有就用系统的 `node`）运行 `index.mjs`，窗口隐藏，输出写到插件的 `logs/` 目录。启动后等待 WebUI 端口就绪，就绪后卡片会显示「运行中 · PID xxx」。
- 停止：按「进程命令行里的脚本在本实例目录下」精确匹配到进程树，确认后结束，避免残留进程占着端口。

安全边界：**只认 `index.mjs` 且目录是 SnowLuma 实例的进程**。同一个 `node.exe` 映像跑着别的程序（比如各类 AI 助手）时不会被列出来，也不会被结束。

如果 QQ 桥接插件开着「自动启动 SnowLuma」，停止后它可能会把实例重新拉起来。面板会在确认框里提醒这一点。

### WebUI 与账号

- 「打开网页」用默认浏览器打开实例 `config/runtime.json` 里配置的 WebUI 地址（默认 `http://127.0.0.1:5099`）。
- 卡片默认展示离线账号信息：从 `config/onebot_<QQ号>.json` 读出 QQ 号、HTTP / WS 端口、是否配置了 accessToken、上报地址。
- 填上 WebUI 密码点「读取账号」，会登录 WebUI 拉取在线账号列表，显示昵称和在线状态。登录只在 `127.0.0.1` 上请求，密码不会写日志。
- 忘记初始密码时，点「复制日志初始密码」可以从 `launch.log` 里找出首次启动时生成的 `admin` 密码。它只在第一次启动时出现过，改过密码后就找不到了。
- 勾选「记住 WebUI 密码」后，密码会存在插件的本地存储 `data/plugins/.state/lfelkeea.snowluma_manager.json` 里（明文，仅限本机）。介意的话不要勾选。

### 其他

- 「打开目录」在资源管理器里定位实例目录。
- 「日志」打开插件为这个实例记录的 stdout 日志（仅对面板启动的实例有效）。
- 「移除路径」只是不再扫描这个目录，不会删除磁盘上的任何文件。

## 设置项

| 设置 | 说明 |
| --- | --- |
| 下载目录 | 默认 `data/snowluma`（桌宠目录下），可以改成别的空目录 |
| 下载源 | 自动 / 直连 / 5 个公共镜像 |
| 更新前备份 | 默认开启，备份到实例目录下的 `.snowluma-backup/` |
| 记住 WebUI 密码 | 默认关闭 |

## 权限

| 权限 | 用途 |
| --- | --- |
| `pet.menu` | 右键菜单「SnowLuma 管理」 |
| `pet.say` | 面板操作失败时用气泡提示（面板没开时） |
| `settings` | 读取 / 保存下载目录、下载源等设置 |
| `storage` | 保存密码记忆和面板状态 |

插件不请求 AI、截屏、模型等权限，也不会上传任何本机信息。所有网络请求只有两个用途：从 GitHub / 镜像下载发行包，以及访问本机 `127.0.0.1` 上的 SnowLuma WebUI。

## 下载来源

SnowLuma 上游仓库已停止公开，本插件从社区维护的归档仓库获取发行包：

- 仓库：[XingYunStar/snowluma](https://github.com/XingYunStar/snowluma)
- 发行页：[Releases](https://github.com/XingYunStar/snowluma/releases)

下载的是仓库发布页里的原始 `win-x64` 发行包，哈希以同页的 `checksums.sha256` 为准。插件不打包、不分发 SnowLuma 本体。

## 常见问题

**扫描不到我的实例？**
确认目录里直接有 `index.mjs`（不是多套了一层文件夹）。然后点「添加实例路径」手动指定。

**启动后一直显示「端口被占用」？**
说明有别的程序占着 WebUI 端口，或者实例已经以别的方式启动了。点「刷新」看进程列；如果是别的程序占用，去它的设置里改端口或关掉它。

**更新后打不开网页、QQ 掉线？**
先从 `.snowluma-backup/<时间戳>/` 把旧文件拷回去，回到旧版本。然后把面板里的错误信息和 `logs/` 里的输出一起反馈。

**下载总是失败？**
在设置里换一个下载源再试。部分网络环境下直连 GitHub 会超时，镜像通常更快，但镜像的可用性会变。

**轻量版启动失败？**
轻量版不带 Node.js，需要系统 `PATH` 里有 Node.js 24+。不确定的话用完整版。

## 数据在哪

- 插件设置：`data/config.json` 的 `plugins.settings.lfelkeea.snowluma_manager`
- 密码记忆：`data/plugins/.state/lfelkeea.snowluma_manager.json`
- 启动日志：`data/plugins/lfelkeea.snowluma_manager/logs/`
- 更新备份：`<实例目录>/.snowluma-backup/<时间戳>/`

## 版本

- 1.0.0：首个版本。实例扫描、下载与更新、启停、WebUI、账号读取。
- 1.0.1：修复打开面板时报 `ModuleNotFoundError`（插件目录不在 `sys.path` 时懒加载失败），
  并改为按真实宿主的 `api.settings()` 方法读取设置。
