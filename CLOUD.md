# FriesDetect 多人试玩

## 开给几位朋友

临时试玩期间，照片经 Cloudflare 转发到这台电脑处理。请勿拍摄敏感信息。电脑、网络、程序和隧道需要一直运行。

从私有仓库首次安装时，先按 [开发与复现](README.md#开发与复现) 安装依赖和模型，再运行 `npm run build:cloud`。用 `.venv\Scripts\python.exe cloud.py` 可在本机预览多人版。开放公网前先关闭这个预览，腾出 7860 端口。

Windows 公网试玩还需将 [cloudflared 的 Windows x64 客户端](https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-windows-amd64.exe) 放在 `tmp/cloudflared-2026.12.2.exe`，启动脚本会校验文件摘要。用 GitHub CLI 登录有权限更新公开入口的账号。启动公网试玩会更换固定入口指向的地址。

1. 给朋友发 [固定入口](https://homerlamlam.github.io/friesdetect/) 或让他们扫 `output/FriesDetect-QR.png`。本机可打开 [电脑预览](http://127.0.0.1:7860/)。入口和试玩服务都需要网络可达，不同地区的连接情况可能不同。
2. 双击「停止公网试玩.cmd」可停止试玩。入口继续存在，访问时会显示连接提示。停止不会影响 8371 本机版，不会清空照片或评分。
3. 双击「启动公网试玩.cmd」后保持窗口打开。隧道连接成功时，脚本通过已登录的 GitHub CLI 自动更新公开仓库 `homerlamlam/friesdetect` 的 `current.txt`。Pages 发布可能稍有延迟，使用同一个网址刷新即可。公网上只有入口页和临时网址，仓库提交历史也可看到旧网址。不要把 8371、开发服务或数据库暴露到公网。
4. GitHub Pages 只负责转到当前服务，链接里的分享标识会一起带过去。每次重新创建隧道，实际域名会变化，旧访客的 Cookie 无法沿用。要保留自己的记录，请在重启前导出。已生成的固定入口分享链接可以在服务恢复后继续打开，直到用户撤回或照片到期。[Cloudflare 临时隧道说明](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
5. 若自动发布失败，可以先使用 `tmp/trial-url.txt` 中的直达链接。检查 `gh auth status` 和网络，恢复后运行 `.venv\Scripts\python.exe -B -X utf8 publish_entry.py`。修改入口 HTML 后才需要额外带 `--page` 参数。发布工具不会上传项目目录。

## 大家的薯条

上传默认私密。首页随机展示三盒薯条和整盒预测分。优先选取用户主动公开的照片，缺少的位置用内置示例补齐。点「换一换」优先看上一轮没出现的照片。只剩三盒时会随机调整顺序。浏览首页和只读详情不会把别人的照片加入自己的历史记录。

- **公开到首页**　上传者在结果页点「分享结果 → 公开到首页」，任何人都可查看完整压缩照片、轮廓和最新预测分。试吃分、好友链接、历史记录和训练授权状态不进入首页。公开前请确认有权发布，并避开人脸和个人信息。
- **从首页撤下**　在历史记录里打开这次检测，点「首页已公开 → 从首页撤下」。删除照片、移除最后一根标记或到期也会停止展示。重新发布会生成新的公开地址。已经加载的照片和别人保存的副本无法收回。
- **分享给朋友**　通过「创建只读链接」单独分享。任何拿到链接的人都能看到整张压缩照片、标记、预测分和最新试吃分。链接可以定位到选中的单根。取消链接分享和从首页撤下各自生效。

公开展示、链接分享和训练授权相互独立。旧记录升级后默认不在首页展示。重启临时隧道会使公网访客失去原浏览器的管理入口，已经公开的照片仍会展示到原定到期时间。

## 数据和训练

公开试玩的「反馈」只接受文字。反馈单独保存在 `cloud-data/feedback.sqlite3`，记录提交时间、类别、页面类型、正文和防止重复写入的单次随机编号。每条最多 500 字，最多 10,000 条，达到上限后停止收新留言，不覆盖已有反馈。反馈不会和照片一起在第 7 天删除，也不会加入训练集。不要在文字中填写个人信息。同一浏览器每分钟最多提交 3 次。

用这台电脑运行时，双击「查看用户反馈.cmd」查看收件箱和存储统计。云主机部署时，反馈存在挂载卷内的 `/srv/guests/feedback.sqlite3`，本机收件箱不会自动同步云主机的数据库。不要对外开放后台或映射数据库文件。

收件箱显示的是试玩 SQLite 主文件的实际大小，包含缩略图、标记、评分和数据库可重用的空闲页。删除记录后，SQLite 通常会复用这些位置，文件大小可能保持不变。日志、桌面版数据和手动导出的 ZIP 另占空间，导出文件不随试玩照片自动清理。

- 浏览器将照片压缩成最长边 1280 的 JPEG 后上传，服务再去掉元数据。真实上传与示例分开标识。每个访客最多保存 30 条记录，每分钟最多上传 6 张，整个实例默认上限 1000 条。一个实例同时只运行一次识别，另有 3 个排队位置。
- 多人版数据库位于 `cloud-data/guests.sqlite3`，原版数据库位于 `data/fries.sqlite3`。记录自上传第 7 天到期，运行中每 5 分钟清理一次，停机期间过期的记录在下次启动时清理。原版记录不受影响。
- 访客的“导出我的评分”只导出自己的真实试吃样本。项目作者只应使用访客主动点击“贡献评分”并授权的记录。**分享和训练授权相互独立。** 可在试吃结果页撤回授权。已经导出的副本需由项目作者管理和清理。
- 在项目根目录执行下方命令，导出当前仍授权、有真实试吃分、未过期的记录。文件写到 `cloud-data/exports/`，没有对外的管理员下载接口。没有合格数据时不会生成压缩包。

```powershell
.venv\Scripts\python.exe -B -X utf8 export_training.py
```

每个 ZIP 包含去元数据的照片、带透明遮罩的单根裁图、评分表和轮廓。示例不进入训练集。验证时按整张照片分组，保留独立测试集。目前使用已有模型识别薯条、按外观公式估分，人工分不会自动改变预测。

## 迁移到云主机

先选 Linux x86-64、2 vCPU、4 GB 内存、50 GB SSD，无需 GPU。建议单容器单进程。以腾讯云内地轻量锐驰型 2 核 4 GB 50 GB 常规月价 65 元作为预算参考，实际以购买页为准。域名和额外备份按需计算。[腾讯云轻量应用服务器价格](https://cloud.tencent.com/document/product/1207/73452)

用 `output/FriesDetect-Cloud.zip` 即可部署。它包含已构建网页、服务代码和校验过的权重，排除了本机和访客记录、临时隧道地址与客户端。只将这个包交给部署环境。安装 Docker 后在解压目录执行以下命令，首次构建需要联网拉取镜像和依赖。

```sh
docker build -t friesdetect:trial .
docker volume create fries-guests
docker run -d --name fries-trial --restart unless-stopped \
  --cpus=2 --memory=3g --security-opt=no-new-privileges --cap-drop ALL \
  -p 127.0.0.1:7860:7860 -v fries-guests:/srv/guests friesdetect:trial
curl -fsS http://127.0.0.1:7860/api/health
```

将固定域名的 HTTPS 反向代理指向 `127.0.0.1:7860`，保留原始 Host，设置 3 MB 请求体限制，读取超时可设为 120 秒。避免记录含分享密钥的请求路径。不要缓存首页和 API。示例 Caddyfile 如下，使用自己的域名替换示例值。

```text
fries.example.com {
    request_body {
        max_size 3MB
    }
    reverse_proxy 127.0.0.1:7860
}
```

服务仅对浏览器发放匿名身份，清理 Cookie 后无法找回。正式大规模开放前，需根据目标地区核实网站上线条件，准备隐私说明、内容举报、访问限制和恢复机制。单机 SQLite 适合先做小规模试用。

服务器导出命令如下。独立数据卷可在替换容器时继续使用，建议定期备份。

```sh
docker exec fries-trial python export_training.py
docker cp fries-trial:/srv/guests/exports ./exports
```

可用 `FRIES_THREADS` 设置推理线程数。镜像默认为 2，临时 Windows 试玩用 4。内存紧张时可以设置 `FRIES_LOW_MEMORY=1`，识别可能变慢。修改 `FRIES_MAX_SCANS` 可调整整个实例的记录上限。不要扩成多个 Uvicorn worker，否则每个进程会各加载一套模型。

## 在原项目重新打包

```powershell
npm run build:cloud
.venv\Scripts\python.exe -B -X utf8 package_cloud.py
```

若在临时试玩期间重新构建，执行 `.venv\Scripts\python.exe -B -c "import trial; trial.make_qr()"` 恢复本机预览页显示的公网链接。独立部署包不包含 Windows 启动脚本。
