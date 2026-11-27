import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'

// https://developer.mozilla.org/en-US/docs/Web/WebDriver/How_to/Create_BiDi_connection
const socket = new WebSocket(process.env.IMG_GEN_BIDI ?? 'ws://127.0.0.1:9222/session')
await new Promise((resolve, reject) => {
  socket.addEventListener('open', resolve, { once: true })
  socket.addEventListener('error', reject, { once: true })
})

let sequence = 0
const pending = new Map()
socket.addEventListener('message', event => {
  const reply = JSON.parse(event.data)
  const callbacks = pending.get(reply.id)
  if (!callbacks) return
  pending.delete(reply.id)
  if (reply.type === 'error') callbacks.reject(new Error(`${reply.error}: ${reply.message}`))
  else callbacks.resolve(reply.result)
})

function command(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++sequence
    pending.set(id, { resolve, reject })
    socket.send(JSON.stringify({ id, method, params }))
  })
}

let sessionActive = false
try {
  await command('session.new', { capabilities: {} })
  sessionActive = true
  const { context } = await command('browsingContext.create', { type: 'tab' })
  const viewport = (width, height) => command('browsingContext.setViewport', { context, viewport: { width, height }, devicePixelRatio: 1 })
  const evaluate = async expression => {
    const result = await command('script.evaluate', { expression, target: { context }, awaitPromise: true })
    if (result.type === 'exception') throw new Error(result.exceptionDetails.text)
    return result.result.value
  }
  async function until(expression, name) {
    for (let attempt = 0; attempt < 120; attempt++) {
      const result = await evaluate(expression)
      if (result) return result
      await wait(50)
    }
    assert.fail(name)
  }
  async function keys(...actions) {
    await command('input.performActions', { context, actions: [{ type: 'key', id: 'keyboard', actions }] })
  }
  const down = value => ({ type: 'keyDown', value })
  const up = value => ({ type: 'keyUp', value })
  const press = value => keys(down(value), up(value))
  const type = value => keys(...Array.from(value).flatMap(character => [down(character), up(character)]))
  const clickText = text => evaluate(`[...document.querySelectorAll('button')].find(button => button.textContent.trim() === ${JSON.stringify(text)})?.click()`)
  async function screenshot(name, origin = 'viewport') {
    const directory = process.env.IMG_GEN_SCREENSHOTS
    if (!directory) return
    await evaluate('document.fonts.ready.then(() => true)')
    await wait(300)
    const { data } = await command('browsingContext.captureScreenshot', { context, origin })
    await mkdir(directory, { recursive: true })
    await writeFile(join(directory, name), Buffer.from(data, 'base64'))
  }

  await viewport(1280, 900)
  await command('browsingContext.navigate', {
    context, url: process.env.IMG_GEN_BROWSER_URL ?? 'http://127.0.0.1:5173', wait: 'complete',
  })
  await until("document.querySelector('select')?.value === 'mock'", 'Use a key-free API for this test.')
  if (await evaluate("!!document.querySelector('option[value=qwen-image]')")) {
    await evaluate(`(() => {
      const menu = document.querySelector('select')
      menu.value = 'qwen-image'
      menu.dispatchEvent(new Event('change', { bubbles: true }))
    })()`)
    await until("document.querySelector('.meta').textContent.includes('$0.04')", 'Square Qwen quote should round up')
    await evaluate("document.querySelector('input[value=\"16:9\"]').click()")
    await until("document.querySelector('.meta').textContent.includes('$0.02')", 'Changing aspect should update the quote')
    await evaluate(`(() => {
      const menu = document.querySelector('select')
      menu.value = 'mock'
      menu.dispatchEvent(new Event('change', { bubbles: true }))
      document.querySelector('input[value="1:1"]').click()
    })()`)
    await until("document.querySelector('select').value === 'mock'", 'Mock should remain available')
  }
  await evaluate("document.documentElement.dataset.theme === 'dark' && document.querySelector('[aria-label=\"Use light theme\"]').click()")
  await until("document.documentElement.dataset.theme === 'light'", 'Light theme should be active')
  await press('/')
  assert.equal(await evaluate("document.activeElement.id"), 'prompt')
  const prompt = 'A blue cup\nBeside a window'
  await type('A blue cup')
  await keys(down('\uE008'), down('\uE007'), up('\uE007'), up('\uE008'))
  await type('Beside a window')
  assert.equal(await evaluate("document.querySelector('#prompt').value"), prompt)
  assert.equal(await evaluate("document.querySelector('.result img') === null"), true)
  await screenshot('desktop-light.png')
  await press('\uE007')
  await until("!!document.querySelector('.skeleton')", 'Generating should show a skeleton')
  const firstSrc = await until("document.querySelector('.result img')?.getAttribute('src')", 'Generated image should render')
  assert.equal(await evaluate("document.querySelector('.result img').alt"), prompt)
  assert.equal(await evaluate("document.querySelector('.result-actions a[download]').getAttribute('href')"), firstSrc)
  await clickText('Regenerate')
  await until(`document.querySelector('.result img')?.getAttribute('src') && document.querySelector('.result img').getAttribute('src') !== ${JSON.stringify(firstSrc)}`, 'Regeneration should create another image')
  assert.equal(await evaluate("fetch('/api/history').then(r => r.json()).then(r => r.items[0].seed !== r.items[1].seed)"), true)
  await evaluate("document.querySelector('#prompt').focus()")
  await type('x')
  await clickText('Use as starting prompt')
  assert.equal(await evaluate("document.querySelector('#prompt').value"), prompt)
  await evaluate("document.querySelector('[aria-label=\"Use dark theme\"]').click()")
  await until("document.documentElement.dataset.theme === 'dark'", 'Dark theme should be active')

  await viewport(375, 844)
  assert.equal(await evaluate('document.documentElement.scrollWidth === innerWidth'), true)
  assert.equal(await evaluate(`(() => {
    const cat = document.querySelector('.pixel-cat').getBoundingClientRect()
    const prompt = document.querySelector('#prompt').getBoundingClientRect()
    return cat.bottom < prompt.top && cat.width === 57
  })()`), true)
  await screenshot('mobile-dark.png', 'document')
  await clickText('History')
  await until("document.querySelector('.history-grid li') && document.querySelector('dialog').open", 'History drawer should show saved images')
  await press('\uE00C')
  await until("!document.querySelector('dialog').open", 'Escape should close history')
  await clickText('History')
  await until("document.querySelectorAll('.history-grid li').length >= 2", 'Both generations should be saved')
  await evaluate("document.querySelector('.history-grid li .delete-image').click()")
  await clickText('Delete image')
  await until("!document.querySelector('.delete-actions')", 'Confirmed delete should close')
  assert.equal(await evaluate("document.querySelector('.result img') === null"), true)
  console.log('Browser checks passed at desktop and 375px.')
} finally {
  if (sessionActive && socket.readyState === WebSocket.OPEN) await command('session.end')
  socket.close()
}
