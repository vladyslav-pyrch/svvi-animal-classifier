import { useRef, type ReactNode } from 'react'
import { CircleHelp, Cpu, X } from 'lucide-react'
import { ClassifyPhoto } from './classify/ClassifyPhoto'
import animals from './classify/animals.json'
import './App.css'

function InfoDialog({ title, children, icon }: { title: string; children: ReactNode; icon?: ReactNode }) {
  const modal = useRef<HTMLDialogElement>(null)
  return (
    <>
      <button className="info-button" onClick={() => modal.current?.showModal()}>
        {icon}{title}
      </button>
      <dialog ref={modal} aria-label={title} onClick={(event) => {
        if (event.target === event.currentTarget) modal.current?.close()
      }}>
        <div className="dialog-content">
          <div className="heading">
            <h2>{title}</h2>
            <button className="icon-button" aria-label="Close" onClick={() => modal.current?.close()}>
              <X />
            </button>
          </div>
          {children}
        </div>
      </dialog>
    </>
  )
}

export default function App() {
  return (
    <>
      <header>
        <div className="wrap">
          <div className="brand"><img src="/favicon.svg" width="36" height="36" alt="" />FaunaLens</div>
          <InfoDialog title="How it works" icon={<CircleHelp size={18} />}>
            <h3>Choose a photo</h3>
            <p>Use a JPG or PNG up to 8 MB. A single animal in clear view works best. The model accepts images up to 8,192 pixels per side and 16,777,216 pixels overall.</p>
            <h3>Classify it</h3>
            <p>Review your preview, then select Classify photo to send it to the server. Example photos run immediately. The app does not keep your uploads after the request.</p>
            <h3>Read the scores</h3>
            <p>The neural network scores the ten animals shown in the gallery. It always picks one, even if your photo shows something else. A high score can still be wrong.</p>
            <p>The model correctly classified 1,962 of 2,618 Animals-10 test photos (74.94%). This measures accuracy across the whole test set.</p>
          </InfoDialog>
        </div>
      </header>
      <main className="wrap">
        <section className="hero">
          <h1>Animal classifier</h1>
          <p>Upload a photo to find the closest match among 10 animal classes.</p>
        </section>
        <ClassifyPhoto />
      </main>
      <footer className="wrap">
        <span><Cpu size={16} />Powered by ONNX Runtime</span>
        <InfoDialog title="Photo credits">
          <p>Example photos come from Wikimedia Commons. The gallery frames each thumbnail to fit. Classification uses the entire photo.</p>
          <ul className="credits">
            {animals.map(({ key, label, author, url, license, terms }) => (
              <li key={key}>
                <a href={url} target="_blank" rel="noreferrer">{label}</a> by {author}
                {' · '}{terms ? <a href={terms} target="_blank" rel="noreferrer">{license}</a> : license}
              </li>
            ))}
          </ul>
        </InfoDialog>
      </footer>
    </>
  )
}
