import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Calendar as CalendarIcon,
  Briefcase,
  CheckSquare,
  Gavel,
  Cake,
  Cog,
  FileText,
  User,
  Plus,
  X,
  Check,
  HeartPulse,
  Palmtree,
  Pencil,
  Trash2,
  Save,
} from 'lucide-react';
import {
  getCalendarEvents,
  getCalendarEventsMock,
  getCalendarBirthdays,
  createCalendarEvent,
  updateCalendarEvent,
  deleteCalendarEvent,
  type CalendarEvent,
  type CalendarEventType,
  type BirthdayEvent,
} from '@/features/calendar/api/calendar';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { useAuthStore } from '@/features/auth/store/authStore';
import { TENDER_VISIBLE_ROLES } from '@/shared/constants/tenderVisibility';

/* Кому видны тендерные события в календаре — единое правило видимости тендеров */
const TENDER_EVENTS_ROLES = TENDER_VISIBLE_ROLES;

type ViewMode = 'month' | 'week';

const EVENT_META: Record<
  CalendarEventType,
  {
    label: string;
    icon: React.ReactNode;
    color: string;
    bg: string;
    border: string;
  }
> = {
  project: {
    label: 'Проект',
    icon: <Briefcase size={14} />,
    color: '#1A5ACC',
    bg: 'rgba(26, 90, 204, 0.10)',
    border: 'rgba(26, 90, 204, 0.35)',
  },
  task: {
    label: 'Задача',
    icon: <CheckSquare size={14} />,
    color: '#059669',
    bg: 'rgba(5, 150, 105, 0.10)',
    border: 'rgba(5, 150, 105, 0.35)',
  },
  tender: {
    label: 'Тендер',
    icon: <Gavel size={14} />,
    color: '#B86E00',
    bg: 'rgba(184, 110, 0, 0.10)',
    border: 'rgba(184, 110, 0, 0.35)',
  },
  operation: {
    label: 'Операция',
    icon: <Cog size={14} />,
    color: '#8B5CF6',
    bg: 'rgba(139, 92, 246, 0.10)',
    border: 'rgba(139, 92, 246, 0.35)',
  },
  document: {
    label: 'Документ',
    icon: <FileText size={14} />,
    color: '#06B6D4',
    bg: 'rgba(6, 182, 212, 0.10)',
    border: 'rgba(6, 182, 212, 0.35)',
  },
  birthday: {
    label: 'День рождения',
    icon: <Cake size={14} />,
    color: '#EC4899',
    bg: 'rgba(236, 72, 153, 0.10)',
    border: 'rgba(236, 72, 153, 0.35)',
  },
  personal: {
    label: 'Личное',
    icon: <User size={14} />,
    color: '#6366F1',
    bg: 'rgba(99, 102, 241, 0.10)',
    border: 'rgba(99, 102, 241, 0.35)',
  },
  sick: {
    label: 'Больничный',
    icon: <HeartPulse size={14} />,
    color: '#E11D48',
    bg: 'rgba(225, 29, 72, 0.10)',
    border: 'rgba(225, 29, 72, 0.35)',
  },
  vacation: {
    label: 'Отпуск',
    icon: <Palmtree size={14} />,
    color: '#0EA5E9',
    bg: 'rgba(14, 165, 233, 0.10)',
    border: 'rgba(14, 165, 233, 0.35)',
  },
};

const WEEK_DAYS = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

/* Типы событий, которые пользователь может создать вручную (дни рождения — системные) */
const CREATABLE_EVENT_TYPES: CalendarEventType[] = [
  'task', 'project', 'tender', 'operation', 'document', 'personal', 'sick', 'vacation',
];
const MONTH_NAMES = [
  'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
  'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
];

