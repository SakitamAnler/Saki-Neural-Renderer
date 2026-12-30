// Exercise the single-clock wipe and cut navigation using real encoded inputs.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const fs=require('node:fs')

async function run(){
  const [input,proof]=process.argv.slice(2)
  const pagePath=path.resolve(input)
  const meta=JSON.parse(fs.readFileSync(path.join(path.dirname(pagePath),'compare.json'),'utf8'))
  const browser=await chromium.launch({headless:true,executablePath:process.env.SAKI_BROWSER||undefined})
  const failures=[]
  try{
    for(const width of [1440,820,390,320]){
      const page=await browser.newPage({viewport:{width,height:940},offline:true})
      page.setDefaultTimeout(10000)
      page.on('pageerror',e=>failures.push(e.message))
      page.on('request',req=>{if(!req.url().startsWith('file:'))failures.push(req.url())})
      await page.goto(pathToFileURL(pagePath).href)
      const ready=async f=>{
        await page.waitForFunction(n=>{
          const v=document.querySelector('#video')
          return v.readyState>=2&&!v.seeking&&v.paused&&+document.querySelector('#slider').value===n
        },f)
        const [t,rate,within]=await page.evaluate(()=>[v.currentTime,fps,document.documentElement.scrollWidth<=innerWidth])
        assert.equal(Math.floor(t*rate)+1,f)
        assert.equal(within,true)
        assert.equal(await page.locator('#fail').isVisible(),false)
      }
      await ready(1)
      assert.equal(await page.locator('#cuts tr').count(),meta.stats.shots.length)
      for(const [i,s] of meta.stats.shots.entries()){
        const row=page.locator('#cuts tr').nth(i)
        await row.locator('button').first().click()
        await ready(s.first)
        assert.equal(await row.locator('button').count(),s.peak?2:1)
        if(s.peak){await row.locator('button').last().click();await ready(s.peak)}
      }
      if(meta.stats.shots.length>1)await page.locator('#cuts tr').nth(meta.stats.shots.length-2).locator('button').first().click()
      await page.locator('#wipe').press('Home')
      assert.equal(await page.locator('#wipe').inputValue(),'0')
      await page.locator('#wipe').press('End')
      assert.equal(await page.locator('#wipe').inputValue(),'100')
      await page.locator('#wipe').evaluate(n=>{n.value='45';n.dispatchEvent(new Event('input'))})
      if(proof)await page.screenshot({path:proof+'-'+width+'.png',fullPage:true})
      await page.locator('#slider').press('Home')
      await ready(1)
      if(meta.clip.frames>2){
        await page.locator('#next').click()
        await ready(2)
        await page.keyboard.press('ArrowRight')
        await ready(3)
      }
      await page.locator('#play').click()
      await page.waitForFunction(()=>!v.paused||v.ended)
      await page.locator('#slider').press('End')
      await ready(meta.clip.frames)
      await page.close()
      console.log(width,'px',meta.clip.frames,'frames',meta.stats.shots.length,'cuts OK')
    }
    assert.deepEqual(failures,[])
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
