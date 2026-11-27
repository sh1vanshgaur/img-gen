import { motion, MotionConfig } from 'framer-motion'
import { Check, ChefHat, Download, Flame, Image, Sparkles } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { api, json, type Baker, type Round } from './api'
import { Mascot } from './Mascot'

const ideas = ['A tiny bakery on the moon', 'A strawberry cake fit for a fairy', 'A cat barista in a cozy café']
const colors = ['pink', 'mint', 'blue']

export function Arena() {
  const [bakers, setBakers] = useState<Baker[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [prompt, setPrompt] = useState('')
  const [size, setSize] = useState('1024x1024')
  const [round, setRound] = useState<Round>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    api<Baker[]>('/providers').then(list => {
      if (!active) return
      setBakers(list)
      setSelected(list.slice(0, 3).map(baker => baker.id))
    }).catch(() => { if (active) setError('Could not load the bakers. Refresh to try again.') })
    return () => { active = false }
  }, [])

  async function bake(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setError('')
    setRound(undefined)
    try {
      setRound(await api<Round>('/rounds/generate', json({ prompt, size, providers: selected })))
    } catch (cause) {
      setError((cause as Error).message)
    } finally {
      setPending(false)
    }
  }

  return <MotionConfig reducedMotion="user">
    <section className="arena" aria-label="Bake-off arena">
      <form className="panel bake-form" onSubmit={bake}>
        <div className="panel-title"><span className="section-icon"><Image size={20} /></span><div><h2>Set the challenge</h2><p>Send the same prompt to every baker.</p></div></div>
        <label htmlFor="prompt">Image prompt</label>
        <textarea id="prompt" placeholder="A little fox running a bakery in the woods…" required value={prompt} onChange={e => setPrompt(e.target.value)} />
        <div className="ideas" aria-label="Prompt ideas">{ideas.map(idea => <button type="button" key={idea} onClick={() => setPrompt(idea)}>{idea}</button>)}</div>
        <div className="form-end">
          <label>Image shape<select value={size} onChange={e => setSize(e.target.value)}><option value="1024x1024">Square</option><option value="1024x768">Landscape</option><option value="768x1024">Portrait</option></select></label>
          <button className="primary" disabled={pending || selected.length < 2 || !prompt.trim()}><Sparkles size={18} />{pending ? 'Baking…' : 'Start the bake-off'}</button>
        </div>
      </form>
      <section className="panel lineup">
        <div className="panel-title"><span className="section-icon mint"><ChefHat size={21} /></span><div><h2>Pick your bakers</h2><p>Choose 2–3 to enter the round.</p></div></div>
        <div className="baker-options">{bakers.map(baker => {
          const checked = selected.includes(baker.id)
          return <button type="button" key={baker.id} aria-pressed={checked} disabled={pending || (!checked && selected.length === 3)} onClick={() => setSelected(checked ? selected.filter(id => id !== baker.id) : [...selected, baker.id])}>
            <Mascot color={baker.color} /><span><strong>{baker.name}</strong><small>{baker.model}</small></span><span className="check">{checked && <Check size={15} strokeWidth={3} />}</span>
          </button>
        })}</div>
      </section>
    </section>
    {error && <p className="notice" role="alert">{error}</p>}
    <section className="results" aria-labelledby="results-title" aria-busy={pending}>
      <h2 id="results-title">{pending ? 'Preheating the models…' : round ? 'Fresh out of the oven!' : 'The tasting table'}</h2>
      {pending || round ? <div className="result-grid">
        {pending ? selected.map((id, index) => <article className="result-card panel" key={id}><Mascot color={colors[index]} /><div className="skeleton"><Flame /></div></article>) : round?.results.map((result, index) =>
          <motion.article className="result-card panel" key={result.id} initial={{ opacity: 0, scale: .96 }} animate={{ opacity: 1, scale: 1 }} transition={{ type: 'spring', delay: index * .06 }}>
            <div className="result-title"><Mascot color={colors[index]} /><h3>{result.baker}</h3></div>
            {result.error ? <p className="notice">{result.error}</p> : result.output && <>
              <img className="bake-image" src={result.output} alt={round.input_text || 'Generated image'} />
              <a className="action" href={result.output} download={`pixel-bake-${result.id}.png`}><Download size={16} /> Download</a>
            </>}
          </motion.article>)}
      </div> : <div className="empty"><ChefHat size={26} /><p>Your bakes will appear here.</p></div>}
    </section>
  </MotionConfig>
}
