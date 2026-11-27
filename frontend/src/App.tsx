import { Arena } from './Arena'
import { ChefHat, Moon, Sun } from 'lucide-react'
import { useEffect, useState } from 'react'

export function App() {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('bake-theme')
    return saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  })

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('bake-theme', dark ? 'dark' : 'light')
  }, [dark])

  return <>
    <header className="site-header">
      <div className="wrap topbar">
        <a className="brand" href="/"><span><ChefHat size={22} /></span>Pixel Bake-Off</a>
        <button className="icon-button" onClick={() => setDark(!dark)} aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}>{dark ? <Sun size={19} /> : <Moon size={19} />}</button>
      </div>
    </header>
    <main className="wrap">
      <section className="hero">
        <div className="hero-copy">
          <h1>Pixel <em>Bake-Off</em></h1>
          <p>Give AI bakers the same challenge, compare what comes out of the oven, and crown your favorite.</p>
        </div>
        <img src="/oven.webp" alt="" width="660" height="440" />
      </section>
      <Arena />
    </main>
  </>
}
