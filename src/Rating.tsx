import {useRef, useState} from "react"
import {ArrowRight, Check, ChevronDown, ChevronUp, Eraser, ListCheck, LoaderCircle, SlidersHorizontal} from "lucide-react"

const choices=[[20,"难吃"],[50,"一般"],[75,"好吃"],[90,"很棒"],[100,"满分"]] as const

type Props={
  rating:number|null
  pending:boolean
  complete:boolean
  mine:boolean
  save:(value:number|null)=>Promise<boolean>
  next:()=>void
  review:()=>void
}

export function Rating({rating,pending,complete,mine,save,next,review}:Props){
  const [exact,setExact]=useState(false)
  const [value,setValue]=useState("")
  const [sending,setSending]=useState<number|null>()
  const [cleared,setCleared]=useState(false)
  const editor=useRef<HTMLFormElement>(null)
  const controls=useRef<HTMLDivElement>(null)
  const valid=value!==""&&Number.isInteger(Number(value))&&Number(value)>=0&&Number(value)<=100
  async function rate(n:number|null){
    if(pending)return
    setSending(n)
    const accepted=await save(n)
    setSending(undefined)
    if(accepted){
      setExact(false)
      setCleared(n===null)
      requestAnimationFrame(()=>controls.current?.scrollIntoView({block:"nearest"}))
    }
  }
  function toggle(){
    setValue(String(rating??""))
    setExact(!exact)
    if(!exact)requestAnimationFrame(()=>editor.current?.scrollIntoView({block:"nearest"}))
  }
  return <div className="rating" ref={controls}>
    <div className="taste-question">
      <strong>这根好吃吗？</strong><span>点一下就保存</span>
    </div>
    <div className="quick" role="group" aria-label="选择口感，立即保存试吃分">
      {choices.map(([n,t])=><button type="button" disabled={pending} aria-pressed={rating===n}
        key={n} onClick={()=>rate(n)}>{t}<span>{n} 分</span></button>)}
    </div>
    <div className="tweak">
      <button className="plain custom-score" disabled={pending} aria-expanded={exact} onClick={toggle}>
        <SlidersHorizontal/>{exact?"收起自定义":"自定义分数"}{exact?<ChevronUp/>:<ChevronDown/>}
      </button>
      {rating!==null&&<button className="plain reset" disabled={pending} onClick={()=>rate(null)}>
        <Eraser/>清除评分</button>}
    </div>
    {exact&&<form className="rate-form" ref={editor} onSubmit={e=>{
      e.preventDefault()
      if(valid)void rate(Number(value))
    }}>
      <label className="rate-instruction" htmlFor="taste-number">拖动滑杆或输入 0–100 分</label>
      <div className="range-line">
        <input aria-label="调整试吃分" type="range" min="0" max="100" step="1" value={valid?value:50} disabled={pending}
          className={valid?"":"unrated"}
          style={{background:"linear-gradient(90deg, var(--red) "+(valid?value:0)+"%, var(--soft) "+(valid?value:0)+"%)"}}
          onChange={e=>setValue(e.target.value)} onPointerUp={e=>{if(!valid)setValue(e.currentTarget.value)}}/>
        <label><input id="taste-number" type="number" min={0} max={100} step={1} inputMode="numeric" aria-label="输入试吃分"
          placeholder="–" value={value} disabled={pending} onChange={e=>setValue(e.target.value)}/>分</label>
      </div>
      <button type="submit" className="btn primary full save" disabled={!valid||pending}>
        <Check/>{valid?"保存 "+value+" 分":"保存评分"}
      </button>
    </form>}
    <div className="rate-status" role="status">
      {sending!==undefined?<span><LoaderCircle className="spin"/>{sending===null?"正在清除…":"正在保存 "+sending+" 分…"}</span>
        :rating!==null?<span className="saved"><Check/>已保存 · 我打了 {rating} 分</span>
        :cleared?<span>已清除评分</span>:null}
    </div>
    {rating!==null&&!exact&&!pending&&(
      complete?<button className="btn small full next-score" onClick={review}><ListCheck/>{mine?"查看历史记录":"查看我的评分"}</button>
        :<button className="btn primary small full next-score" onClick={next}>评下一根<ArrowRight/></button>)}
  </div>
}
