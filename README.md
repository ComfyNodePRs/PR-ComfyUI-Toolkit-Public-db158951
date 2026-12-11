# ComfyUI Toolkit · 公开分发版

一次安装 **GrsAI、OpenAI 官方 Images、QuickRouter** 的 API 节点，以及 [22 个示例工作流](./example_workflows)。无需 GitHub 账号，不需要下载本地生成模型。

- **GrsAI**：GPT Image、Nano Banana 2／3／Pro 文生图与参考图编辑；视频节点支持 Wan、MiniMax H3、Agnes、HappyWan，有文生、图生和首尾帧示例。
- **OpenAI 官方**：GPT Image 文生图与参考图编辑，直连 OpenAI Images API。
- **QuickRouter**：GPT Image、Nano Banana 文生图与参考图编辑。

## 第一次安装

1. **用过旧分享包或私库版本**：先关闭 ComfyUI，把旧的 `ComfyUI-GrsAI`、`ComfyUI-Custom-Endpoint-Nodes` 或 `ComfyUI-Toolkit` 及同类副本移出 `custom_nodes`。只移插件目录，不要删你的工作流或图片。
2. 打开 **ComfyUI-Manager → Install via Git URL**，粘贴：
   ```text
   https://github.com/cho1ce-im/ComfyUI-Toolkit-Public.git
   ```
3. 重启 ComfyUI。在 **模板** 中搜索服务或模型；也可从仓库的 `example_workflows` 导入 JSON。参考图工作流先上传素材。每位成员在蓝色节点填对应平台的 API Key，发起生成才会按平台规则计费。

**Manager 禁止安装未登记的 Git 地址？** 保留现有安全设置，请维护者把这个可信仓库用 Git 克隆到 ComfyUI 的 `custom_nodes`，然后重启。公共仓库克隆不需要 GitHub 登录：

```powershell
# 在 ComfyUI 的 custom_nodes 目录内，仅首次执行
git clone https://github.com/cho1ce-im/ComfyUI-Toolkit-Public.git
```

请勿用 **Download ZIP** 代替可更新的 Git 安装。若环境确实缺 Python 依赖，请维护者用 ComfyUI 自己的 Python 安装 `requirements.txt`；不要重新安装或替换其 PyTorch。

## 以后更新

进入 **ComfyUI-Manager → Custom Nodes Manager → 已安装**，更新 `ComfyUI-Toolkit-Public` 后重启。提供单项更新的 Manager 可直接点 **Update**；某些版本只在 **Update All Custom Nodes** 中更新未登记的 Git 节点。插件和模板由同一个 Git 版本发布，更新不会覆盖个人另存的工作流。

公开仓库、模板和安装包里没有 API Key，也不包含原始参考图。请不要把含密钥的工作流或截图提交到此仓库。

[ComfyUI-Manager 官方说明](https://github.com/Comfy-Org/ComfyUI-Manager) · [ComfyUI 模板机制](https://docs.comfy.org/custom-nodes/workflow_templates)

## 来源与许可证

- [ComfyUI-GrsAI](https://github.com/31702160136/ComfyUI-GrsAI) · [MIT](./toolkit_grsai/LICENSE)
- [ComfyUI-Custom-Endpoint-Nodes](https://github.com/let-the-name-be-x1/ComfyUI-Custom-Endpoint-Nodes) · [MIT](./toolkit_endpoint/LICENSE)
