'use client';
import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
export function CommandPalette({ commands }: { commands: { id: string; label: string; group: string }[] }) {
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const router = useRouter();
  useEffect(() => {
    const open = () => {
      if (!dialog.current?.open) {
        dialog.current?.showModal();
        input.current?.focus();
      }
    };
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        open();
      }
    };
    window.addEventListener('keydown', key);
    window.addEventListener('seismoai:commands', open);
    return () => {
      window.removeEventListener('keydown', key);
      window.removeEventListener('seismoai:commands', open);
    };
  }, []);
  const matches = commands.filter((v) =>
    (v.group + ' ' + v.label).toLowerCase().includes(query.toLowerCase())
  );
  const go = (id: string) => {
    dialog.current?.close();
    setQuery('');
    router.push(id === 'overview' ? '/' : '/' + id);
  };
  return (
    <dialog className="command-palette" ref={dialog} aria-label="Workspace command palette">
      <header>
        <h2>Find a workspace</h2>
        <button aria-label="Close command palette" onClick={() => dialog.current?.close()}>
          ×
        </button>
      </header>
      <input
        ref={input}
        aria-label="Search workspaces"
        placeholder="Earthquakes, faults, experiments…"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && matches[0]) go(matches[0].id);
        }}
      />
      <div>
        {matches.map((v) => (
          <button key={v.id} onClick={() => go(v.id)}>
            <span>{v.label}</span>
            <small>{v.group}</small>
          </button>
        ))}
      </div>
      {!matches.length && <p>No implemented workspace matches this search.</p>}
      <p className="inspector-note">Ctrl/Cmd K · search. Tab · select. Enter · open. Escape · close.</p>
    </dialog>
  );
}