function startOfMonth(date: Date) {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function endOfMonth(date: Date) {
  return new Date(date.getFullYear(), date.getMonth() + 1, 0);
}

function addMonths(date: Date, months: number) {
  const d = new Date(date);
  d.setMonth(d.getMonth() + months);
  return d;
}

function getMonthGrid(date: Date): Date[] {
  const start = startOfMonth(date);
  const end = endOfMonth(date);
  const startDay = start.getDay() || 7;
  const totalDays = end.getDate();
  const days: Date[] = [];
  const prevMonthEnd = new Date(start.getFullYear(), start.getMonth(), 0);
  for (let i = startDay - 1; i > 0; i--) {
    days.push(new Date(prevMonthEnd.getFullYear(), prevMonthEnd.getMonth(), prevMonthEnd.getDate() - i + 1));
  }
  for (let i = 1; i <= totalDays; i++) {
    days.push(new Date(start.getFullYear(), start.getMonth(), i));
  }
  const remaining = 42 - days.length;
  for (let i = 1; i <= remaining; i++) {
    days.push(new Date(end.getFullYear(), end.getMonth() + 1, i));
  }
  return days;
}

function getWeekGrid(date: Date): Date[] {
  const d = new Date(date);
  const day = d.getDay() || 7;
  const monday = new Date(d);
  monday.setDate(d.getDate() - day + 1);
  const days: Date[] = [];
  for (let i = 0; i < 7; i++) {
    const curr = new Date(monday);
    curr.setDate(monday.getDate() + i);
    days.push(curr);
  }
  return days;
}

function sameDate(a: Date, b: Date) {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function toISODate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function birthdaysToEvents(birthdays: BirthdayEvent[], year: number): CalendarEvent[] {
  return birthdays.map((b) => {
    const [month, day] = b.date.split('-');
    return {
      id: `birthday-${b.id}`,
      type: 'birthday' as CalendarEventType,
      title: `🎂 ${b.name}`,
      date: `${year}-${month}-${day}`,
      is_global: true,
      is_editable: false,
      source: 'system',
      details: {
        status: b.role,
        description: 'День рождения сотрудника',
      },
    };
  });
}

interface CalendarWidgetProps {
  isDark?: boolean;
}

export function CalendarWidget({ isDark = false }: CalendarWidgetProps) {
  const navigate = useNavigate();
  const userRole = useAuthStore((state) => state.user?.role);
  const canSeeTenders = TENDER_EVENTS_ROLES.includes(userRole ?? '');
  const [currentDate, setCurrentDate] = useState(new Date());
  const [view, setView] = useState<ViewMode>('month');
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedDate, setSelectedDate] = useState<Date | null>(null);
  // Форма добавления задачи/события прямо из виджета
  const [showForm, setShowForm] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newDescription, setNewDescription] = useState('');
  const [newDateISO, setNewDateISO] = useState('');
  const [newEndDateISO, setNewEndDateISO] = useState(''); // второй период: «действует по»
  const [newType, setNewType] = useState<CalendarEventType>('task');
  const [saving, setSaving] = useState(false);
  // Редактирование существующего события (карандаш в панели дня)
  const [editingEvent, setEditingEvent] = useState<CalendarEvent | null>(null);
  // Подтверждение удаления: id события, для которого показан запрос
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  /* Адаптив по ширине контейнера (а не окна): на дашборде виджет живёт в колонке,
     поэтому двухколоночный вид включаем, только когда реально хватает места. */
  const layoutRef = useRef<HTMLDivElement>(null);
  const [wideLayout, setWideLayout] = useState(false);
  useEffect(() => {
    const el = layoutRef.current;
    if (!el) return undefined;
    const apply = (w: number) => setWideLayout(w >= 1040);
    apply(el.getBoundingClientRect().width);
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) apply(entry.contentRect.width);
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth() + 1;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    Promise.all([
      getCalendarEvents(year, month).catch(() => getCalendarEventsMock()),
      getCalendarBirthdays().catch(() => [] as BirthdayEvent[]),
    ])
      .then(([calendarEvents, birthdays]) => {
        if (cancelled) return;
        const birthdayEvents = birthdaysToEvents(birthdays, year);
        // Тендерные события видны только тендерному отделу и руководству
        const visible = canSeeTenders
          ? calendarEvents
          : calendarEvents.filter((ev) => ev.type !== 'tender');
        setEvents([...visible, ...birthdayEvents]);
      })
      .catch(() => {
        if (!cancelled) {
          getCalendarEventsMock().then((data) => setEvents(data));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [year, month, canSeeTenders]);

  const eventsByDate = useMemo(() => {
    const map: Record<string, CalendarEvent[]> = {};
    const monthStart = toISODate(new Date(year, month - 1, 1));
    const monthEnd = toISODate(new Date(year, month, 0));
    const push = (iso: string, ev: CalendarEvent) => {
      if (!map[iso]) map[iso] = [];
      map[iso].push(ev);
    };
    for (const ev of events) {
      // Событие с периодом показывается на каждый день диапазона
      // (в пределах отображаемого месяца)
      const end = ev.end_date && ev.end_date > ev.date ? ev.end_date : null;
      if (!end) {
        push(ev.date, ev);
        continue;
      }
      const startISO = ev.date < monthStart ? monthStart : ev.date;
      const endISO = end > monthEnd ? monthEnd : end;
      const d = new Date(`${startISO}T00:00:00`);
      const last = new Date(`${endISO}T00:00:00`);
      while (d <= last) {
        push(toISODate(d), ev);
        d.setDate(d.getDate() + 1);
      }
    }
    return map;
  }, [events, year, month]);

  const gridDays = useMemo(() => {
    return view === 'month' ? getMonthGrid(currentDate) : getWeekGrid(currentDate);
  }, [currentDate, view]);

  const today = new Date();

  const headerTitle =
    view === 'month'
      ? `${MONTH_NAMES[currentDate.getMonth()]} ${currentDate.getFullYear()}`
      : (() => {
          const days = getWeekGrid(currentDate);
          const start = days[0];
          const end = days[6];
          const sameMonth = start.getMonth() === end.getMonth();
          if (sameMonth) {
            return `${start.getDate()}–${end.getDate()} ${MONTH_NAMES[start.getMonth()]} ${start.getFullYear()}`;
          }
          return `${start.getDate()} ${MONTH_NAMES[start.getMonth()]} – ${end.getDate()} ${MONTH_NAMES[end.getMonth()]} ${end.getFullYear()}`;
        })();

  const selectedDateEvents = useMemo(() => {
    if (!selectedDate) return [];
    return eventsByDate[toISODate(selectedDate)] || [];
  }, [selectedDate, eventsByDate]);

  // Upcoming deadlines (horizon: 5 days). Для периодических задач
  // дедлайн — дата окончания периода. Строго только дедлайны:
  // отпуск, больничный и дни рождения сюда не попадают.
  const upcomingEvents = useMemo(() => {
    const todayISO = toISODate(today);
    const horizonISO = toISODate(new Date(today.getTime() + 5 * 86400000));
    const deadline = (e: CalendarEvent) =>
      e.end_date && e.end_date > e.date ? e.end_date : e.date;
    const future = events
      .filter(
        (e) =>
          deadline(e) >= todayISO &&
          deadline(e) <= horizonISO &&
          e.type !== 'birthday' &&
          e.type !== 'vacation' &&
          e.type !== 'sick',
      )
      .sort((a, b) => deadline(a).localeCompare(deadline(b)))
      .slice(0, 5);
    return future;
  }, [events]);

  // Upcoming birthdays (next 3)
  const upcomingBirthdays = useMemo(() => {
    const todayISO = toISODate(today);
    const bdays = events
      .filter((e) => e.type === 'birthday' && e.date >= todayISO)
      .sort((a, b) => a.date.localeCompare(b.date))
      .slice(0, 3);
    return bdays;
  }, [events]);

  const handleDateClick = (day: Date) => {
    if (selectedDate && sameDate(selectedDate, day)) {
      setSelectedDate(null);
    } else {
      setSelectedDate(day);
    }
  };

  const openForm = () => {
    setEditingEvent(null);
    setNewTitle('');
    setNewDescription('');
    const iso = toISODate(selectedDate ?? new Date());
    setNewDateISO(iso);
    setNewEndDateISO(iso);
    setNewType('task');
    setShowForm(true);
  };

  const startEdit = (ev: CalendarEvent) => {
    setEditingEvent(ev);
    setNewTitle(ev.title);
    setNewDescription(ev.details?.description ?? '');
    setNewDateISO(ev.date);
    // Период предзаполняем: пустой end_date = однодневное событие
    setNewEndDateISO(ev.end_date && ev.end_date > ev.date ? ev.end_date : ev.date);
    setNewType(ev.type);
    setShowForm(true);
  };

  const cancelEdit = () => {
    setEditingEvent(null);
    setShowForm(false);
  };

  const handleDeleteEvent = async (ev: CalendarEvent) => {
    if (!ev.is_editable) return;
    try {
      await deleteCalendarEvent(ev.id);
      setEvents((prev) => prev.filter((e) => e.id !== ev.id));
      // Если удаляли событие, которое сейчас редактировалось — закрываем форму
      if (editingEvent?.id === ev.id) {
        setEditingEvent(null);
        setShowForm(false);
      }
      toast.success('Событие удалено');
    } catch {
      toast.error('Не удалось удалить событие');
    } finally {
      setConfirmDeleteId(null);
    }
  };

  const handleUpdateEvent = async () => {
    if (!editingEvent) return;
    if (!newTitle.trim() || !newDateISO) {
      toast.error('Укажите название и дату задачи');
      return;
    }
    if (newEndDateISO && newEndDateISO < newDateISO) {
      toast.error('Дата окончания не может быть раньше даты начала');
      return;
    }
    setSaving(true);
    try {
      const updated = await updateCalendarEvent(editingEvent.id, {
        title: newTitle.trim(),
        date: newDateISO,
        // Второй период: end_date равен date — считаем событие однодневным
        // и явно сбрасываем период через null
        end_date:
          newEndDateISO && newEndDateISO > newDateISO ? newEndDateISO : null,
        type: newType,
        description: newDescription.trim() || undefined,
      });
      setEvents((prev) =>
        prev.map((e) => (e.id === editingEvent.id ? { ...e, ...updated } : e)),
      );
      const [y, m, d] = newDateISO.split('-').map(Number);
      setCurrentDate(new Date(y, m - 1, 1));
      setSelectedDate(new Date(y, m - 1, d));
      setShowForm(false);
      setEditingEvent(null);
      toast.success('Событие обновлено');
    } catch {
      toast.error('Не удалось обновить событие');
    } finally {
      setSaving(false);
    }
  };

  const handleAddEvent = async () => {
    if (editingEvent) {
      await handleUpdateEvent();
      return;
    }
    if (!newTitle.trim() || !newDateISO) {
      toast.error('Укажите название и дату задачи');
      return;
    }
    if (newEndDateISO && newEndDateISO < newDateISO) {
      toast.error('Дата окончания не может быть раньше даты начала');
      return;
    }
    setSaving(true);
    try {
      const created = await createCalendarEvent({
        title: newTitle.trim(),
        date: newDateISO,
        // Второй период: задача действует с date по end_date включительно
        ...(newEndDateISO && newEndDateISO > newDateISO
          ? { end_date: newEndDateISO }
          : {}),
        type: newType,
        description: newDescription.trim() || undefined,
      });
      setEvents((prev) => [...prev, created]);
      // Показываем месяц с новой задачей и выделяем день
      const [y, m, d] = newDateISO.split('-').map(Number);
      setCurrentDate(new Date(y, m - 1, 1));
      setSelectedDate(new Date(y, m - 1, d));
      setShowForm(false);
      toast.success('Задача добавлена в календарь');
    } catch {
      toast.error('Не удалось добавить задачу');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div ref={layoutRef} className="rounded-xl p-3 md:p-4" style={{ background: 'var(--card-bg)', border: '1px solid var(--border-color)' }}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2.5">
          <CalendarIcon size={20} style={{ color: '#3B82F6' }} />
          <h3 className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>
            Календарь
          </h3>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setView('month')}
            className="px-3 py-1.5 rounded-md text-xs font-medium transition-colors"
            style={{
              background: view === 'month' ? '#3B82F6' : 'transparent',
              color: view === 'month' ? '#fff' : 'var(--text-secondary)',
            }}
          >
            Месяц
          </button>
          <button
            onClick={() => setView('week')}
            className="px-3 py-1.5 rounded-md text-xs font-medium transition-colors"
            style={{
              background: view === 'week' ? '#3B82F6' : 'transparent',
              color: view === 'week' ? '#fff' : 'var(--text-secondary)',
            }}
          >
            Неделя
          </button>
          <button
            onClick={openForm}
            title="Добавить задачу в календарь"
            className="ml-1 flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium transition-colors"
            style={{ background: '#059669', color: '#fff' }}
          >
            <Plus size={14} /> Добавить
          </button>
        </div>
      </div>

      {/* Модальное окно создания/редактирования события */}
      {showForm && (
        <div
          className="fixed inset-0 z-[95] flex items-center justify-center p-4"
          style={{ background: 'rgba(0, 0, 0, 0.55)' }}
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !saving) cancelEdit();
          }}
        >
          <div
            className="w-full max-w-lg rounded-2xl border overflow-hidden max-h-[90vh] overflow-y-auto"
            style={{
              background: 'var(--iris-bg-surface)',
              borderColor: 'var(--iris-border-subtle)',
              boxShadow: 'var(--iris-shadow-xl)',
            }}
            role="dialog"
            aria-modal="true"
            aria-labelledby="calendar-event-modal-title"
          >
            <div className="flex items-center justify-between gap-3 px-5 py-4 border-b" style={{ borderColor: 'var(--iris-border-subtle)' }}>
              <div className="min-w-0">
                <h3 id="calendar-event-modal-title" className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
                  {editingEvent ? 'Редактировать событие' : 'Новая задача в календаре'}
                </h3>
                <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  {editingEvent
                    ? 'Измените параметры события и сохраните'
                    : 'Укажите название, период и тип события'}
                </p>
              </div>
              <button
                type="button"
                onClick={cancelEdit}
                className="p-1 rounded-lg transition-colors cursor-pointer shrink-0"
                style={{ color: 'var(--text-secondary)' }}
                title="Закрыть"
              >
                <X size={18} />
              </button>
            </div>

            <div className="p-5 space-y-4">
              <div>
                <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                  Название <span style={{ color: '#DC2626' }}>*</span>
                </label>
                <input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Название задачи (например: Инвентаризация склада)"
                  autoFocus
                  className="w-full text-sm px-3 py-2 rounded-lg border outline-none"
                  style={{
                    background: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                    Действует с
                  </label>
                  <input
                    type="date"
                    value={newDateISO}
                    onChange={(e) => {
                      setNewDateISO(e.target.value);
                      // Не даём концу периода оказаться раньше начала
                      if (newEndDateISO && newEndDateISO < e.target.value) {
                        setNewEndDateISO(e.target.value);
                      }
                    }}
                    className="w-full text-sm px-3 py-2 rounded-lg border outline-none"
                    style={{
                      background: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                    }}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                    Действует по (включительно)
                  </label>
                  <input
                    type="date"
                    value={newEndDateISO}
                    min={newDateISO}
                    onChange={(e) => setNewEndDateISO(e.target.value)}
                    className="w-full text-sm px-3 py-2 rounded-lg border outline-none"
                    style={{
                      background: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                    }}
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                  Тип события
                </label>
                <select
                  value={newType}
                  onChange={(e) => setNewType(e.target.value as CalendarEventType)}
                  className="w-full text-sm px-3 py-2 rounded-lg border outline-none cursor-pointer"
                  style={{
                    background: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                >
                  {CREATABLE_EVENT_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {EVENT_META[type].label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                  Комментарий (необязательно)
                </label>
                <input
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  placeholder="Комментарий (необязательно)"
                  className="w-full text-sm px-3 py-2 rounded-lg border outline-none"
                  style={{
                    background: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 px-5 py-3.5 border-t" style={{ borderColor: 'var(--iris-border-subtle)' }}>
              <button
                type="button"
                onClick={cancelEdit}
                disabled={saving}
                className="px-4 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                style={{ color: 'var(--text-secondary)', border: '1px solid var(--iris-border-subtle)' }}
              >
                Отмена
              </button>
              <button
                type="button"
                onClick={handleAddEvent}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                style={{ background: '#059669', color: '#fff', opacity: saving ? 0.6 : 1 }}
              >
                {saving ? 'Сохранение…' : (
                  <>
                    <Save size={14} />
                    Сохранить
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Основная область: календарь (слева) + повестка дня и списки (справа) */}
      <div className={wideLayout
        ? 'grid grid-cols-2 gap-5 xl:gap-6 items-start'
        : 'flex flex-col gap-4'}>
        {/* ═══ ЛЕВАЯ КОЛОНКА: календарная сетка ═══ */}
        <div className={wideLayout ? 'min-w-0 w-full' : 'min-w-0 w-full max-w-[760px] mx-auto'}>
          {/* Navigation */}
          <div className="flex items-center justify-between mb-3">
            <button
              onClick={() =>
                setCurrentDate((d) => (view === 'month' ? addMonths(d, -1) : new Date(d.getTime() - 7 * 86400000)))
              }
              className="flex h-8 w-8 items-center justify-center rounded-lg transition-colors cursor-pointer"
              style={{ color: 'var(--text-secondary)', background: 'var(--bg-surface)' }}
              title="Назад"
            >
              <ChevronLeft size={18} />
            </button>
            <span className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>
              {headerTitle}
            </span>
            <button
              onClick={() =>
                setCurrentDate((d) => (view === 'month' ? addMonths(d, 1) : new Date(d.getTime() + 7 * 86400000)))
              }
              className="flex h-8 w-8 items-center justify-center rounded-lg transition-colors cursor-pointer"
              style={{ color: 'var(--text-secondary)', background: 'var(--bg-surface)' }}
              title="Вперёд"
            >
              <ChevronRight size={18} />
            </button>
          </div>

          {/* Weekday headers */}
          <div className="grid grid-cols-7 mb-1.5">
            {WEEK_DAYS.map((wd) => (
              <div
                key={wd}
                className="text-center text-[13px] font-semibold py-1.5"
                style={{ color: 'var(--text-muted)' }}
              >
                {wd}
              </div>
            ))}
          </div>

          {/* Calendar grid */}
          <div className="grid grid-cols-7 gap-1">
            {gridDays.map((day, idx) => {
              const iso = toISODate(day);
              const dayEvents = eventsByDate[iso] || [];
              const isCurrentMonth = view === 'week' || day.getMonth() === currentDate.getMonth();
              const isToday = sameDate(day, today);
              const isSelected = selectedDate && sameDate(selectedDate, day);
              // Отпуск: тонкая линия под числом — без заливки ячейки и без точки,
              // чтобы не перетягивать внимание и не сливаться с событиями.
              const vacCover = events.find(
                (e) =>
                  e.type === 'vacation' &&
                  e.end_date != null &&
                  e.end_date > e.date &&
                  iso >= e.date &&
                  iso <= e.end_date,
              );
              const visibleEvents = dayEvents.filter((ev) => ev.type !== 'vacation');
              const MAX_IN_CELL = 2;

              return (
                <button
                  key={idx}
                  onClick={() => handleDateClick(day)}
                  className="flex flex-col items-stretch rounded-lg p-1.5 text-left transition-all min-h-[78px] cursor-pointer"
                  style={{
                    background: isSelected
                      ? 'rgba(59, 130, 246, 0.16)'
                      : isToday
                      ? 'rgba(59, 130, 246, 0.08)'
                      : 'var(--bg-surface)',
                    border: isSelected
                      ? '1px solid #3B82F6'
                      : isToday
                      ? '1px solid rgba(59, 130, 246, 0.4)'
                      : '1px solid var(--border-color)',
                    opacity: isCurrentMonth ? 1 : 0.45,
                  }}
                  title={`${day.getDate()} ${MONTH_NAMES[day.getMonth()]} ${day.getFullYear()}`}
                >
                  <div className="flex items-center justify-between gap-1 mb-1">
                    <span
                      className="text-sm font-semibold leading-none"
                      style={{ color: isToday ? '#3B82F6' : 'var(--text-primary)' }}
                    >
                      {day.getDate()}
                    </span>
                    {isToday && (
                      <span className="text-[10px] font-medium leading-none" style={{ color: '#3B82F6' }}>
                        сегодня
                      </span>
                    )}
                  </div>
                  {vacCover && (
                    <div
                      className="h-0.5 w-full rounded-full mb-1"
                      style={{ background: 'rgba(14, 165, 233, 0.55)' }}
                      aria-label="Отпуск"
                    />
                  )}
                  {visibleEvents.length > 0 && (
                    <div className="flex flex-col gap-0.5 overflow-hidden">
                      {visibleEvents.slice(0, MAX_IN_CELL).map((ev, i) => {
                        if (ev.type === 'birthday') {
                          return (
                            <span
                              key={i}
                              title={ev.title}
                              className="flex items-center gap-1 text-[11px] leading-tight truncate"
                              style={{ color: EVENT_META.birthday.color }}
                            >
                              <Cake size={11} className="shrink-0" />
                              <span className="truncate">{ev.title.replace('🎂 ', '')}</span>
                            </span>
                          );
                        }
                        const meta = EVENT_META[ev.type];
                        return (
                          <span
                            key={i}
                            title={ev.title}
                            className="text-[11px] leading-tight truncate rounded px-1 py-0.5 font-medium"
                            style={{
                              background: meta.bg,
                              color: meta.color,
                              borderLeft: `2px solid ${meta.border}`,
                            }}
                          >
                            {ev.title}
                          </span>
                        );
                      })}
                      {visibleEvents.length > MAX_IN_CELL && (
                        <span className="text-[10px] leading-none pl-0.5" style={{ color: 'var(--text-muted)' }}>
                          +{visibleEvents.length - MAX_IN_CELL} ещё
                        </span>
                      )}
                    </div>
                  )}
                </button>
              );
            })}
          </div>

          {/* Легенда типов событий — всегда одной строкой на всю ширину календаря */}
          <div className="flex flex-nowrap items-center justify-between gap-x-1.5 mt-3 w-full overflow-hidden">
            {(Object.keys(EVENT_META) as CalendarEventType[]).map((type) => (
              <span
                key={type}
                className="flex items-center gap-1 text-[10px] whitespace-nowrap min-w-0"
                style={{ color: 'var(--text-muted)' }}
                title={EVENT_META[type].label}
              >
                <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: EVENT_META[type].color }} />
                <span className="truncate">{EVENT_META[type].label}</span>
              </span>
            ))}
          </div>
        </div>

        {/* ═══ ПРАВАЯ КОЛОНКА: повестка дня, дедлайны, дни рождения ═══ */}
        <div className={wideLayout ? 'w-full space-y-4' : 'w-full max-w-[760px] mx-auto space-y-4'}>
          {/* Повестка дня */}
          <div className="rounded-xl border p-3.5" style={{ background: 'var(--card-elevated)', borderColor: 'var(--border-color)' }}>
            <div className="flex items-center justify-between gap-2 mb-2.5">
              <p className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>Повестка дня</p>
              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                {(selectedDate ?? today).toLocaleDateString('ru-RU', { day: '2-digit', month: 'long', weekday: 'short' })}
              </span>
            </div>
            {(() => {
              const agendaEvents = selectedDate ? selectedDateEvents : (eventsByDate[toISODate(today)] || []);
              if (agendaEvents.length === 0) {
                return (
                  <p className="text-[13px] py-1" style={{ color: 'var(--text-muted)' }}>
                    {selectedDate ? 'На этот день событий нет' : 'На сегодня событий нет. Выберите дату в календаре.'}
                  </p>
                );
              }
              return (
                <div className="flex flex-col gap-1.5">
                  {agendaEvents.map((ev) => {
                    const meta = EVENT_META[ev.type];
                    return (
                      <div
                        key={ev.id}
                        className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[13px]"
                        style={{
                          background: meta.bg,
                          color: meta.color,
                          borderLeft: `3px solid ${meta.border}`,
                        }}
                      >
                        <span className="shrink-0">{meta.icon}</span>
                        <span className="truncate font-medium" title={ev.title}>{ev.title}</span>
                        {ev.end_date && ev.end_date > ev.date && (
                          <span className="text-[11px] opacity-80 whitespace-nowrap ml-auto">
                            {new Date(`${ev.date}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })}
                            {' – '}
                            {new Date(`${ev.end_date}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })}
                          </span>
                        )}
                        {ev.is_editable &&
                          (confirmDeleteId === ev.id ? (
                            <span
                              className="shrink-0 ml-auto flex items-center gap-1 rounded-md px-1.5 py-0.5"
                              style={{ background: 'rgba(225, 29, 72, 0.12)' }}
                            >
                              <span className="text-[11px] font-medium" style={{ color: '#E11D48' }}>
                                Удалить?
                              </span>
                              <button
                                type="button"
                                title="Подтвердить удаление"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleDeleteEvent(ev);
                                }}
                                className="rounded p-0.5 transition-colors hover:bg-black/10 dark:hover:bg-white/10"
                                style={{ color: '#E11D48' }}
                              >
                                <Check size={13} />
                              </button>
                              <button
                                type="button"
                                title="Отмена"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setConfirmDeleteId(null);
                                }}
                                className="rounded p-0.5 transition-colors hover:bg-black/10 dark:hover:bg-white/10"
                                style={{ color: 'var(--text-secondary)' }}
                              >
                                <X size={13} />
                              </button>
                            </span>
                          ) : (
                            <>
                              <button
                                type="button"
                                title="Редактировать событие"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  startEdit(ev);
                                }}
                                className="shrink-0 ml-auto rounded p-1 transition-colors hover:bg-black/10 dark:hover:bg-white/10 cursor-pointer"
                                style={{ color: 'var(--text-secondary)' }}
                              >
                                <Pencil size={13} />
                              </button>
                              <button
                                type="button"
                                title="Удалить событие"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setConfirmDeleteId(ev.id);
                                }}
                                className="shrink-0 rounded p-1 transition-colors hover:bg-black/10 dark:hover:bg-white/10 cursor-pointer"
                                style={{ color: 'var(--text-secondary)' }}
                                onMouseEnter={(e) => { e.currentTarget.style.color = '#E11D48'; }}
                                onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--text-secondary)'; }}
                              >
                                <Trash2 size={13} />
                              </button>
                            </>
                          ))}
                      </div>
                    );
                  })}
                </div>
              );
            })()}
          </div>

          {/* Ближайшие дедлайны */}
          {upcomingEvents.length > 0 && (
            <div className="rounded-xl border p-3.5" style={{ background: 'var(--card-elevated)', borderColor: 'var(--border-color)' }}>
              <p className="text-xs font-bold uppercase tracking-wider mb-2.5" style={{ color: 'var(--text-muted)' }}>
                Ближайшие дедлайны
              </p>
              <div className="flex flex-col gap-1">
                {upcomingEvents.map((ev) => {
                  const meta = EVENT_META[ev.type];
                  // Для задачи с периодом дедлайн — дата окончания периода
                  const deadlineISO = ev.end_date && ev.end_date > ev.date ? ev.end_date : ev.date;
                  const daysLeft = Math.ceil((new Date(`${deadlineISO}T00:00:00`).getTime() - new Date(`${toISODate(today)}T00:00:00`).getTime()) / (1000 * 60 * 60 * 24));
                  const isRange = Boolean(ev.end_date && ev.end_date > ev.date);
                  return (
                    <div
                      key={ev.id}
                      className="flex items-center gap-2.5 p-2 rounded-lg cursor-pointer transition-colors"
                      style={{ background: 'transparent' }}
                      onMouseEnter={(e) => { e.currentTarget.style.background = isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.03)'; }}
                      onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; }}
                      onClick={() => navigate('/calendar')}
                    >
                      <div className="flex items-center justify-center h-8 w-8 rounded-lg shrink-0" style={{ background: meta.bg, color: meta.color }}>
                        {meta.icon}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-semibold truncate" style={{ color: 'var(--text-primary)' }}>{ev.title}</div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                          {isRange
                            ? `с ${new Date(`${ev.date}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })} по ${new Date(`${deadlineISO}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })}`
                            : ev.details?.status || meta.label}
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="text-xs font-semibold" style={{ color: daysLeft <= 2 ? '#DC2626' : daysLeft <= 5 ? '#D4AF37' : 'var(--text-secondary)' }}>
                          {new Date(`${deadlineISO}T00:00:00`).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })}
                        </div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                          {daysLeft === 0 ? 'Сегодня' : daysLeft === 1 ? 'Завтра' : `через ${daysLeft} дн`}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Дни рождения */}
          {upcomingBirthdays.length > 0 && (
            <div className="rounded-xl border p-3.5" style={{ background: 'var(--card-elevated)', borderColor: 'var(--border-color)' }}>
              <p className="text-xs font-bold uppercase tracking-wider mb-2.5" style={{ color: 'var(--text-muted)' }}>
                Дни рождения
              </p>
              <div className="flex flex-col gap-1.5">
                {upcomingBirthdays.map((ev) => {
                  const meta = EVENT_META.birthday;
                  const daysLeft = Math.ceil((new Date(ev.date).getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
                  return (
                    <div
                      key={ev.id}
                      className="flex items-center gap-2.5 p-2 rounded-lg"
                      style={{ background: 'rgba(236, 72, 153, 0.05)' }}
                    >
                      <div className="flex items-center justify-center h-8 w-8 rounded-full shrink-0" style={{ background: meta.bg, color: meta.color }}>
                        <Cake size={14} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-semibold truncate" style={{ color: 'var(--text-primary)' }}>{ev.title.replace('🎂 ', '')}</div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{ev.details?.status}</div>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="text-xs font-semibold" style={{ color: '#EC4899' }}>
                          {new Date(ev.date).toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })}
                        </div>
                        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                          {daysLeft === 0 ? 'Сегодня!' : daysLeft === 1 ? 'Завтра' : `через ${daysLeft} дн`}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Link to full calendar — скрыто, вкладка календаря встроена в Dashboard
      <button
        onClick={() => navigate('/calendar')}
        className="mt-4 w-full flex items-center justify-center gap-1.5 py-2.5 rounded-xl text-xs font-semibold transition-colors"
        style={{ color: 'var(--text-secondary)', border: '1px solid var(--border-color)' }}
      >
        Открыть полный календарь <ChevronRightIcon size={12} />
      </button>
      */}

      {loading && (
        <div className="flex items-center justify-center gap-2 py-3">
          <span className="animate-spin h-4 w-4 border-2 border-current border-t-transparent rounded-full" style={{ color: 'var(--text-muted)' }} />
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Загрузка…</span>
        </div>
      )}
    </div>
  );
}
