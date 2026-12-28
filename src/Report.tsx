import {useRef, useState} from "react"
import {ArrowLeft, Check, ChevronLeft, ChevronRight, CircleHelp, Crown, MousePointerClick,
  PencilLine, Plus, Trash2, Undo2} from "lucide-react"
import {type Action, type Point, type Scan, cloud, err, request, topFry} from "./data"
import {Rating} from "./Rating"
import {FryFocus} from "./FryFocus"
import {CloudActions} from "./Cloud"
import {Dialog} from "./Dialog"
import {Photo, type Mode} from "./Photo"

type Props={
  scan:Scan
  update:(s:Scan)=>void
  fail:(msg:string)=>void
  back:()=>void
  explain:()=>void
  openHistory:()=>void
}
type Editing="none"|"edit"|"add"

export function Report({scan,update,fail,back,explain,openHistory}:Props){
  const {fries,score,personal,count,rated}=scan
  const winner=topFry(fries)
  const best=fries.filter(f=>f.predicted===winner?.predicted)
  const [mode,setMode]=useState<Mode>("prediction")
  const [selection,setSelection]=useState<string|undefined>(()=>fries.find(f=>f.rating===null)?.id??fries[0]?.id)
  const [image,setImage]=useState<HTMLImageElement>()
  const panel=useRef<HTMLElement>(null)
  const visual=useRef<HTMLDivElement>(null)
  const [editing,setEditing]=useState<Editing>(count?"none":"edit")
  const [point,setPoint]=useState<Point|null>(null)
  const [pending,setPending]=useState(false)
  const [removing,setRemoving]=useState(false)
  const selected=fries.find(f=>f.id===selection)
  const index=fries.findIndex(f=>f.id===selection)
  const complete=count>0&&count===rated
  const blind=mode==="blind"
  const adding=editing==="add"

  function select(id?:string){
    if(!pending)setSelection(id)
  }
  function selectFromPhoto(id:string){
    if(pending)return
    select(id)
    if(editing==="none")requestAnimationFrame(()=>{
      panel.current?.scrollIntoView({block:"nearest",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"})
    })
  }
  function nextUnrated(){
    const next=[...fries.slice(index+1),...fries.slice(0,index)].find(f=>f.rating===null)
    if(next)select(next.id)
    if(matchMedia("(max-width:850px)").matches)visual.current?.scrollIntoView({block:"nearest"})
  }
  function review(){
    if(mode==="mine"){openHistory();return}
    setMode("mine")
    visual.current?.scrollIntoView({block:"nearest"})
  }
  function edit(mode:Editing){
    setEditing(mode)
    setPoint(null)
  }
  function step(delta:number){
    if(count)select(fries[(index+count+delta)%count].id)
  }
  async function apply(action:Action){
    if(pending)return false
    setPending(true)
    try{
      const result=await request<Scan>("scans/"+scan.id,{
        method:"PATCH",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...action,revision:scan.revision}),
      })
      update(result)
      if(action.op==="add"){
        setSelection(result.fries[result.count-1].id)
        edit("edit")
      }else if(action.op==="remove"){
        setSelection(result.fries[Math.min(index,result.count-1)]?.id)
      }
      return true
    }catch(e){fail(err(e));return false}
    finally{setPending(false);setRemoving(false)}
  }
  function mark(p:Point){
    if(point)void apply({op:"add",a:point,b:p})
    else setPoint(p)
  }

  return <main className="wrap report">
    <div className="report-title">
      <button className="plain back" onClick={back}><ArrowLeft/>重新检测</button>
      {cloud?<CloudActions scan={scan} selected={selected} busy={pending} update={update}/>:
        scan.example?<span className="tag">示例照片 · 不计入训练集</span>:
        <span className="saved"><Check/>已存至历史记录</span>}
    </div>
    <div className="report-grid">
      <div className="visual outline" ref={visual}>
        <div className="visual-head">
          <div className="switch" role="group" aria-label="图上显示">
            {([["prediction","预测分"],["mine","我的评分"],["blind","盲评"]] as const).map(([key,label])=>
              <button key={key} aria-pressed={mode===key} onClick={()=>setMode(key)}>{label}</button>)}
          </div>
          <button className="plain edit-toggle" onClick={()=>edit(editing==="none"?"edit":"none")}>
            {editing==="none"?<><PencilLine/>校正标记</>:<><Check/>完成校正</>}
          </button>
        </div>
        {count>0&&editing==="none"&&<div className="pick-tip"><MousePointerClick/>
          {blind?"按编号选薯条，试吃后再揭晓预测分":mode==="mine"?"点薯条查看或修改评分，横线表示还没评":"图上是预测分，点一根薯条给它打分"}
        </div>}
        <Photo scan={scan} imageReady={setImage} select={selectFromPhoto} selected={selected?.id} mode={mode} adding={adding} start={point} mark={mark}/>
        {editing!=="none"&&<div className="correction">
          {adding?<><p aria-live="polite">{point?"再点这根薯条的另一端。":"请点在漏掉的薯条一端。"}</p>
            <button className="plain" disabled={pending} onClick={()=>edit("edit")}><Undo2/>取消</button></>:
            <><button className="plain" disabled={pending} onClick={()=>edit("add")}><Plus/>补标一根</button>
              {selected&&<button className="plain delete" disabled={pending} onClick={()=>setRemoving(true)}><Trash2/>移除选中标记</button>}</>}
        </div>}
      </div>
      <aside className="sidebar outline">
        <section className="grade">
          <div>
            <button className="grade-title" onClick={explain}>{mode==="mine"?"试吃均分":"整盒预测"}<CircleHelp/></button>
            <div className="grade-number">{blind?"?":(mode==="mine"?personal:score)??"–"}<small> / 100</small></div>
          </div>
          <div className="grade-detail">
            <strong>共 {count} 根薯条</strong>
            {winner&&mode==="prediction"?
              <button className="best-link" onClick={()=>select(best[(best.findIndex(f=>f.id===selection)+1)%best.length].id)}>
                <Crown fill="#ffcf33"/>{best.length>1?"并列最高":"最高"} {winner.predicted} 分
              </button>:
              <span>{blind?"已隐藏预测分":mode==="mine"?rated+" 根已评分":"等待标记"}</span>}
          </div>
        </section>
        {!count ? <section className="no-fries">
          <h2>还没找到薯条</h2>
          <p>换张光线充足、薯条铺开的照片，或点薯条的两端手动补标。</p>
          <button className="btn small" disabled={adding} onClick={()=>edit("add")}><Plus/>{adding?"请点照片":"手动补标"}</button>
        </section> : <section className="taste" ref={panel}>
          <div className="taste-title"><h2>给这根打分</h2>
            <span className={complete?"done":""} role="status">{complete?"已全部评分":"已评 "+rated+" / "+count}</span>
          </div>
          <div className="progress"><div style={{width:rated/count*100+"%"}}/></div>
          {selected&&<>
            <div className="turn">
              <button className="icon" aria-label="上一根" disabled={count===1||pending} onClick={()=>step(-1)}><ChevronLeft/></button>
              <FryFocus image={image} fry={selected} mode={mode}/>
              <button className="icon" aria-label="下一根" disabled={count===1||pending} onClick={()=>step(1)}><ChevronRight/></button>
            </div>
            <Rating key={selected.id} rating={selected.rating} pending={pending} complete={complete} mine={mode==="mine"}
              save={rating=>apply({op:"rate",fry:selected.id,rating})} next={nextUnrated} review={review}/>
          </>}
        </section>}
      </aside>
    </div>
    {removing&&selected&&<Dialog title="移除这根薯条的标记？" close={()=>setRemoving(false)}>
      <FryFocus image={image} fry={selected} mode={mode}/>
      <p>{selected.rating!=null?"这根薯条的试吃分也会删除。":""}整盒预测分会重新计算。</p>
      <div className="modal-actions">
        <button className="btn small" onClick={()=>setRemoving(false)}>取消</button>
        <button className="btn small primary" disabled={pending} onClick={()=>apply({op:"remove",fry:selected.id})}>确认移除</button>
      </div>
    </Dialog>}
  </main>
}
