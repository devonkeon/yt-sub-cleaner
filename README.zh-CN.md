# yt-sub-cleaner

用不消耗 API 配额的公开 Atom RSS 批量体检 YouTube 订阅，在本地网页里快速筛查，再按每日免费配额分批退订。

[English](README.md) | [简体中文](README.zh-CN.md)

![yt-sub-cleaner 演示](docs/demo.gif)

## 为什么要做这个工具

我的账号多年下来攒了 800 多个订阅，其中几百个频道早就注销、长期停更，或者彻底转成了 Shorts 刷屏。YouTube 网页端没有批量清理视图，只能一个一个点进去退订。

直接调 YouTube Data API 也会撞上配额墙：免费版每天只有 10,000 units，而每次 `subscriptions.delete` 就要扣 50 units，每天最多删 200 个。程序默认按每次 190 个封顶，给拉取列表留出余量。

所以 API 配额只花在两处：一次性拉取订阅列表，和最后的退订。中间的检查都走公开 RSS 和本地文件：

1. 用 YouTube API 拉一次完整订阅列表，并顺带保存 JSON/CSV 备份。
2. 并发拉取每个频道的公开 Atom RSS（`https://www.youtube.com/feeds/videos.xml?channel_id=...`），零配额统计停更天数和 Shorts 占比。
3. 可选把 Google Takeout 的 `watch-history.json` 放进 `./data/`，交叉对比近 1 年观看次数。
4. 生成本地单文件 `review.html`，用 `J`/`K`/`D`/`S` 快捷键筛完后导出 `to_unsubscribe.json`。
5. 先跑 `yt-sub-cleaner unsubscribe` 做 dry-run 预览，再用 `--apply` 按每天 190 个上限分天执行，每退订一个立即写入 `data/unsubscribe_progress.json` 以便次日断点续跑。

## 免凭据试用（虚构数据）

不需要申请任何 Google 凭据，可以直接用内置的 120 个虚构频道体验看板和命令输出：

```bash
pip install git+https://github.com/devonkeon/yt-sub-cleaner.git
yt-sub-cleaner demo --open
```

这会在 `./demo_out/review.html` 生成纯本地演示看板（内嵌 SVG 头像、`UC_DEMO_*` 虚构 ID，零网络请求），并在终端打印 dry-run 预览。

## 安装

需要 Python 3.10 及以上版本。

```bash
git clone https://github.com/devonkeon/yt-sub-cleaner.git
cd yt-sub-cleaner
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

## Google Cloud OAuth 准备（免费无账单）

OAuth 凭据只保存在你自己的电脑上，走你自己的免费 Google Cloud 项目，不需要绑定结算账号或信用卡：

1. 打开 [Google Cloud Console](https://console.cloud.google.com/) 新建一个免费项目。
2. 进入 **API 和服务 -> 库**，搜索 **YouTube Data API v3** 并启用。
3. 在 **Google Auth Platform -> 目标受众** 选择 **External**、保持 **Testing** 状态，把你自己的 Google 账号邮箱加入 **Test users**。
4. 创建一个 **Desktop app（桌面应用）** 类型的 OAuth 客户端并下载 JSON。
5. 保存为 `~/.config/yt-sub-cleaner/client_secret.json`（macOS/Linux 建议 `chmod 600`）。首次运行时浏览器会弹出授权页，并在同目录自动生成 `0600` 权限的 `token.json`。

注意：Google 在 **Testing** 模式下，refresh token 大约 7 天会过期。如果跨周分批退订时遇到授权失效，删掉 `~/.config/yt-sub-cleaner/token.json` 重新授权一次即可。

## 完整使用步骤

建议在单独的工作目录运行（产物默认写入 `./data`，也可传 `--data-dir`）：

```bash
# 1. 拉取全部订阅并保存备份（首次会打开浏览器完成 OAuth 授权）
yt-sub-cleaner fetch

# 2. 并发检查公开 RSS 活跃度与 Shorts 占比（不消耗 API 配额）
yt-sub-cleaner check-rss

# 3. 可选：把 Google Takeout 导出的 watch-history.json 放进 ./data/ 后再分类
yt-sub-cleaner classify

# 4. 生成本地交互看板 review.html
yt-sub-cleaner review
```

用浏览器打开 `review.html`：

- 可按分类标签（`死号/404`、`停更≥1年`、`1年0观看`、`Shorts刷屏`、`半年~1年未更`、`活跃/其他`、`常看保底`）、主题或关键词筛选。
- 支持键盘操作：`J` / `K` 下一条/上一条，`D` 切换退订，`S` 标记保留（保存在浏览器 `localStorage`）。
- 筛完点击 **导出 to_unsubscribe.json**，并放到 `./data/to_unsubscribe.json`。

执行退订：

```bash
# dry-run 预览下一批退订清单与配额消耗
yt-sub-cleaner unsubscribe

# 按每日 190 个上限执行退订（约消耗 9,500 / 10,000 units）
yt-sub-cleaner unsubscribe --apply --limit 190

# 可选：按分类、语言、订阅量级统计保留率
yt-sub-cleaner stats
```

如果待退订超过 190 个，等太平洋时间午夜配额重置后再次运行 `--apply` 即可；如果同一天刚跑过 `fetch`，建议把 `--limit` 略调低（如 `180`）以免顶满 10,000 配额。需要定时每日自动执行时，可生成显式绑定路径的模板配置：

```bash
yt-sub-cleaner schedule --format launchd
yt-sub-cleaner schedule --format cron
```

## 安全机制

- **不会悄悄删订阅**：只有导出了 `to_unsubscribe.json` 且显式加上 `--apply`，才会真正退订。`--apply` 不会回退读取 `~/Downloads` 里的旧清单，也会核对 `subs_raw.json` 防止跨账号误删。
- **妥善保管 `./data/`**：`data/` 下包含你的完整订阅记录、可选的 `watch-history.json` 观看历史与进度文件，请勿提交到公开仓库或打包发给别人。

## 局限性与边界

- **每日 190 个默认上限**：YouTube Data API v3 免费版每天 10,000 units，每次退订消耗 50 units（理论上限 200/天，默认 190/天）。
- **RSS 条数与 Shorts 启发式判断**：YouTube 公开 Atom RSS 仅返回最近 15 个视频。`shorts_ratio` 仅基于这 15 条里的 `/shorts/` 链接和 `#short` 标签做启发式估算，可能会漏判或误判。
- **真实数据看板会请求头像图片**：`review.html` 的脚本与订阅数据都在本地运行，但查看真实订阅时，浏览器会通过 HTTPS 从 YouTube CDN（`yt3.ggpht.com` / `yt3.googleusercontent.com`）加载频道头像；`demo` 模式使用内嵌 SVG 头像，全程零联网请求。
- **观看记录依赖 Takeout**：YouTube API 不提供个人观看历史接口；如需区分“活跃但从不看”的频道，需从 [Google Takeout](https://takeout.google.com/) 导出 `watch-history.json` 放进 `./data/`。
- **需要自建个人 OAuth**：因 Google 对读写订阅权限的第三方应用审核严格，工具采用个人桌面端 Testing 模式 OAuth 客户端。

## 开发与测试

```bash
pip install -e ".[dev]"
pytest -v
```

## 开源协议

MIT，详见 [LICENSE](LICENSE)。
