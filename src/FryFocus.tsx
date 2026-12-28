import {useLayoutEffect, useRef} from "react"
import {type Fry} from "./data"
import {fryStroke, scoreLabel, type Mode} from "./Photo"

// Draw from the already loaded photo. Do not refetch a private preview on every selection.
function FryCrop({image, fry}:{image?:HTMLImageElement; fry:Fry}) {
  const canvas=useRef<HTMLCanvasElement>(null)
  useLayoutEffect(()=>{
    const el=canvas.current
    const ctx=el?.getContext("2d")
    if(!el || !ctx || !image)return
    const [x,y,w,h]=fry.bbox
    const W=image.naturalWidth, H=image.naturalHeight
    const scale=Math.min(el.width/(w*W),el.height/(h*H))*.86
    const left=el.width/2-(x+w/2)*W*scale, top=el.height/2-(y+h/2)*H*scale
    const outline=new Path2D()
    fry.polygon.forEach(([px,py],i)=>{
      const a=left+px*W*scale,b=top+py*H*scale
      if(i===0)outline.moveTo(a,b)
      else outline.lineTo(a,b)
    })
    outline.closePath()
    const background=new Path2D(outline)
    background.rect(0,0,el.width,el.height)
    const draw=()=>{
      if(!el.clientWidth)return
      const density=el.width/el.clientWidth
      ctx.clearRect(0,0,el.width,el.height)
      ctx.drawImage(image,left,top,W*scale,H*scale)
      ctx.fillStyle="rgba(255,250,239,.44)"
      ctx.fill(background,"evenodd")
      ctx.lineWidth=fryStroke(fry,W*scale/density,H*scale/density)*density
      ctx.lineJoin="round"
      ctx.strokeStyle="#d82f19"
      ctx.stroke(outline)
    }
    const observer=new ResizeObserver(draw)
    observer.observe(el)
    draw()
    return ()=>observer.disconnect()
  },[image,fry])
  return <canvas ref={canvas} width={288} height={210} aria-hidden="true"/>
}

type Props={image?:HTMLImageElement;fry:Fry;mode:Mode;shared?:boolean}
export function FryFocus({image,fry,mode,shared}:Props){
  const {features, rating, predicted}=fry
  const color=features.dark_fraction>.2||features.hue<16?"上色偏深":features.saturation<160?"色泽偏浅":"色泽金黄"
  const texture=features.texture>5?"纹理明显":"纹理较浅"
  const label=mode==="prediction"?"预测":mode==="blind"?"盲评":shared?"试吃":"我打的"
  return <div className="fry-focus" aria-live="polite" aria-atomic="true">
    <FryCrop image={image} fry={fry}/>
    <div>
      <strong>{mode==="mine"&&rating===null?"未评分":label}
        <span className="score-echo">{scoreLabel(fry,mode)}</span>
        {mode!=="blind"&&(mode==="prediction"||rating!==null)&&"分"}</strong>
      <small>{mode==="blind"?"预测分已隐藏":mode==="mine"?"预测 "+predicted+" 分":shared?
        rating===null?"好友还没评分":"好友试吃 "+rating+" 分":color+" · "+texture}</small>
    </div>
  </div>
}
