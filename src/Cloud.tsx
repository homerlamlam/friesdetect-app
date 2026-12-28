import {useEffect, useState} from "react"
import {ArrowLeft, Check, Copy, Heart, ImagePlus, Link2Off, LoaderCircle, Share2} from "lucide-react"
import {Dialog} from "./Dialog"
import {Photo, type Mode} from "./Photo"
import {FryFocus} from "./FryFocus"
import {err, localDevice, request, type Fry, type Result, type Scan} from "./data"

export async function preparePhoto(file: File): Promise<Blob> {
  // Re-encode before sending so EXIF and the original filename stay on the phone.
  const url = URL.createObjectURL(file)
  try {
    const img = new Image()
    img.src = url
    await img.decode().catch(()=>{throw new Error("浏览器读不出这张照片，请转为 JPG 或截图后上传。")})
    const scale = Math.min(1, 1280/Math.max(img.naturalWidth, img.naturalHeight))
    const canvas = document.createElement("canvas")
    canvas.width = Math.round(img.naturalWidth * scale)
    canvas.height = Math.round(img.naturalHeight * scale)
    const ctx = canvas.getContext("2d")
    if (!ctx) throw new Error("无法压缩照片，请换一张小图。")
    ctx.fillStyle = "white"
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    return await new Promise<Blob>((resolve, reject)=>canvas.toBlob(
      b=>b ? resolve(b) : reject(new Error("无法压缩照片，请上传一张 JPG。")), "image/jpeg", .85))
  } finally {
    URL.revokeObjectURL(url)
  }
}

type Props={scan:Scan; selected?:Fry; busy:boolean; update:(scan:Scan)=>void}
export function CloudActions({scan, selected, busy, update}:Props) {
  const [menu,setMenu] = useState<"share"|"consent">()
  const [waiting,setWaiting] = useState(false)
  const [error,setError] = useState("")
  const [copied,setCopied] = useState(false)
  const trial=localDevice||location.hostname.endsWith(".trycloudflare.com")
  const [base,setBase] = useState(trial?"":location.origin+"/")
  useEffect(()=>{
    if(!trial||menu!=="share")return
    let current=true
    fetch("/trial-link.txt",{cache:"no-store"}).then(r=>r.ok?r.text():"")
      .catch(()=>"").then(url=>{
        const fixed=url==="https://homerlamlam.github.io/friesdetect/"
        if(current)setBase(fixed||/^https:\/\/[a-z0-9-]+\.trycloudflare\.com\/$/.test(url)?url:location.origin+"/")
      })
    return ()=>{current=false}
  },[menu,trial])
  const link = base+"#share/"+scan.share+(selected?"/"+selected.id:"")
  const close = ()=>{setMenu(undefined); setCopied(false); setError("")}
  async function change(enabled:boolean) {
    if (waiting || !menu) return
    setError("")
    setWaiting(true)
    try {
      const result = await request<Scan>("scans/"+scan.id+"/"+menu, {
        method:"PUT", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({revision:scan.revision,enabled}),
      })
      update(result)
      if(!enabled||menu==="consent") close()
    } catch(e) {setError(err(e))}
    finally {setWaiting(false)}
  }
  return <div className="cloud-actions">
    {scan.example ? <span className="tag">示例</span> :
      (!!scan.rated || !!scan.consent)&&<button className="plain" disabled={busy} onClick={()=>setMenu("consent")}>
        <Heart fill={scan.consent?"#df321c":"none"}/>{scan.consent?"已授权":"贡献评分"}
      </button>}
    {(!!scan.count || !!scan.share)&&<button className="plain share-btn" disabled={busy} onClick={()=>setMenu("share")}>
      <Share2/>{scan.share?"分享中":"分享结果"}
    </button>}
    {menu&&<Dialog title={menu==="share"?"分享这盒薯条":"贡献试吃评分"} close={waiting?undefined:close}>
      <div className="cloud-dialog">
        {menu==="share"?<>
          <p>拿到链接的人可以查看整张照片、预测分和最新试吃分。{selected?"打开时会突出显示你选中的这根。":""}对方无法修改评分。</p>
          {scan.share ? !base ? <LoaderCircle className="spin"/> : <>
            {localDevice&&base===location.origin+"/"&&<p role="alert">当前链接只在本机可用。</p>}
            <input value={link} aria-label="只读分享链接" readOnly onFocus={e=>e.target.select()}/>
            <button className="btn primary small full" disabled={waiting} onClick={async()=>{
              try {await navigator.clipboard.writeText(link);setCopied(true);setError("")}
              catch {setError("请长按上方链接复制。")}
            }}>{copied?<Check/>:<Copy/>}{copied?"已复制":"复制链接"}</button>
            <button className="plain revoke" disabled={waiting} onClick={()=>change(false)}>
              <Link2Off/>取消分享
            </button>
          </>:<button className="btn primary small full" disabled={waiting} onClick={()=>change(true)}>
            <Share2/>创建只读链接
          </button>}
          <p className="fine">可随时取消分享。服务离线时无法查看，照片到期后链接失效。分享不会授权训练。</p>
        </>:<>
          <p>允许项目作者导出这张压缩照片、薯条轮廓及试吃分，用来训练和评估美味预测模型。这不会公开照片。</p>
          <p className="fine">仅提交自己有权使用的照片。授权包括本次检测后续的评分修改。撤回可阻止之后的导出，已导出的副本无法自动收回。</p>
          <button className="btn primary small full" disabled={waiting} onClick={()=>change(!scan.consent)}>
            <Heart/>{scan.consent?"撤回训练授权":"同意用于训练"}
          </button>
        </>}
        {error&&<p role="alert">{error}</p>}
      </div>
    </Dialog>}
  </div>
}

