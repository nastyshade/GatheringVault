'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from './ui/dialog';
import { toast } from './ui/toast';

type Quotas = { max_collections: number | null; max_decks: number | null; max_cards: number | null };
type Account = { id: string; username: string; is_admin: boolean; disabled: boolean; last_login_at: string | null; quotas: Quotas };
type Entry = { id: string; actor: string | null; target: string; action: string; date: string };
type AccountChange = Partial<Quotas> & { username?: string; disabled?: boolean; revoke_sessions?: boolean };
const quotaFields: { field: keyof Quotas; label: string; max: number }[] = [
  { field: 'max_collections', label: 'Collections', max: 2_147_483_647 },
  { field: 'max_decks', label: 'Decks', max: 2_147_483_647 },
  { field: 'max_cards', label: 'Exemplaires physiques', max: Number.MAX_SAFE_INTEGER },
];
const labels: Record<string, string> = {
  enabled: 'Connexion réactivée', disabled: 'Connexion bloquée',
  sessions_revoked: 'Sessions révoquées', renamed: 'Identifiant modifié', quotas_updated: 'Quotas modifiés', deleted: 'Compte supprimé',
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/admin/${path}`, init);
  const data = await response.json().catch(() => ({})) as { detail?: unknown };
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Demande impossible.');
  return data as T;
}

export function AccountManagement() {
  const [users, setUsers] = useState<Account[]>([]);
  const [actions, setActions] = useState<Entry[]>([]);
  const [more, setMore] = useState(false);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    Promise.all([
      request<{ items: Account[]; has_more: boolean }>(`accounts?offset=${offset}`, { signal: controller.signal }),
      request<Entry[]>('account-actions', { signal: controller.signal }),
    ]).then(([page, journal]) => {
      if (controller.signal.aborted) return;
      setUsers(page.items);
      setMore(page.has_more);
      setActions(journal);
    }).catch((reason) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Comptes indisponibles.');
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [offset, revision]);

  return <section className="collection-tool-panel account-management">
    <h3>Comptes utilisateurs</h3>
    {loading && <p role="status">Chargement des comptes…</p>}
    {error && <p role="alert">{error}</p>}
    {!error && <ul className="collection-tool-results">
      {users.map((user) => <li key={user.id}>
        <div>
          <strong>{user.username}</strong>
          <p>{user.is_admin ? 'Administrateur' : user.disabled ? 'Connexion bloquée' : 'Actif'}</p>
          <small>{user.last_login_at ? `Dernière connexion le ${new Date(user.last_login_at).toLocaleString('fr-FR')}` : 'Aucune connexion enregistrée'}</small>
        </div>
        {!user.is_admin && <AccountActions key={user.username} user={user} onDeleted={() => {
          setUsers((current) => current.filter((item) => item.id !== user.id));
          if (users.length === 1 && offset > 0) setOffset(offset - 50);
          setRevision((current) => current + 1);
        }} onSaved={(next) => {
          setUsers((current) => current.map((item) => item.id === next.id ? next : item));
          setRevision((current) => current + 1);
        }} />}
      </li>)}
    </ul>}
    {(offset > 0 || more) && <div className="collection-tool-controls">
      <button className="dialog-secondary" disabled={loading || offset === 0} onClick={() => setOffset(offset - 50)}>Précédents</button>
      <button className="dialog-secondary" disabled={loading || !more} onClick={() => setOffset(offset + 50)}>Suivants</button>
    </div>}
    <details>
      <summary>Journal des actions sur les comptes</summary>
      {actions.length ? <ul className="collection-tool-results">
        {actions.map((entry) => <li key={entry.id}>
          <strong>{labels[entry.action] || entry.action} · {entry.target}</strong>
          <span>{entry.actor || 'Administrateur'} · {new Date(entry.date).toLocaleString('fr-FR')}</span>
        </li>)}
      </ul> : <p>Aucune action enregistrée.</p>}
    </details>
  </section>;
}

function AccountActions({ user, onSaved, onDeleted }: { user: Account; onSaved: (next: Account) => void; onDeleted: () => void }) {
  const [username, setUsername] = useState(user.username);
  const [quotas, setQuotas] = useState({
    max_collections: String(user.quotas.max_collections ?? ''),
    max_decks: String(user.quotas.max_decks ?? ''),
    max_cards: String(user.quotas.max_cards ?? ''),
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [deletion, setDeletion] = useState(false);
  const [confirmation, setConfirmation] = useState('');
  async function save(update: AccountChange) {
    setError('');
    setBusy(true);
    try {
      const next = await request<Account>(`accounts/${user.id}`, {
        method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify(update),
      });
      onSaved(next);
      toast.add({ type: 'success', title: 'Compte mis à jour.' });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Compte non modifié.');
    } finally {
      setBusy(false);
    }
  }
  function rename(event: FormEvent) {
    event.preventDefault();
    void save({ username: username.trim() });
  }
  async function remove(event: FormEvent) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      await request(`accounts/${user.id}`, {
        method: 'DELETE', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ confirmation }),
      });
      toast.add({ type: 'success', title: `Compte ${user.username} supprimé.` });
      onDeleted();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Suppression impossible.');
    } finally {
      setBusy(false);
    }
  }
  return <details>
    <summary>Gérer {user.username}</summary>
    <form className="collection-tool-controls" onSubmit={rename}>
      <label>Identifiant<input value={username} onChange={(event) => setUsername(event.target.value)}
        required minLength={3} maxLength={40} pattern="[A-Za-z0-9_.\-]+" disabled={busy} />
      </label>
      <button className="dialog-secondary" disabled={busy || username.trim() === user.username}>Renommer</button>
    </form>
    <div className="collection-tool-controls">
      <button className="dialog-secondary" disabled={busy} onClick={() => void save({ disabled: !user.disabled })}>
        {user.disabled ? 'Réautoriser la connexion' : 'Bloquer la connexion'}
      </button>
      <button className="dialog-secondary" disabled={busy} onClick={() => void save({ revoke_sessions: true })}>Révoquer les sessions</button>
    </div>
    <form className="collection-tool-controls" onSubmit={(event) => {
      event.preventDefault();
      void save(Object.fromEntries(quotaFields.map(({ field }) => [field, quotas[field] === '' ? null : Number(quotas[field])])) as Partial<Quotas>);
    }}>
      <fieldset>
        <legend>Quotas facultatifs</legend>
        <p>Laisse un champ vide pour autoriser un nombre illimité.</p>
        <div className="collection-tool-controls">
          {quotaFields.map(({ field, label, max }) => <label key={field}>{label}
            <input type="number" min={0} max={max} step={1} value={quotas[field]} disabled={busy}
              onChange={(event) => setQuotas({ ...quotas, [field]: event.target.value })} />
          </label>)}
        </div>
        <button className="dialog-secondary" disabled={busy}>Enregistrer les quotas</button>
      </fieldset>
    </form>
    {user.disabled && <button type="button" className="danger" disabled={busy} onClick={() => {
      setConfirmation('');
      setError('');
      setDeletion(true);
    }}>Supprimer le compte</button>}
    {!deletion && error && <p role="alert">{error}</p>}
    <Dialog open={deletion} onOpenChange={(open) => { if (!busy) setDeletion(open); }}>
      <DialogContent className="vault-dialog inventory-editor">
        <DialogHeader>
          <DialogTitle>Supprimer le compte {user.username}</DialogTitle>
          <DialogDescription>Ses collections, decks et préférences seront supprimés. Dans Maintenance, lance une sauvegarde après avoir bloqué ce compte et attends sa réussite.</DialogDescription>
        </DialogHeader>
        <form onSubmit={remove}>
          <label>Saisis « {user.username} » pour confirmer
            <input value={confirmation} onChange={(event) => setConfirmation(event.target.value)} autoComplete="off" disabled={busy} required />
          </label>
          {error && <p role="alert" className="inline-notice error">{error}</p>}
          <DialogFooter>
            <button type="button" className="dialog-secondary" disabled={busy} onClick={() => setDeletion(false)}>Annuler</button>
            <button className="danger" disabled={busy || confirmation !== user.username}>Supprimer définitivement</button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  </details>;
}
