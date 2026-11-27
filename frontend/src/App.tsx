import { Copy, Download, History as HistoryIcon, Moon, Pencil, RotateCcw, Sun } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { api, generate, type GenerateInput, type Generation, type Model } from './api'
import { APP_NAME, ASPECTS, MAX_PROMPT, type Aspect } from './config'
import { History } from './History'
import pixelCat from './assets/pixel-cat.svg'

function formatPrice(amount: number) {
  return amount.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 4 })
}

export function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('img-gen-theme'))
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches)
  const [modelRefresh, setModelRefresh] = useState(0)
  const [models, setModels] = useState<Model[]>([])
  const [modelId, setModelId] = useState('')
  const [prompt, setPrompt] = useState('')
  const [aspect, setAspect] = useState<Aspect>('1:1')
  const [quotedAspect, setQuotedAspect] = useState<Aspect>('1:1')
  const [seed, setSeed] = useState('')
  const [steps, setSteps] = useState('')
  const [enhance, setEnhance] = useState(true)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [result, setResult] = useState<Generation>()
  const [pending, setPending] = useState(false)
  const [actionStatus, setActionStatus] = useState('')
  const [pendingAspect, setPendingAspect] = useState<Aspect>('1:1')
  const [error, setError] = useState('')
  const textarea = useRef<HTMLTextAreaElement>(null)
  const advanced = useRef<HTMLDetailsElement>(null)
  const resultRegion = useRef<HTMLElement>(null)
  const dark = theme ? theme === 'dark' : systemDark
  const model = models.find(item => item.id === modelId)
  const price = model?.est_paid_cost_usd
  const waitingForPrice = price != null && quotedAspect !== aspect
  const canGenerate = !pending && !!model && model.free_runs_left !== 0 && !!prompt.trim() && !waitingForPrice

  useEffect(() => {
    document.title = APP_NAME
    const media = matchMedia('(prefers-color-scheme: dark)')
    const update = (event: MediaQueryListEvent) => setSystemDark(event.matches)
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [])

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    if (theme) localStorage.setItem('img-gen-theme', theme)
  }, [dark, theme])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({ aspect })
    if (steps && /^\d+$/.test(steps) && Number(steps) >= 1 && Number(steps) <= 1000) params.set('steps', steps)
    api<Model[]>(`/models?${params}`, { signal: controller.signal }).then(list => {
      if (controller.signal.aborted) return
      setModels(list)
      setQuotedAspect(aspect)
      setModelId(current => list.some(item => item.id === current)
        ? current : (list.find(item => item.is_default)?.id || list.find(item => item.id === 'mock')?.id || (list.length === 1 ? list[0].id : '')))
    }).catch(() => {
      if (!controller.signal.aborted) setError('Models could not be loaded. Refresh to try again.')
    })
    return () => controller.abort()
  }, [aspect, steps, modelRefresh])

  useLayoutEffect(() => {
    const field = textarea.current
    if (field) {
      field.style.height = 'auto'
      field.style.height = `${field.scrollHeight}px`
    }
  }, [prompt])

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.key !== '/' || event.altKey || event.ctrlKey || event.metaKey || historyOpen) return
      if (event.target instanceof HTMLElement &&
          (event.target.matches('input, textarea, select') || event.target.isContentEditable)) return
      event.preventDefault()
      textarea.current?.focus()
    }
    document.addEventListener('keydown', shortcut)
    return () => document.removeEventListener('keydown', shortcut)
  }, [historyOpen])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canGenerate || !model) return
    await run({
      prompt, aspect, model: model.id, enhance,
      seed: !model.supports_seed || seed === '' ? undefined : Number(seed),
      steps: steps === '' ? undefined : Number(steps),
    })
  }

  async function run(input: GenerateInput) {
    setPending(true)
    setPendingAspect(input.aspect)
    setError('')
    setActionStatus('')
    try {
      setResult(await generate(input))
    } catch (cause) {
      setError((cause as Error).message)
    } finally {
      setPending(false)
      setModelRefresh(value => value + 1)
    }
  }

  async function copyPrompt(text: string) {
    setActionStatus('')
    try {
      await navigator.clipboard.writeText(text)
      setActionStatus('Prompt copied.')
    } catch {
      setActionStatus('Could not copy the prompt.')
    }
  }

  function usePrompt(text: string) {
    setPrompt(text)
    textarea.current?.focus()
  }

  return <>
    <header className="site-header">
      <div className="site-row">
        <a className="brand" href="/">{APP_NAME}</a>
        <div className="header-actions">
          <button type="button" className="secondary history-trigger" aria-haspopup="dialog" disabled={pending} onClick={() => setHistoryOpen(true)}>
            <HistoryIcon size={17} /> History
          </button>
          <button type="button" className="icon-button" aria-label={dark ? 'Use light theme' : 'Use dark theme'} onClick={() => setTheme(dark ? 'light' : 'dark')}>
            {dark ? <Sun size={19} /> : <Moon size={19} />}
          </button>
        </div>
      </div>
    </header>
    <main className={`workspace${result || pending ? ' has-result' : ''}`}>
      <section className="composer" aria-labelledby="title">
        <h1 id="title">Generate an image</h1>
        <form className="prompt-bar" onSubmit={submit} onInvalidCapture={event => {
          if (advanced.current?.contains(event.target as Node)) advanced.current.open = true
        }}>
          <img className="pixel-cat" src={pixelCat} alt="" width="57" height="48" />
          <label className="sr-only" htmlFor="prompt">Image prompt</label>
          <textarea ref={textarea} id="prompt" maxLength={MAX_PROMPT} rows={3} value={prompt}
            placeholder="Describe the image you want to create…" required
            onChange={event => setPrompt(event.target.value)}
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }} />
          <div className="prompt-tools">
            <label className="model-label">Model
              <select value={modelId} onChange={event => { setModelId(event.target.value); setSteps('') }}>
                {!model && <option value="" disabled>Choose a model</option>}
                {models.map(item => <option value={item.id} key={item.id}>{item.label}{item.est_paid_cost_usd != null ? ' (paid)' : ''}{item.free_runs_left === 0 ? ' (limit reached)' : ''}</option>)}
              </select>
            </label>
            <fieldset className="ratios">
              <legend>Aspect ratio</legend>
              <div className="ratio-list">{ASPECTS.map(ratio => <label key={ratio} className="ratio">
                <input type="radio" name="aspect" value={ratio} checked={aspect === ratio} onChange={() => setAspect(ratio)} />
                <span>{ratio}</span>
              </label>)}</div>
            </fieldset>
            <button type="submit" className="primary" disabled={!canGenerate}>{pending ? 'Generating…' : 'Generate'}</button>
          </div>
          <details className="advanced" ref={advanced}>
            <summary>Advanced</summary>
            <div className="advanced-fields">
              <label>Seed<input type="number" min="0" max="4294967295" step="1" disabled={!model?.supports_seed} value={model?.supports_seed ? seed : ''} placeholder={model?.supports_seed ? 'Random' : 'Unavailable'} onChange={event => setSeed(event.target.value)} /></label>
              <label>Steps<input type="number" min={model?.min_steps ?? 1} max={model?.max_steps ?? 8} step="1" disabled={model?.min_steps === model?.max_steps} value={steps} placeholder={String(model?.default_steps ?? 8)} onChange={event => setSteps(event.target.value)} /></label>
              <label className="checkbox"><input type="checkbox" checked={enhance} onChange={event => setEnhance(event.target.checked)} /> Enhance prompt</label>
            </div>
          </details>
        </form>
        <p className="meta" aria-live="polite">{model?.id === 'mock' ? 'Mock mode' : waitingForPrice ? 'Updating price…'
          : price != null ? `Hugging Face · ${formatPrice(price)} est. per image` : model?.free_runs_left === 0
          ? '0 free generations left today. Try another model or wait until 00:00 UTC.'
          : model?.free_runs_left != null ? `~${model.free_runs_left} free generations left today (est.)` : ''}</p>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <section className="result" ref={resultRegion} tabIndex={-1} aria-label="Generated image" aria-busy={pending}>
        <p className="sr-only" role="status">{pending ? 'Generating image' : result ? 'Image ready' : ''}</p>
        {pending ? <div className="skeleton" aria-hidden="true" style={{ aspectRatio: pendingAspect.replace(':', ' / ') }} />
          : result && <>
            <img src={result.image_url} alt={result.prompt_used} />
            <div className="result-actions">
              <a className="secondary" href={result.image_url} download><Download size={16} /> Download</a>
              <button type="button" className="secondary" onClick={() => copyPrompt(result.prompt)}><Copy size={16} /> Copy prompt</button>
              <button type="button" className="secondary" onClick={() => run({
                prompt: result.prompt, model: result.model, aspect: result.aspect, steps: result.steps, enhance: result.enhance,
              })}><RotateCcw size={16} /> Regenerate
                {models.some(item => item.id === result.model && item.est_paid_cost_usd != null) && ` (${formatPrice(result.est_cost_usd)} est.)`}
              </button>
              <button type="button" className="secondary" onClick={() => usePrompt(result.prompt)}><Pencil size={16} /> Use as starting prompt</button>
            </div>
            {result.prompt_used !== result.prompt && <details className="prompt-used">
              <summary>Prompt used</summary><p>{result.prompt_used}</p>
            </details>}
            <p className="meta" role="status">{actionStatus}</p>
          </>}
      </section>
    </main>
    <History open={historyOpen} onClose={() => setHistoryOpen(false)} onSelect={image => {
      setResult(image)
      setActionStatus('')
      setHistoryOpen(false)
      requestAnimationFrame(() => resultRegion.current?.focus())
    }} onDelete={id => {
      setResult(current => current?.id === id ? undefined : current)
    }} />
  </>
}
