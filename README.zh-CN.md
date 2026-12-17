# yt-sub-cleaner

用零 API 配额的 Atom RSS 批量体检 YouTube 订阅，在离线本地网页里快速筛查，并按每日免费配额安全分批退订。

[English](README.md) | [简体中文](README.zh-CN.md)

![yt-sub-cleaner 演示](docs/demo.gif)

## 为什么要做这个工具

长期使用 YouTube 很容易攒下几百上千个订阅，其中大量频道早已停更、注销，或者彻底转成了 Shorts 刷屏。YouTube 网页端没有批量体检和批量退订界面，手动点几百次非常耗时。

直接写脚本调 YouTube Data API 也会撞上配额墙：免费额度每天只有 10,000 units，而每调用一次 `subscriptions.delete` 就要扣 50 units，相当于每天最多退订 200 个频道。

因此这个工具把能省的配额全部分流到离线与公开接口，只把 API 配额留给最后一步：

1. 用 YouTube API 一次性拉取完整订阅列表并顺带保存 JSON/CSV 备份。
2. 并发拉取每个频道的公开 Atom RSS（`https://www.youtube.com/feeds/videos.xml?channel_id=...`），零配额统计停更天数和 Shorts 占比。
3. 可选放入 Google Takeout 的 `watch-history.json`，交叉对比近 1 年真实观看次数。
4. 生成完全离线的单文件 `review.html`，用 `J`/`K`/`D`/`S` 快捷键筛完后导出 `to_unsubscribe.json`。
5. 先跑 `yt-sub-cleaner unsubscribe` 干跑预览，再用 `--apply` 按每天 190 个安全上限分天执行，每退订一个立即原子落盘进度。

## 5 秒免 API 体验（内置虚构示例数据）

无需申请任何 Google 凭据，可以直接用内置的 120 个虚构频道体验完整分类与看板交互：

```bash
pip install git+https://github.com/devonkeon/yt-sub-cleaner.git
yt-sub-cleaner demo --open
```

命令会在 `./demo_out/review.html` 生成纯离线交互看板（使用本地 SVG 头像和 `UC_DEMO_*` 虚构 ID），并在终端打印干跑退订预览。

## 安装

需要 Python 3.10 及以上版本。

```bash
git clone https://github.com/devonkeon/yt-sub-cleaner.git
cd yt-sub-cleaner
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Google Cloud OAuth 准备（免费无账单）

OAuth 凭据仅保存在你自己的电脑上，不需要绑定任何结算账号或信用卡：

1. 打开 [Google Cloud Console](https://console.cloud.google.com/) 新建一个免费项目。
2. 进入 **API 和服务 -> 库**，搜索 **YouTube Data API v3** 并启用。
3. 在 **Google Auth Platform** 中选择 **External**、保持 **Testing** 状态，把你自己的 Google 账号邮箱加入 **Test users**。
4. 创建一个 **Desktop app（桌面应用）** 类型的 OAuth 客户端，下载 JSON 文件。
5. 保存为 `~/.config/yt-sub-cleaner/client_secret.json`（macOS/Linux 建议执行 `chmod 600 ~/.config/yt-sub-cleaner/client_secret.json`）。

## 完整使用步骤

```bash
# 1. 拉取全部订阅并保存备份（首次会打开浏览器完成 OAuth 授权）
yt-sub-cleaner fetch

# 2. 并发检查公开 RSS 活跃度与 Shorts 占比（不消耗 API 配额）
yt-sub-cleaner check-rss

# 3. 可选：把 Google Takeout 导出的 watch-history.json 放进 ./data/ 后再分类
yt-sub-cleaner classify

# 4. 生成离线交互看板 review.html
yt-sub-cleaner review
```

用浏览器打开 `review.html`：

- 可按分类标签（`死号/404`、`停更≥1年`、`1年0观看`、`Shorts刷屏`、`半年~1年未更`、`常看保底`）、主题或关键词搜索筛选。
- 支持键盘操作：`J` / `K` 切换下一条/上一条，`D` 切换退订，`S` 标记保留（进度自动保存在浏览器 `localStorage`）。
- 筛完点击 **导出 to_unsubscribe.json**，放回 `./data/to_unsubscribe.json`（或留在 `~/Downloads/`）。

执行退订：

```bash
# 先干跑预览下一批退订清单与配额消耗
yt-sub-cleaner unsubscribe

# 按每日 190 个安全上限执行退订（约消耗 9,500 / 10,000 units）
yt-sub-cleaner unsubscribe --apply --limit 190

# 可选：按分类、语言、订阅量级统计保留率
yt-sub-cleaner stats
```

如果待退订超过 190 个，等太平洋时间午夜配额重置后再次运行 `--apply` 即可；`data/unsubscribe_progress.json` 会自动跳过已完成和已注销（404）的频道。需要定时每日自动执行时，可用内置模板命令生成配置：

```bash
yt-sub-cleaner schedule --format launchd
yt-sub-cleaner schedule --format cron
```

## 局限性与边界

- **每日配额上限**：YouTube Data API v3 免费版每天仅 10,000 units，每次退订消耗 50 units，每天上限约 190–200 个。
- **RSS 条数与 Shorts 启发式判断**：YouTube 公开 Atom RSS 仅返回最近 15 个视频。`shorts_ratio` 仅基于这 15 条记录里的 `/shorts/` 链接和 `#short` 标签做启发式估算，可能会有漏判或误判。
- **真实数据看板会请求头像图片**：`review.html` 的脚本、数据和交互逻辑全部本地运行，但查看真实拉取的订阅时，浏览器仍会通过 HTTPS 从 YouTube CDN（`yt3.ggpht.com`）加载频道头像；`demo` 模式使用内嵌 SVG 头像，全程零联网请求。
- **观看记录依赖 Takeout**：YouTube API 不提供个人观看历史接口；如需区分“活跃但从不看”的频道，需要手动从 [Google Takeout](https://takeout.google.com/) 导出 `watch-history.json` 放进 `./data/`。
- **需要自建个人 OAuth**：因 Google 对读写订阅权限的第三方应用审核严格，工具采用个人桌面端 Testing 模式 OAuth 凭据。
- **绝不静默删订阅**：不导出 `to_unsubscribe.json` 且显式加 `--apply`，程序不会删除任何订阅。

## 开发与测试

```bash
pip install -e ".[dev]"
pytest -v
```

## 开源协议

MIT，详见 [LICENSE](LICENSE)。
