import { useEffect, useMemo, useState } from 'react';
import {
  Briefcase, ChevronDown, ChevronRight, GraduationCap, IdCard, KeyRound, Loader2, Mail, Pencil,
  Phone, Save, Search, ShieldCheck, UserCheck, UserX, Users, X,
} from 'lucide-react';
import { toast } from 'sonner';
import { adminApi, type AdminUser, type EmployeeProfile, type UserUpdatePayload } from '@/features/auth/api/adminApi';
import { ROLE_ORDER, roleLabel, permLabel, splitList } from '@/shared/constants/userCard';

type StatKey = 'total' | 'active' | 'inactive' | 'full';

interface CardForm {
  full_name: string;
  username: string;
  email: string;
  role: string;
  is_active: boolean;
  is_superuser: boolean;
  birthdate: string;
  telegram_chat_id: string;
  position: string;
  department: string;
  phone: string;
  hire_date: string;
  skills: string;
  certifications: string;
  notes: string;
}

const EMPTY_CARD: CardForm = {
  full_name: '',
  username: '',
  email: '',
  role: 'engineer',
  is_active: true,
  is_superuser: false,
  birthdate: '',
  telegram_chat_id: '',
  position: '',
  department: '',
  phone: '',
  hire_date: '',
  skills: '',
  certifications: '',
  notes: '',
};

const fieldStyle = {
  backgroundColor: 'var(--iris-bg-app)',
  border: '1px solid var(--iris-border-subtle)',
  color: 'var(--text-primary)',
};

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString('ru-RU');
}

function formatDateTime(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function InfoField({ label, value, muted = false }: { label: string; value: string; muted?: boolean }) {
  return (
    <div className="min-w-0">
      <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>{label}</div>
      <div className="text-[15px] leading-snug break-words" style={{ color: muted ? 'var(--text-muted)' : 'var(--text-primary)' }} title={value}>
        {value}
      </div>
    </div>
  );
}

function SectionTitle({ icon, children }: { icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="text-xs font-semibold uppercase tracking-wider mb-2.5 flex items-center gap-1.5" style={{ color: 'var(--text-muted)' }}>
      {icon}
      {children}
    </div>
  );
}

function FormField({ label, children, className = '' }: { label: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={className}>
      <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>{label}</label>
      {children}
    </div>
  );
}

function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium"
      style={{
        backgroundColor: active ? 'rgba(12,114,5,0.12)' : 'rgba(220,38,38,0.12)',
        color: active ? '#0C7205' : '#DC2626',
      }}
    >
      {active ? <UserCheck size={11} /> : <UserX size={11} />}
      {active ? 'Активен' : 'Неактивен'}
    </span>
  );
}

