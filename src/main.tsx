import {useEffect, useRef, useState} from "react"
import {createRoot} from "react-dom/client"
import {ArrowLeft, Check, ChevronRight, CircleHelp, Copy, Download, History, ImagePlus,
  Lightbulb, LoaderCircle, LockKeyhole, MessageCircle, RefreshCw, Smartphone, Trash2} from "lucide-react"
import "@fontsource/lilita-one/latin-400.css"
import "./style.css"
import {Dialog} from "./Dialog"
import {Home} from "./Home"
import {Report} from "./Report"
import {cloud, day, err, localDevice, photo, request, samples, type Phone, type Scan, type Summary} from "./data"
import {preparePhoto, SharedResult} from "./Cloud"
import {Feedback, FeedbackInbox} from "./Feedback"

function Help({close}: {close: () => void}) {
  return <Dialog title="拍照指南" close={close}>
    <img className="guide" src="/photos/classic.webp" alt="分开平铺的薯条示例"/>
    <div className="guide-tips">
      <p><b>先摊开，留点空隙</b>把薯条铺在素色盘子或白纸上，尽量让每根都露出两端。</p>
      <p><b>从正上方拍</b>用自然光，让薯条尽量占满画面。避开深阴影、手指和酱汁。</p>
      <p><b>拍完先别打乱位置</b>图上是预测分。点中一根，核对红框里的薯条，尝过后点口感就能保存试吃分。也可以自定义分数。漏掉或认错的可以手动校正。</p>
    </div>
    <button className="btn primary full" onClick={close}>知道了</button>
  </Dialog>
}

function About({close}: {close: () => void}) {
  return <Dialog title="美味分怎么算？" close={close}>
    <div className="guide-tips">
      <p><b>先看外观</b>{cloud?"服务器":"本机"}模型分出照片里可见的薯条，再按色泽 42%、表面纹理 24%、形态 17%、上色分布 17% 估分。偏好金黄、表面纹理清晰的薯条。</p>
      <p><b>整盒取平均</b>整盒预测分是图中所有标记的算术平均值，四舍五入到整数。你的试吃均分只算已评分的薯条。</p>
      <p><b>最后由你尝</b>照片无法确定咸度、温度和真实口感。试吃分单独保存，暂时不会改变预测。示例记录不会导出到训练集。</p>
      {cloud&&<p><b>试玩数据</b>照片和评分保存在运营者的服务器上，7 天后自动清理。清除 Cookie 或更换网址后无法找回。你可以在历史记录里手动删除。只有主动授权的照片与评分才会进入训练数据导出。</p>}
    </div>
    <button className="btn primary full" onClick={close}>知道了</button>
  </Dialog>
}

