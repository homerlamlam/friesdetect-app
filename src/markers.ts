import type {Fry} from "./data"

export type Marker = {
  x:number; y:number; width:number; height:number; fontSize:number; leader:boolean
}

const clamp=(v:number,min:number,max:number)=>Math.max(min,Math.min(v,max))

/** All measurements are in displayed pixels, so the layout also responds to zoom. */
export function layoutMarkers(fries:Fry[], w:number, h:number, label:(f:Fry)=>string){
  const sizes=fries.map((f,i)=>{
    const [x,y,bw,bh]=f.bbox
    const length=f.features.length*Math.max(w,h)||Math.max(bw*w,bh*h)
    const area=f.features.area*w*h||bw*w*bh*h
    const height=clamp(Math.round(9+.17*Math.sqrt(area)+.028*length),16,30)
    const fontSize=Math.max(12,Math.round(height*.56))
    const width=Math.ceil(Math.max(1.16*height,fontSize*.6*label(f).length+6))
    // Move a readable minimum-size label off a fry if it would hide too much of it.
    const outside=length<width*3 || area<width*height*1.1
    return {i,width,height,fontSize,outside,ox:f.center[0]*w,oy:f.center[1]*h,
      left:x*w,top:y*h,right:(x+bw)*w,bottom:(y+bh)*h}
  })
  const result:Marker[]=[]
  const placed:Marker[]=[]
  // Reserve the natural positions first, then use nearby free space for small fries.
  const order=[...sizes].sort((a,b)=>Number(a.outside)-Number(b.outside))
  for(const item of order){
    const {i,width,height,fontSize,ox,oy,outside}=item
    const hw=width/2, hh=height/2
    let best=Infinity, x=ox, y=oy
    const step=Math.max(6,hh*.75)
    for(let ring=0;ring<16&&ring*step<best;ring++){
      const steps=Math.max(1,ring*8)
      for(let k=0;k<steps;k++){
        const angle=k/steps*Math.PI*2
        const a=clamp(ox+Math.cos(angle)*ring*step,hw+5,w-hw-5)
        const b=clamp(oy+Math.sin(angle)*ring*step,hh+5,h-hh-5)
        let cost=Math.hypot(a-ox,b-oy)
        for(const tag of placed){
          if(Math.abs(a-tag.x)<hw+tag.width/2+5 && Math.abs(b-tag.y)<hh+tag.height/2+6)cost+=500
        }
        if(cost>=best)continue
        for(const fry of sizes){
          if(fry.i===i&&!outside)continue
          if(a+hw+3<fry.left||a-hw-3>fry.right||b+hh+3<fry.top||b-hh-3>fry.bottom)continue
          // A diagonal fry leaves much of its bounding box empty. Check the
          // contour before placing a displaced label over its neighbour.
          if(fry.outside && Math.abs(a-fry.ox)<hw+4 && Math.abs(b-fry.oy)<hh+4)cost+=100
          else if((ring||fry.outside)&&fries[fry.i].polygon.some(([px,py])=>
            Math.abs(a-px*w)<hw+3&&Math.abs(b-py*h)<hh+3))cost+=fry.outside?32:22
        }
        if(cost<best){best=cost;x=a;y=b}
      }
    }
    const marker={x,y,width,height,fontSize,leader:Math.hypot((x-ox)/hw,(y-oy)/hh)>1}
    placed.push(marker)
    result[i]=marker
  }
  return result
}
