import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Archive, Building2, ChevronRight, FileSignature, FileText, FolderKanban, Gavel,
  ListChecks, Loader2, MessageSquareWarning, Package, Search, ShoppingCart, Users, X,
} from 'lucide-react';
import client from '@/shared/api/client';
import { useGlobalSearchStore } from '@/stores/globalSearchStore';

interface SearchItem {
  kind: string;
  id: string;
  title: string;
  subtitle?: string | null;
  url: string;
}

interface GroupMeta {
  label: string;
  icon: React.ReactNode;
  color: string;
  order: number;
}

const GROUPS: Record<string, GroupMeta> = {
  project: { label: 'Проекты', icon: <FolderKanban size={14} />, color: '#7C3AED', order: 1 },
  document: { label: 'Документы', icon: <FileText size={14} />, color: '#4F7A4C', order: 2 },
  remark: { label: 'Замечания', icon: <MessageSquareWarning size={14} />, color: '#FF6B6B', order: 3 },
  task: { label: 'Задачи', icon: <ListChecks size={14} />, color: '#0EA5E9', order: 4 },
  tender: { label: 'Тендеры', icon: <Gavel size={14} />, color: '#D4AF37', order: 5 },
  purchase_request: { label: 'Заявки на закупку', icon: <ShoppingCart size={14} />, color: '#B45309', order: 6 },
  contract: { label: 'Договоры', icon: <FileSignature size={14} />, color: '#B45309', order: 7 },
  order: { label: 'Заказы поставщикам', icon: <Package size={14} />, color: '#B45309', order: 8 },
  invoice: { label: 'Счета', icon: <FileText size={14} />, color: '#B45309', order: 9 },
  supplier: { label: 'Поставщики', icon: <Building2 size={14} />, color: '#B45309', order: 10 },
  archive: { label: 'Архив', icon: <Archive size={14} />, color: '#6B7280', order: 11 },
  user: { label: 'Пользователи', icon: <Users size={14} />, color: '#3B82F6', order: 12 },
};

const RECENT_KEY = 'iris_global_search_recent';

function loadRecent(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    const arr = raw ? JSON.parse(raw) : [];
    return Array.isArray(arr) ? arr.filter((x): x is string => typeof x === 'string').slice(0, 6) : [];
  } catch {
    return [];
  }
}

/**
 * Глобальный поиск по всей программе (единое поле в шапке).
 * По образцу больших PLM-систем (Windchill / Teamcenter / 3DEXPERIENCE):
 * поиск идёт по всем доступным разделам сразу, без выбора «области»;
 * результаты сгруппированы по типам объектов; есть недавние запросы
 * и навигация с клавиатуры (↑↓, Enter, Esc).
 */
