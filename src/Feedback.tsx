import {useEffect, useState} from "react"
import {ArrowLeft, Check, Inbox, LoaderCircle, MessageCircle, RefreshCw, Send} from "lucide-react"
import {Dialog} from "./Dialog"
import {day, err, request} from "./data"

const labels={recognition:"识别不准", rating:"打分体验", idea:"功能建议", other:"其他"}
const pages={home:"首页",report:"检测结果",history:"历史记录",shared:"好友分享"}
type Kind=keyof typeof labels
type Screen=keyof typeof pages
const choices=Object.keys(labels) as Kind[]
const prompts={
  recognition:"比如，哪几根没识别出来？当时薯条是怎么摆的？",
  rating:"比如，点了哪个按钮？你原本希望看到什么？",
  idea:"比如，吃薯条时，你还希望它能帮你做什么？",
  other:"说说刚才发生了什么，或者你想改进的地方。",
}
function randomKey(){
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("")
}

export function Feedback({page,close,openInbox}:{page:Screen;close:()=>void;openInbox?:()=>void}){
  const [kind,setKind]=useState<Kind>("other")
  const [note,setNote]=useState("")
  const [sending,setSending]=useState(false)
  const [error,setError]=useState("")
  const [done,setDone]=useState(false)
  const [key,setKey]=useState(randomKey)
  async function submit(){
    if(sending||!note.trim())return
    setSending(true)
    setError("")
    const timer=new AbortController()
    const timeout=window.setTimeout(()=>timer.abort(),15000)
    try{
      const result=await request<{saved:boolean}>("feedback",{
        method:"POST",headers:{"Content-Type":"application/json"},signal:timer.signal,
        body:JSON.stringify({key,kind,page,text:note.trim()}),
      })
      if(!result.saved)throw new Error("未能保存，请重试。")
      setDone(true)
    }catch(e){setError(timer.signal.aborted?"连接超时，文字已保留，请重试。":err(e))}
    finally{clearTimeout(timeout);setSending(false)}
  }
  return <Dialog title={done?"谢谢你的反馈！":"意见反馈"} close={sending?undefined:close}>
    {done?<div className="feedback-sent">
      <div role="status"><Check/>反馈已收到，作者可以在收件箱查看。</div>
      <button className="btn primary small full" onClick={close}>完成</button>
    </div>:<form className="feedback-form" onSubmit={e=>{e.preventDefault();void submit()}}>
      <fieldset disabled={sending}>
        <legend>想反馈哪方面？</legend>
        <div className="feedback-choices">
          {choices.map(item=><button key={item} type="button" aria-pressed={kind===item} onClick={()=>{
            if(kind!==item){setKind(item);setKey(randomKey());setError("")}
          }}>{labels[item]}</button>)}
        </div>
      </fieldset>
      <div className="feedback-label">
        <label htmlFor="feedback-note">具体说说</label>
        <span>{note.length} / 500</span>
      </div>
      <textarea id="feedback-note" value={note} maxLength={500} rows={5} required disabled={sending}
        aria-describedby="feedback-note-help" placeholder={prompts[kind]}
        onChange={e=>{setNote(e.target.value);setKey(randomKey());setError("")}}/>
      <p id="feedback-note-help">匿名提交文字和当前页面类型，不附带照片或评分。请勿填写个人信息。</p>
      {error&&<p role="alert">{error}</p>}
      <button type="submit" className="btn primary small full" disabled={!note.trim()||sending}>
        {sending?<LoaderCircle className="spin"/>:<Send/>}{sending?"正在提交…":"提交反馈"}
      </button>
    </form>}
    {openInbox&&<button className="plain inbox-link" onClick={openInbox}><Inbox/>查看反馈收件箱</button>}
  </Dialog>
}

type Message={id:number;message:string;page:Screen;kind:Kind;created:string}
type Data={count:number;items:Message[];more:boolean;storage:{
  uploads:number;examples:number;databaseBytes:number;feedbackBytes:number;exportBytes:number
}}

function size(bytes:number){
  if(!bytes)return "0 B"
  if(bytes<1024*1024)return Math.ceil(bytes/1024)+" KiB"
  if(bytes<1024**3)return (bytes/1024**2).toFixed(1)+" MiB"
  return (bytes/1024**3).toFixed(2)+" GiB"
}

export function FeedbackInbox({back}:{back:()=>void}){
  const [kind,setKind]=useState("")
  const [data,setData]=useState<Data>()
  const [loading,setLoading]=useState(false)
  const [error,setError]=useState("")
  async function load(append=false){
    setLoading(true);setError("")
    const query=new URLSearchParams()
    if(kind)query.set("kind",kind)
    if(append&&data?.items.length)query.set("before",String(data.items[data.items.length-1].id))
    try{
      const result=await request<Data>("inbox?"+query)
      setData(append&&data?{...result,items:[...data.items,...result.items]}:result)
    }catch(e){setError(err(e))}finally{setLoading(false)}
  }
  useEffect(()=>{void load()},[kind])
  const stats=data?.storage
  return <main className="wrap records inbox-page">
    <button className="plain back" onClick={back}><ArrowLeft/>返回检测</button>
    <div className="records-head">
      <div><h1>反馈收件箱</h1><p>仅本机可见 · 按提交时间从新到旧排列</p></div>
      <button className="btn small" disabled={loading} onClick={()=>load()}>
        <RefreshCw className={loading?"spin":""}/>刷新
      </button>
    </div>
    {stats&&<section className="storage-strip outline">
      <div><b>试玩数据库　{size(stats.databaseBytes)}</b><p>用户上传 {stats.uploads} 张 · 示例 {stats.examples} 张 · 保留 7 天</p></div>
      <div><b>文字反馈　{size(stats.feedbackBytes)}</b><p>训练集导出文件 {size(stats.exportBytes)}</p></div>
    </section>}
    <div className="inbox-filter">
      <strong>共 {data?.count??0} 条反馈</strong>
      <select aria-label="按反馈类型筛选" value={kind} disabled={loading} onChange={e=>{setKind(e.target.value);setData(undefined)}}>
        <option value="">全部类型</option>
        {choices.map(item=><option key={item} value={item}>{labels[item]}</option>)}
      </select>
    </div>
    {error&&<p role="alert">{error}</p>}
    {data&&!data.items.length&&<section className="empty outline">
      <MessageCircle size={38}/><h2>{kind?"这个分类还没有反馈":"还没有收到反馈"}</h2>
      <p>访客通过右上角的「反馈」提交后，在这里刷新就能看到。</p>
    </section>}
    {data?.items.map(item=><article key={item.id} className="inbox-note">
      <header><span className="tag">{labels[item.kind]}</span><span>{pages[item.page]}</span>
        <time dateTime={item.created}>{day(item.created)}</time>
      </header>
      <p>{item.message}</p>
    </article>)}
    {data?.more&&<button disabled={loading} className="btn full small" onClick={()=>load(true)}>查看更多</button>}
  </main>
}
