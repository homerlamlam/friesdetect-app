import {cloud, type Result} from "./data"
import cloudSamples from "./gallery-cloud.json"
import localSamples from "./gallery-local.json"

// Precomputed from the three built-in photos, independent of personal demo edits.
const examples:Record<string,Result>=(cloud?cloudSamples:localSamples) as unknown as Record<string,Result>
export const exampleResult=(key:string)=>Object.prototype.hasOwnProperty.call(examples,key)?examples[key]:undefined
export type Card={key:string;score:number}
export const starters:Card[]=Object.entries(examples).map(([key,s])=>({key,score:s.score!}))

function shuffled<T>(items:T[]){
  const copy=items.slice()
  for(let i=copy.length-1;i>0;i--){
    const j=Math.floor(Math.random()*(i+1))
    ;[copy[i],copy[j]]=[copy[j],copy[i]]
  }
  return copy
}

// Prefer new uploads. Only fill unused slots with demos, rotating the order
// even when the same three pictures are all that's available.
export function chooseCards(posts:Card[],previous:Card[]){
  const seen=new Set(previous.map(c=>c.key))
  const freshFirst=(a:Card,b:Card)=>Number(seen.has(a.key))-Number(seen.has(b.key))
  const candidates=[...shuffled(posts).sort(freshFirst),...shuffled(starters).sort(freshFirst)]
  const cards=shuffled(candidates.slice(0,3))
  for(let i=0;i<cards.length;i++){
    if(cards[i].key===previous[i]?.key){
      const j=(i+1)%cards.length
      ;[cards[i],cards[j]]=[cards[j],cards[i]]
    }
  }
  return cards
}
