// Exercise real, offline skill outputs. Pass a Groom comparison and a performance take.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { pathToFileURL } = require("node:url")
const { chromium } = require("playwright")

async function run() {
  const [groom, act, save, workshop] = process.argv.slice(2)
  assert(groom && act, "node tools/check-skills.cjs <groom-after> <performance> [screenshot-folder] [workshop]")
  const info = JSON.parse(fs.readFileSync(path.join(act,"report.json"),"utf8"))
  const hair = JSON.parse(fs.readFileSync(path.join(groom,"inspection.json"),"utf8"))
  assert(hair.compared_with && hair.zones.length > 1)
  const browser = await chromium.launch({headless:true, executablePath:process.env.SAKI_BROWSER||undefined})
  const errors = []
  try {
    for (const width of [1280, 375, 320]) {
      const page = await browser.newPage({viewport:{width, height:1024},offline:true,reducedMotion:"reduce"})
      page.on("pageerror",e=>errors.push(e.message))
      page.on("request",r=>{if(!r.url().startsWith("file:"))errors.push(r.url())})
      const check = async (dir, name) => {
        await page.goto(pathToFileURL(path.resolve(dir,"index.html")).href)
        assert.deepEqual(errors,[])
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"horizontal overflow: "+name+" / "+width)
        if(save) await page.screenshot({path:path.join(save,name+"-"+width+".png"),fullPage:true})
      }
      if (workshop) {
        const run = JSON.parse(fs.readFileSync(path.join(workshop, "exercise.json"), "utf8"))
        await check(workshop,"workshop")
        const links = await page.locator("a").evaluateAll(items=>items.map(a=>a.getAttribute("href")))
        for (const link of links) assert.ok(fs.statSync(path.join(workshop,link)).isFile(),link)
        assert.equal(await page.locator(".film").count(),Number(run.blender_rendered)+Number(run.fringe_filmed))
        assert.deepEqual(await page.locator("img").evaluateAll(items=>items.filter(i=>!i.naturalWidth).map(i=>i.src)),[])
        await page.locator("summary").click()
        assert.equal(await page.locator("details li").count(),run.steps.length)
        if(run.fringe_filmed){
          await page.locator("a[href='silk/index.html']").click()
          await page.waitForFunction(()=>document.querySelector("video")?.readyState>=2)
          assert.equal(await page.locator("video").count(),1)
        }
      }
      await check(groom,"groom")
      const canvases = page.locator("canvas")
      assert.equal(await canvases.count(),2)
      const reading = async () => canvases.last().evaluate(c=>c.toDataURL())
      const home = await reading()
      await page.getByText("侧面",{exact:true}).click()
      assert.notEqual(await reading(),home)
      await page.getByText("俯视",{exact:true}).click()
      await page.locator("#zone").selectOption("0")
      await page.locator("#hair").uncheck()
      const msg = await page.locator("#measure").textContent()
      assert(msg.includes(hair.zones[0].comparison.strands.changed+" 根发丝"))
      await page.locator("#roots").check()
      await page.locator("#focus").click()
      assert.equal(await page.locator("#focus").getAttribute("aria-pressed"),"true")
      if(save)await page.screenshot({path:path.join(save,"detail-"+width+".png"),fullPage:true})
      await page.locator("#focus").click()
      await check(act,"acting")
      assert.equal(await canvases.count(),7)
      assert.equal(await page.locator("#seek").getAttribute("max"), String(info.frames))
      await page.locator("#next").click()
      assert.equal(await page.locator("#seek").inputValue(),"2")
      await page.keyboard.press("ArrowRight")
      assert.equal(await page.locator("#seek").inputValue(),"3")
      await page.keyboard.press("ArrowLeft")
      assert.equal(await page.locator("#seek").inputValue(),"2")
      await page.locator("#speed").selectOption(".5")
      await page.locator("#play").click()
      await page.waitForFunction(()=>Number(document.querySelector("#seek").value)>2)
      await page.locator("#play").click()
      assert.equal(await page.locator("#play").textContent(),"播放")
      await page.locator("#prev").click()
      assert.deepEqual(errors,[])
      await page.close()
      console.log(width, "px | offline, strand rotation, group toggles, channels and scrub OK")
    }
  } finally {
    await browser.close()
  }
}
run().catch(err=>{console.error(err);process.exitCode=1})
