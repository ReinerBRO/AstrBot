# Persbot Showcase Startup Guide

## 答辩部署：记忆 + 推荐（master）

答辩演示使用 `master` 分支，同时包含 HeLa 记忆（记忆图谱、激活对照、Sarah 演示数据）和对话内 Skill / 插件推荐。聊天模型使用 **Claude Opus 5.5**（`claude-opus-5-5`）；`gpt-4o-mini` 只用于初始化演示记忆，`text-embedding-3-small` 用于记忆的语义检索。仓库不包含个人聊天数据库或 API Key。

### 1. 安装和启动

前端依赖必须用 pnpm 10 安装（新版 pnpm 会因 `pnpm.overrides` 配置报错），下面统一用 `npx` 固定版本：

```bash
git clone https://github.com/ReinerBRO/AstrBot.git persbot
cd persbot
uv sync
cd dashboard
npx --yes pnpm@10.32.1 install --frozen-lockfile
npx --yes pnpm@10.32.1 build
cd ..
uv run main.py --webui-dir dashboard/dist
```

打开 `http://127.0.0.1:6185`。以下命令都在服务运行后、另开一个终端执行。

### 2. 配置 gpt-4o-mini 并初始化演示记忆

在「模型提供商」里添加 OpenAI 兼容提供商：Key 为自己的 ZZZ Key，API Base 为 `https://api.zhizengzeng.com/v1`，模型选择并启用 `gpt-4o-mini`，**设为当前默认聊天模型**。网关需要同时支持 `text-embedding-3-small`。初始化只接受 `gpt-4o-mini` 作为当前模型，所以这一步必须在切换到 Opus 之前完成：

```bash
curl --fail-with-body -X POST http://127.0.0.1:6185/api/memory/initialize-demo \
  -H 'Content-Type: application/json' \
  -d '{}'
```

成功返回 `status: ok`，安装 **5 段 Chat 会话、34 轮对话、39 条记忆**及已保存的关联，并启用语义记忆（编码器绑定在这个 gpt-4o-mini 提供商上，之后不要删除它）。初始化使用当前仪表盘用户，无需复制原作者账号或数据库。重复执行不会重复插入，也不会删除已有聊天；若已有记忆使用不同编码器，先在记忆设置中重建索引。初始化只重算 embedding，不重新生成历史回复和归纳。

### 3. 添加 Claude Opus 5.5 并设为默认聊天模型

用 Anthropic 兼容接口添加 Opus 5.5。`api_base` 填网关的 Anthropic 兼容地址，**不带** `/v1`（SDK 会自动拼上 `/v1/messages`）。`custom_extra_body` 里的 `max_tokens` 必须设置：Persbot 的 Anthropic 接口默认只给 1024 个输出 token，Opus 的思考过程会把它用完，导致回答截断或报错。

```bash
curl --fail-with-body -X POST http://127.0.0.1:6185/api/config/provider/new \
  -H 'Authorization: Bearer persbot-showcase-token' \
  -H 'Content-Type: application/json' \
  -d '{
    "id": "claude-opus-5-5",
    "provider": "anthropic",
    "type": "anthropic_chat_completion",
    "provider_type": "chat_completion",
    "enable": true,
    "key": ["<你的 Key>"],
    "api_base": "<网关的 Anthropic 兼容地址，不带 /v1>",
    "timeout": 300,
    "proxy": "",
    "anth_thinking_config": {"type": "", "budget": 0, "effort": ""},
    "custom_extra_body": {"max_tokens": 16000},
    "model": "claude-opus-5-5"
  }'
```

然后在 WebUI 把 `claude-opus-5-5` 设为当前默认聊天模型。gpt-4o-mini 提供商保留（记忆 embedding 仍使用它）。可在聊天里发一句「你是什么模型？」确认已切换。

如需现场联网检索，在「配置文件」的「网页搜索」中打开「启用网页搜索」。默认引擎免费但结果质量一般。

