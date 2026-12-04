'use client';

import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { DEFAULT_THEME, getTheme, isThemeId, type ThemeId } from './theme-config';

export type Space = {
  id: string;
  name: string;
  color: string;
  note: string | null;
  position: number;
  archived: boolean;
  cover_image: string | null;
  custom_cover_image?: string | null;
  unique_cards: number;
  total_cards: number;
  total_value: number;
  created_at?: string;
  updated_at?: string | null;
};
export type Stats = {
  total_cards: number;
  distinct_printings: number;
  spaces: number;
  catalog_printings: number;
  estimated_value: number;
};
export type Profile = {
  avatar_data?: string | null;
  is_admin?: boolean;
  username: string;
  display_name: string | null;
  theme: ThemeId;
  card_language: 'original' | 'fr' | 'en';
  text_size: 'normal' | 'large' | 'extra-large';
  default_view: 'list' | 'binder';
  binder_columns: number;
  valuation_method: 'manual_priority' | 'scryfall';
};
export type SpaceInput = { name: string; color: string; note: string | null };

type Vault = {
  spaces: Space[];
  stats: Stats | null;
  profile: Profile;
  username: string;
  loading: boolean;
  activeTheme: ReturnType<typeof getTheme>;
  refresh: () => Promise<void>;
  createSpace: (input: SpaceInput) => Promise<Space>;
  deleteSpace: (id: string, confirmation: string) => Promise<void>;
  saveProfile: (profile: Profile) => Promise<void>;
  logout: () => Promise<void>;
};

const Context = createContext<Vault | null>(null);
const defaultProfile: Profile = {
  username: 'Compte', display_name: null, theme: DEFAULT_THEME, card_language: 'original',
  text_size: 'normal', default_view: 'list', binder_columns: 5, valuation_method: 'manual_priority',
};

function applyProfile(profile: Profile) {
  document.documentElement.setAttribute('data-theme', profile.theme);
  document.documentElement.setAttribute('data-text-size', profile.text_size);
}

async function responseError(response: Response, fallback: string) {
  const data = await response.json().catch(() => ({})) as { detail?: unknown };
  return new Error(typeof data.detail === 'string' ? data.detail : fallback);
}

export function VaultDataProvider({ children }: { children: React.ReactNode }) {
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [profile, setProfile] = useState(defaultProfile);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [collections, dashboard, account] = await Promise.all([
        fetch('/api/spaces'), fetch('/api/dashboard'), fetch('/api/profile'),
      ]);
      if (collections.ok) setSpaces(await collections.json() as Space[]);
      if (dashboard.ok) setStats(await dashboard.json() as Stats);
      if (account.ok) {
        const raw = await account.json() as Profile;
        const value: Profile = {
          ...defaultProfile,
          ...raw,
          theme: isThemeId(raw.theme) ? raw.theme : DEFAULT_THEME,
          card_language: raw.card_language || defaultProfile.card_language,
          text_size: raw.text_size || defaultProfile.text_size,
          default_view: raw.default_view || defaultProfile.default_view,
          binder_columns: raw.binder_columns || defaultProfile.binder_columns,
          valuation_method: raw.valuation_method || defaultProfile.valuation_method,
        };
        setProfile(value);
        applyProfile(value);
      }
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { void refresh().catch(() => {}); }, [refresh]);

  async function createSpace(input: SpaceInput) {
    const response = await fetch('/api/spaces', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ ...input, name: input.name.trim() }),
    });
    if (!response.ok) throw await responseError(response, 'Impossible de créer la collection.');
    const created = await response.json() as Space;
    await refresh();
    return created;
  }

  async function deleteSpace(id: string, confirmation: string) {
    const response = await fetch('/api/spaces/' + id + '?confirmation=' + encodeURIComponent(confirmation), { method: 'DELETE' });
    if (!response.ok) throw await responseError(response, 'Suppression impossible.');
    await refresh();
  }

  async function saveProfile(value: Profile) {
    const response = await fetch('/api/profile', {
      method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(value),
    });
    if (!response.ok) throw await responseError(response, 'Enregistrement des paramètres impossible.');
    const saved = await response.json() as Profile;
    setProfile(saved);
    applyProfile(saved);
    await refresh();
  }

  async function logout() {
    localStorage.removeItem('gv-scan-target');
    await fetch('/api/auth/logout', { method: 'POST' });
    location.reload();
  }

  return <Context.Provider value={{
    spaces, stats, profile, username: profile.display_name || profile.username, loading,
    activeTheme: getTheme(profile.theme), refresh, createSpace, deleteSpace, saveProfile, logout,
  }}>{children}</Context.Provider>;
}

export function useVault() {
  const vault = useContext(Context);
  if (!vault) throw Error('VaultDataProvider manquant');
  return vault;
}



