'use client';

import type { ReactElement } from 'react';
import { ContextMenu, ContextMenuContent, ContextMenuItem, ContextMenuTrigger } from './ui/context-menu';

type Action = { label: string; run: () => void; disabled?: boolean; destructive?: boolean };

export function CardContextActions({ children, actions }: { children: ReactElement; actions: Action[] }) {
  return <ContextMenu>
    <ContextMenuTrigger render={children} />
    <ContextMenuContent>
      {actions.map(({ label, run, disabled, destructive }) => (
        <ContextMenuItem key={label} onClick={run} disabled={disabled} variant={destructive ? 'destructive' : 'default'}>
          {label}
        </ContextMenuItem>
      ))}
    </ContextMenuContent>
  </ContextMenu>;
}