### 4. 演示顺序

**先演示记忆，再演示聊天。** Chat 与图谱共享这份记忆，新聊天会继续写入；对照页面只读，不会把测试问题写进记忆。先在「记忆展示」中演示，才能保留初始化时的检索对照。部署时保留 `data/`，不要在重启容器时丢弃该目录。

**记忆。** 进入左侧「记忆展示」（`http://127.0.0.1:6185/#/memory`），选择「HeLa 激活对照」，保持每侧 **Top-4**，逐一输入：

1. 我是在几月几日向 Melanie 谈起自己给学生分享经历的？
2. 我第一次在哪里遇见那位影响我职业选择的人？

关键事实分别是 **2023 年 6 月 9 日**（谈起这件事的日期，不是学校活动日期）、**收养支持会议**。第一个问题使用真实语义排序和保存的关联；第二个沿用论文案例的明确预设检索分数。两侧由当前默认聊天模型用正常 Chat 人格提示词现场回答，没有写死回答。用 Opus 5.5 预演时，HeLa 一侧答出两个事实；只用向量检索的一侧回答记录里没有日期、没有提到相遇地点。模型表述每次可能不同，正式展示前请在部署机器上预演。

**推荐。** 在聊天中输入：

```text
/推荐 帮我检索和整理最近的大模型论文
```

会出现 PaperRAG、ArXiv Paper Pusher 等插件卡片，可展开「为什么推荐」，未安装的插件可直接点「安装插件」。插件市场数据在线获取，演示机器需要联网。Skill 只有安装后才会被推荐（例如第 18 页的 Continuous Monitor）。