export default function GlobalSearch() {
  const navigate = useNavigate();
  const query = useGlobalSearchStore((s) => s.query);
  const setQuery = useGlobalSearchStore((s) => s.setQuery);

  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<SearchItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recent, setRecent] = useState<string[]>(() => loadRecent());
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const openPalette = () => {
    setOpen(true);
    setQuery('');
    setItems([]);
    setError(null);
    setActiveIndex(0);
    setRecent(loadRecent());
  };

  const closePalette = () => {
    setOpen(false);
    setQuery('');
    setItems([]);
    setError(null);
  };

  /* Ctrl+K — открыть поиск, Esc — закрыть */
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (open) {
          inputRef.current?.focus();
        } else {
          openPalette();
        }
      }
      if (e.key === 'Escape' && open) {
        closePalette();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [open]);

  /* Фокус в поле при открытии */
  useEffect(() => {
    if (open) {
      const t = setTimeout(() => inputRef.current?.focus(), 0);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [open]);

  /* Поиск с задержкой (debounce) */
  useEffect(() => {
    if (!open) return undefined;
    const q = query.trim();
    if (q.length < 2) {
      setItems([]);
      setLoading(false);
      setError(null);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const { data } = await client.get('/search', { params: { q, limit: 5 } });
        if (!cancelled) {
          setItems(Array.isArray(data?.items) ? data.items : []);
          setError(null);
        }
      } catch {
        if (!cancelled) {
          setItems([]);
          setError('Не удалось выполнить поиск. Попробуйте ещё раз.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, open]);

  const grouped = useMemo(() => {
    const map = new Map<string, SearchItem[]>();
    items.forEach((it) => {
      const arr = map.get(it.kind) || [];
      arr.push(it);
      map.set(it.kind, arr);
    });
    return Array.from(map.entries()).sort(
      (a, b) => (GROUPS[a[0]]?.order ?? 99) - (GROUPS[b[0]]?.order ?? 99),
    );
  }, [items]);

  const flat = useMemo(() => grouped.flatMap(([, arr]) => arr), [grouped]);

  useEffect(() => {
    setActiveIndex((cur) => (cur >= flat.length ? 0 : cur));
  }, [flat.length]);

  const rememberQuery = (q: string) => {
    const value = q.trim();
    if (value.length < 2) return;
    const next = [value, ...loadRecent().filter((x) => x.toLowerCase() !== value.toLowerCase())].slice(0, 6);
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
    } catch {
      /* localStorage недоступен — не страшно */
    }
    setRecent(next);
  };

  const pick = (item: SearchItem) => {
    rememberQuery(query);
    closePalette();
    navigate(item.url);
  };

  const handleInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (flat.length > 0) setActiveIndex((i) => (i + 1) % flat.length);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (flat.length > 0) setActiveIndex((i) => (i - 1 + flat.length) % flat.length);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const item = flat[activeIndex];
      if (item) pick(item);
    }
  };

  const q = query.trim();

  return (
    <>
      {/* Поле-кнопка в шапке: открывает окно глобального поиска */}
      <button
        id="global-search"
        type="button"
        onClick={openPalette}
        className="w-full flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-[13px] transition-colors cursor-pointer"
        style={{
          background: 'var(--bg-surface)',
          borderColor: 'var(--border-default)',
          color: 'var(--text-muted)',
        }}
        title="Глобальный поиск по всей программе (Ctrl+K)"
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <Search size={14} className="shrink-0" />
        <span className="flex-1 text-left truncate">Поиск по всей программе</span>
        <kbd
          className="hidden sm:inline shrink-0 text-[10px] px-1.5 py-0.5 rounded border leading-none"
          style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)' }}
        >
          Ctrl K
        </kbd>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-[90] flex items-start justify-center px-4 pt-[9vh] pb-8"
          style={{ background: 'rgba(0, 0, 0, 0.55)' }}
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) closePalette();
          }}
        >
          <div
            className="w-full max-w-2xl rounded-2xl border overflow-hidden flex flex-col"
            style={{
              maxHeight: '80vh',
              background: 'var(--iris-bg-surface)',
              borderColor: 'var(--iris-border-subtle)',
              boxShadow: 'var(--iris-shadow-xl)',
            }}
            role="dialog"
            aria-modal="true"
            aria-label="Поиск по всей программе"
          >
            {/* Строка ввода */}
            <div className="flex items-center gap-2.5 px-4 py-3 border-b shrink-0" style={{ borderColor: 'var(--iris-border-subtle)' }}>
              <Search size={17} className="shrink-0" style={{ color: 'var(--accent-engineering)' }} />
              <input
                ref={inputRef}
                id="global-search-input"
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setActiveIndex(0);
                }}
                onKeyDown={handleInputKeyDown}
                placeholder="Поиск по всей программе: документы, проекты, замечания, задачи, заказы, сотрудники…"
                className="flex-1 min-w-0 bg-transparent outline-none text-base"
                style={{ color: 'var(--text-primary)' }}
                aria-label="Строка глобального поиска"
                autoComplete="off"
              />
              {loading && <Loader2 size={15} className="animate-spin shrink-0" style={{ color: 'var(--text-muted)' }} />}
              {query && !loading && (
                <button
                  type="button"
                  onClick={() => { setQuery(''); inputRef.current?.focus(); }}
                  className="shrink-0 rounded p-0.5 transition-colors cursor-pointer"
                  style={{ color: 'var(--text-muted)' }}
                  aria-label="Очистить поиск"
                >
                  <X size={14} />
                </button>
              )}
              <kbd
                className="hidden sm:inline shrink-0 text-[10px] px-1.5 py-0.5 rounded border leading-none"
                style={{ borderColor: 'var(--border-default)', color: 'var(--text-muted)' }}
              >
                Esc
              </kbd>
            </div>

            {/* Область результатов */}
            <div className="overflow-y-auto min-h-0">
              {q.length < 2 ? (
                <div className="p-4 space-y-4">
                  <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    Единый поиск по всем разделам, доступным вашей роли: проекты, документы, замечания,
                    задачи, тендеры, закупки и МТО, архив, сотрудники. Введите не менее 2 символов.
                  </p>
                  {recent.length > 0 && (
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--text-muted)' }}>
                        Недавние запросы
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {recent.map((r) => (
                          <button
                            key={r}
                            type="button"
                            onClick={() => { setQuery(r); setActiveIndex(0); inputRef.current?.focus(); }}
                            className="text-xs px-2.5 py-1 rounded-full border transition-colors cursor-pointer"
                            style={{ borderColor: 'var(--border-default)', color: 'var(--text-secondary)', background: 'var(--bg-surface)' }}
                          >
                            {r}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : error ? (
                <div className="p-6 text-center text-sm" style={{ color: 'var(--error)' }}>{error}</div>
              ) : !loading && flat.length === 0 ? (
                <div className="p-6 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
                  По запросу «{q}» ничего не найдено
                </div>
              ) : loading && flat.length === 0 ? (
                <div className="flex items-center justify-center gap-2 py-8 text-sm" style={{ color: 'var(--text-secondary)' }}>
                  <Loader2 size={16} className="animate-spin" />
                  Поиск по программе…
                </div>
              ) : (
                <div className="py-1">
                  {grouped.map(([kind, arr]) => {
                    const meta = GROUPS[kind] || { label: kind, icon: <Search size={14} />, color: 'var(--text-secondary)', order: 99 };
                    return (
                      <div key={kind}>
                        <div
                          className="flex items-center gap-2 px-4 pt-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider"
                          style={{ color: 'var(--text-muted)' }}
                        >
                          <span style={{ color: meta.color }}>{meta.icon}</span>
                          <span>{meta.label}</span>
                          <span className="font-normal">({arr.length})</span>
                        </div>
                        {arr.map((item) => {
                          const idx = flat.indexOf(item);
                          const selected = idx === activeIndex;
                          return (
                            <button
                              key={`${kind}-${item.id}`}
                              type="button"
                              onMouseEnter={() => setActiveIndex(idx)}
                              onClick={() => pick(item)}
                              className="w-full flex items-center gap-3 px-4 py-2 text-left transition-colors cursor-pointer"
                              style={{ background: selected ? 'var(--iris-bg-hover)' : 'transparent' }}
                            >
                              <div className="min-w-0 flex-1">
                                <div className="text-sm truncate" style={{ color: 'var(--text-primary)' }}>{item.title}</div>
                                {item.subtitle && (
                                  <div className="text-xs truncate mt-0.5" style={{ color: 'var(--text-muted)' }}>{item.subtitle}</div>
                                )}
                              </div>
                              <ChevronRight
                                size={15}
                                className="shrink-0"
                                style={{ color: selected ? 'var(--accent-engineering)' : 'var(--text-muted)' }}
                              />
                            </button>
                          );
                        })}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Подсказки клавиатуры */}
            <div
              className="flex items-center justify-between gap-2 px-4 py-2 border-t text-[11px] shrink-0"
              style={{ borderColor: 'var(--iris-border-subtle)', color: 'var(--text-muted)' }}
            >
              <span>↑↓ — выбор · Enter — открыть · Esc — закрыть</span>
              <span>По всем разделам</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
