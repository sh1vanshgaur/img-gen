import { Trash2, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { deleteGeneration, getHistory, type Generation } from './api'

type Props = {
  open: boolean
  onClose: () => void
  onSelect: (image: Generation) => void
  onDelete: (id: string) => void
}

export function History({ open, onClose, onSelect, onDelete }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [items, setItems] = useState<Generation[]>([])
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [refresh, setRefresh] = useState(0)
  const [confirm, setConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal()
    if (!open && dialog.current?.open) dialog.current?.close()
  }, [open])

  useEffect(() => {
    if (!open) {
      setPage(1)
      setItems([])
      setHasMore(false)
      setLoading(true)
      setConfirm('')
      setError('')
      return
    }
    const controller = new AbortController()
    setLoading(true)
    getHistory(page, controller.signal).then(result => {
      if (controller.signal.aborted) return
      setItems(previous => {
        if (page === 1) return result.items
        const seen = new Set(previous.map(item => item.id))
        return [...previous, ...result.items.filter(item => !seen.has(item.id))]
      })
      setHasMore(result.has_more)
    }).catch(() => {
      if (!controller.signal.aborted) setError('History could not be loaded.')
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [open, page, refresh])

  async function remove(id: string) {
    setError('')
    setDeleting(true)
    try {
      await deleteGeneration(id)
      setItems(previous => previous.filter(item => item.id !== id))
      setPage(1)
      setRefresh(value => value + 1)
      onDelete(id)
      setConfirm('')
    } catch (cause) {
      setError((cause as Error).message)
    } finally {
      setDeleting(false)
    }
  }

  return <dialog ref={dialog} className="history-drawer" aria-labelledby="history-title"
    onCancel={event => { event.preventDefault(); onClose() }}
    onClick={event => { if (event.target === event.currentTarget) onClose() }}>
    <div className="history-content">
      <div className="history-heading">
        <h2 id="history-title">History</h2>
        <button type="button" className="icon-button" aria-label="Close history" onClick={onClose} autoFocus><X size={19} /></button>
      </div>
      {error && <p className="error" role="alert">{error} <button type="button" className="text-button" onClick={() => {
        setError('')
        setRefresh(value => value + 1)
      }}>Retry</button></p>}
      <div aria-busy={loading}>
        {!loading && !items.length && !error && <p className="history-empty">Generated images will appear here.</p>}
        <ul className="history-grid" aria-label="Saved images">
          {items.map(image => <li key={image.id}>
            <button type="button" className="history-image" onClick={() => onSelect(image)} aria-label={`Open image: ${image.prompt}`}>
              <img src={image.image_url} alt="" loading="lazy" />
              <span>{image.prompt}</span>
            </button>
            {confirm === image.id ? <div className="delete-actions">
              <button type="button" className="secondary danger" disabled={deleting} onClick={() => remove(image.id)}>Delete image</button>
              <button type="button" className="secondary" disabled={deleting} onClick={() => setConfirm('')}>Cancel</button>
            </div> : <button type="button" className="icon-button delete-image" disabled={deleting}
              aria-label={`Delete image: ${image.prompt}`} onClick={() => setConfirm(image.id)}><Trash2 size={15} /></button>}
          </li>)}
        </ul>
        {loading && <p className="meta" role="status">Loading history…</p>}
        {hasMore && !error && <button type="button" className="secondary history-more" disabled={loading}
          onClick={() => { setError(''); setPage(value => value + 1) }}>Load more</button>}
      </div>
    </div>
  </dialog>
}
