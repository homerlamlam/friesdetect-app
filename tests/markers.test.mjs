import assert from "node:assert/strict"
import test from "node:test"
import {layoutMarkers} from "../src/markers.js"

// Detector output for a horizontal fry in a 400 by 300 photo.
function fry(x,y,length,thickness){
  const l=(x-length/2)/400, t=(y-thickness/2)/300
  const w=length/400, h=thickness/300
  return {
    center:[x/400,y/300], bbox:[l,t,w,h],
    polygon:[[l,t],[l+w,t],[l+w,t+h],[l,t+h]],
    features:{length:w,area:w*h}
  }
}
const layout=(fries,text="82",zoom=1)=>layoutMarkers(fries,400*zoom,300*zoom,()=>text)

test("size follows the individual fry, with a readable minimum and bounded zoom",()=>{
  const fries=[fry(40,80,20,4),fry(140,180,120,12),fry(275,110,200,32)]
  const [tiny,medium,large]=layout(fries)
  assert.ok(tiny.height<medium.height && medium.height<large.height)
  assert.ok(tiny.fontSize>=12 && tiny.width<large.width)
  assert.ok(tiny.leader && !medium.leader && !large.leader)
  assert.ok(Math.abs(medium.x-140)<.01)
  assert.ok(Math.abs(large.y-110)<.01)
  const zoomed=layout(fries,"82",2)
  assert.ok(zoomed[1].height>medium.height && zoomed[2].height<=30)
})

test("three-digit scores and blind numbers fit without shrinking the text",()=>{
  const fries=[fry(100,50,24,6)]
  const values=["82","100","#100"].map(text=>layout(fries,text)[0])
  assert.ok(values[0].width<values[1].width && values[1].width<values[2].width)
  for(const tag of values){
    assert.equal(tag.fontSize,values[0].fontSize)
    assert.ok(tag.leader)
    assert.ok(Math.abs(tag.y-50)>tag.height/2+3 || Math.abs(tag.x-100)>tag.width/2+12)
  }
})

test("close labels near the corners stay in bounds and clear of each other",()=>{
  const fries=[fry(12,5,22,6),fry(18,17,28,6),fry(32,8,16,4),fry(387,295,24,6)]
  const tags=layout(fries,"100")
  for(const [i,tag] of tags.entries()){
    assert.ok(tag.x-tag.width/2>=0 && tag.x+tag.width/2<=400)
    assert.ok(tag.y-tag.height/2>=0 && tag.y+tag.height/2<=300)
    assert.ok(tag.leader)
    for(const other of tags.slice(0,i)){
      assert.ok(Math.abs(tag.x-other.x)>=(tag.width+other.width)/2 ||
                Math.abs(tag.y-other.y)>=(tag.height+other.height)/2)
    }
  }
})

test("empty photos and older detections with missing measurements",()=>{
  assert.deepEqual(layout([]),[])
  const old=fry(70,50,100,16)
  assert.deepEqual(layout([{...old,features:{}}]),layout([old]))
})
