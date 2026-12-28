import {useRef, useEffect, type ReactNode} from "react"
import {X} from "lucide-react"
export function Dialog({title, children, close}: {title: string; children: ReactNode; close?: () => void}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const el = ref.current!
    el.showModal()
    return ()=>el.close()
  }, [])
  return <dialog ref={ref} className="modal outline" aria-label={title}
      onCancel={e=>{e.preventDefault();close?.()}}
      onClick={e=>{if(e.target===e.currentTarget) close?.()}}>
    <div className="dialog-body">
      {close && <button aria-label="关闭" className="icon close" onClick={close}><X/></button>}
      <h2>{title}</h2>
      {children}
    </div>
  </dialog>
}


