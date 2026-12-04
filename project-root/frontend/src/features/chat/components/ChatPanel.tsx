import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { MessageSquare, Send, Search, Circle } from 'lucide-react';

import { useAuth } from '@/context/useAuth';
import {
  getChatContacts,
  getChatMessages,
  sendChatMessage,
} from '@/features/chat/api/chatApi';
import type { ChatContact, ChatMessage } from '@/features/chat/api/chatApi';

const ROLE_LABELS: Record<string, string> = {
  admin: 'Администратор',
  director: 'Директор',
  gip: 'ГИП',
  techdoc: 'Технический документооборот',
  engineer: 'Инженер',
  designer: 'Проектировщик',
  pto: 'ПТО',
  mto: 'МТО',
  logistics: 'Логистика',
  storekeeper: 'Кладовщик',
  installer: 'Монтажник',
};

function formatTime(iso: string): string {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  return d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
}

function formatDay(iso: string): string {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  return d.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

function initials(name: string): string {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase();
}

const AVATAR_COLORS = ['#3B82F6', '#059669', '#B86E00', '#8B5CF6', '#EC4899', '#06B6D4', '#6366F1', '#DC2626'];

function avatarColor(id: number): string {
  return AVATAR_COLORS[id % AVATAR_COLORS.length];
}

/**
 * Чат между сотрудниками компании: список контактов слева,
 * переписка справа. Обновление — поллинг (4 с активный диалог, 15 с контакты).
 */
export default function ChatPanel() {
  const { user } = useAuth();
  const [contacts, setContacts] = useState<ChatContact[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [search, setSearch] = useState('');
  const [loadingContacts, setLoadingContacts] = useState(true);
  const [sending, setSending] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  // Чтобы поллинг не пересоздавался на каждый ввод — храним активный id в ref
  const activeIdRef = useRef<number | null>(null);
  activeIdRef.current = activeId;

  const loadContacts = useCallback(async () => {
    try {
      const data = await getChatContacts();
      // Сначала контакты с непрочитанными, затем по последнему сообщению
      data.sort((a, b) => {
        if ((b.unread_count > 0) !== (a.unread_count > 0)) {
          return b.unread_count > 0 ? 1 : -1;
        }
        const ta = a.last_message_at ? new Date(a.last_message_at).getTime() : 0;
        const tb = b.last_message_at ? new Date(b.last_message_at).getTime() : 0;
        return tb - ta;
      });
      setContacts(data);
      return data;
    } catch {
      return [];
    }
  }, []);

  const loadThread = useCallback(async (withUserId: number) => {
    try {
      const data = await getChatMessages(withUserId);
      setMessages(data);
      // Прочитанные обновим и в списке контактов
      setContacts((prev) =>
        prev.map((c) => (c.id === withUserId ? { ...c, unread_count: 0 } : c)),
      );
    } catch {
      toast.error('Не удалось загрузить переписку');
    }
  }, []);

  useEffect(() => {
    loadContacts().then((data) => {
      setLoadingContacts(false);
      if (data.length > 0) {
        setActiveId(data[0].id);
      }
    });
    // Обновление непрочитанных и порядка контактов
    const contactsTimer = setInterval(() => {
      loadContacts().then((data) => {
        const cur = activeIdRef.current;
        if (cur !== null && !data.some((c) => c.id === cur)) {
          setActiveId(data.length > 0 ? data[0].id : null);
        }
      });
    }, 15000);
    return () => clearInterval(contactsTimer);
  }, [loadContacts]);

  useEffect(() => {
    if (activeId === null) return;
    loadThread(activeId);
    const timer = setInterval(() => {
      if (activeIdRef.current !== null) {
        loadThread(activeIdRef.current);
      }
    }, 4000);
    return () => clearInterval(timer);
  }, [activeId, loadThread]);

  // Автопрокрутка вниз при новых сообщениях
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const send = async () => {
    const text = draft.trim();
    if (!text || activeId === null || sending) return;
    setSending(true);
    try {
      const created = await sendChatMessage(activeId, text);
      setMessages((prev) => [...prev, created]);
      setDraft('');
      setContacts((prev) =>
        prev.map((c) =>
          c.id === activeId
            ? { ...c, last_message: text, last_message_at: created.created_at }
            : c,
        ),
      );
    } catch {
      toast.error('Не удалось отправить сообщение');
    } finally {
      setSending(false);
    }
  };

  const activeContact = useMemo(
    () => contacts.find((c) => c.id === activeId) ?? null,
    [contacts, activeId],
  );

  const filteredContacts = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return contacts;
    return contacts.filter((c) => c.full_name.toLowerCase().includes(q));
  }, [contacts, search]);

  const totalUnread = contacts.reduce((s, c) => s + c.unread_count, 0);

  return (
    <div
      className="rounded-xl overflow-hidden flex"
      style={{
        border: '1px solid var(--border-default)',
        background: 'var(--bg-surface)',
        height: '560px',
      }}
    >
      {/* Список контактов */}
      <div
        className="w-full sm:w-72 shrink-0 flex flex-col"
        style={{ borderRight: '1px solid var(--border-default)' }}
      >
        <div className="px-3 pt-3 pb-2">
          <div className="flex items-center gap-2 mb-2">
            <MessageSquare size={15} style={{ color: 'var(--brand-iris)' }} />
            <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              Сотрудники
            </span>
            {totalUnread > 0 && (
              <span
                className="text-[10px] px-1.5 py-0.5 rounded-full font-bold"
                style={{ background: '#DC2626', color: '#fff' }}
              >
                {totalUnread}
              </span>
            )}
          </div>
          <div
            className="flex items-center gap-2 px-2 py-1.5 rounded-md"
            style={{ background: 'var(--bg-surface-2)' }}
          >
            <Search size={13} style={{ color: 'var(--text-tertiary)' }} />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск сотрудника…"
              className="bg-transparent text-xs outline-none w-full"
              style={{ color: 'var(--text-primary)' }}
            />
          </div>
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-2 space-y-1">
          {loadingContacts ? (
            <p className="text-xs text-center py-6" style={{ color: 'var(--text-tertiary)' }}>
              Загрузка…
            </p>
          ) : filteredContacts.length === 0 ? (
            <p className="text-xs text-center py-6" style={{ color: 'var(--text-tertiary)' }}>
              Сотрудники не найдены
            </p>
          ) : (
            filteredContacts.map((c) => {
              const isActive = c.id === activeId;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setActiveId(c.id)}
                  className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left transition-colors"
                  style={{
                    background: isActive ? 'var(--bg-surface-2)' : 'transparent',
                    border: `1px solid ${isActive ? 'var(--border-default)' : 'transparent'}`,
                  }}
                >
                  <div
                    className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
                    style={{ background: avatarColor(c.id), color: '#fff' }}
                  >
                    {initials(c.full_name)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-1">
                      <span
                        className="text-xs font-semibold truncate"
                        style={{ color: 'var(--text-primary)' }}
                      >
                        {c.full_name}
                      </span>
                      {c.last_message_at && (
                        <span className="text-[10px] shrink-0" style={{ color: 'var(--text-tertiary)' }}>
                          {formatTime(c.last_message_at)}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[11px] truncate" style={{ color: 'var(--text-tertiary)' }}>
                        {c.last_message ?? (ROLE_LABELS[c.role] ?? c.role)}
                      </span>
                      {c.unread_count > 0 && (
                        <span
                          className="text-[10px] px-1.5 py-px rounded-full font-bold shrink-0"
                          style={{ background: '#DC2626', color: '#fff' }}
                        >
                          {c.unread_count}
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>

      {/* Переписка */}
      <div className="hidden sm:flex flex-1 flex-col min-w-0">
        {activeContact ? (
          <>
            <div
              className="flex items-center gap-2.5 px-4 py-3"
              style={{ borderBottom: '1px solid var(--border-default)' }}
            >
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0"
                style={{ background: avatarColor(activeContact.id), color: '#fff' }}
              >
                {initials(activeContact.full_name)}
              </div>
              <div>
                <div className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                  {activeContact.full_name}
                </div>
                <div className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                  {ROLE_LABELS[activeContact.role] ?? activeContact.role}
                </div>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-3 space-y-1">
              {messages.length === 0 ? (
                <p className="text-xs text-center py-8" style={{ color: 'var(--text-tertiary)' }}>
                  Переписка пуста — напишите первое сообщение
                </p>
              ) : (
                messages.map((m, idx) => {
                  const mine = m.sender_id === user?.id;
                  const prev = idx > 0 ? messages[idx - 1] : null;
                  const showDay =
                    !prev || formatDay(prev.created_at) !== formatDay(m.created_at);
                  return (
                    <div key={m.id}>
                      {showDay && (
                        <div className="flex items-center justify-center my-2">
                          <span
                            className="text-[10px] px-2 py-0.5 rounded-full"
                            style={{ background: 'var(--bg-surface-2)', color: 'var(--text-tertiary)' }}
                          >
                            {formatDay(m.created_at)}
                          </span>
                        </div>
                      )}
                      <div className={`flex ${mine ? 'justify-end' : 'justify-start'} mb-1`}>
                        <div
                          className="max-w-[70%] rounded-xl px-3 py-2"
                          style={{
                            background: mine ? 'var(--brand-iris)' : 'var(--bg-surface-2)',
                            color: mine ? '#fff' : 'var(--text-primary)',
                            borderBottomRightRadius: mine ? '4px' : undefined,
                            borderBottomLeftRadius: mine ? undefined : '4px',
                          }}
                        >
                          {!mine && (
                            <div className="text-[10px] font-semibold mb-0.5" style={{ color: 'var(--text-tertiary)' }}>
                              {m.sender_name}
                            </div>
                          )}
                          <div className="text-xs whitespace-pre-wrap break-words">{m.text}</div>
                          <div
                            className="text-[10px] mt-1 text-right"
                            style={{ color: mine ? 'rgba(255,255,255,0.75)' : 'var(--text-tertiary)' }}
                          >
                            {formatTime(m.created_at)}
                            {mine && (m.is_read ? ' · прочитано' : '')}
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
              <div ref={bottomRef} />
            </div>

            <div className="px-3 py-2.5" style={{ borderTop: '1px solid var(--border-default)' }}>
              <div className="flex items-end gap-2">
                <textarea
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      send();
                    }
                  }}
                  rows={1}
                  placeholder="Сообщение… (Enter — отправить)"
                  className="flex-1 text-xs px-3 py-2.5 rounded-lg border resize-none outline-none"
                  style={{
                    borderColor: 'var(--border-default)',
                    background: 'var(--bg-surface-2)',
                    color: 'var(--text-primary)',
                    maxHeight: '96px',
                  }}
                />
                <button
                  type="button"
                  onClick={send}
                  disabled={sending || !draft.trim()}
                  className="flex items-center justify-center h-9 w-9 rounded-lg transition-opacity shrink-0"
                  style={{
                    background: 'var(--brand-iris)',
                    color: '#fff',
                    opacity: sending || !draft.trim() ? 0.5 : 1,
                  }}
                  title="Отправить"
                >
                  <Send size={15} />
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center gap-2">
            <Circle size={28} style={{ color: 'var(--text-tertiary)' }} />
            <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
              Выберите сотрудника для переписки
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
