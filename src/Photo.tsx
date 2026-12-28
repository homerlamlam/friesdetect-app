import {useEffect, useMemo, useRef, useState, type MouseEvent} from "react"
import {Check, Crown, Download, Eye, EyeOff, ZoomOut, ZoomIn} from "lucide-react"
import {num, photo, topFry, type Fry, type Point, type Result} from "./data"
import {layoutMarkers, type Marker} from "./markers"

export type Mode = "prediction" | "mine" | "blind"
export const scoreLabel = (f:Fry, mode:Mode)=>mode==="prediction"?f.predicted:mode==="mine"?f.rating??"–":"#"+num(f.number)
const clamp=(x:number,lo:number,hi:number)=>Math.max(lo,Math.min(x,hi))

// Area divided by length estimates thickness without counting a tilted fry's bounding box.
// The detector normalizes area by image area, but length by the longest image side.
export function fryStroke(f:Fry, w:number, h:number, focused=false){
  const {area,length,width}=f.features
  const thickness=area>0&&length>0 ? area*Math.min(w,h)/length : (width||0)*Math.max(w,h)
  const t=clamp((thickness-6)/38,0,1)
  return focused ? 1.1+.7*t : .75+.5*t
}

function savePhoto(img:HTMLImageElement, scan:Result & {id:string}, mode:Mode, markers:Marker[], dims:Point){
  const c=document.createElement("canvas")
  const w=img.naturalWidth,h=img.naturalHeight
  const [displayW,displayH]=dims
  const bottom=Math.round(w*.09)
  c.width=w;c.height=h+bottom
  const ctx=c.getContext("2d")!
  ctx.drawImage(img,0,0)
  const winner=mode==="prediction"?topFry(scan.fries):null
  ctx.save()
  ctx.scale(w/displayW,h/displayH)
  ctx.lineJoin="round"
  for(const [i,f] of scan.fries.entries()){
    ctx.beginPath()
    f.polygon.forEach(([x,y])=>ctx.lineTo(x*displayW,y*displayH))
    ctx.closePath()
    ctx.lineWidth=fryStroke(f,displayW,displayH)
    ctx.strokeStyle="#ffffffd5";ctx.stroke()
    const tag=markers[i]
    if(tag.leader){
      ctx.beginPath()
      ctx.moveTo(f.center[0]*displayW,f.center[1]*displayH)
      ctx.lineTo(tag.x,tag.y)
      ctx.strokeStyle="#311e14";ctx.stroke()
    }
  }
  ctx.textAlign="center";ctx.textBaseline="middle"
  ctx.strokeStyle="#321e16"
  scan.fries.forEach((f,i)=>{
    const {x,y,width,height,fontSize}=markers[i]
    ctx.fillStyle=f.predicted===winner?.predicted?"#ffd43c":"#fffdf8"
    ctx.lineWidth=height<22?1:1.5
    ctx.beginPath()
    ctx.roundRect(x-width/2,y-height/2,width,height,height/2)
    ctx.fill();ctx.stroke()
    ctx.fillStyle="#321e16"
    ctx.font="bold "+fontSize+"px Arial"
    ctx.fillText(String(scoreLabel(f,mode)),x,y+.5,width-4)
  })
  ctx.restore()
  ctx.textBaseline="middle"
  ctx.fillStyle="#ffde63";ctx.fillRect(0,h,w,bottom)
  ctx.font="900 "+w*.039+"px 'Lilita One',Arial";ctx.fillStyle="#321e16";ctx.textAlign="left"
  ctx.fillText("FriesDetect",.04*w,h+bottom*.53)
  ctx.font="bold "+w*.032+"px sans-serif";ctx.textAlign="right"
  const caption=mode==="blind"?"仅编号":mode==="mine"?"试吃均分 "+(scan.personal??"–"):"整盒预测 "+(scan.score??"–")
  ctx.fillText(scan.count+" 根  ·  "+caption,w*.96,h+bottom*.53)
  c.toBlob(blob=>{
    if(!blob)return
    const a=document.createElement("a")
    a.href=URL.createObjectURL(blob)
    a.download="FriesDetect-"+scan.id.slice(0,6)+".jpg"
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  },"image/jpeg",.95)
}

type Props={
  scan:Result & {id:string}
  source?:string
  imageReady?:(image:HTMLImageElement)=>void
  imageError?:()=>void
  select:(s:string)=>void
  selected?:string
  mode:Mode
  adding:boolean
  start:Point|null
  mark:(p:Point)=>void
}

