import { useEffect, useRef, useState } from 'react'
import {
  ChartNoAxesColumn, ChevronDown, ChevronUp, CloudUpload, FolderOpen, Image as Photo,
  LayoutGrid, LoaderCircle, RefreshCw, ScanLine, TriangleAlert, X,
} from 'lucide-react'
import { classify, fileIssue, loadSample, sampleUrl, type Prediction } from './api'
import animals from './animals.json'
import './ClassifyPhoto.css'

type View =
  | { kind: 'empty'; message?: string }
  | { kind: 'loadingSample' }
  | { kind: 'ready' | 'pending'; file: File }
  | { kind: 'failed'; file: File; message: string }
  | { kind: 'result'; file: File; prediction: Prediction }

const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 })

function Preview({ file, onInvalid }: { file: File; onInvalid: () => void }) {
  const image = useRef<HTMLImageElement>(null)
  useEffect(() => {
    const url = URL.createObjectURL(file)
    if (image.current) image.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [file])

  return <img ref={image} className="preview" alt={`Preview of ${file.name}`} onError={onInvalid} />
}

function Scores({ prediction }: { prediction: Prediction }) {
  const [expanded, setExpanded] = useState(false)
  const ranked = animals.map((animal, index) => ({ ...animal, score: prediction.scores[index] }))
    .sort((a, b) => b.score - a.score)
  return (
    <>
      <h2><ChartNoAxesColumn />Classification result</h2>
      <div className="winner">
        <img src={sampleUrl(prediction.label)} className={prediction.label} alt="" />
        <div><small>Top match</small><h3>{prediction.label}</h3></div>
        <strong>{percent.format(prediction.score)}</strong>
      </div>
      <ol className="scores" id="scores">
        {ranked.slice(0, expanded ? ranked.length : 3).map(({ label, key, score }) => (
          <li key={key}>
            <span>{label}</span>
            <div className="track"><div style={{ width: `${score * 100}%` }} /></div>
            {percent.format(score)}
          </li>
        ))}
      </ol>
      <button className="text-button" aria-expanded={expanded} aria-controls="scores"
        onClick={() => setExpanded(!expanded)}>
        {expanded ? 'Show top 3' : 'View all 10 scores'}{expanded ? <ChevronUp /> : <ChevronDown />}
      </button>
    </>
  )
}

/** Keep one active action across example downloads, uploads and replacement selections. */
export function ClassifyPhoto() {
  const [view, setView] = useState<View>({ kind: 'empty' })
  const [dragging, setDragging] = useState(false)
  const picker = useRef<HTMLInputElement>(null)
  const chooser = useRef<HTMLButtonElement>(null)
  const submitButton = useRef<HTMLButtonElement>(null)
  const result = useRef<HTMLElement>(null)
  const current = useRef<AbortController | null>(null)
  const file = 'file' in view ? view.file : undefined
  const message = 'message' in view ? view.message : undefined
  const busy = view.kind === 'pending' || view.kind === 'loadingSample'

  useEffect(() => () => current.current?.abort(), [])
  useEffect(() => {
    if (view.kind === 'ready' || view.kind === 'failed') {
      // Wait until the native file chooser finishes restoring focus.
      const frame = requestAnimationFrame(() => submitButton.current?.focus())
      return () => cancelAnimationFrame(frame)
    }
    if (view.kind === 'result') {
      result.current?.focus({ preventScroll: true })
      result.current?.scrollIntoView?.({ block: 'nearest' })
    }
  }, [view.kind, file])

  function reset(message?: string) {
    current.current?.abort()
    setView({ kind: 'empty', message })
    requestAnimationFrame(() => chooser.current?.focus({ preventScroll: true }))
  }

  function select(files: FileList | null) {
    if (!files?.length) return
    if (files.length !== 1) return reset('Choose one photo at a time.')
    const selected = files[0]
    const issue = fileIssue(selected)
    if (issue) return reset(issue)
    current.current?.abort()
    setView({ kind: 'ready', file: selected })
  }

  async function submit(source: File | string) {
    current.current?.abort()
    const action = new AbortController()
    current.current = action
    let selected: File
    if (typeof source === 'string') {
      setView({ kind: 'loadingSample' })
      try {
        selected = await loadSample(source, action.signal)
      } catch {
        if (!action.signal.aborted) reset('Could not load this example. Check your connection and try again.')
        return
      }
      if (action.signal.aborted) return
    } else {
      selected = source
    }
    setView({ kind: 'pending', file: selected })
    try {
      const prediction = await classify(selected, action.signal)
      if (!action.signal.aborted) setView({ kind: 'result', file: selected, prediction })
    } catch (error) {
      if (!action.signal.aborted) {
        setView({
          kind: 'failed', file: selected,
          message: error instanceof Error ? error.message : 'Classification failed. Please try again.',
        })
      }
    }
  }

  return (
    <div className="workspace">
      <section className="panel upload" aria-label="Upload a photo"
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={(event) => {
          if (!(event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget))) {
            setDragging(false)
          }
        }}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          select(event.dataTransfer.files)
        }}
      >
        <div className="heading">
          <h2><Photo />{file ? 'Your photo' : 'Upload a photo'}</h2>
          {file && <button className="icon-button" aria-label="Remove photo" onClick={() => reset()}><X /></button>}
        </div>
        <input hidden ref={picker} type="file" aria-label="Animal photo" accept="image/jpeg,image/png,.jpg,.jpeg,.png"
          onChange={(event) => {
            select(event.currentTarget.files)
            event.currentTarget.value = ''
          }}
        />
        {file ? (
          <div className={dragging ? 'selected dragging' : 'selected'}>
            <Preview file={file} onInvalid={() => reset('Cannot preview this photo. Choose a valid JPG or PNG.')} />
            <p className="filename" title={file.name}>{file.name}</p>
            <div className="actions">
              <button className="secondary" onClick={() => picker.current?.click()}>Replace</button>
              {busy ? <button className="primary" onClick={() => reset()}>Cancel</button>
                : view.kind === 'result'
                  ? <button className="primary" onClick={() => reset()}><RefreshCw />Start over</button>
                  : <button ref={submitButton} className="primary" onClick={() => submit(file)}>
                      <ScanLine />{view.kind === 'failed' ? 'Try again' : 'Classify photo'}
                    </button>}
            </div>
          </div>
        ) : (
          <div className={dragging ? 'dropzone dragging' : 'dropzone'}>
            <div className="cloud"><CloudUpload /></div>
            <strong>{dragging ? 'Drop your photo here' : 'Drag and drop a photo here'}</strong>
            <p>JPG or PNG · Up to 8 MB</p>
            <button ref={chooser} className="primary" onClick={() => picker.current?.click()}>
              <FolderOpen />Choose photo
            </button>
          </div>
        )}
        {message && <p className="error" role="alert"><TriangleAlert />{message}</p>}
      </section>
      <section ref={result} className="panel output" tabIndex={-1} aria-label="Classifier" aria-live="polite">
        {view.kind === 'result' ? <Scores prediction={view.prediction} />
          : busy ? (
            <div className="pending" role="status">
              <LoaderCircle /><h2>{file ? 'Classifying photo…' : 'Loading example…'}</h2>
              {!file && <button className="secondary" onClick={() => reset()}>Cancel</button>}
            </div>
          ) : (
            <>
              <h2><LayoutGrid />Try an example</h2>
              <p>Choose an animal to classify its photo instantly.</p>
              <div className="gallery">
                {animals.map(({ key, label }) => (
                  <button key={key} aria-label={`Classify example: ${label}`} onClick={() => submit(label)}>
                    <img src={sampleUrl(label)} alt="" className={label} />
                    {label}
                  </button>
                ))}
              </div>
            </>
          )}
      </section>
    </div>
  )
}
