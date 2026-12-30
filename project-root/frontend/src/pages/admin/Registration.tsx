import { useState } from 'react';
import { Loader2, UserPlus, KeyRound, CheckCircle2, Save, IdCard, ShieldCheck } from 'lucide-react';
import { Card } from '@/components/ui';
import {
  adminApi,
  type AdminUser,
  type CreateUserPayload,
  type EmployeeProfile,
} from '@/features/auth/api/adminApi';
import { ROLE_ORDER, roleLabel, permLabel, splitList } from '@/shared/constants/userCard';
import { toast } from 'sonner';

interface UserFormData {
  email: string;
  username: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_superuser: boolean;
  birthdate: string;
  telegram_chat_id: string;
  password: string;
  confirmPassword: string;
}

interface EmployeeFormData {
  position: string;
  department: string;
  phone: string;
  hire_date: string;
  skills: string;
  certifications: string;
  notes: string;
}

const initialUserForm: UserFormData = {
  email: '',
  username: '',
  full_name: '',
  role: 'engineer',
  is_active: true,
  is_superuser: false,
  birthdate: '',
  telegram_chat_id: '',
  password: '',
  confirmPassword: '',
};

const initialEmployeeForm: EmployeeFormData = {
  position: '',
  department: '',
  phone: '',
  hire_date: '',
  skills: '',
  certifications: '',
  notes: '',
};

function generatePassword(): string {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%';
  let pwd = '';
  for (let i = 0; i < 12; i++) {
    pwd += chars.charAt(Math.floor(Math.random() * chars.length));
  }
  return pwd;
}

const fieldStyle = {
  background: 'var(--iris-bg-app)',
  border: '1px solid var(--iris-border-subtle)',
  color: 'var(--text-primary)',
};

function SectionTitle({ icon, children }: { icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="text-xs font-semibold uppercase tracking-wider mb-2.5 flex items-center gap-1.5" style={{ color: 'var(--text-muted)' }}>
      {icon}
      {children}
    </div>
  );
}

function FormField({ label, children, className = '' }: { label: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <div className={className}>
      <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>{label}</label>
      {children}
    </div>
  );
}

/** Вкладка «Регистрация»: карточка создания учётной записи и карточки сотрудника.
 *  Шаг 1 «Учётная запись» и шаг 2 «Карточка сотрудника» повторяют секции,
 *  поля и порядок новой карточки сотрудника (вкладка «Пользователи»). */
