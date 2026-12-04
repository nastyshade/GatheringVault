'use client';
import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Check,
  LoaderCircle,
  RotateCcw,
  ShieldCheck,
  X,
} from 'lucide-react';
type Target = { type: 'collection'; id: string; name: string };
type Card = {
  id: string;
  name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
};
type History = { id: string; name: string; image_uri: string | null };
type ScanResult = {
  query?: string; message?: string; set_code?: string; collector_number?: string;
  lang?: string; confidence?: number;
};
export function ScannerView() {
  const video = useRef<HTMLVideoElement>(null),
    canvas = useRef<HTMLCanvasElement>(null),
    guide = useRef<HTMLDivElement>(null),
    stream = useRef<MediaStream | null>(null),
    [target, setTarget] = useState<Target | null>(null),
    [active, setActive] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState(''),
    [candidates, setCandidates] = useState<Card[]>([]),
    [history, setHistory] = useState<History[]>([]),
    [preview, setPreview] = useState(''),
    [manual, setManual] = useState('');
  useEffect(() => {
    try {
      const raw = localStorage.getItem('gv-scan-target');
      const parsed = raw ? (JSON.parse(raw) as Target) : null;
      setTarget(parsed?.type === 'collection' ? parsed : null);
    } catch {
      setTarget(null);
    }
    return () => stop();
  }, []);
  async function start() {
    setMessage('');
    setActive(true);
    await new Promise<void>((resolve) =>
      requestAnimationFrame(() => resolve()),
    );
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
        audio: false,
      });
      if (!video.current) throw new Error('Élément vidéo indisponible');
      video.current.srcObject = stream.current;
      await video.current.play();
    } catch {
      stream.current?.getTracks().forEach((track) => track.stop());
      stream.current = null;
      setActive(false);
      setMessage(
        'Impossible d’afficher la caméra. Vérifiez son autorisation puis rechargez la page.',
      );
    }
  }
  function stop() {
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    setActive(false);
  }
  async function addCard(card: Card) {
    if (!target) return false;
    const r = await fetch('/api/inventory/add', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        operation_id: crypto.randomUUID(),
        printing_id: card.id,
        space_id: target.id,
        lang: card.lang,
        finish: 'normal',
        quantity: 1,
      }),
    });
    if (!r.ok) {
      setMessage('La carte a été reconnue mais son ajout a échoué.');
      return false;
    }
    setHistory((items) =>
      [
        { id: crypto.randomUUID(), name: card.name, image_uri: card.image_uri },
        ...items,
      ].slice(0, 20),
    );
    setCandidates([]);
    setMessage(card.name + ' ajoutée à ' + target.name + '.');
    return true;
  }
  async function manualSearch() {
    const value = manual.trim();
    if (value.length < 2) return;
    setBusy(true);
    setMessage('Recherche de « ' + value + ' »…');
    try {
      const found = await fetch(
        '/api/catalog/search?q=' + encodeURIComponent(value) + '&limit=12',
      );
      const cards: Card[] = found.ok ? await found.json() : [];
      setCandidates(cards);
      setMessage(
        cards.length
          ? 'Choisissez l’impression exacte.'
          : 'Aucune carte trouvée pour « ' + value + ' ».',
      );
    } finally {
      setBusy(false);
    }
  }
  async function capture() {
    if (!video.current || !canvas.current || !target) return;
    setBusy(true);
    setMessage('Analyse de la carte…');
    setCandidates([]);
    const c = canvas.current,
      v = video.current,
      g = guide.current;
    c.width = 744;
    c.height = 1040;
    let sx = 0,
      sy = 0,
      cropW = v.videoWidth,
      cropH = v.videoHeight;
    if (g) {
      const vr = v.getBoundingClientRect(),
        gr = g.getBoundingClientRect(),
        scale = Math.max(vr.width / v.videoWidth, vr.height / v.videoHeight),
        renderW = v.videoWidth * scale,
        renderH = v.videoHeight * scale,
        offsetX = (renderW - vr.width) / 2,
        offsetY = (renderH - vr.height) / 2;
      sx = (gr.left - vr.left + offsetX) / scale;
      sy = (gr.top - vr.top + offsetY) / scale;
      cropW = gr.width / scale;
      cropH = gr.height / scale;
    }
    c.getContext('2d')?.drawImage(
      v,
      sx,
      sy,
      cropW,
      cropH,
      0,
      0,
      c.width,
      c.height,
    );
    setPreview(c.toDataURL('image/jpeg', 0.78));
    const blob = await new Promise<Blob | null>((resolve) =>
      c.toBlob(resolve, 'image/jpeg', 0.9),
    );
    if (!blob) {
      setBusy(false);
      setMessage('Capture impossible.');
      return;
    }
    const form = new FormData();
    form.append('image', blob, 'capture.jpg');
    try {
      const ocr = await fetch('/api/scanner/recognize', {
        method: 'POST',
        body: form,
      });
      if (!ocr.ok) {
        const problem = await ocr.json().catch(() => ({})) as { detail?: unknown };
        throw Error(typeof problem.detail === 'string' ? problem.detail : 'Analyse OCR impossible');
      }
      const result = await ocr.json() as ScanResult;
      if (!result.query) {
        setManual('');
        setMessage(
          result.message || 'Titre non reconnu. Réessayez sans reflet.',
        );
        setBusy(false);
        return;
      }
      setManual(result.query);
      const params = new URLSearchParams({ q: result.query, limit: '8' });
      if (result.set_code) params.set('set_code', result.set_code);
      if (result.collector_number)
        params.set('collector_number', result.collector_number);
      if (result.lang) params.set('lang', result.lang);
      const found = await fetch('/api/catalog/search?' + params.toString());
      const cards = found.ok ? await found.json() as Card[] : [];
      if (!cards.length) {
        setMessage(
          '« ' + result.query + ' » n’a pas été trouvé dans le catalogue.',
        );
        setBusy(false);
        return;
      }
      if ((result.confidence ?? 0) >= 65 && cards.length === 1) {
        await addCard(cards[0]);
      } else {
        setCandidates(cards);
        setMessage(
          'Titre reconnu (« ' +
            result.query +
            ' »). Choisissez l’impression exacte pour éviter une mauvaise édition.',
        );
      }
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : 'Le service de reconnaissance est indisponible.',
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
    <div className="content scanner-page-head"><div className="page-head"><div><h2>Scanner continu</h2><p>Identifiez vos cartes et ajoutez-les à une collection.</p></div></div></div>
    <div className="scanner real-scanner">
      <div className="scanner-beta" role="note">
        <b>Scanner en bêta</b>
        <p>
          La reconnaissance peut encore être imprécise. Pour le moment, nous
          vous conseillons de scanner vos cartes avec ManaBox, puis d’importer
          ses exports de collection CSV dans GatheringVault.
        </p>
      </div>
      <div className="scanner-bar">
        <label>
          DESTINATION DU SCAN
          <strong>
            {target
              ? 'Collection · ' + target.name
              : 'Aucune destination choisie'}
          </strong>
        </label>
        <div>
          <small>SESSION</small>
          <b>
            {history.length} carte{history.length > 1 ? 's' : ''}
          </b>
        </div>
      </div>
      <div className="camera-stage">
        {active ? (
          <>
            <video
              ref={video}
              muted
              playsInline
              autoPlay
              onLoadedMetadata={() => video.current?.play().catch(() => {})}
            />
            <div ref={guide} className="camera-guide">
              <i />
              <i />
              <i />
              <i />
            </div>
            <button
              className="capture-button"
              disabled={busy || !target}
              onClick={capture}
            >
              {busy ? <LoaderCircle className="spin" /> : <Camera />}
            </button>
            <button className="stop-camera" onClick={stop}>
              <X />
              Fermer la caméra
            </button>
          </>
        ) : (
          <div className="scanner-placeholder">
            <Camera />
            <h2>
              {target
                ? 'Scanner dans ' + target.name
                : 'Choisissez une destination'}
            </h2>
            <p>
              {target
                ? 'Placez une carte à plat, bien éclairée et sans reflet. Son titre doit être lisible.'
                : 'Ouvrez une collection puis utilisez son bouton Scanner.'}
            </p>
            {target && (
              <button className="primary" onClick={start}>
                <Camera />
                Activer la caméra
              </button>
            )}
          </div>
        )}
        <canvas ref={canvas} hidden />
      </div>
      <aside className="scan-aside">
        <span>
          <ShieldCheck /> RECONNAISSANCE OCR
        </span>
        {message && (
          <div className="scan-message">
            {busy ? <LoaderCircle className="spin" /> : <ShieldCheck />}
            <p>{message}</p>
          </div>
        )}
        {preview && (
          <div className="scan-preview">
            <b>Image analysée</b>
            <img src={preview} alt="Capture recadrée envoyée au moteur OCR" />
            <small>
              La carte entière doit être visible, droite, avec peu de marge.
            </small>
          </div>
        )}
        <div className="manual-card-search">
          <label>
            Corriger ou saisir le titre
            <input
              value={manual}
              onChange={(e) => setManual(e.target.value)}
              placeholder="Ex. Mountain ou Montagne"
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  void manualSearch();
                }
              }}
            />
          </label>
          <button
            onClick={manualSearch}
            disabled={busy || manual.trim().length < 2}
          >
            Rechercher
          </button>
        </div>
        {candidates.length > 0 && (
          <div className="scan-candidates">
            <b>Choisir l’impression</b>
            {candidates.map((card) => (
              <button key={card.id} onClick={() => addCard(card)}>
                {card.image_uri ? <img src={card.image_uri} alt="" /> : <i />}
                <span>
                  <strong>{card.name}</strong>
                  <small>
                    {card.set_code} · {card.collector_number} ·{' '}
                    {card.lang.toUpperCase()}
                  </small>
                </span>
                <Check />
              </button>
            ))}
          </div>
        )}
        <div className="scan-history">
          <b>Ajouts de la session</b>
          {history.length ? (
            history.map((item) => (
              <article key={item.id}>
                {item.image_uri ? <img src={item.image_uri} alt="" /> : <i />}
                <span>{item.name}</span>
                <Check />
              </article>
            ))
          ) : (
            <p>Aucune carte ajoutée.</p>
          )}
        </div>
        {active && (
          <button className="retry-scan" onClick={capture} disabled={busy}>
            <RotateCcw />
            Nouvelle capture
          </button>
        )}
      </aside>
    </div>
    </>
  );
}
