# FriesDetect 🍟

在已装好 uv 和 Node.js 20 的 Windows 电脑上双击 **启动薯条检测.cmd**，或在服务运行时打开 [本机网页](http://127.0.0.1:8371/)。初次启动会安装依赖、构建前端和下载模型，之后在本机检测无需联网。

多人试玩使用独立网站和数据库。分享 [固定入口](https://homerlamlam.github.io/friesdetect/) 前请看 [启动与部署说明](CLOUD.md)，原来的 8371 端口请保持本机使用。

私有仓库 `homerlamlam/friesdetect-app` 保存源码、测试、内置示例和模型下载脚本。数据库、上传照片、反馈、训练集导出和模型权重均保留在仓库之外。公开仓库 `homerlamlam/friesdetect` 只用于试玩入口。

## 大家的薯条

首页每次显示三盒薯条和整盒预测分。点照片看每根薯条的分数，点「换一换」刷新。浏览结果不会新增历史记录。点示例详情里的「试着给这盒打分」可以在自己的记录中试用评分功能。

多人试玩版优先展示用户主动公开的照片，不足三盒时用内置示例补齐。本机版只显示内置示例。要公开自己上传的照片，在试玩检测结果中点「分享结果 → 公开到首页」。要撤下，打开该条历史记录，点「首页已公开 → 从首页撤下」。好友链接和训练授权分别管理。

## 收集反馈

点右上角「反馈」，选择问题类型，写最多 500 字，点「提交反馈」。本机版和试玩版的反馈都保存在这台电脑的 `cloud-data/feedback.sqlite3`，不会附上薯条照片、网址或分数。

双击「查看用户反馈.cmd」，或在原版服务运行时打开 [本机反馈收件箱](http://127.0.0.1:8371/#inbox)。也可以在 8371 本机版点「反馈 → 查看反馈收件箱」。收件箱可按类型筛选并查看试玩数据库与导出文件的大小，点刷新获取最新数据。只有本机版提供收件箱，手机配对和公网版不提供读取入口。

## 拍第一份

1. 把薯条平铺在纯色盘子或白纸上，留出缝隙，从上方拍。拍完尽量保留每根的位置。
2. 在电脑上选「上传照片」，也可以拖入或粘贴照片。支持 JPG、PNG、HEIC、WebP 和 AVIF，单张上限 25 MB、5400 万像素。
3. 想直接用手机时，电脑点「手机拍照」，手机连到同一路由器后扫码，选择「拍照检测」。电脑端从历史记录可以查看手机的检测和打分。
4. 在图中点分数或轮廓选薯条。红色标记和评分区显示相同的数字，旁边有这根薯条的局部照片。「预测分」显示外观估分，「我的评分」显示试吃分。仅在「盲评」时使用编号。可放大、查看原图或下载当前模式的标分图。
5. 用「校正标记」移除误识别，或用「补标一根」点薯条的两端。每次校正都会重算整盒预测分。
6. 尝过后点口感按钮立即保存。要给其他分数，打开「自定义分数」，拖动滑杆或输入 0 到 100 的整数后点保存。确认后点「评下一根」或自己选一根。已评分的可修改或清除。关闭页面后，从历史记录接着评。

## 分数含义

- 检测在本机 CPU 上运行。先用 [CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) 辅助筛选场景，再用颜色与边缘选取候选点，交给 [SAM 2.1 Tiny](https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX) 切分可见轮廓，用形状、颜色和重叠比例过滤。模型许可在 models 目录。
- 照片中被挡住的部分无法可靠还原。叠放、截断、深色调味、偏色、桌面或包装上的相近色块，都可能导致漏检、拆分或误识别。首版每张图最多尝试 96 个自动提示点。分几批平铺拍摄更方便标注。
- 预测采用固定的外观规则。色泽占 42%，表面局部明暗纹理占 24%，长宽比和轮廓占 17%，上色分布和暗色比例占 17%。规则偏好金黄、表面有纹理的样子，尚未按个人口味训练，无法从照片确定盐味、温度和实际酥脆度。
- 整盒预测为所有当前有效标记预测分的算术平均，四舍五入为整数。图中选「我的评分」会显示已试吃部分的平均分。预测分和试吃分独立保存。

## 数据与隐私

电脑端默认只监听本机。点「手机拍照」会在局域网开启一个临时 HTTP 服务。二维码包含随机连接密钥，持链接的人能查看、修改、删除和导出数据。请只在可信的私人网络使用，不要分享链接。连接两小时后失效，也可点「断开手机连接」立即关闭。若连接不上，请检查是否同一局域网以及路由器隔离和防火墙设置。不会自动更改防火墙。

本机文件 **data/fries.sqlite3** 包含上传原文件、预览、拍摄方向校正后的尺寸、标记、特征与评分。原文件可能含定位等元数据。备份时先停止服务再复制整个 data 目录。删除记录会同时移除照片和标签。

历史记录里点「导出训练集」会下载 ZIP。只收录至少有一根人工评分的真实上传，内置示例不会入选。

| 文件 | 内容 |
| --- | --- |
| labels.csv | 每条人工标签一行，rating 为实评分，predicted 为预测分。0 分是有效标签 |
| photos/ | 方向校正、保留原始分辨率、去除元数据的整图 JPEG |
| crops/ | 已打分的单根 PNG，透明通道表示标记区域 |
| annotations.json | 入选照片的全部轮廓、位置、特征、来源与评分。未评为 null |

坐标以校正后的图像左上角为原点，分别除以宽和高。bbox 顺序为 x、y、宽、高。source 为 manual 时，轮廓仅表示沿所点两端连线的窄取样带。后续训练时应检查标记，按 scan_id 分开训练和验证样本，避免同一张图泄漏到验证集。不要将空标签填成预测分。

## 开发与复现

使用 Python 3.12、uv 和 Node.js 20。以下命令在项目目录的 PowerShell 中运行。

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe setup_models.py
npm ci
npm run build
.venv/Scripts/python.exe app.py
```

模型权重约 245 MB。首次下载会校验文件摘要。仓库内的 models/prompts.npy 已预计算分类文本向量。如需修改文本，可安装 tokenizers==0.22.2 后运行 make_prompts.py。前端可另开终端运行 npm run dev 代理本机 API。FRIES_PORT 和 FRIES_DATA_DIR 分别覆盖服务端口和数据目录。

```powershell
npm test
uv pip install --python .venv/Scripts/python.exe pytest httpx
.venv/Scripts/python.exe -m pytest -q tests
```

测试使用独立数据库。演示素材和提示词见 [ARTWORK.md](ARTWORK.md)。本地排版使用 Lilita One 和 Noto Sans SC 字体子集，许可文件位于 static 目录。

修改评分逻辑、模型或内置示例后，先用 `.venv\Scripts\python.exe -B -X utf8 make_gallery.py` 从三个内置素材重新生成 `src/gallery-cloud.json` 和 `src/gallery-local.json`，再构建前端。两版按各自的图像处理尺寸计算分数，脚本不读取访客记录。

开发阶段另用三张公开实拍图检查遮挡、包装和背景，分别为[盒装薯条](https://commons.wikimedia.org/wiki/File:McDonald_french_fries.jpg)、[木板上堆叠的薯条](https://commons.wikimedia.org/wiki/File:French_Fries.JPG)、[盘装调味薯条](https://commons.wikimedia.org/wiki/File:Seasoned_french_fries.jpg)。这些照片没有人工试吃分，也未放入正式数据。
