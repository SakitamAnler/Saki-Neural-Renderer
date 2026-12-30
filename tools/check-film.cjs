// Verify an offline review, including the frames at both sides of each cut.
const {chromium}=require('playwright')
const fs=require('node:fs')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')

async function run(){
  const [pageFile,proof]=process.argv.slice(2)
  const input=path.resolve(pageFile)
  const data=JSON.parse(fs.readFileSync(path.join(path.dirname(input),'film.json'),'utf8'))
  const shots=data.frames.filter((f,i,a)=>i===0||f.camera!==a[i-1].camera)
  const {first,last}=data.job
  const browser=await chromium.launch({headless:true,executablePath:process.env.SAKI_BROWSER||undefined})
  const errors=[]
  try {
    for(const width of [1440,820,390,320]){
      const page=await browser.newPage({viewport:{width,height:920},offline:true})
      page.setDefaultTimeout(5500)
      page.on('pageerror',e=>errors.push(e.message))
      page.on('request',req=>{if(!req.url().startsWith('file:'))errors.push(req.url())})
      await page.goto(pathToFileURL(input).href)
      const frame=async n=>{
        const sample=data.frames[n-first]
        await page.waitForFunction(i=>!document.querySelector('#plate').hidden&&
          document.querySelector('#plate').naturalWidth>0&&document.querySelector('#bar').value===String(i),n)
        await page.locator('#plate').evaluate(img=>img.decode())
        assert.equal(await page.locator('#camera').textContent(),sample.camera)
        assert.equal(await page.locator('#full').getAttribute('href'),'../'+sample.file)
        assert.equal(await page.locator('#plate').evaluate(img=>img.currentSrc===document.querySelector('#full').href),true)
        assert.equal(await page.locator('#prev').isDisabled(),n===first)
        assert.equal(await page.locator('#next').isDisabled(),n===last)
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
        assert.equal(await page.locator('#cuts [aria-current="true"]').count(),1)
        if(sample.aperture)assert.match(await page.locator('#meta').textContent(),/ƒ\//)
      }
      await frame(first)
      assert.equal(await page.locator('#cuts button').count(),shots.length)
      if(proof)await page.screenshot({path:proof+'-'+width+'.png',fullPage:true})
      for (const [i,shot] of shots.entries()){
        await page.locator('#cuts button').nth(i).click()
        await frame(shot.frame)
        if(i){
          await page.keyboard.press('ArrowLeft')
          await frame(shot.frame-1)
          await page.keyboard.press('ArrowRight')
          await frame(shot.frame)
        }
      }
      await page.locator('#bar').press('End')
      await frame(last)
      if(data.movie){
        await page.locator('#movie').click()
        await page.waitForFunction(()=>{let v=document.querySelector('#film');return !v.hidden&&v.readyState>=2&&v.currentTime>0})
        const seconds=await page.locator('#film').evaluate(v=>v.duration)
        assert.ok(Math.abs(seconds-data.frames.length*data.scene.fps[1]/data.scene.fps[0])<0.002)
        await page.locator('#movie').click()
        await page.waitForFunction(()=>document.querySelector('#film').paused)
      }else assert.equal(await page.locator('#movie').isVisible(),false)
      await page.locator('#bar').press('Home')
      await frame(first)
      await page.close()
      console.log(width,'px',data.frames.length,'frames',shots.length,'shots',data.movie?'MP4 + plates':'plates')
    }
    assert.deepEqual(errors,[])
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