function Pair({close, fail}: {close: () => void; fail: (msg: string)=>void}) {
  const [link,setLink] = useState<Phone>()
  const [copied, setCopied] = useState(false)
  const [address, setAddress] = useState(false)
  useEffect(()=>{
    request<Phone>("phone", {method:"POST"}).then(setLink).catch(e=>fail(err(e)))
  }, [])
  return <Dialog title="用手机拍照" close={close}>
    {link ? <div className="phone">
      <p>手机和电脑连接同一局域网，用手机相机扫码打开。</p>
      <img className="qr" src={link.qr} alt="手机连接二维码"/>
      <button className="plain" onClick={async ()=>{
        try {await navigator.clipboard.writeText(link.url);setCopied(true)}
        catch{setAddress(true)}
      }}>{copied?<Check/>:<Copy/>}{copied?"已复制":"复制手机链接"}</button>
      {address && <input value={link.url} aria-label="手机链接" readOnly onFocus={e=>e.target.select()}/>}
      <p className="subtle">仅在可信网络使用。持链接者可查看和修改记录，请勿外传。连接将于 {new Date(link.expiry).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit"})} 失效。</p>
      <button className="btn small full" onClick={async ()=>{
        try{await request("phone",{method:"DELETE"});close()}catch(e){fail(err(e))}
      }}>断开手机连接</button>
    </div> : <LoaderCircle className="spin"/>}
  </Dialog>
}

function Records({back, fail, view}: {back:()=>void; fail:(msg:string)=>void; view:(id:string)=>void}) {
  const [items,setItems] = useState<Summary[]>()
  const [deleting,setDeleting] = useState<Summary>()
  const [exporting,setExporting] = useState(false)
  const load = ()=>request<Summary[]>("scans").then(setItems).catch(e=>fail(err(e)))
  useEffect(()=>{
    void load()
    const reload = ()=>void load()
    window.addEventListener("focus",reload)
    return ()=>window.removeEventListener("focus",reload)
  }, [])
  const count = items?.reduce((total, x)=>total + (x.example?0:x.rated),0)
  async function download(){
    setExporting(true)
    try{
      const res = await fetch("/api/export")
      if (!res.ok) throw new Error("导出失败，请检查本机存储空间或重新连接。")
      const url = URL.createObjectURL(await res.blob())
      const a = document.createElement("a")
      a.href = url
      a.download = "FriesDetect-training.zip"
      a.click()
      setTimeout(()=>URL.revokeObjectURL(url),60000)
    }catch(e){fail(err(e))}finally{setExporting(false)}
  }
  return <main className="wrap records">
    <button className="plain back" onClick={back}><ArrowLeft/>返回检测</button>
    <div className="records-head">
      <div><h1>历史记录</h1>
        <p>已积累 <b>{count??0}</b> 根试吃标注，示例不计入训练集。</p>
      </div>
      <div className="inline">
        <button aria-label="刷新记录" className="icon refresh" onClick={load}><RefreshCw/></button>
        <button className="btn small" disabled={!count||exporting} onClick={download}>
          {exporting?<LoaderCircle className="spin"/>:<Download/>}{exporting?"正在导出":cloud?"导出我的评分":"导出训练集"}
        </button>
      </div>
    </div>
    {cloud&&<p className="retention">仅此浏览器可管理。上传 7 天后自动删除，清除 Cookie 或更换网址后无法找回。</p>}
    {!items ? <LoaderCircle className="spin"/> : !items.length ? <div className="empty outline">
      <img src="/fries.svg" alt="" width={73}/><h2>还没有检测记录</h2>
      <p>上传照片后，检测结果和试吃分会自动保存在这里。</p>
      <button className="btn primary" onClick={back}><ImagePlus/>去检测</button>
    </div> : <div className="history-list">
      {items.map(s=><article key={s.id} className="history-row">
        <button className="history-link" onClick={()=>view(s.id)}>
          <img src={photo(s.id,"thumb")} alt="" loading="lazy"/>
          <div className="history-label">
            <b>{s.example ? samples[s.example] : day(s.created)}{s.example && <span className="tag">示例</span>}</b>
            <span>{s.count} 根薯条 · 已评分 {s.rated}/{s.count}{s.gallery?" · 首页公开":""}{s.share?" · 链接分享中":""}{s.consent?" · 已授权":""}</span>
          </div>
          <div className="history-grade"><b>{s.score??"–"}</b><span>整盒预测</span></div><ChevronRight/>
        </button>
        <button className="icon danger" aria-label="删除这次检测" onClick={()=>setDeleting(s)}><Trash2/></button>
      </article>)}
    </div>}
    {!!count && <p className="export-note">导出的 ZIP 包含照片、已评分的单根裁图、评分表和轮廓坐标。</p>}
    {deleting && <Dialog title="删除这次检测？" close={()=>setDeleting(undefined)}>
      <p>照片、检测结果和 {deleting.rated} 条试吃评分将一起删除，无法恢复。</p>
      <div className="modal-actions">
        <button className="btn small" onClick={()=>setDeleting(undefined)}>取消</button>
        <button className="btn primary small" onClick={async ()=>{
          try{
            await request(`scans/${deleting.id}?revision=${deleting.revision}`,{method:"DELETE"})
            setDeleting(undefined);void load()
          }catch(e){setDeleting(undefined);fail(err(e))}
        }}>确认删除</button>
      </div>
    </Dialog>}
  </main>
}

type Modal = "help" | "about" | "pair" | "feedback" | null
const hash = ()=>location.hash.slice(1)
function go(route="") {
  if(hash()!==route) location.hash=route
  window.scrollTo({top:0})
}

function App() {
  const [page,setPage]=useState(hash)
  const [modal,setModal]=useState<Modal>(null)
  const [busy,setBusy]=useState("")
  const [error,setError]=useState("")
  const [scan,setScan]=useState<Scan>()
  const uploadRef=useRef<HTMLInputElement>(null)
  const cameraRef=useRef<HTMLInputElement>(null)
  const close=()=>setModal(null)
  const fail=(msg:string)=>{setError(msg);close()}
  const toHistory=()=>go("history")
  const view=(id:string)=>go("scan/"+id)
  const toHome=()=>go()
  const pick=(camera:boolean)=>(camera?cameraRef:uploadRef).current?.click()
  const shared=(cloud&&page.startsWith("share/"))||page.startsWith("gallery/")
  const admin=!cloud&&localDevice
  const inbox=admin&&page==="inbox"
  const onHome=!shared&&!inbox&&(!page || (!page.startsWith("scan/")&&page!=="history"))
  useEffect(()=>{
    const change=()=>{setPage(hash());close();window.scrollTo(0,0)}
    window.addEventListener("hashchange",change)
    return ()=>window.removeEventListener("hashchange",change)
  },[])
  useEffect(()=>{
    let active=true
    if(!cloud&&page.startsWith("pair=")){
      const key=page.slice(5)
      history.replaceState(null,"",location.pathname)
      setBusy("连接电脑")
      request("pair",{method:"POST",headers:{"X-Pair-Key":key}})
        .catch(e=>fail(err(e))).finally(()=>{setBusy("");setPage("")})
    }else if(page.startsWith("scan/")&&page!=="scan/"+scan?.id){
      const id=page.slice(5)
      if(!/^[a-f0-9]{32}$/.test(id)){toHome();return}
      request<Scan>("scans/"+id).then(s=>{if(active)setScan(s)})
        .catch(e=>{if(active){toHistory();fail(err(e))}})
    }else if(!page.startsWith("scan/")){
      setScan(undefined)
    }
    return ()=>{active=false}
  },[page])
  async function analyse(file?:File,example?:string){
    if(busy)return
    if(file&&file.size>25*1024*1024){fail("请选择小于 25 MB 的照片。");return}
    setBusy("正在逐根检测")
    try{
      // A zero-length POST may arrive via the tunnel with chunked encoding.
      const body=example&&cloud ? "{}" : cloud&&file ? await preparePhoto(file) : file
      const s=await request<Scan>(example?"examples/"+example:"scans",{method:"POST",body})
      setScan(s);view(s.id)
    }catch(e){fail(err(e))}finally{setBusy("")}
  }
  useEffect(()=>{
    if(!onHome||modal||busy)return
    const paste=(e:ClipboardEvent)=>{
      const file=e.clipboardData?.files[0]
      if(file?.type.startsWith("image/"))void analyse(file)
    }
    window.addEventListener("paste",paste)
    return ()=>window.removeEventListener("paste",paste)
  },[onHome,modal,busy])
  function read(el:HTMLInputElement){
    const file=el.files?.[0]
    if(file)void analyse(file)
    el.value=""
  }
  return <>
    <header className="topbar">
      <div className="wrap bar-inner">
        <button className="brand" onClick={toHome} aria-label="FriesDetect 首页">
          <img src="/fries.svg" alt=""/>FriesDetect
        </button>
        <nav>
          <button className="plain guide-button" onClick={()=>setModal("help")} aria-label="拍照指南">
            <CircleHelp/><span>拍照指南</span>
          </button>
          <button className="history-button" aria-label="历史记录" onClick={toHistory}><History/><span>历史<span>记录</span></span></button>
          {inbox?<button className="plain feedback-button" onClick={toHome}><ArrowLeft/>首页</button>:
            <button className="plain feedback-button" onClick={()=>setModal("feedback")}><MessageCircle/>反馈</button>}
        </nav>
      </div>
    </header>
    <input hidden ref={uploadRef} type="file" accept="image/jpeg,image/png,image/webp,image/heic,image/heif,image/avif,.heic,.heif" onChange={e=>read(e.target)} />
    <input hidden ref={cameraRef} type="file" accept="image/*" capture="environment" onChange={e=>read(e.target)}/>
    {inbox ? <FeedbackInbox back={toHome}/>
      :shared ? <SharedResult key={page} page={page} back={toHome} example={id=>analyse(undefined,id)}/>
      :onHome ? <Home pick={pick} upload={file=>analyse(file)} view={key=>go("gallery/"+key)} connect={()=>setModal("pair")}/>
      :page==="history"? <Records back={toHome} view={view} fail={fail}/>
      :scan&&page==="scan/"+scan.id ? <Report key={scan.id} scan={scan} update={setScan} fail={fail}
          back={toHome} explain={()=>setModal("about")} openHistory={toHistory}/>
      :<main className="wrap loading"><LoaderCircle className="spin"/></main>}
    <footer className="wrap footer">
      <span><LockKeyhole/>{cloud?"云端试玩 · 记录保留 7 天":"照片和评分仅保存在"+(localDevice?"本机":"连接的电脑")+"上"}</span>
      <button onClick={()=>setModal("about")} className="plain"><Lightbulb/>评分说明</button>
    </footer>
    {modal==="help"&&<Help close={close}/>}
    {modal==="about"&&<About close={close}/>}
    {modal==="feedback"&&<Feedback close={close} openInbox={admin?()=>go("inbox"):undefined}
      page={shared?"shared":page==="history"?"history":page.startsWith("scan/")?"report":"home"}/>}
    {!cloud&&modal==="pair"&&<Pair close={close} fail={fail}/>}
    {busy&&<Dialog title={busy}>
      <div className="pending">
        {busy==="连接电脑"? <Smartphone/>:<img src="/fries.svg" alt=""/>}
        <span><LoaderCircle className="spin"/>{busy==="连接电脑"?"正在配对…":"寻找薯条轮廓，计算美味分…"}</span>
      </div>
    </Dialog>}
    {error&&<Dialog title="操作未完成" close={()=>setError("")}>
      <p role="alert">{error}</p>
      <button className="btn small full" onClick={()=>setError("")}>知道了</button>
    </Dialog>}
  </>
}

createRoot(document.getElementById("root")!).render(<App/>)

