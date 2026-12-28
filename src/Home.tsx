import {useState, type DragEvent} from "react"
import {ArrowUpRight, Camera, ImagePlus, MousePointer2, ScanLine, Smartphone} from "lucide-react"
import {cloud, localDevice, samples} from "./data"

export function Spark({className=""}: {className?: string}) {
  return <svg className={className} viewBox="0 0 40 48" aria-hidden="true">
    <path d="M20 2C22 16 25 20 38 23C25 26 22 31 20 46C17 32 14 27 2 24C16 20 17 15 20 2Z"
      fill="currentColor" stroke="var(--ink)" strokeWidth="3" strokeLinejoin="round"/>
  </svg>
}

type Props = {
  pick: (camera: boolean) => void
  upload: (file: File) => void
  example: (name: string) => void
  connect: () => void
}

export function Home({pick, upload, example, connect}: Props) {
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
    <section className="examples">
      <div className="example-head">
        <div className="sparkle-pair" aria-hidden="true"><Spark/><Spark/></div>
        <h2>试试示例</h2><span>点击照片，体验检测效果</span>
      </div>
      <div className="example-grid">
        {Object.entries(samples).map(([key,title])=>
          <button key={key} className="sample outline" onClick={()=>example(key)}>
            <div className="sample-image"><img src={`/photos/${key}.webp`} alt="" width="1536" height="1024"/></div>
            <div className="sample-title">{title}<ArrowUpRight aria-hidden="true" strokeWidth={2.4}/></div>
          </button>)}
      </div>
    </section>
  </main>
}
