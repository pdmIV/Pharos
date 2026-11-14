import { useEffect, useRef } from 'react'
import { ChevronDown, Moon, Palette, RotateCcw, Sun } from 'lucide-react'
import type { useAppearance } from '../appearance'

const TINTS = [{ name:'Ocean', hue:215 }, { name:'Violet', hue:270 }, { name:'Rose', hue:335 }, { name:'Amber', hue:38 }, { name:'Mint', hue:158 }]

export function AppearanceControls({ appearance }: { appearance: ReturnType<typeof useAppearance> }) {
  const { look, setLook, dark, setDark, hue, setHue, opacity, setOpacity, reset } = appearance
  const container = useRef<HTMLDetailsElement>(null)
  const summary = useRef<HTMLElement>(null)

  useEffect(() => {
    const outside = (event: PointerEvent) => { if (event.target instanceof Node && !container.current?.contains(event.target)) container.current?.removeAttribute('open') }
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && container.current?.open) { container.current.open = false; summary.current?.focus() }
    }
    document.addEventListener('pointerdown', outside)
    document.addEventListener('keydown', escape)
    return () => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape) }
  }, [])

  return <details className="appearance-controls" ref={container}>
    <summary className="appearance-trigger" ref={summary}><Palette size={17} aria-hidden="true"/><span>Appearance</span><ChevronDown size={14} aria-hidden="true"/></summary>
    <section className="appearance-popover" aria-label="Glass appearance">
      <div className="appearance-heading"><div><p className="appearance-eyebrow">MAKE IT YOURS</p><h2>{look === 'sleek' ? 'Sleek' : 'Liquid glass'}</h2></div><span className="glass-sample" aria-hidden="true"/></div>
      <div className="appearance-modes" role="group" aria-label="Style">
        <button aria-pressed={look === 'sleek'} onClick={() => setLook('sleek')}>Sleek</button>
        <button aria-pressed={look === 'glass'} onClick={() => setLook('glass')}>Liquid glass</button>
      </div>
      <div className="appearance-modes" role="group" aria-label="Color mode">
        <button aria-pressed={!dark} onClick={() => setDark(false)}><Sun size={17} aria-hidden="true"/>Light</button>
        <button aria-pressed={dark} onClick={() => setDark(true)}><Moon size={17} aria-hidden="true"/>Dark</button>
      </div>
      <div className="appearance-slider"><div><label htmlFor="glass-tint">Color tint</label><output htmlFor="glass-tint">{hue}°</output></div><input id="glass-tint" className="hue-slider" type="range" min="0" max="360" step="1" value={hue} onChange={e => setHue(Number(e.target.value))}/></div>
      <div className="tint-presets" role="group" aria-label="Tint presets">{TINTS.map(t => <button key={t.name} aria-label={`Use ${t.name.toLowerCase()} tint`} aria-pressed={hue === t.hue} onClick={() => setHue(t.hue)}><span style={{ backgroundColor:`hsl(${t.hue} 70% 62%)` }}/><span>{t.name}</span></button>)}</div>
      <div className="appearance-slider"><div><label htmlFor="glass-opacity">Glass opacity</label><output htmlFor="glass-opacity">{opacity}%</output></div><input id="glass-opacity" type="range" min="20" max="100" step="1" value={opacity} onChange={e => setOpacity(Number(e.target.value))}/><div className="range-ends"><span>More transparent</span><span>More opaque</span></div></div>
      <div className="appearance-footer"><span>Saved on this browser</span><button className="text-button" onClick={reset}><RotateCcw size={13} aria-hidden="true"/>Reset glass</button></div>
    </section>
  </details>
}
