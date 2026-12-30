/* Optional browser acceptance test. No server or browser profile required. */
const { chromium } = require('playwright')
const { pathToFileURL } = require('node:url')
const path = require('node:path')
const fs = require('node:fs')
const assert = require('node:assert/strict')

async function check() {
  const [input, output] = process.argv.slice(2)
  if (!input) throw Error('Usage: node tools/check-report.cjs path/to/index.html [proof-dir]')
  const file = path.resolve(input)
  const data = JSON.parse(fs.readFileSync(path.join(path.dirname(file), 'preflight.json'), 'utf8'))
  const template = path.resolve(__dirname, '../Lab/Plugins/SakiProbe/Content/Report/index.html')
  const browser = await chromium.launch({
    executablePath: process.env.SAKI_BROWSER || undefined, headless: true,
    args: ['--no-first-run', '--disable-background-networking', '--disable-gpu']
  })
  const problems = []
  const snap = async (page, name) => {
    if (!output) return
    fs.mkdirSync(output, { recursive: true })
    await page.screenshot({path:path.join(output, name + '.png'), fullPage:true})
  }
  try {
    for (const width of [1440, 820, 390, 320]) {
      const page = await browser.newPage({viewport:{width, height:900}, offline:true})
      page.setDefaultTimeout(4500)
      page.on('pageerror', error=>problems.push(error.message))
      page.on('request', request=>{if (!request.url().startsWith('file:')) problems.push(request.url())})
      const fit = async () => {
        const overflow = await page.evaluate(()=>document.documentElement.scrollWidth - innerWidth)
        assert.ok(overflow<=1, String(width) + 'px viewport overflow by ' + overflow)
      }
      await page.goto(pathToFileURL(template).href)
      assert.equal(await page.locator('#show-probe').isDisabled(), true)
      await fit()
      if(width===1440 || width===390) await snap(page, 'offline-route-'+width)
      const stageKeys=()=>page.locator('#stages button').evaluateAll(items=>items.map(b=>b.dataset.stage))
      await page.selectOption('#hair','groom')
      assert.ok((await stageKeys()).includes('groom'))
      await page.selectOption('#kind','scene')
      assert.ok(await page.locator('#hair').isDisabled())
      assert.deepEqual(await stageKeys(),['brief','scene','mesh','surface','transfer','light','dlaa','realtime','archive'])
      await page.selectOption('#delivery','film')
      assert.equal(await page.locator('#fx option').count(),1)
      await page.selectOption('#kind','prop')
      await page.selectOption('#delivery','still')
      await page.selectOption('#fx','optix')
      await page.locator('[data-stage="optix"]').click()
      assert.deepEqual(await stageKeys(),['brief','prop','mesh','surface','light','optix','still','archive'])
      assert.ok((await page.locator('#prompt').textContent()).startsWith('$saki-nvidia'))
      await page.evaluate(deny=>Object.defineProperty(navigator,'clipboard',{value:{
        async writeText(value){if(deny)throw Error('Unavailable');window.copiedText=value}
      }}),width===320)
      await page.locator('#copy').click()
      await page.waitForFunction(()=>document.querySelector('#copy').textContent.startsWith('已'))
      assert.equal(await page.evaluate(()=>window.copiedText || getSelection().toString()),await page.locator('#prompt').textContent())
      await fit()
      await page.goto(pathToFileURL(file).href)
      assert.equal(await page.locator('#probe').isVisible(), true)
      assert.equal(await page.locator('#effect').textContent(), data.routes.find(r=>r.key===data.focus).name)
      assert.equal(await page.locator('#engine').textContent(), 'UE '+data.inventory.engine.version)
      if(width===1440 || width===390) await snap(page, 'probe-'+width)
      for (const route of data.routes) {
        await page.locator('[data-key="'+route.key+'"]').click()
        assert.equal(await page.locator('#effect').textContent(),route.name)
        assert.equal(await page.locator('#action').textContent(),route.next)
        assert.equal(await page.locator('#picker [aria-pressed=true]').count(),1)
        assert.equal(await page.locator('.step strong').last().textContent(),'未测')
        await fit()
      }
      await page.locator('summary').click()
      assert.ok(await page.locator('#facts').isVisible())
      await fit()
      await page.getByRole('button',{name:'制作流程'}).click()
      assert.ok((await stageKeys()).includes('character'))
      await fit()
      if(width===1440 || width===390) await snap(page,'plan-'+width)
      await page.getByRole('button',{name:'UE 预检'}).click()
      assert.ok(await page.locator('#probe').isVisible())
      await page.goto(pathToFileURL(file).href+'#workflow')
      await page.reload()
      assert.ok(await page.locator('#path').isVisible())
      await page.close()
      console.log(width + 'px OK')
    }
    assert.deepEqual(problems,[])
    console.log('SAKI_BROWSER_PASS')
  } finally {
    await browser.close()
  }
}

check().catch(error=>{console.error(error);process.exitCode=1})
