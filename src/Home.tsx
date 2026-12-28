import {useEffect, useState, type DragEvent} from "react"
import {ArrowUpRight, Camera, ImagePlus, MousePointer2, RefreshCw, ScanLine, Smartphone} from "lucide-react"
import {cloud, localDevice, request} from "./data"
import {chooseCards, exampleResult, starters, type Card} from "./gallery"

export function Spark({className=""}: {className?: string}) {
  return <svg className={className} viewBox="0 0 40 48" aria-hidden="true">
    <path d="M20 2C22 16 25 20 38 23C25 26 22 31 20 46C17 32 14 27 2 24C16 20 17 15 20 2Z"
      fill="currentColor" stroke="var(--ink)" strokeWidth="3" strokeLinejoin="round"/>
  </svg>
}

type Props = {
  pick: (camera: boolean) => void
  upload: (file: File) => void
  view: (key: string) => void
  connect: () => void
}

function Gallery({view}:Pick<Props,"view">){
  const [cards,setCards]=useState(()=>chooseCards([],[]))
  const [turn,setTurn]=useState(0)
  const [loading,setLoading]=useState(false)
  const [error,setError]=useState(false)
  useEffect(()=>{
    if(!cloud){
      if(turn)setCards(previous=>chooseCards([],previous))
      return
    }
    const controller=new AbortController()
    const {signal}=controller
    setLoading(true)
    setError(false)
    request<Card[]>("gallery",{signal,cache:"no-store"}).then(posts=>{
      if(!signal.aborted&&(posts.length||turn))setCards(previous=>chooseCards(posts,previous))
    }).catch(()=>{
      if(signal.aborted)return
      setCards(previous=>chooseCards([],previous))
      setError(true)
    }).finally(()=>{if(!signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[turn])
  function unavailable(key:string){
    if(exampleResult(key))return
    setCards(previous=>{
      const demo=starters.find(s=>!previous.some(c=>c.key===s.key))
      return demo?previous.map(c=>c.key===key?demo:c):previous
    })
  }
  return <section className="examples" aria-labelledby="gallery-title">
    <div className="example-head">
      <div className="sparkle-pair" aria-hidden="true"><Spark/><Spark/></div>
      <h2 id="gallery-title">大家的薯条</h2>
      <span>点开照片，看每根薯条的预测分</span>
      <button className="plain gallery-refresh" onClick={()=>setTurn(n=>n+1)} disabled={loading}
        title="刷新薯条照片">
        <RefreshCw key={turn} className={loading?"spin":turn?"turned":""} aria-hidden="true"/>换一换
      </button>
    </div>
    {error&&<p role="status" className="gallery-error">暂时加载不了公开照片，先看看这三盒示例吧。</p>}
    <div className="example-grid" aria-busy={loading} aria-live="polite">
      {cards.map(({key,score},i)=>{
        const demo=exampleResult(key)
        return <button key={key} className="sample outline" onClick={()=>view(key)}
          aria-label={`第 ${i+1} 盒，整盒预测 ${score} 分，查看每根薯条的分数`}>
          <div className="sample-image"><img src={demo?`/photos/${key}.webp`:`/api/gallery/${key}/thumb`}
            onError={()=>unavailable(key)} alt="" className={key==="wave"?"wave":""}/></div>
          <div className="sample-title">
            <span>整盒<strong>{score}</strong>分</span><ArrowUpRight aria-hidden="true" strokeWidth={2.4}/>
          </div>
        </button>
      })}
    </div>
  </section>
}

export function Home({pick, upload, view, connect}: Props) {
  const [dragging, setDragging] = useState(false)
  const camera = cloud || !localDevice || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)
  function drop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) upload(file)
  }
  return <main className="wrap home" onDragOver={e=>{e.preventDefault(); setDragging(true)}}
    onDragLeave={e=>{if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false)}} onDrop={drop}>
    <section className="hero outline">
      <div className="hero-dots"/>
      <div className="checker"/>
      <div className="hero-copy">
        <h1>哪根薯条<span>最好吃<svg viewBox="0 0 210 19" aria-hidden="true" preserveAspectRatio="none">
          <path fill="currentColor" d="M4 12Q75 -4 186 3L207 7Q213 11 200 11Q107 7 60 12L14 17Q-5 20 4 12Z"/>
          <path d="M96 15Q143 10 182 14" stroke="currentColor" strokeWidth="3.4" strokeLinecap="round" fill="none"/>
        </svg></span>？</h1>
        <p>上传一张照片，预测每根薯条和整盒的美味分。</p>
        <div className="hero-actions">
          <button className="btn primary" onClick={()=>pick(false)}><ImagePlus/>上传照片</button>
          <button className="btn" onClick={()=>camera ? pick(true) : connect()}>
            {camera ? <Camera/> : <Smartphone/>}{camera ? "拍照检测" : "手机拍照"}
          </button>
        </div>
        {cloud ? <div className="trial-note">照片会上传到试玩服务器，默认私密，保存 7 天。<br/>请只拍薯条，避开人脸和个人信息。</div> : <div className="formats">
          <span><MousePointer2 size={15} fill="currentColor"/>也可将照片拖到这里</span>
          <span>支持 JPG、PNG、WebP、HEIC</span>
        </div>}
      </div>
      <div className="art" aria-hidden="true">
        <Spark className="spark big"/>
        <Spark className="spark mini"/>
        <Spark className="spark right"/>
        <img className="detective" src="/detective.webp" alt="" fetchPriority="high" width={410} height={410}/>
      </div>
      {dragging && <div className="drop"><ScanLine size={48}/>松开即可检测</div>}
    </section>
    <Gallery view={view}/>
  </main>
}