export default function RegistrationTab() {
  const [step, setStep] = useState<'user' | 'employee'>('user');
  const [userForm, setUserForm] = useState<UserFormData>(initialUserForm);
  const [employeeForm, setEmployeeForm] = useState<EmployeeFormData>(initialEmployeeForm);
  const [registeredUserId, setRegisteredUserId] = useState<number | null>(null);
  const [registeredUser, setRegisteredUser] = useState<AdminUser | null>(null);
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState<{ email: string; name: string; password: string } | null>(null);

  const setUser = <K extends keyof UserFormData>(key: K, value: UserFormData[K]) =>
    setUserForm((prev) => ({ ...prev, [key]: value }));

  const setEmployee = <K extends keyof EmployeeFormData>(key: K, value: EmployeeFormData[K]) =>
    setEmployeeForm((prev) => ({ ...prev, [key]: value }));

  const resetAll = () => {
    setStep('user');
    setUserForm(initialUserForm);
    setEmployeeForm(initialEmployeeForm);
    setRegisteredUserId(null);
    setRegisteredUser(null);
    setCreated(null);
  };

  const handleGenerate = () => {
    const pwd = generatePassword();
    setUserForm((prev) => ({ ...prev, password: pwd, confirmPassword: pwd }));
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userForm.email || !userForm.password) {
      toast.error('Эл. почта и пароль обязательны');
      return;
    }
    if (userForm.password !== userForm.confirmPassword) {
      toast.error('Пароли не совпадают');
      return;
    }
    if (userForm.password.length < 6) {
      toast.error('Пароль должен быть не менее 6 символов');
      return;
    }

    setSaving(true);
    try {
      const payload: CreateUserPayload = {
        email: userForm.email.trim(),
        username: userForm.username.trim() || undefined,
        full_name: userForm.full_name.trim() || undefined,
        password: userForm.password,
      };
      const user = await adminApi.createUser(payload);
      setRegisteredUserId(user.id);
      let savedUser = user;
      try {
        // Роль, статус и остальные сведения учётной записи применяем отдельным
        // обновлением: /auth/register принимает только email/логин/ФИО/пароль.
        savedUser = await adminApi.updateUser(user.id, {
          role: userForm.role,
          is_active: userForm.is_active,
          is_superuser: userForm.is_superuser,
          birthdate: userForm.birthdate || null,
          telegram_chat_id: userForm.telegram_chat_id.trim() || null,
        });
      } catch {
        toast.error('Пользователь создан, но сведения учётной записи не сохранились');
      }
      setRegisteredUser(savedUser);
      setCreated({
        email: user.email,
        name: user.full_name || user.username || user.email,
        password: userForm.password,
      });
      toast.success('Пользователь зарегистрирован');
      setUserForm(initialUserForm);
      setEmployeeForm(initialEmployeeForm);
      setStep('employee');
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      toast.error(e.response?.data?.detail || 'Ошибка регистрации');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveEmployeeCard = async () => {
    if (!registeredUserId) return;
    setSaving(true);
    try {
      const payload: Partial<EmployeeProfile> = {
        position: employeeForm.position.trim(),
        department: employeeForm.department.trim(),
        phone: employeeForm.phone.trim(),
        hire_date: employeeForm.hire_date || null,
        skills: splitList(employeeForm.skills),
        certifications: splitList(employeeForm.certifications),
        notes: employeeForm.notes.trim(),
      };
      await adminApi.updateEmployeeProfile(registeredUserId, payload);
      toast.success('Карточка сотрудника сохранена');
      resetAll();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      toast.error(e.response?.data?.detail || 'Ошибка сохранения карточки');
    } finally {
      setSaving(false);
    }
  };

  const stepCircle = (num: number, active: boolean, done: boolean) => (
    <div
      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs ${
        done ? 'bg-green-500 text-white' : active ? 'bg-blue-500 text-white' : 'bg-gray-300 text-gray-600'
      }`}
    >
      {num}
    </div>
  );

  const fullAccess = Boolean(
    registeredUser && (registeredUser.is_superuser || registeredUser.role === 'admin' || (registeredUser.permissions || []).includes('*')),
  );
  const permissions = registeredUser?.permissions || [];

  return (
    <div className="max-w-2xl">
      <Card padding="md">
        <div className="flex items-center gap-3 mb-4">
          <div
            className="w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0"
            style={{ backgroundColor: 'rgba(59,130,246,0.12)', color: '#3B82F6' }}
          >
            {step === 'user' ? <UserPlus size={18} /> : <IdCard size={18} />}
          </div>
          <div>
            <h3 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
              {step === 'user' ? 'Регистрация пользователя' : 'Карточка сотрудника'}
            </h3>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {step === 'user'
                ? 'Создание учётной записи для входа в систему'
                : `Дополнительные сведения о ${created?.name ?? 'сотруднике'} — можно заполнить позже`}
            </p>
          </div>
        </div>

        {/* Индикатор шагов */}
        <div className="flex items-center gap-2 pb-4 mb-4 border-b" style={{ borderColor: 'var(--iris-border-subtle)' }}>
          <div className={`flex items-center gap-1.5 text-xs font-medium ${step === 'user' ? 'text-blue-500' : 'text-green-500'}`}>
            {stepCircle(1, step === 'user', step === 'employee')}
            Учётная запись
          </div>
          <div className="flex-1 h-px" style={{ backgroundColor: 'var(--iris-border-subtle)' }} />
          <div className={`flex items-center gap-1.5 text-xs font-medium ${step === 'employee' ? 'text-blue-500' : 'text-gray-400'}`}>
            {stepCircle(2, step === 'employee', false)}
            Карточка сотрудника
          </div>
        </div>

        {created && step === 'employee' && (
          <div
            className="mb-5 flex items-start gap-2 rounded-lg border p-3 text-sm"
            style={{
              borderColor: 'rgba(12,114,5,0.3)',
              backgroundColor: 'rgba(12,114,5,0.06)',
              color: 'var(--text-primary)',
            }}
          >
            <CheckCircle2 size={16} className="mt-0.5 flex-shrink-0" style={{ color: '#0C7205' }} />
            <div>
              <div>
                Пользователь <strong>{created.name}</strong> ({created.email}) зарегистрирован.
              </div>
              <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                Пароль для передачи пользователю: <code>{created.password}</code>
              </div>
            </div>
          </div>
        )}

        {step === 'user' && (
          <form onSubmit={handleRegister} className="space-y-4">
            {/* Секция «Учётная запись» — как в новой карточке сотрудника */}
            <div>
              <SectionTitle icon={<ShieldCheck size={13} />}>Учётная запись</SectionTitle>

              <div className="space-y-3">
                <FormField label="ФИО">
                  <input
                    type="text"
                    value={userForm.full_name}
                    onChange={(e) => setUser('full_name', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Фамилия Имя Отчество"
                  />
                </FormField>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <FormField label="Роль">
                    <select
                      value={userForm.role}
                      onChange={(e) => setUser('role', e.target.value)}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none cursor-pointer"
                      style={fieldStyle}
                    >
                      {ROLE_ORDER.map((r) => (
                        <option key={r} value={r}>{roleLabel(r)}</option>
                      ))}
                    </select>
                  </FormField>
                  <FormField label="Статус">
                    <select
                      value={userForm.is_active ? 'active' : 'inactive'}
                      onChange={(e) => setUser('is_active', e.target.value === 'active')}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none cursor-pointer"
                      style={fieldStyle}
                    >
                      <option value="active">Активен</option>
                      <option value="inactive">Неактивен</option>
                    </select>
                  </FormField>
                  <FormField label="Эл. почта *">
                    <input
                      type="email"
                      required
                      value={userForm.email}
                      onChange={(e) => setUser('email', e.target.value)}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={fieldStyle}
                      placeholder="user@company.ru"
                    />
                  </FormField>
                  <FormField label="Логин">
                    <input
                      type="text"
                      value={userForm.username}
                      onChange={(e) => setUser('username', e.target.value)}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={fieldStyle}
                      placeholder="ivanov_ap"
                    />
                  </FormField>
                  <FormField label="Суперадминистратор">
                    <select
                      value={userForm.is_superuser ? 'yes' : 'no'}
                      onChange={(e) => setUser('is_superuser', e.target.value === 'yes')}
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
                      value={userForm.birthdate}
                      onChange={(e) => setUser('birthdate', e.target.value)}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={fieldStyle}
                    />
                  </FormField>
                  <FormField label="Telegram">
                    <input
                      value={userForm.telegram_chat_id}
                      onChange={(e) => setUser('telegram_chat_id', e.target.value)}
                      className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                      style={fieldStyle}
                      placeholder="ID чата, например 123456789"
                    />
                  </FormField>
                  <FormField label="Двухфакторная аутентификация">
                    <div className="px-3 py-2 rounded-lg text-sm" style={{ ...fieldStyle, color: 'var(--text-muted)' }}>
                      Выключена
                      <span className="text-xs ml-2">— управляется пользователем</span>
                    </div>
                  </FormField>
                  <FormField label="Дата регистрации">
                    <div className="px-3 py-2 rounded-lg text-sm" style={{ ...fieldStyle, color: 'var(--text-muted)' }}>
                      Будет установлена автоматически
                    </div>
                  </FormField>
                </div>
              </div>
            </div>

            {/* Пароль */}
            <div>
              <SectionTitle icon={<KeyRound size={13} />}>Пароль</SectionTitle>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <FormField
                  label={(
                    <span className="flex items-center justify-between gap-2">
                      <span>Пароль *</span>
                      <button
                        type="button"
                        onClick={handleGenerate}
                        className="text-xs font-normal flex items-center gap-1 transition-colors cursor-pointer"
                        style={{ color: '#3B82F6' }}
                      >
                        <KeyRound size={12} />
                        Сгенерировать
                      </button>
                    </span>
                  )}
                >
                  <input
                    type="text"
                    required
                    value={userForm.password}
                    onChange={(e) => setUser('password', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Минимум 6 символов"
                  />
                </FormField>
                <FormField label="Подтверждение пароля *">
                  <input
                    type="text"
                    required
                    value={userForm.confirmPassword}
                    onChange={(e) => setUser('confirmPassword', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Повторите пароль"
                  />
                </FormField>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setUserForm(initialUserForm)}
                className="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                style={{ color: 'var(--text-secondary)', border: '1px solid var(--iris-border-subtle)' }}
              >
                Очистить
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 rounded-lg text-sm font-medium transition-colors flex items-center gap-1.5"
                style={{ background: 'var(--brand-iris)', color: '#fff' }}
              >
                {saving ? <Loader2 size={14} className="animate-spin" /> : <UserPlus size={14} />}
                Зарегистрировать
              </button>
            </div>
          </form>
        )}

        {step === 'employee' && registeredUserId && (
          <div className="space-y-5">
            {/* Секция «Карточка сотрудника» — как в новой карточке */}
            <div>
              <SectionTitle icon={<IdCard size={13} />}>Карточка сотрудника</SectionTitle>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <FormField label="Должность">
                  <input
                    type="text"
                    value={employeeForm.position}
                    onChange={(e) => setEmployee('position', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Например, Ведущий инженер"
                  />
                </FormField>
                <FormField label="Отдел / подразделение">
                  <input
                    type="text"
                    value={employeeForm.department}
                    onChange={(e) => setEmployee('department', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="Например, ПТО"
                  />
                </FormField>
                <FormField label="Телефон">
                  <input
                    type="tel"
                    value={employeeForm.phone}
                    onChange={(e) => setEmployee('phone', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="+7 (___) ___-__-__"
                  />
                </FormField>
                <FormField label="Дата приёма">
                  <input
                    type="date"
                    value={employeeForm.hire_date}
                    onChange={(e) => setEmployee('hire_date', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                  />
                </FormField>
                <FormField label="Навыки (через запятую)" className="sm:col-span-2">
                  <input
                    type="text"
                    value={employeeForm.skills}
                    onChange={(e) => setEmployee('skills', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="AutoCAD, Revit, Tekla"
                  />
                </FormField>
                <FormField label="Сертификаты (через запятую)" className="sm:col-span-2">
                  <input
                    type="text"
                    value={employeeForm.certifications}
                    onChange={(e) => setEmployee('certifications', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none"
                    style={fieldStyle}
                    placeholder="ISO 9001, НАКС"
                  />
                </FormField>
                <FormField label="Примечания" className="sm:col-span-2">
                  <textarea
                    rows={3}
                    value={employeeForm.notes}
                    onChange={(e) => setEmployee('notes', e.target.value)}
                    className="w-full px-3 py-2 rounded-lg text-sm outline-none resize-none"
                    style={fieldStyle}
                    placeholder="Дополнительные сведения о сотруднике"
                  />
                </FormField>
              </div>
            </div>

            {/* Секция «Права доступа» — как в новой карточке */}
            {registeredUser && (
              <div className="rounded-lg border p-3.5" style={{ backgroundColor: 'var(--bg-surface-2)', borderColor: 'var(--border-default)' }}>
                <SectionTitle icon={<KeyRound size={13} />}>
                  Права доступа{fullAccess ? '' : ` (${permissions.length})`}
                </SectionTitle>
                {fullAccess ? (
                  <span className="inline-block text-[13px] px-2.5 py-1 rounded-full font-medium" style={{ backgroundColor: 'rgba(139,92,246,0.15)', color: '#8B5CF6' }}>
                    Полный доступ ко всем разделам системы
                  </span>
                ) : permissions.length === 0 ? (
                  <span className="text-sm" style={{ color: 'var(--text-muted)' }}>Права не назначены</span>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {permissions.map((perm) => (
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
                <p className="text-xs mt-2.5" style={{ color: 'var(--text-muted)' }}>
                  Права определяются ролью (RBAC); изменить роль можно в карточке сотрудника на вкладке «Пользователи».
                </p>
              </div>
            )}

            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={resetAll}
                className="px-4 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                style={{ color: 'var(--text-secondary)' }}
              >
                ← Новая регистрация
              </button>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={resetAll}
                  className="px-4 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                  style={{ color: 'var(--text-secondary)', border: '1px solid var(--iris-border-subtle)' }}
                >
                  Пропустить
                </button>
                <button
                  type="button"
                  onClick={handleSaveEmployeeCard}
                  disabled={saving}
                  className="px-4 py-2 rounded-lg text-sm font-medium transition-colors flex items-center gap-1.5"
                  style={{ background: 'var(--brand-iris)', color: '#fff', opacity: saving ? 0.6 : 1 }}
                >
                  {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
                  Сохранить карточку
                </button>
              </div>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
