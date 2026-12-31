// Exercise the installed skill's local player. Playwright is only used by this test.
const fs=require("node:fs")
const path=require("node:path")
const {pathToFileURL}=require("node:url")
const assert=require("node:assert/strict")
const {chromium}=require("playwright")

async function run(){
  const file=path.resolve(process.argv[2])
  const data=JSON.parse(fs.readFileSync(path.join(path.dirname(file),"verification.json"),"utf8"))
  const browser=await chromium.launch({headless:true,executablePath:process.env.SAKI_BROWSER||undefined})
  const errors=[]
  try{
    for(const width of [1440,820,390,320]){
      const page=await browser.newPage({viewport:{width,height:920},offline:true,reducedMotion:"reduce"})
      page.setDefaultTimeout(12000)
      page.on("pageerror",e=>errors.push(e.message))
      page.on("request",req=>{if(!req.url().startsWith("file:"))errors.push(req.url())})
      await page.goto(pathToFileURL(file).href)
      const video=page.locator("video")
      const tabs=page.locator("nav button")
      const count=await tabs.count()
      assert.equal(count,data.chapters.length)
      await page.waitForFunction(()=>document.querySelector("video").readyState>=2)
      assert.deepEqual(await video.evaluate(v=>[v.videoWidth,v.videoHeight,v.muted,v.loop,v.paused]),[...data.size,true,true,true])
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))
      assert.equal(await page.locator("#problem").isVisible(),false)
      const bound=async expected=>{
        await page.waitForFunction(([n,fps])=>{
          const v=document.querySelector("video")
          return v.paused&&!v.seeking&&Math.floor(v.currentTime*fps+.00001)===n&&Number(document.querySelector("#scrub").value)===n
        },[expected,data.fps])
        assert.equal(await page.locator("#frame").textContent(),(expected+1)+" / "+data.frames)
      }
      for(let i=0;i<count;i++){
        assert.equal(await tabs.nth(i).textContent(),data.chapters[i].label)
        await tabs.nth(i).click()
        await bound(data.chapters[i].show)
        assert.equal(await tabs.nth(i).getAttribute("aria-current"),"true")
        assert.equal(await page.locator('nav [aria-current="true"]').count(),1)
        if(process.argv[3]&&i===Math.floor(count/2)){
          await page.screenshot({path:path.join(process.argv[3],"player-"+width+".png"),fullPage:true})
        }
      }
      const tracks=data.spread?.anchor_tracks
      if(tracks){
        const first=tracks.first_output-1
        const n=tracks.xy[0].length,mid=Math.floor(n/2)
        const speed=tracks.xy[0].map((_,i)=>i?Math.max(...tracks.xy.map(row=>Math.hypot(row[i][0]-row[i-1][0],row[i][1]-row[i-1][1]))):0)
        const peak=(a,b)=>speed.slice(a,b).reduce((best,v,k)=>v>speed[best]?a+k:best,a)
        await page.locator('#trace summary').click()
        await page.locator('#openPeak').click()
        await bound(first+peak(1,mid))
        assert.equal(await page.locator('#traceValues b').count(),3)
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))
        if(process.argv[3])await page.screenshot({path:path.join(process.argv[3],"curve-"+width+".png"),fullPage:true})
        await page.locator('#held').click()
        await bound(first+mid)
        await page.locator('#closePeak').click()
        await bound(first+peak(mid,n))
        await page.locator('#traceRange').press('Home')
        await bound(first)
        await page.keyboard.press('ArrowRight')
        await bound(first+1)
        await page.keyboard.press('End')
        await bound(first+n-1)
        await page.locator('#trace summary').click()
      }else assert.equal(await page.locator('#trace').isVisible(),false)
      await page.locator("#scrub").press("Home")
      await bound(0)
      await page.locator("#prev").click()
      await bound(0)
      await page.keyboard.press("ArrowRight")
      await bound(1)
      await page.locator("#next").click()
      await bound(2)
      await page.keyboard.press("ArrowLeft")
      await bound(1)
      await page.locator("#scrub").press("End")
      await bound(data.frames-1)
      await page.locator("#speed").selectOption(".5")
      assert.equal(await video.evaluate(v=>v.playbackRate),.5)
      await page.locator("#play").click()
      await page.waitForFunction(()=>!document.querySelector("video").paused)
      await video.click()
      assert.equal(await video.evaluate(v=>v.paused),true)
      await page.locator("#speed").selectOption("1")
      await page.locator("#seam").click()
      await page.waitForFunction(()=>{const v=document.querySelector("video");return !v.paused&&v.currentTime<.65})
      await page.locator("#play").click()
      assert.equal(await video.evaluate(v=>v.paused),true)
      if(await page.locator('#playback').isVisible()){
        await page.locator('#playback summary').click()
        await page.waitForFunction(()=>document.querySelector('#counts').textContent.includes('帧'))
        const counts=await page.locator('#counts').textContent()
        const [received,dropped]=counts.match(/\d+/g).map(Number)
        assert.ok(received>0&&received>=dropped)
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))
      }
      await page.close()
      console.log(width,"px |",count,"chapters | seek, rate and loop OK")
    }
    assert.deepEqual(errors,[])
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