function PermissionsBlock({ user }: { user: AdminUser }) {
  const fullAccess = user.is_superuser || user.role === 'admin' || (user.permissions || []).includes('*');
  const perms = user.permissions || [];
  return (
    <div>
      <SectionTitle icon={<KeyRound size={13} />}>
        Права доступа{fullAccess ? '' : ` (${perms.length})`}
      </SectionTitle>
      {fullAccess ? (
        <span className="inline-block text-[13px] px-2.5 py-1 rounded-full font-medium" style={{ backgroundColor: 'rgba(139,92,246,0.15)', color: '#8B5CF6' }}>
          Полный доступ ко всем разделам системы
        </span>
      ) : perms.length === 0 ? (
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>Права не назначены</span>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {perms.map((perm) => (
            <span
              key={perm}
              title={perm}
              className="text-[13px] px-2.5 py-1 rounded-md"
              style={{ backgroundColor: 'var(--iris-bg-app)', border: '1px solid var(--border-default)', color: 'var(--text-primary)' }}
            >
              {permLabel(perm)}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/* Полная карточка сотрудника (используется в боковой панели) */
function UserCardView({ user, profile }: { user: AdminUser; profile?: EmployeeProfile }) {
  const displayName = user.full_name || user.username || user.email;
  const fullAccess = user.is_superuser || user.role === 'admin' || (user.permissions || []).includes('*');
  return (
    <div className="space-y-5">
      {/* Учётная запись */}
      <div>
        <SectionTitle icon={<ShieldCheck size={13} />}>Учётная запись</SectionTitle>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-3">
          <InfoField label="ФИО" value={displayName} />
          <div className="min-w-0">
            <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>Роль</div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[15px]" style={{ color: 'var(--text-primary)' }}>{roleLabel(user.role)}</span>
              {fullAccess && (
                <span className="text-xs px-2 py-0.5 rounded-full font-medium" style={{ backgroundColor: 'rgba(139,92,246,0.15)', color: '#8B5CF6' }}>
                  Полный доступ
                </span>
              )}
            </div>
          </div>
          <div className="min-w-0">
            <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>Статус</div>
            <StatusBadge active={user.is_active} />
          </div>
          <div className="min-w-0">
            <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>Эл. почта</div>
            <a href={`mailto:${user.email}`} className="text-[15px] flex items-center gap-1.5 min-w-0" style={{ color: '#3B82F6' }}>
              <Mail size={13} className="flex-shrink-0" />
              <span className="truncate" title={user.email}>{user.email}</span>
            </a>
          </div>
          <InfoField label="Логин" value={user.username || '—'} muted={!user.username} />
          <InfoField label="Суперадминистратор" value={user.is_superuser ? 'Да' : 'Нет'} muted={!user.is_superuser} />
          <InfoField label="Дата рождения" value={formatDate(user.birthdate)} muted={!user.birthdate} />
          <InfoField label="Telegram" value={user.telegram_chat_id ? `Привязан (${user.telegram_chat_id})` : 'Не привязан'} muted={!user.telegram_chat_id} />
          <InfoField label="Двухфакторная аутентификация" value={user.totp_enabled ? 'Включена' : 'Выключена'} muted={!user.totp_enabled} />
          <InfoField label="Дата регистрации" value={formatDateTime(user.created_at)} />
          <InfoField label="ID" value={String(user.id)} />
        </div>
      </div>

      {/* Карточка сотрудника */}
      <div>
        <SectionTitle icon={<IdCard size={13} />}>Карточка сотрудника</SectionTitle>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-3">
          <InfoField label="Должность" value={profile?.position || '—'} muted={!profile?.position} />
          <InfoField label="Отдел / подразделение" value={profile?.department || '—'} muted={!profile?.department} />
          <div className="min-w-0">
            <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>Телефон</div>
            {profile?.phone ? (
              <a href={`tel:${profile.phone.replace(/[^+\d]/g, '')}`} className="text-[15px] flex items-center gap-1.5" style={{ color: '#3B82F6' }}>
                <Phone size={13} className="flex-shrink-0" />
                {profile.phone}
              </a>
            ) : (
              <div className="text-[15px]" style={{ color: 'var(--text-muted)' }}>—</div>
            )}
          </div>
          <InfoField label="Дата приёма" value={formatDate(profile?.hire_date)} muted={!profile?.hire_date} />
          <div className="min-w-0">
            <div className="text-xs mb-1 flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
              <Briefcase size={12} /> Навыки
            </div>
            {profile?.skills && profile.skills.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {profile.skills.map((s, i) => (
                  <span key={i} className="text-[13px] px-2.5 py-0.5 rounded-full" style={{ backgroundColor: 'var(--iris-bg-hover)', color: 'var(--text-secondary)' }}>{s}</span>
                ))}
              </div>
            ) : (
              <div className="text-[15px]" style={{ color: 'var(--text-muted)' }}>—</div>
            )}
          </div>
          <div className="min-w-0">
            <div className="text-xs mb-1 flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
              <GraduationCap size={12} /> Сертификаты
            </div>
            {profile?.certifications && profile.certifications.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {profile.certifications.map((c, i) => (
                  <span key={i} className="text-[13px] px-2.5 py-0.5 rounded-full" style={{ backgroundColor: 'var(--iris-bg-hover)', color: 'var(--text-secondary)' }}>{c}</span>
                ))}
              </div>
            ) : (
              <div className="text-[15px]" style={{ color: 'var(--text-muted)' }}>—</div>
            )}
          </div>
          <div className="min-w-0 sm:col-span-2">
            <div className="text-xs mb-0.5" style={{ color: 'var(--text-muted)' }}>Примечания</div>
            <p className="text-[15px] leading-relaxed whitespace-pre-wrap" style={{ color: profile?.notes ? 'var(--text-secondary)' : 'var(--text-muted)' }}>
              {profile?.notes || '—'}
            </p>
          </div>
        </div>
      </div>

      {/* Права доступа */}
      <div className="rounded-lg border p-3.5" style={{ backgroundColor: 'var(--bg-surface-2)', borderColor: 'var(--border-default)' }}>
        <PermissionsBlock user={user} />
      </div>
    </div>
  );
}

function SummaryTile({
  icon, label, value, color, active, onClick,
}: { icon: React.ReactNode; label: string; value: number | string; color: string; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-expanded={active}
      title={active ? 'Свернуть список' : 'Показать список'}
      className="w-full flex items-center gap-3 p-3 rounded-xl border text-left transition-all cursor-pointer hover:opacity-90"
      style={{
        background: 'var(--card-bg)',
        borderColor: active ? color : 'var(--border-color)',
        boxShadow: active ? `0 0 0 2px ${color}33` : 'none',
      }}
    >
      <div className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0" style={{ backgroundColor: `${color}18`, color }}>
        {icon}
      </div>
      <div className="min-w-0 flex-1">
        <div className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>{value}</div>
        <div className="text-xs truncate" style={{ color: 'var(--text-tertiary)' }}>{label}</div>
      </div>
      <ChevronDown
        size={14}
        className="flex-shrink-0"
        style={{ color: 'var(--text-muted)', transform: active ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s' }}
      />
    </button>
  );
}

/**
 * Вкладка «Пользователи» раздела «Администрирование».
 * Отображение: ограниченная по ширине страница, компактная таблица-реестр
 * и боковая панель с полной карточкой сотрудника (учётная запись,
 * карточка сотрудника, права доступа). Карточка и форма редактирования
 * используют один и тот же набор полей в одном порядке.
 */
export default function UsersRegistry() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [profiles, setProfiles] = useState<Map<number, EmployeeProfile>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all');

  /* Раскрывающийся список по клику на плитку статистики */
  const [openStat, setOpenStat] = useState<StatKey | null>(null);

  /* Выбранный сотрудник (боковая панель) */
  const [selectedId, setSelectedId] = useState<number | null>(null);

  /* Редактирование карточки сотрудника */
  const [editUser, setEditUser] = useState<AdminUser | null>(null);
  const [editForm, setEditForm] = useState<CardForm>(EMPTY_CARD);
  const [editLoading, setEditLoading] = useState(false);
  const [editSaving, setEditSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const [data, profileList] = await Promise.all([
          adminApi.getUsers(),
          adminApi.listEmployeeProfiles().catch(() => [] as EmployeeProfile[]),
        ]);
        if (cancelled) return;
        setUsers(data);
        setProfiles(new Map(profileList.map((p) => [p.user_id, p])));
      } catch (err: unknown) {
        if (cancelled) return;
        const e = err as { response?: { data?: { detail?: string } }; message?: string };
        setError(e.response?.data?.detail || e.message || 'Не удалось загрузить пользователей');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const isFullAccess = (u: AdminUser) =>
    u.is_superuser || u.role === 'admin' || (u.permissions || []).includes('*');

  const openEditCard = async (user: AdminUser) => {
    setEditUser(user);
    setEditForm(EMPTY_CARD);
    setEditLoading(true);
    try {
      const profile = (await adminApi.getEmployeeProfile(user.id)) || profiles.get(user.id) || null;
      setEditForm({
        full_name: user.full_name || '',
        username: user.username || '',
        email: user.email || '',
        role: user.role || 'engineer',
        is_active: user.is_active,
        is_superuser: Boolean(user.is_superuser),
        birthdate: user.birthdate ? String(user.birthdate).slice(0, 10) : '',
        telegram_chat_id: user.telegram_chat_id || '',
        position: profile?.position || '',
        department: profile?.department || '',
        phone: profile?.phone || '',
        hire_date: profile?.hire_date ? String(profile.hire_date).slice(0, 10) : '',
        skills: profile?.skills?.join(', ') || '',
        certifications: profile?.certifications?.join(', ') || '',
        notes: profile?.notes || '',
      });
    } finally {
      setEditLoading(false);
    }
  };

  const handleSaveCard = async () => {
    if (!editUser) return;
    const email = editForm.email.trim();
    if (!email || !email.includes('@')) {
      toast.error('Укажите корректную эл. почту');
      return;
    }
    setEditSaving(true);
    try {
      const userPayload: UserUpdatePayload = {
        full_name: editForm.full_name.trim() || null,
        username: editForm.username.trim() || null,
        email,
        role: editForm.role,
        is_active: editForm.is_active,
        is_superuser: editForm.is_superuser,
        birthdate: editForm.birthdate || null,
        telegram_chat_id: editForm.telegram_chat_id.trim() || null,
      };
      const updatedUser = await adminApi.updateUser(editUser.id, userPayload);
      setUsers((prev) => prev.map((u) => (u.id === updatedUser.id ? updatedUser : u)));

      const profilePayload: Partial<EmployeeProfile> = {
        position: editForm.position.trim(),
        department: editForm.department.trim(),
        phone: editForm.phone.trim(),
        hire_date: editForm.hire_date || null,
        skills: splitList(editForm.skills),
        certifications: splitList(editForm.certifications),
        notes: editForm.notes.trim(),
      };
      const savedProfile = await adminApi.updateEmployeeProfile(editUser.id, profilePayload);
      setProfiles((prev) => new Map(prev).set(editUser.id, savedProfile));

      toast.success('Карточка сотрудника сохранена');
      setEditUser(null);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      toast.error(e.response?.data?.detail || e.message || 'Ошибка сохранения карточки');
    } finally {
      setEditSaving(false);
    }
  };

  const roles = useMemo(
    () => Array.from(new Set(users.map((u) => u.role))).sort((a, b) => roleLabel(a).localeCompare(roleLabel(b), 'ru')),
    [users],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return users
      .filter((u) => {
        if (roleFilter !== 'all' && u.role !== roleFilter) return false;
        if (statusFilter === 'active' && !u.is_active) return false;
        if (statusFilter === 'inactive' && u.is_active) return false;
        if (!q) return true;
        const p = profiles.get(u.id);
        const haystack = [
          u.full_name, u.username, u.email, u.role, roleLabel(u.role),
          p?.position, p?.department, p?.phone,
          ...(u.permissions || []).map((perm) => `${perm} ${permLabel(perm)}`),
        ].filter(Boolean).join(' ').toLowerCase();
        return haystack.includes(q);
      })
      .sort((a, b) => (a.full_name || a.username || a.email || '').localeCompare(b.full_name || b.username || b.email || '', 'ru'));
  }, [users, profiles, search, roleFilter, statusFilter]);

  const stats = useMemo(() => ({
    total: users.length,
    active: users.filter((u) => u.is_active).length,
    inactive: users.filter((u) => !u.is_active).length,
    admins: users.filter((u) => isFullAccess(u)).length,
  }), [users]);

  const STAT_TITLES: Record<StatKey, string> = {
    total: 'Все зарегистрированные пользователи',
    active: 'Активные пользователи',
    inactive: 'Неактивные пользователи',
    full: 'Пользователи с полным доступом',
  };

  const statUsers = useMemo(() => {
    const byName = (a: AdminUser, b: AdminUser) =>
      (a.full_name || a.username || a.email || '').localeCompare(b.full_name || b.username || b.email || '', 'ru');
    const sorted = [...users].sort(byName);
    switch (openStat) {
      case 'active': return sorted.filter((u) => u.is_active);
      case 'inactive': return sorted.filter((u) => !u.is_active);
      case 'full': return sorted.filter((u) => isFullAccess(u));
      case 'total': return sorted;
      default: return [];
    }
  }, [users, openStat]);

  const selectedUser = selectedId !== null ? users.find((u) => u.id === selectedId) || null : null;

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-12" style={{ color: 'var(--text-secondary)' }}>
        <Loader2 size={18} className="animate-spin" />
        <span>Загрузка пользователей…</span>
      </div>
    );
  }

  return (
    <div className="w-full space-y-5">
      {/* Сводка */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <SummaryTile
          icon={<Users size={16} />} label="Всего зарегистрировано" value={stats.total} color="#3B82F6"
          active={openStat === 'total'}
          onClick={() => setOpenStat((cur) => (cur === 'total' ? null : 'total'))}
        />
        <SummaryTile
          icon={<UserCheck size={16} />} label="Активных" value={stats.active} color="#0C7205"
          active={openStat === 'active'}
          onClick={() => setOpenStat((cur) => (cur === 'active' ? null : 'active'))}
        />
        <SummaryTile
          icon={<UserX size={16} />} label="Неактивных" value={stats.inactive} color="#DC2626"
          active={openStat === 'inactive'}
          onClick={() => setOpenStat((cur) => (cur === 'inactive' ? null : 'inactive'))}
        />
        <SummaryTile
          icon={<ShieldCheck size={16} />} label="С полным доступом" value={stats.admins} color="#8B5CF6"
          active={openStat === 'full'}
          onClick={() => setOpenStat((cur) => (cur === 'full' ? null : 'full'))}
        />
      </div>

      {/* Раскрывающийся список по выбранной плитке */}
      {openStat && (
        <div className="rounded-xl border p-3" style={{ background: 'var(--card-bg)', borderColor: 'var(--border-color)' }}>
          <div className="flex items-center justify-between mb-2 px-1">
            <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
              {STAT_TITLES[openStat]}
              <span className="text-xs font-normal ml-1.5" style={{ color: 'var(--text-muted)' }}>({statUsers.length})</span>
            </div>
            <button
              type="button"
              onClick={() => setOpenStat(null)}
              className="p-1 rounded transition-colors cursor-pointer"
              style={{ color: 'var(--text-secondary)' }}
              title="Свернуть список"
            >
              <X size={14} />
            </button>
          </div>
          {statUsers.length === 0 ? (
            <p className="text-xs px-1 py-2" style={{ color: 'var(--text-muted)' }}>В этой категории пользователей нет</p>
          ) : (
            <div className="space-y-0.5 max-h-72 overflow-y-auto">
              {statUsers.map((u) => {
                const p = profiles.get(u.id);
                const displayName = u.full_name || u.username || u.email;
                const fullAccess = isFullAccess(u);
                return (
                  <button
                    key={u.id}
                    type="button"
                    onClick={() => setSelectedId(u.id)}
                    className="w-full flex items-center justify-between gap-3 px-2 py-1.5 rounded-lg text-left transition-colors cursor-pointer hover:opacity-90"
                    style={{ background: selectedId === u.id ? 'var(--iris-bg-hover)' : 'transparent' }}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = selectedId === u.id ? 'var(--iris-bg-hover)' : 'transparent'; }}
                    title="Открыть карточку сотрудника"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <div
                        className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
                        style={{ backgroundColor: fullAccess ? 'var(--iris-accent-purple)' : 'var(--iris-accent-cyan)', color: '#fff' }}
                      >
                        {displayName.charAt(0).toUpperCase()}
                      </div>
                      <div className="min-w-0">
                        <div className="text-sm truncate" style={{ color: 'var(--text-primary)' }}>
                          {displayName}
                          <span className="text-xs" style={{ color: 'var(--text-muted)' }}> · {roleLabel(u.role)}</span>
                        </div>
                        <div className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>
                          {u.email}
                          {p?.department ? ` · ${p.department}` : ''}
                          {p?.position ? ` · ${p.position}` : ''}
                        </div>
                      </div>
                    </div>
                    <span className="text-xs flex-shrink-0" style={{ color: 'var(--text-muted)' }}>Открыть →</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Поиск и фильтры */}
      <div className="flex flex-col md:flex-row md:items-center gap-2">
        <div className="relative flex-1 min-w-0 max-w-md">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск: ФИО, логин, эл. почта, должность, отдел, право…"
            className="w-full text-sm pl-8 pr-3 py-1.5 rounded-md border outline-none"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)', color: 'var(--text-primary)' }}
          />
        </div>
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="text-xs px-2 py-1.5 rounded-md border cursor-pointer"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
          title="Фильтр по роли"
        >
          <option value="all">Все роли</option>
          {roles.map((r) => (
            <option key={r} value={r}>{roleLabel(r)}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as 'all' | 'active' | 'inactive')}
          className="text-xs px-2 py-1.5 rounded-md border cursor-pointer"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
          title="Фильтр по статусу"
        >
          <option value="all">Все статусы</option>
          <option value="active">Активные</option>
          <option value="inactive">Неактивные</option>
        </select>
        <span className="text-xs md:ml-auto" style={{ color: 'var(--text-muted)' }}>
          Показано: {filtered.length} из {users.length}
        </span>
      </div>

      {error && (
        <div className="rounded-lg border p-4 text-sm" style={{ borderColor: 'var(--error)', backgroundColor: 'var(--error-bg, #fef2f2)', color: 'var(--error)' }}>
          {error}
        </div>
      )}

      {!error && users.length === 0 && (
        <div className="rounded-xl border p-8 text-center text-sm" style={{ borderColor: 'var(--border-color)', background: 'var(--card-bg)', color: 'var(--text-muted)' }}>
          Зарегистрированных пользователей пока нет
        </div>
      )}

      {!error && users.length > 0 && filtered.length === 0 && (
        <div className="rounded-xl border p-8 text-center text-sm" style={{ borderColor: 'var(--border-color)', background: 'var(--card-bg)', color: 'var(--text-muted)' }}>
          По заданным условиям пользователи не найдены
        </div>
      )}

      {/* Таблица-реестр */}
      {!error && filtered.length > 0 && (
        <div className="rounded-xl border overflow-hidden" style={{ borderColor: 'var(--border-color)', background: 'var(--card-bg)' }}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm min-w-[720px]">
              <thead>
                <tr style={{ background: 'var(--bg-surface-2)', borderBottom: '1px solid var(--border-color)' }}>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Сотрудник</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Роль</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Отдел / должность</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Статус</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Права</th>
                  <th className="px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider hidden lg:table-cell" style={{ color: 'var(--text-muted)' }}>2FA</th>
                  <th className="px-4 py-3 text-right text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }} />
                </tr>
              </thead>
              <tbody>
                {filtered.map((u) => {
                  const p = profiles.get(u.id);
                  const displayName = u.full_name || u.username || u.email;
                  const fullAccess = isFullAccess(u);
                  const permsCount = (u.permissions || []).length;
                  const isSelected = selectedId === u.id;
                  return (
                    <tr
                      key={u.id}
                      onClick={() => setSelectedId(u.id)}
                      className="cursor-pointer transition-colors"
                      style={{
                        borderBottom: '1px solid var(--border-color)',
                        backgroundColor: isSelected ? 'color-mix(in srgb, var(--brand-iris) 8%, transparent)' : 'transparent',
                      }}
                      onMouseEnter={(e) => { if (!isSelected) e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                      onMouseLeave={(e) => { if (!isSelected) e.currentTarget.style.backgroundColor = 'transparent'; }}
                    >
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-2.5 min-w-0">
                          <div
                            className="w-9 h-9 rounded-full flex items-center justify-center text-sm font-bold flex-shrink-0"
                            style={{ backgroundColor: fullAccess ? 'var(--iris-accent-purple)' : 'var(--iris-accent-cyan)', color: '#fff' }}
                          >
                            {displayName.charAt(0).toUpperCase()}
                          </div>
                          <div className="min-w-0">
                            <div className="font-medium truncate text-sm" style={{ color: 'var(--text-primary)' }}>{displayName}</div>
                            <div className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>
                              {u.username ? `@${u.username} · ` : ''}{u.email}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="text-sm" style={{ color: 'var(--text-primary)' }}>{roleLabel(u.role)}</div>
                        {fullAccess && (
                          <span className="text-[11px] font-medium" style={{ color: '#8B5CF6' }}>полный доступ</span>
                        )}
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="text-sm truncate max-w-[220px]" style={{ color: p?.position ? 'var(--text-primary)' : 'var(--text-muted)' }} title={p?.position || undefined}>
                          {p?.position || '—'}
                        </div>
                        <div className="text-xs truncate max-w-[220px]" style={{ color: 'var(--text-muted)' }} title={p?.department || undefined}>
                          {p?.department || ''}
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge active={u.is_active} />
                      </td>
                      <td className="px-3 py-2.5">
                        {fullAccess ? (
                          <span className="inline-block text-xs px-2 py-0.5 rounded-full font-medium" style={{ backgroundColor: 'rgba(139,92,246,0.15)', color: '#8B5CF6' }}>
                            Все разделы
                          </span>
                        ) : (
                          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                            {permsCount} <span className="text-xs" style={{ color: 'var(--text-muted)' }}>прав</span>
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 hidden lg:table-cell">
                        <span
                          className="text-xs px-2 py-0.5 rounded-full font-medium"
                          style={{
                            backgroundColor: u.totp_enabled ? 'rgba(12,114,5,0.12)' : 'var(--iris-bg-hover)',
                            color: u.totp_enabled ? '#0C7205' : 'var(--text-muted)',
                          }}
                        >
                          {u.totp_enabled ? 'вкл' : 'выкл'}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <button
                            type="button"
                            onClick={(e) => { e.stopPropagation(); void openEditCard(u); }}
                            className="p-1.5 rounded-lg transition-colors cursor-pointer"
                            style={{ color: 'var(--text-secondary)' }}
                            title="Редактировать карточку"
                            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                          >
                            <Pencil size={14} />
                          </button>
                          <ChevronRight size={16} style={{ color: 'var(--text-muted)' }} />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Боковая панель с карточкой сотрудника */}
      {selectedUser && (
        <div className="fixed inset-0 z-40 flex justify-end">
          <div
            className="absolute inset-0"
            style={{ backgroundColor: 'rgba(0,0,0,0.45)' }}
            onClick={() => setSelectedId(null)}
          />
          <aside
            className="relative h-full w-full max-w-xl overflow-y-auto border-l"
            style={{ backgroundColor: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)', boxShadow: '-8px 0 32px rgba(0,0,0,0.35)' }}
          >
            <div className="sticky top-0 z-10 flex items-center justify-between gap-3 px-5 py-4 border-b" style={{ backgroundColor: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)' }}>
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className="w-11 h-11 rounded-full flex items-center justify-center text-base font-bold flex-shrink-0"
                  style={{
                    backgroundColor: isFullAccess(selectedUser) ? 'var(--iris-accent-purple)' : 'var(--iris-accent-cyan)',
                    color: '#fff',
                  }}
                >
                  {(selectedUser.full_name || selectedUser.username || selectedUser.email).charAt(0).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <h2 className="text-base font-bold truncate" style={{ color: 'var(--text-primary)' }}>
                    {selectedUser.full_name || selectedUser.username || selectedUser.email}
                  </h2>
                  <p className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>{selectedUser.email}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 flex-shrink-0">
                <button
                  type="button"
                  onClick={() => void openEditCard(selectedUser)}
                  className="flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg font-medium transition-opacity hover:opacity-85"
                  style={{ background: 'var(--brand-iris)', color: '#fff' }}
                >
                  <Pencil size={13} />
                  Редактировать
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  className="p-1.5 rounded-lg transition-colors cursor-pointer"
                  style={{ color: 'var(--text-secondary)' }}
                  title="Закрыть"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <div className="p-5">
              <UserCardView user={selectedUser} profile={profiles.get(selectedUser.id)} />
            </div>
          </aside>
        </div>
      )}

      {/* Модалка редактирования карточки сотрудника */}
      {editUser && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}
          onClick={() => { if (!editSaving) setEditUser(null); }}
        >
          <div
            className="w-full max-w-2xl rounded-xl border overflow-hidden max-h-[90vh] overflow-y-auto"
            style={{ backgroundColor: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-5 py-4 border-b" style={{ borderColor: 'var(--iris-border-subtle)' }}>
              <div className="min-w-0">
                <h2 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
                  Карточка сотрудника
                </h2>
                <p className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>
                  {editUser.full_name || editUser.username || editUser.email} · {editUser.email}
                </p>
              </div>
              <button
                type="button"
                onClick={() => { if (!editSaving) setEditUser(null); }}
                className="p-1 rounded-lg transition-colors"
                style={{ color: 'var(--text-secondary)' }}
              >
                <X size={18} />
              </button>
            </div>

            {editLoading ? (
              <div className="flex items-center justify-center gap-2 py-10" style={{ color: 'var(--text-secondary)' }}>
                <Loader2 size={16} className="animate-spin" />
                <span className="text-sm">Загрузка карточки…</span>
              </div>
            ) : (
              <div className="p-5 space-y-4">
                {/* ФИО */}
                <FormField label="ФИО">
                  <input
                    value={editForm.full_name}
                    onChange={(e) => setEditForm((f) => ({ ...f, full_name: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Фамилия Имя Отчество"
                  />
                </FormField>

                {/* Секция «Учётная запись» — поля в том же порядке, что и в карточке */}
                <div>
                  <SectionTitle icon={<ShieldCheck size={13} />}>Учётная запись</SectionTitle>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <FormField label="Роль">
                      <select
                        value={editForm.role}
                        onChange={(e) => setEditForm((f) => ({ ...f, role: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none cursor-pointer"
                        style={fieldStyle}
                      >
                        {(ROLE_ORDER.includes(editForm.role) ? ROLE_ORDER : [...ROLE_ORDER, editForm.role]).map((r) => (
                          <option key={r} value={r}>{roleLabel(r)}</option>
                        ))}
                      </select>
                    </FormField>
                    <FormField label="Статус">
                      <select
                        value={editForm.is_active ? 'active' : 'inactive'}
                        onChange={(e) => setEditForm((f) => ({ ...f, is_active: e.target.value === 'active' }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none cursor-pointer"
                        style={fieldStyle}
                      >
                        <option value="active">Активен</option>
                        <option value="inactive">Неактивен</option>
                      </select>
                    </FormField>
                    <FormField label="Эл. почта">
                      <input
                        type="email"
                        value={editForm.email}
                        onChange={(e) => setEditForm((f) => ({ ...f, email: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="user@company.ru"
                      />
                    </FormField>
                    <FormField label="Логин">
                      <input
                        value={editForm.username}
                        onChange={(e) => setEditForm((f) => ({ ...f, username: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="ivanov"
                      />
                    </FormField>
                    <FormField label="Суперадминистратор">
                      <select
                        value={editForm.is_superuser ? 'yes' : 'no'}
                        onChange={(e) => setEditForm((f) => ({ ...f, is_superuser: e.target.value === 'yes' }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none cursor-pointer"
                        style={fieldStyle}
                      >
                        <option value="no">Нет</option>
                        <option value="yes">Да</option>
                      </select>
                    </FormField>
                    <FormField label="Дата рождения">
                      <input
                        type="date"
                        value={editForm.birthdate}
                        onChange={(e) => setEditForm((f) => ({ ...f, birthdate: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                      />
                    </FormField>
                    <FormField label="Telegram">
                      <input
                        value={editForm.telegram_chat_id}
                        onChange={(e) => setEditForm((f) => ({ ...f, telegram_chat_id: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="ID чата, например 123456789"
                      />
                    </FormField>
                    <FormField label="Двухфакторная аутентификация">
                      <div className="px-3 py-2 rounded-lg text-sm" style={{ ...fieldStyle, color: editUser.totp_enabled ? '#0C7205' : 'var(--text-muted)' }}>
                        {editUser.totp_enabled ? 'Включена' : 'Выключена'}
                        <span className="text-xs ml-2" style={{ color: 'var(--text-muted)' }}>— управляется пользователем</span>
                      </div>
                    </FormField>
                    <FormField label="Дата регистрации">
                      <div className="px-3 py-2 rounded-lg text-sm" style={fieldStyle}>
                        {formatDateTime(editUser.created_at)}
                      </div>
                    </FormField>
                  </div>
                </div>

                {/* Секция «Карточка сотрудника» — поля в том же порядке, что и в карточке */}
                <div>
                  <SectionTitle icon={<IdCard size={13} />}>Карточка сотрудника</SectionTitle>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <FormField label="Должность">
                      <input
                        value={editForm.position}
                        onChange={(e) => setEditForm((f) => ({ ...f, position: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="Например, Ведущий инженер"
                      />
                    </FormField>
                    <FormField label="Отдел / подразделение">
                      <input
                        value={editForm.department}
                        onChange={(e) => setEditForm((f) => ({ ...f, department: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="Например, ПТО"
                      />
                    </FormField>
                    <FormField label="Телефон">
                      <input
                        type="tel"
                        value={editForm.phone}
                        onChange={(e) => setEditForm((f) => ({ ...f, phone: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="+7 (___) ___-__-__"
                      />
                    </FormField>
                    <FormField label="Дата приёма">
                      <input
                        type="date"
                        value={editForm.hire_date}
                        onChange={(e) => setEditForm((f) => ({ ...f, hire_date: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                      />
                    </FormField>
                    <FormField label="Навыки (через запятую)" className="sm:col-span-2">
                      <input
                        value={editForm.skills}
                        onChange={(e) => setEditForm((f) => ({ ...f, skills: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="AutoCAD, Revit, Tekla"
                      />
                    </FormField>
                    <FormField label="Сертификаты (через запятую)" className="sm:col-span-2">
                      <input
                        value={editForm.certifications}
                        onChange={(e) => setEditForm((f) => ({ ...f, certifications: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                        style={fieldStyle}
                        placeholder="ISO 9001, НАКС"
                      />
                    </FormField>
                    <FormField label="Примечания" className="sm:col-span-2">
                      <textarea
                        rows={3}
                        value={editForm.notes}
                        onChange={(e) => setEditForm((f) => ({ ...f, notes: e.target.value }))}
                        className="w-full px-3 py-2 rounded-lg text-sm outline-none resize-none"
                        style={fieldStyle}
                        placeholder="Дополнительные сведения о сотруднике"
                      />
                    </FormField>
                  </div>
                </div>

                {/* Права доступа (только просмотр, определяются ролью) */}
                <div className="rounded-lg border p-3" style={{ backgroundColor: 'var(--bg-surface-2)', borderColor: 'var(--border-default)' }}>
                  <PermissionsBlock user={editUser} />
                  <p className="text-xs mt-2" style={{ color: 'var(--text-muted)' }}>
                    Права определяются ролью (RBAC) и пересчитываются после сохранения карточки.
                  </p>
                </div>

                <div className="flex justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setEditUser(null)}
                    disabled={editSaving}
                    className="px-4 py-2 rounded-lg text-sm font-medium"
                    style={{ color: 'var(--text-secondary)', border: '1px solid var(--iris-border-subtle)' }}
                  >
                    Отмена
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSaveCard()}
                    disabled={editSaving}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium"
                    style={{ background: 'var(--brand-iris)', color: '#fff', opacity: editSaving ? 0.6 : 1 }}
                  >
                    {editSaving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
                    Сохранить
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
