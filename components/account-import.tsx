'use client';
import { toast } from "./ui/toast";
import { useRef, useState } from 'react';
import { UserRound } from 'lucide-react';
import { useVault } from './vault-data';

async function request<T>(
  path: string,
  body?: FormData,
  method = 'POST',
): Promise<T> {
  const response = await fetch('/api/' + path, { method, body });
  const data = (await response.json()) as T & {
    detail?: string | { message?: string };
  };
  if (!response.ok)
    throw Error(
      typeof data.detail === 'string'
        ? data.detail
        : data.detail?.message || 'La demande a été refusée.',
    );
  return data;
}

export function AvatarSettings() {
  const { profile, username, refresh } = useVault();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  async function upload(file: File) {
    setError('');
    if (file.size > 2 * 1024 * 1024) {
      setError('Image trop lourde : 2 Mo maximum.');
      return;
    }
    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', file);
      await request('profile/avatar', form);
      await refresh();
      toast.add({ type: 'success', title: 'Avatar enregistré.' });
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : 'Téléversement impossible.',
      );
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }
  async function remove() {
    setBusy(true);
    setError('');
    try {
      await request('profile/avatar', undefined, 'DELETE');
      await refresh();
      toast.add({ type: 'success', title: 'Avatar supprimé.' });
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : 'Suppression impossible.',
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="account-upload">
      <div className="avatar-preview">
        {profile.avatar_data ? (
          <img src={profile.avatar_data} alt="Votre avatar" />
        ) : (
          <UserRound aria-label={username} />
        )}
      </div>
      <div>
        <h3>Avatar</h3>
        <p>
          PNG, JPEG ou WebP fixe · 2 Mo maximum. L’image est centrée au format
          carré et enregistrée immédiatement sur votre compte.
        </p>
        <input
          aria-label="Choisir un avatar"
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          disabled={busy}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void upload(file);
          }}
        />
        <div className="account-upload-actions">
          {profile.avatar_data && (
            <button
              className="dialog-secondary"
              disabled={busy}
              onClick={remove}
            >
              Supprimer l’avatar
            </button>
          )}
          {busy && <span role="status">Enregistrement…</span>}
        </div>
        {error && (
          <p role="alert" className="inline-notice error">
            {error}
          </p>
        )}
      </div>
    </section>
  );
}