export function Photo({scan,source,select,selected,mode,adding,start,mark,imageReady,imageError}:Props){
  const board=useRef<HTMLDivElement>(null)
  const img=useRef<HTMLImageElement>(null)
  const [dims,setDims]=useState<Point>([600,400])
  const [loaded,setLoaded]=useState(false)
  const [zoom,setZoom]=useState(false)
  const [original,setOriginal]=useState(false)
  const [w,h]=dims
  const {fries, width, height}=scan
  const winner=mode==="prediction"?topFry(fries):null
  const group=useMemo(()=>{
    if(!fries.length)return {x:.5,y:.5,width:1,height:1}
    const left=Math.min(...fries.map(f=>f.bbox[0]))
    const right=Math.max(...fries.map(f=>f.bbox[0]+f.bbox[2]))
    const top=Math.min(...fries.map(f=>f.bbox[1]))
    const bottom=Math.max(...fries.map(f=>f.bbox[1]+f.bbox[3]))
    return {x:(left+right)/2,y:(top+bottom)/2,width:right-left,height:bottom-top}
  },[fries])
  const markers=useMemo(()=>layoutMarkers(fries,w,h,f=>String(scoreLabel(f,mode))),[fries,w,h,mode])
  const hidden=original&&!adding
  useEffect(()=>setOriginal(false),[adding, mode, selected])
  useEffect(()=>{
    const frame=board.current?.parentElement
    const point=fries.find(f=>f.id===selected)?.center
    if(!frame||!point||!zoom)return
    const x=point[0]*frame.scrollWidth, y=point[1]*frame.scrollHeight
    if(x<frame.scrollLeft+32||x>frame.scrollLeft+frame.clientWidth-32)
      frame.scrollLeft=x-frame.clientWidth/2
    if(y<frame.scrollTop+32||y>frame.scrollTop+frame.clientHeight-32)
      frame.scrollTop=y-frame.clientHeight/2
  },[selected])
  useEffect(()=>{
    const observer=new ResizeObserver(entries=>{
      const {width,height}=entries[0].contentRect
      if(width&&height)setDims([width,height])
    })
    observer.observe(board.current!)
    return ()=>observer.disconnect()
  },[])
  function click(e:MouseEvent){
    if(!adding)return
    const r=board.current!.getBoundingClientRect()
    mark([clamp((e.clientX-r.left)/r.width,0,1),clamp((e.clientY-r.top)/r.height,0,1)])
  }
  function magnify(){
    setZoom(!zoom)
    const focus=fries.find(f=>f.id===selected)?.center??[.5,.5]
    requestAnimationFrame(()=>{
      const frame=board.current?.parentElement
      if(!frame)return
      const x=group.width*frame.scrollWidth<frame.clientWidth ? group.x : focus[0]
      const y=group.height*frame.scrollHeight<frame.clientHeight ? group.y : focus[1]
      frame.scrollLeft=frame.scrollWidth*x-frame.clientWidth/2
      frame.scrollTop=frame.scrollHeight*y-frame.clientHeight/2
    })
  }
  return <div className="photo-shell">
    <div className={"photo-scroll"+(zoom?" zoomed":"")}>
      <div ref={board} className={"photo-board"+(adding?" marking":"")} onClick={click}
        style={{aspectRatio:width+"/"+height, width:zoom?"200%":`min(100%, ${Math.round(61*width/height)}vh)`}}>
        <img draggable={false} className="photo" ref={img} src={source??photo(scan.id)} alt="本次薯条检测照片" onError={imageError}
          onLoad={e=>{setLoaded(true);imageReady?.(e.currentTarget)}}/>
        {!hidden&&<svg viewBox="0 0 1000 1000" preserveAspectRatio="none" className="outlines">
          {fries.map(f=><polygon key={f.id} points={f.polygon.map(([x,y])=>x*1000+","+y*1000).join(" ")}
            strokeWidth={fryStroke(f,w,h,f.id===selected&&!adding)}
            vectorEffect="non-scaling-stroke" onClick={()=>{if(!adding)select(f.id)}}
            className={f.id===selected&&!adding?"focused":""}/>)}
          {!adding&&fries.map((f,i)=>{
            const {x,y,leader}=markers[i]
            if(!leader)return null
            return <line key={f.id} x1={x/w*1000} y1={y/h*1000} x2={f.center[0]*1000} y2={f.center[1]*1000}
              strokeWidth={fryStroke(f,w,h)} vectorEffect="non-scaling-stroke"/>
          })}
        </svg>}
        {!adding&&!hidden&&fries.map((f,i)=>{
          const isBest=f.predicted===winner?.predicted
          const val=scoreLabel(f,mode)
          const tag=markers[i]
          return <button key={f.id} className={"marker"+(tag.height<22?" compact":"")+(f.id===selected?" chosen":"")+(isBest?" best":"")}
            onClick={()=>select(f.id)} aria-pressed={f.id===selected}
            aria-label={mode==="blind"?"薯条 "+val:(mode==="prediction"?"预测 "+val+" 分":f.rating===null?"还没评分":"试吃 "+val+" 分")}
            style={{left:tag.x,top:tag.y,fontSize:tag.fontSize,height:tag.height,width:tag.width}}>
            {isBest&&!tag.leader&&tag.height>=20&&tag.y>tag.height*1.3&&<Crown className="crown" fill="#ffce28" strokeWidth={2.6}/>}
            {val}
            {f.rating!==null&&mode!=="mine"&&<i><Check size={10} strokeWidth={4}/></i>}
          </button>
        })}
        {adding&&start&&<span className="start-point" style={{left:start[0]*100+"%",top:start[1]*100+"%"}}/>}
      </div>
    </div>
    <div className="photo-tools">
      <button className="plain" onClick={magnify}>{zoom?<ZoomOut/>:<ZoomIn/>}{zoom?"缩小":"放大"}</button>
      <button className="plain" aria-pressed={hidden} disabled={adding||!scan.count} onClick={()=>setOriginal(!hidden)}>
        {hidden?<EyeOff/>:<Eye/>}{hidden?"显示标记":"看原图"}
      </button>
      <button className="plain" disabled={!loaded||adding||!scan.count} onClick={()=>savePhoto(img.current!,scan,mode,markers,dims)}><Download/>保存标分图</button>
    </div>
  </div>
}
