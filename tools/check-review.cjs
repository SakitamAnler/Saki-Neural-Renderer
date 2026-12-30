/* Optional end-to-end checks on the actual Blender outputs, in a disposable browser. */
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const fs=require('node:fs')
const assert=require('node:assert/strict')

async function run() {
  const [input,proof]=process.argv.slice(2)
  const pagePath=path.resolve(input)
  const info=JSON.parse(fs.readFileSync(path.join(path.dirname(pagePath),'render.json'),'utf8'))
  const sample=info.shots.some(row=>row.pass==='clay')
  const browser=await chromium.launch({headless:true,executablePath:process.env.SAKI_BROWSER||undefined})
  try {
    const failures=[]
    for (const width of [1440,820,390,320]) {
      const page=await browser.newPage({viewport:{width,height:950},offline:true})
      page.on('pageerror',error=>failures.push(error.message))
      page.on('request',req=>{if(!req.url().startsWith('file:'))failures.push(req.url())})
      page.setDefaultTimeout(4000)
      await page.goto(pathToFileURL(pagePath).href)
      const check=async (mode,label)=>{
        await page.locator('#'+mode).click()
        await page.evaluate(()=>Promise.all([...document.images].filter(x=>!x.hidden).map(x=>x.decode())))
        assert.equal(await page.locator('#right').getAttribute('src'),label+'.png')
        assert.deepEqual(await page.locator('#right').evaluate(el=>[el.naturalWidth,el.naturalHeight]),info.resolution)
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
        if(proof&&(width===1440||width===390)){
          fs.mkdirSync(proof,{recursive:true})
          await page.screenshot({path:path.join(proof,mode+'-'+width+'.png'),fullPage:true})
        }
      }
      await check('pair','filtered')
      const handle=page.locator('#split')
      assert.equal(await page.locator('#left').getAttribute('src'),'raw.png')
      const r=await handle.boundingBox()
      await page.mouse.move(r.x+.5*r.width,r.y+.5*r.height)
      await page.mouse.down()
      await page.mouse.move(r.x+.78*r.width,r.y+.4*r.height,{steps:6})
      await page.mouse.up()
      assert.ok(Math.abs(Number(await handle.inputValue())-78)<2)
      await handle.press('Home')
      assert.equal(await handle.inputValue(),'0')
      await handle.press('ArrowRight')
      assert.equal(await handle.inputValue(),'1')
      assert.equal(await page.locator('#clay').isVisible(),sample)
      assert.equal(await page.locator('#source').isVisible(),sample)
      if(sample) {
        await handle.evaluate(e=>{e.value=48;e.dispatchEvent(new Event('input'))})
        await check('clay','beauty')
        assert.equal(await page.locator('#left').getAttribute('src'),'clay.png')
      }
      await check('final','beauty')
      assert.ok(!(await handle.isVisible()))
      for(const href of await page.locator('footer a:visible').evaluateAll(a=>a.map(x=>x.getAttribute('href')))){
        assert.ok(fs.existsSync(path.join(path.dirname(pagePath),href)))
      }
      await page.close()
    }
    assert.deepEqual(failures,[])
    console.log('SAKI_REVIEW_PASS',info.resolution,info.deviceRequest)
  } finally {await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
