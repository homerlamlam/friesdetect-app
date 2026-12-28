<p align="center">
  <img src="./assets/readme/title.svg" width="100%" alt="FriesDetect · 哪根薯条最好吃？">
</p>

**FriesDetect** 从照片里找出每根薯条，按外观给它打分。切到「盲评」，先尝再看。你最喜欢的那根，预测分也最高吗？

[在本机运行](#在本机运行) · [分数怎么算](#分数怎么算) · [多人试玩](https://homerlamlam.github.io/friesdetect/)（不定期开启）

<p align="center">
  <img src="./assets/readme/scoring.png" width="100%" alt="本机版评分页。左侧照片标出 10 根薯条的预测分，右侧显示整盒 84 分和选中薯条的试吃打分选项。">
</p>

这张[内置示例图](./static/photos/classic.webp)里，10 根薯条的**整盒预测为 84 分，两根并列最高 94 分**。示例图由 AI 生成，仅用于演示。

## 在本机运行

1. 在 Windows 上装好 [uv](https://docs.astral.sh/uv/getting-started/installation/) 和 [Node.js 20](https://nodejs.org/dist/latest-v20.x/)。
2. [下载源码 ZIP](https://github.com/homerlamlam/friesdetect-app/archive/refs/heads/main.zip) 并解压，双击 **启动薯条检测.cmd**。
3. 浏览器会自动打开[本机网页](http://127.0.0.1:8371/)。在「大家的薯条」点开一张示例图，选「试着给这盒打分」，不用上传照片就能体验。

首次启动需要联网安装依赖、构建页面并下载约 245 MB 的模型。之后可以离线使用，检测在本机 CPU 上运行。

## 给自己的薯条打分

1. **拍一张俯视照。** 把薯条铺在白纸或纯色盘子上，彼此留点空隙。拍完先别挪动，方便按图找到每一根。
2. **上传并校正。** 把照片拖进页面或直接粘贴。点「校正标记」移除误识别。漏了一根就选「补标一根」，依次点它的两端。
3. **先尝，再揭晓。** 切到「盲评」，按图上的编号选一根，尝完点口感按钮即可保存。也可以在「自定义分数」里输入 0 到 100 的整数。点「评下一根」继续，已保存的分数可以修改或清除。
4. **对照结果。** 在「我的评分」里看已尝过的薯条，切回「预测分」看外观估分。可以放大照片、保存标分图，或从历史记录继续评分。

本机版支持 JPG、PNG、HEIC、WebP 和 AVIF，单张最多 25 MB、5400 万像素。

<details>
<summary>用手机拍照，回到电脑查看结果</summary>

电脑和手机连到同一私人网络，在电脑上点「手机拍照」，用手机扫码后选「拍照检测」。电脑端的历史记录会同步显示这次检测和打分。

**配对链接允许查看、修改、删除和导出本机数据，请勿转发。** 配对会开启临时 HTTP 服务，两小时后失效，也可以点「断开手机连接」立即关闭。若连不上，请检查路由器隔离和防火墙设置。应用不会自动更改防火墙。

</details>

## 分数怎么算

**照片能看出上色，尝过才知道脆不脆。** 外观预测按固定规则计算，偏爱金黄、表面有纹理的薯条。盐味、温度和真实酥脆度都需要你自己判断。

| 外观特征 | 权重 |
| --- | ---: |
| 金黄色泽 | 42% |
| 表面明暗纹理 | 24% |
| 长宽比和轮廓 | 17% |
| 上色分布和暗色比例 | 17% |

「整盒预测」取所有有效标记的预测分均值，四舍五入为整数。校正标记后会重新计算。「试吃均分」只算你已经评分的薯条。两套分数独立保存，打分不会改变预测规则。

<details>
<summary>识别原理和容易漏检的情况</summary>

[CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) 辅助筛选场景，程序根据颜色与边缘选择候选点，再用 [SAM 2.1 Tiny](https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX) 切出可见轮廓，按形状、颜色和重叠比例过滤。每张图最多尝试 96 个自动提示点。[模型许可](./models/)

被遮住的部分很难还原。叠放、截断、深色调味、偏色或包装上的相近色块都可能造成漏检、拆分或误识别。薯条多时，分几批平铺拍摄更容易校正。

</details>

## 照片和评分存在哪里

**本机版** 默认只监听本机。原图、预览、标记、特征和评分保存在 `data/fries.sqlite3`。原图可能含定位信息。备份前先停止服务，再复制整个 `data` 目录。删除记录也会移除对应照片和标签。

**多人试玩版** 使用独立数据库，上传的照片会发往试玩服务器，默认私密，保存 7 天。请避开人脸和个人信息。自行部署请看[多人版说明](./CLOUD.md)，不要把本机端口 `8371` 暴露到公网。

首页「大家的薯条」优先展示主动公开的照片，不足三盒时用示例补齐。本机版只展示示例。点「换一换」刷新，浏览不会新增历史记录。

要展示自己的照片，在试玩结果页点「分享结果 → 公开到首页」。想撤下时，从历史记录打开它，点「首页已公开 → 从首页撤下」。首页展示、好友只读链接和训练授权分别管理。

<details>
<summary>导出训练集</summary>

在本机版的历史记录里点「导出训练集」下载 ZIP。只有至少一根薯条获得人工评分的真实上传才会入选，内置示例不会导出。

| 文件 | 内容 |
| --- | --- |
| labels.csv | 每条人工标签一行，rating 为实评分，predicted 为预测分。0 分是有效标签 |
| photos/ | 方向校正、保留原始分辨率、去除元数据的整图 JPEG |
| crops/ | 已打分的单根 PNG，透明通道表示标记区域 |
| annotations.json | 入选照片的全部轮廓、位置、特征、来源与评分。未评为 null |

坐标以校正后的图像左上角为原点，分别除以宽和高。bbox 顺序为 x、y、宽、高。source 为 manual 时，轮廓仅表示沿所点两端连线的窄取样带。后续训练时应检查标记，按 scan_id 分开训练和验证样本，避免同一张图泄漏到验证集。不要将空标签填成预测分。

</details>

<details>
<summary>提交与查看文字反馈</summary>

点右上角「反馈」，选择问题类型并填写最多 500 字。反馈不会附上照片、网址或分数。两版在同一台电脑运行时，反馈都保存在 `cloud-data/feedback.sqlite3`。

双击「查看用户反馈.cmd」或在本机服务运行时打开[反馈收件箱](http://127.0.0.1:8371/#inbox)，可以按类型筛选、刷新并查看试玩数据库与导出文件的大小。只有本机版提供收件箱。

</details>

## 开发与复现

<details>
<summary>手动安装、测试与更新内置示例</summary>

使用 Python 3.12、uv 和 Node.js 20。以下命令在项目目录的 PowerShell 中运行。

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe setup_models.py
npm ci
npm run build
.venv/Scripts/python.exe app.py
```

首次下载会校验模型文件摘要。仓库内的 `models/prompts.npy` 已预计算分类文本向量。如需修改文本，可安装 `tokenizers==0.22.2` 后运行 `make_prompts.py`。前端可另开终端运行 `npm run dev` 代理本机 API。`FRIES_PORT` 和 `FRIES_DATA_DIR` 分别覆盖服务端口和数据目录。

```powershell
npm test
uv pip install --python .venv/Scripts/python.exe pytest httpx
.venv/Scripts/python.exe -m pytest -q tests
```

测试使用独立数据库。演示素材和提示词见 [素材说明](./ARTWORK.md)。本地排版使用 Lilita One 和 Noto Sans SC 字体子集，许可文件位于 `static` 目录。

修改评分逻辑、模型或内置示例后，先用 `.venv\Scripts\python.exe -B -X utf8 make_gallery.py` 从三个内置素材重新生成 `src/gallery-cloud.json` 和 `src/gallery-local.json`，再构建前端。两版按各自的图像处理尺寸计算分数，脚本不读取访客记录。

开发阶段另用三张公开实拍图检查遮挡、包装和背景，分别为[盒装薯条](https://commons.wikimedia.org/wiki/File:McDonald_french_fries.jpg)、[木板上堆叠的薯条](https://commons.wikimedia.org/wiki/File:French_Fries.JPG)、[盘装调味薯条](https://commons.wikimedia.org/wiki/File:Seasoned_french_fries.jpg)。这些照片没有人工试吃分，也未放入正式数据。

</details>