export function SharedResult({page,back}:{page:string;back:()=>void}) {
  const [,key,focus] = page.split("/")
  const [result,setResult] = useState<Result>()
  const [image,setImage] = useState<HTMLImageElement>()
  const [selection,setSelection] = useState(focus)
  const [mode,setMode] = useState<Mode>("prediction")
  const [error,setError] = useState("")
  useEffect(()=>{
    let active=true
    if (!/^[A-Za-z0-9_-]{32}$/.test(key)) {setError("分享链接不完整。");return}
    request<Result>("shared/"+key).then(s=>{
      if(!active)return
      setResult(s)
      if(s.rated)setMode("mine")
    }).catch(e=>{if(active)setError(err(e))})
    return ()=>{active=false}
  },[key])
  const current=result?.fries.find(f=>f.id===selection)??result?.fries[0]
  return <main className="wrap report">
    <div className="report-title">
      <button className="plain back" onClick={back}><ArrowLeft/>我也试试</button>
      <span className="tag">{result?.example?"示例 · ":""}好友分享 · 只读</span>
    </div>
    {error?<div className="empty outline"><h2>{error}</h2>
      <button className="btn primary small" onClick={back}>检测我的薯条</button></div>:
      !result?<LoaderCircle className="spin"/>:
      <div className="report-grid">
        <div className="visual outline">
          <div className="visual-head">
            <div className="switch" role="group" aria-label="图上显示">
              <button aria-pressed={mode==="prediction"} onClick={()=>setMode("prediction")}>预测分</button>
              <button aria-pressed={mode==="mine"} onClick={()=>setMode("mine")}>好友试吃分</button>
            </div>
            <span className="subtle">共 {result.count} 根</span>
          </div>
          <Photo scan={{...result,id:"shared"}} source={"/api/shared/"+key+"/preview"} selected={current?.id}
            imageReady={setImage} select={setSelection} mode={mode} adding={false} start={null} mark={()=>{}}/>
        </div>
        <aside className="sidebar outline">
          <section className="grade shared-grade">
            <div><strong>整盒预测</strong><div className="grade-number">{result.score??"–"}</div></div>
            <div><strong>试吃均分</strong><div className="grade-number">{result.personal??"–"}</div></div>
          </section>
          <section className="taste shared-stats">
            {current?<><FryFocus image={image} fry={current} mode={mode} shared/>
              <p className="subtle">点图上的分数看其他薯条，已试吃 {result.rated} 根。</p>
            </>:<p>暂时没有薯条标记。</p>}
            <button className="btn primary full" onClick={back}><ImagePlus/>检测我的薯条</button>
          </section>
        </aside>
      </div>}
  </main>
}