演示数据中的前三段会话摘自 [LoCoMo](https://github.com/snap-research/locomo) 的 `conv-26 / Caroline`，作者为 Adyasha Maharana、Dong-Ho Lee、Sergey Tulyakov、Mohit Bansal、Francesco Barbieri、Yuwei Fang，遵循 [CC BY-NC 4.0](https://github.com/snap-research/locomo/blob/main/LICENSE.txt)。本项目保留这些用户话语，配以此前 `gpt-4o-mini` 生成的回复、归纳及记忆关联；未打包 QA 标准答案或个人后续聊天。许可副本见 `persbot/core/memory/fixtures/LOCOMO_LICENSE.txt`。另两段为已有论文案例与手工背景记录。

---

这个仓库现在按“单一最终代码基座 + 5 个前端展示入口”来演示 5 个版本。

## 1. 安装依赖

后端：

```bash
uv sync
```

前端：

```bash
cd dashboard
pnpm install
```

如果没有全局 `pnpm`，可以改用：

```bash
npx --yes pnpm@10.32.1 install
```

## 2. 启动后端

在仓库根目录运行：

```bash
uv run main.py
```

默认后端地址：

- API: `http://localhost:6185`

## 3. 启动前端 5 个版本

在 `dashboard` 目录运行：

```bash
pnpm dev:v1
pnpm dev:v2
pnpm dev:v3
pnpm dev:v4
pnpm dev:v5
```

如果没有全局 `pnpm`，可以改用：

```bash
npx --yes pnpm@10.32.1 dev:v1
npx --yes pnpm@10.32.1 dev:v2
npx --yes pnpm@10.32.1 dev:v3
npx --yes pnpm@10.32.1 dev:v4
npx --yes pnpm@10.32.1 dev:v5
```

默认前端地址：

- WebUI: `http://localhost:3000`

## 4. 构建前端 5 个版本

在 `dashboard` 目录运行：

```bash
pnpm build:v1
pnpm build:v2
pnpm build:v3
pnpm build:v4
pnpm build:v5
```

如果没有全局 `pnpm`，可以改用：

```bash
npx --yes pnpm@10.32.1 build:v1
npx --yes pnpm@10.32.1 build:v2
npx --yes pnpm@10.32.1 build:v3
npx --yes pnpm@10.32.1 build:v4
npx --yes pnpm@10.32.1 build:v5
```

## 5. 五个版本对应关系

- `v1`: Base Agent
- `v2`: Connected Workspace
- `v3`: Plugin Ecosystem
- `v4`: Operational Agent
- `v5`: Full Persbot

## 6. 版本说明文档

版本总方案：

- `docs/showcase_versions_plan.md`
- `docs/showcase_demo_playbook.md`

逐版说明：

- `docs/showcase/v1-base-agent.md`
- `docs/showcase/v2-connected-workspace.md`
- `docs/showcase/v3-plugin-ecosystem.md`
- `docs/showcase/v4-operational-agent.md`
- `docs/showcase/v5-full-persbot.md`

## 7. 当前展示环境说明

- 5 个版本共用同一套后端与同一套最终代码
- 版本差异由前端启动入口控制
- 登录与注册流程已移除，打开 WebUI 直接进入系统

## 8. 对话中的 Skill 与插件推荐

在聊天中输入 `/推荐 你的需求` 或 `/recommend your task`，可以从已安装插件、插件市场和已启用的 Skills 中寻找适合当前任务的能力。例如：

```text
/推荐 帮我检索和整理最近的大模型论文
/推荐 持续跟踪项目风险，出现异常时提醒我
```

普通对话也会并行生成相关建议，显示在输入框上方，每个会话有两分钟的推荐间隔。卡片可以展开查看推荐依据，也可以选择“不感兴趣”，让后续排序参考这次反馈。手动请求生成的推荐卡片会保存在聊天记录中，重新打开会话时会更新市场插件的安装状态。

已启用插件会显示运行时真实注册的指令，点击后填入聊天输入框；未安装的插件标注“未安装”，可直接点击“安装插件”。安装成功后，原卡片更新为已安装状态并展示可用指令。已安装但停用的插件会引导用户到插件管理中启用。Skill 卡片通过“查看技能”打开技能管理页面，查看对应说明。

推荐服务使用当前需求、近期对话、能力描述和反馈进行轻量排序，复用插件市场缓存，不额外调用语言模型。相关实现位于 `persbot/core/recommendation/` 与 `persbot/dashboard/routes/recommendation.py`。

回归检查：

```bash
uv run pytest tests/unit/test_recommendation_service.py tests/unit/test_recommendation_route.py tests/unit/test_plugin_compat.py tests/test_skill_metadata_enrichment.py
cd dashboard
pnpm test:recommendation
pnpm build:v5
```

<a href="https://discord.gg/hAVk6tgV36"><img alt="Discord_community" src="https://img.shields.io/badge/Discord-Persbot-purple?style=for-the-badge&color=76bad9"></a>

## ❤️ Special Thanks

Special thanks to all Contributors and plugin developers for their contributions to Persbot ❤️

<a href="https://github.com/PersbotDevs/Persbot/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=PersbotDevs/Persbot&max=200&columns=14" />
</a>

Additionally, the birth of this project would not have been possible without the help of the following open-source projects:

- [NapNeko/NapCatQQ](https://github.com/NapNeko/NapCatQQ) - The amazing cat framework

## ⭐ Star History

> [!TIP]
> If this project has helped you in your life or work, or if you're interested in its future development, please give the project a Star. It's the driving force behind maintaining this open-source project <3

<div align="center">

[![Star History Chart](https://api.star-history.com/svg?repos=persbotdevs/persbot&type=Date)](https://star-history.com/#persbotdevs/persbot&Date)

</div>

<div align="center">

_Companionship and capability should never be at odds. What we aim to create is a robot that can understand emotions, provide genuine companionship, and reliably accomplish tasks._

_私は、高性能ですから!_

<img src="https://files.persbot.app/watashiwa-koseino-desukara.gif" width="100"/>
</div>
