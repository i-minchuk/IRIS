import { useEffect, useRef, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';

/* ── Prefetch часто используемых страниц ── */
const prefetchDashboard = () => import('@/pages/Dashboard');
const prefetchDocuments = () => import('@/pages/DocumentsPage');
import {
  User, LogOut, ChevronDown,
  BarChart3, FileText, Archive,
  Shield, Briefcase, Factory,
  BookOpen, Settings, MessageSquareWarning,
  ImagePlus, X, GitBranch, ShoppingCart, Package, MoreHorizontal,
} from 'lucide-react';
import { toast } from 'sonner';

import { useZoomStore } from "@/features/zoom/store/zoomStore";
import { useAuth } from '@/context/useAuth';
import { useAuthStore } from '@/features/auth/store/authStore';
import { useAppModeStore } from '@/stores/appModeStore';
import client from '@/shared/api/client';
import Breadcrumbs from '@/components/Breadcrumbs';
import NotificationBell from '@/features/notifications/components/NotificationBell';
import GlobalSearch from '@/components/GlobalSearch';
import { useGlobalSearchStore } from '@/stores/globalSearchStore';
import LiveClock from '@/shared/components/LiveClock';

/* ── Role-based nav config ── */
// Доступ к пунктам меню определяется правами RBAC (docs/RBAC.md).
// perm — требуемое право; roles — запасной вариант, если права ещё не загружены.
const ALL_NAV_ITEMS = [
  { to: '/dashboard', label: 'Панель аналитики', shortLabel: 'Аналитика', iconOnly: false, icon: <BarChart3 size={16} />, color: '#3B82F6', bgActive: 'rgba(59, 130, 246, 0.15)', perm: 'dashboard.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'manager', 'site_manager', 'engineer', 'norm_controller', 'admin'] },
  { to: '/portfolio', label: 'Портфель заказов', shortLabel: 'Портфель', iconOnly: false, icon: <Briefcase size={16} />, color: '#7C3AED', bgActive: 'rgba(124, 58, 237, 0.15)', perm: 'tenders.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'manager', 'engineer', 'site_manager', 'norm_controller', 'tender_specialist', 'chief_doc_controller', 'admin'] },
  { to: '/documents', label: 'Документация', shortLabel: 'Документы', iconOnly: false, icon: <FileText size={16} />, color: '#4F7A4C', bgActive: 'rgba(79, 122, 76, 0.15)', perm: 'documents.read', roles: ['department_head', 'gip', 'site_manager', 'engineer', 'norm_controller', 'manager', 'admin'] },
  { to: '/my-tasks', label: 'Мои задачи', shortLabel: 'Задачи', iconOnly: false, icon: <GitBranch size={16} />, color: '#0EA5E9', bgActive: 'rgba(14, 165, 233, 0.15)', perm: 'tasks.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'site_manager', 'engineer', 'norm_controller', 'manager', 'admin'] },
  { to: '/mto', label: 'МТО', shortLabel: 'МТО', iconOnly: false, icon: <ShoppingCart size={16} />, color: '#B45309', bgActive: 'rgba(180, 83, 9, 0.15)', perm: 'srm.receipt.write', roles: ['storekeeper'] },
  { to: '/issues', label: 'Выдача оборудования', shortLabel: 'Выдача', iconOnly: false, icon: <Package size={16} />, color: '#0E7490', bgActive: 'rgba(14, 116, 144, 0.15)', perm: 'srm.issues.pto', roles: ['pto'] },
  { to: '/my-issues', label: 'Мне выдано', shortLabel: 'Выдано', iconOnly: false, icon: <Package size={16} />, color: '#0E7490', bgActive: 'rgba(14, 116, 144, 0.15)', perm: 'srm.issues.installer', roles: ['installer'] },
  { to: '/production', label: 'Производственный контроль', shortLabel: 'Пр-во', iconOnly: false, icon: <Factory size={16} />, color: '#F59E0B', bgActive: 'rgba(245, 158, 11, 0.15)', perm: 'production.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'manager', 'engineer', 'site_manager', 'norm_controller', 'admin'] },
  { to: '/archive', label: 'Архив', shortLabel: 'Архив', iconOnly: false, icon: <Archive size={16} />, color: '#6B7280', bgActive: 'rgba(107, 114, 128, 0.15)', perm: 'archive.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'site_manager', 'engineer', 'norm_controller', 'manager', 'doc_controller', 'chief_doc_controller', 'admin'] },
  { to: '/admin', label: 'Администрирование', shortLabel: 'Админ', iconOnly: false, icon: <Shield size={16} />, color: '#FF6B6B', bgActive: 'rgba(255, 107, 107, 0.15)', perm: null, roles: ['admin'] },
  { to: '/references?tab=contacts', label: 'Справочники', shortLabel: 'Справ.', iconOnly: false, icon: <BookOpen size={16} />, color: '#14B8A6', bgActive: 'rgba(20, 184, 166, 0.15)', perm: 'references.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'manager', 'engineer', 'site_manager', 'norm_controller', 'admin'] },
  { to: '/reports', label: 'Отчёты', shortLabel: 'Отчёты', iconOnly: false, icon: <FileText size={16} />, color: '#EC4899', bgActive: 'rgba(236, 72, 153, 0.15)', perm: 'reports.read', roles: ['director', 'deputy_director', 'department_head', 'gip', 'manager', 'engineer', 'site_manager', 'norm_controller', 'admin'] },
];

function hasPerm(user: { permissions?: string[] } | null | undefined, perm: string | null): boolean {
  if (!perm) return false; // только через roles (например, админка)
  const perms = user?.permissions;
  if (!perms) return false; // права не загружены — решает roles-фолбэк
  return perms.includes('*') || perms.includes(perm);
}

/* Роли, для которых в шапке остаётся классический вид аватара
   (без «пилюли» с живыми часами): руководство и ПТО */
const CLOCK_PILL_EXCLUDED_ROLES = ['admin', 'director', 'gip', 'pto'];

function getNavItems(user: { role?: string; permissions?: string[] } | null | undefined) {
  if (!user?.role) return ALL_NAV_ITEMS.filter(item => item.to === '/dashboard');
  if (user.role === 'admin') return ALL_NAV_ITEMS;
  const role = user.role; // фиксируем роль до замыкания, чтобы TS сузил тип
  return ALL_NAV_ITEMS.filter(item => {
    if (item.perm) return hasPerm(user, item.perm);
    return item.roles.includes(role);
  });
}



export default function Layout() {
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [avatarUrl] = useState<string | null>(() => {
    if (typeof window === 'undefined') return null;
    return localStorage.getItem('iris_profile_avatar');
  });
  const navigate = useNavigate();
  const location = useLocation();
  const setActiveTab = useGlobalSearchStore((state) => state.setActiveTab);
  const userMenuRef = useRef<HTMLDivElement | null>(null);
  const navRowRef = useRef<HTMLDivElement | null>(null);
  const navRef = useRef<HTMLElement | null>(null);
  const navMeasureRef = useRef<HTMLDivElement | null>(null);
  const navMoreRef = useRef<HTMLDivElement | null>(null);
  const { user } = useAuth();
  const navItems = getNavItems(user);
  const [navMoreOpen, setNavMoreOpen] = useState(false);
  const [navVisibleCount, setNavVisibleCount] = useState(99);

  /* ── Режим работы (demo/prod) ── */
  const meta = useAppModeStore((s) => s.meta);
  const fetchMeta = useAppModeStore((s) => s.fetchMeta);
  const [showFeedback, setShowFeedback] = useState(false);
  const [feedbackText, setFeedbackText] = useState('');
  const [feedbackSending, setFeedbackSending] = useState(false);
  const [feedbackImage, setFeedbackImage] = useState<File | null>(null);
  const feedbackFileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetchMeta();
  }, [fetchMeta]);

  const submitFeedback = async () => {
    if (!feedbackText.trim()) return;
    setFeedbackSending(true);
    try {
      // Сначала грузим скриншот (если прикреплён), затем создаём тикет
      let attachment_name: string | undefined;
      let attachment_stored: string | undefined;
      if (feedbackImage) {
        const formData = new FormData();
        formData.append('file', feedbackImage);
        const uploadRes = await client.post('/support/attachments/upload', formData);
        attachment_stored = uploadRes.data.stored_name;
        attachment_name = uploadRes.data.original_name;
      }
      await client.post('/support/tickets', {
        title: feedbackText.trim().slice(0, 80),
        description: feedbackText.trim(),
        requester: user?.email || 'unknown',
        priority: 'medium',
        category: 'feedback',
        attachment_name,
        attachment_stored,
      });
      toast.success('Спасибо! Обращение отправлено.');
      setFeedbackText('');
      setFeedbackImage(null);
      setShowFeedback(false);
    } catch {
      toast.error('Не удалось отправить обращение');
    } finally {
      setFeedbackSending(false);
    }
  };

  const onFeedbackImageSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      toast.error('Можно прикрепить только изображение');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      toast.error('Изображение больше 5 МБ');
      return;
    }
    setFeedbackImage(file);
    e.target.value = '';
  };

  const scale = useZoomStore((state) => state.scale);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) {
        setShowUserMenu(false);
      }
      if (navMoreRef.current && !navMoreRef.current.contains(event.target as Node)) {
        setNavMoreOpen(false);
      }
    };
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setShowUserMenu(false);
        setNavMoreOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, []);

  /* Prefetch после монтирования Layout (пользователь залогинен) */
  useEffect(() => {
    const timer = setTimeout(() => {
      prefetchDashboard();
      prefetchDocuments();
    }, 2000);
    return () => clearTimeout(timer);
  }, []);

  const handleLogout = () => {
    setShowUserMenu(false);
    useAuthStore.getState().logout();
    navigate('/login');
  };
  const isActive = (path: string) =>
    location.pathname === path || location.pathname.startsWith(`${path}/`);

  useEffect(() => {
    const activeItem = navItems.find((item) => isActive(item.to));
    setActiveTab(activeItem?.to ?? null);
  }, [location.pathname, navItems, setActiveTab]);

  /* Адаптивная навигация: сколько пунктов помещается по ширине окна,
     остальные уходят в выпадающее меню «Ещё» (без горизонтального скролла). */
  const navKey = navItems.map((item) => item.to).join('|');
  useEffect(() => {
    const recalc = () => {
      const navEl = navRef.current;
      const measure = navMeasureRef.current;
      if (!navEl || !measure) return;
      // Навигация занимает левую колонку шапки (5fr, как левая колонка дашборда),
      // поиск — правую колонку (2fr, над правой колонкой дашборда).
      const available = navEl.clientWidth;
      const gap = window.innerWidth >= 1536 ? 6 : window.innerWidth >= 1280 ? 4 : 2;
      const widths = Array.from(measure.children).map((el) => (el as HTMLElement).offsetWidth);
      const total = widths.reduce((a, b) => a + b, 0) + gap * Math.max(0, widths.length - 1);
      if (total <= available) {
        setNavVisibleCount(widths.length);
        return;
      }
      const moreW = 78;
      let used = 0;
      let count = 0;
      for (let i = 0; i < widths.length; i += 1) {
        const next = used + (i > 0 ? gap : 0) + widths[i];
        if (next + gap + moreW > available) break;
        used = next;
        count += 1;
      }
      setNavVisibleCount(Math.max(0, count));
    };
    recalc();
    const ro = new ResizeObserver(recalc);
    if (navRowRef.current) ro.observe(navRowRef.current);
    window.addEventListener('resize', recalc);
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', recalc);
    };
  }, [navKey]);

  const activeNavItem = navItems.find((item) => isActive(item.to));
  const baseShown = navItems.slice(0, Math.max(0, Math.min(navVisibleCount, navItems.length)));
  let shownNavItems = baseShown;
  if (baseShown.length < navItems.length && activeNavItem && !baseShown.includes(activeNavItem)) {
    shownNavItems = baseShown.length > 0 ? [...baseShown.slice(0, -1), activeNavItem] : [activeNavItem];
  }
  const shownNavSet = new Set(shownNavItems.map((item) => item.to));
  const overflowNavItems = navItems.filter((item) => !shownNavSet.has(item.to));

  return (
    <div
      className="flex flex-col min-h-screen"
      style={{
        zoom: scale,
        background: 'var(--layout-bg)',
        color: 'var(--text-primary)',
      }}
    >
      {/* ═══ STICKY ШАПКА ═══ */}
      <div className="sticky top-0 z-50 shrink-0" style={{ background: 'var(--header-bg)' }}>
        
        {/* ===== ВЕРХНИЙ БАР ===== */}
        <header className="shrink-0 border-b" style={{ borderColor: 'var(--header-border)' }}>
          <div className="w-full flex min-h-14 items-center justify-between gap-4 px-4 md:px-6">
            {/* Logo */}
            <Link to="/dashboard" className="flex items-center gap-3 no-underline shrink-0">
              <img src="/icon-iris.png" alt="ДокПоток IRIS" className="h-9 w-9 rounded-lg object-contain" />
              <div className="flex items-baseline gap-2">
                <span className="text-lg font-bold tracking-tight" style={{ color: 'var(--text-primary)', letterSpacing: '2px' }}>ДокПоток</span>
                <span className="text-xs font-bold px-2 py-0.5 rounded" style={{ background: '#3B82F6', color: '#FFFFFF', letterSpacing: '1px' }}>IRIS</span>
              </div>
            </Link>

            {/* Right panel */}
            <div className="flex shrink-0 items-center gap-2">
              {/* Feedback (prod-режим) */}
              {meta?.features.feedback_button && (
                <button
                  type="button"
                  onClick={() => setShowFeedback(true)}
                  className="flex items-center gap-1.5 rounded-lg px-2 py-2 text-xs font-medium transition-all"
                  style={{ color: 'var(--text-secondary)' }}
                  title="Сообщить о проблеме"
                  onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                >
                  <MessageSquareWarning size={16} />
                  <span className="hidden xl:inline">Сообщить о проблеме</span>
                </button>
              )}

              {/* Notifications */}
              <NotificationBell />

              {/* User menu */}
              <div className="relative" ref={userMenuRef}>
                <button
                  type="button"
                  onClick={() => setShowUserMenu((prev) => !prev)}
                  className="flex items-center gap-2 rounded-lg px-2 py-2 text-sm font-medium transition-all duration-150"
                  style={{ color: 'var(--text-primary)' }}
                  aria-haspopup="menu"
                  aria-expanded={showUserMenu}
                  onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                  onMouseLeave={(e) => { if (!showUserMenu) e.currentTarget.style.backgroundColor = 'transparent'; }}
                >
                  {user?.role && !CLOCK_PILL_EXCLUDED_ROLES.includes(user.role) ? (
                    /* Время + аватар — единая «пилюля» */
                    <>
                      <span
                        className="flex items-center rounded-full pl-3 pr-5 py-1 text-sm font-semibold text-white tabular-nums"
                        style={{ background: '#3B82F6' }}
                      >
                        <LiveClock />
                      </span>
                      <div
                        className="relative z-10 -ml-3.5 flex h-8 w-8 items-center justify-center rounded-full overflow-hidden text-xs font-bold"
                        style={{
                          background: avatarUrl ? 'transparent' : '#3B82F6',
                          color: 'white',
                          border: avatarUrl ? '2px solid var(--border-default)' : '2px solid #3B82F6',
                          boxShadow: '0 0 0 2px var(--header-bg)',
                        }}
                      >
                        {avatarUrl ? (
                          <img src={avatarUrl} alt="Аватар" className="w-full h-full object-cover" />
                        ) : (
                          <User size={16} color="white" />
                        )}
                      </div>
                      <span className="hidden md:inline">{user?.full_name || user?.username || 'Пользователь'}</span>
                      <ChevronDown size={16} />
                    </>
                  ) : (
                    <>
                      <div
                        className="flex h-8 w-8 items-center justify-center rounded-full overflow-hidden text-xs font-bold"
                        style={{
                          background: avatarUrl ? 'transparent' : '#3B82F6',
                          color: 'white',
                          border: avatarUrl ? '2px solid var(--border-default)' : 'none',
                        }}
                      >
                        {avatarUrl ? (
                          <img src={avatarUrl} alt="Аватар" className="w-full h-full object-cover" />
                        ) : (
                          <User size={16} color="white" />
                        )}
                      </div>
                      <span className="hidden md:inline">{user?.full_name || user?.username || 'Пользователь'}</span>
                      <ChevronDown size={16} />
                    </>
                  )}
                </button>

                {showUserMenu && (
                  <div className="absolute right-0 mt-2 w-64 rounded-xl border shadow-lg" style={{ background: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)', color: 'var(--text-primary)', boxShadow: 'var(--iris-shadow-lg)', zIndex: 100 }} role="menu">
                    <div className="border-b px-4 py-3" style={{ borderColor: 'var(--iris-border-subtle)' }}>
                      <div className="font-semibold">{user?.full_name || user?.username || 'Пользователь'}</div>
                      <div className="text-sm" style={{ color: 'var(--text-muted)' }}>{user?.email || ''}</div>
                      <div className="text-xs mt-0.5 px-1.5 py-0.5 rounded-full inline-block" style={{ background: 'var(--iris-bg-hover)', color: 'var(--text-muted)' }}>{user?.role || 'engineer'}</div>
                    </div>
                    <div className="p-2">
                      <button type="button" onClick={() => { navigate('/profile'); setShowUserMenu(false); }}
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-all"
                        style={{ color: 'var(--text-primary)' }} role="menuitem"
                        onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                        onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                      >
                        <Settings size={16} style={{ color: '#3B82F6' }} /> Настройки профиля
                      </button>
                      <button type="button"
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-all"
                        style={{ color: '#F87171' }} role="menuitem" onClick={handleLogout}
                        onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'rgba(248, 113, 113, 0.15)'; }}
                        onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                      >
                        <LogOut size={16} /> Выйти
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        {/* ===== ЦВЕТНАЯ ЛИНИЯ НАВЕРХУ ===== */}
        <div className="shrink-0 h-0.5 w-full relative" style={{ background: 'var(--header-border)' }}>
          {navItems.map((item) => {
            const active = isActive(item.to);
            return active ? (
              <div
                key={`line-${item.to}`}
                className="absolute top-0 h-full transition-all duration-300"
                style={{
                  backgroundColor: item.color,
                  boxShadow: `0 0 12px ${item.color}66`,
                  left: 0,
                  right: 0,
                  width: '100%',
                }}
              />
            ) : null;
          })}
        </div>

        {/* ===== ТАБЫ + ГЛОБАЛЬНЫЙ ПОИСК ===== */}
        <div className="shrink-0 relative pt-3" style={{ borderColor: 'var(--header-border)' }}>
          <div ref={navRowRef} className="w-full px-3 md:px-6 grid grid-cols-1 xl:grid-cols-[5fr_2fr] gap-2 md:gap-8 xl:gap-12 items-end relative z-10">
            <nav ref={navRef} className="flex items-end justify-between gap-0.5 xl:gap-1 2xl:gap-1.5 min-w-0 w-full" aria-label="Главная навигация">
              {/* Скрытый макет для измерения ширины пунктов */}
              <div
                ref={navMeasureRef}
                aria-hidden="true"
                className="flex items-center pointer-events-none whitespace-nowrap"
                style={{ position: 'absolute', left: 0, top: '-9999px', width: 0, height: 0, overflow: 'hidden', visibility: 'hidden', opacity: 0 }}
              >
                {navItems.map((item) => {
                  const active = isActive(item.to);
                  return (
                    <span
                      key={`measure-${item.to}`}
                      className={`flex items-center gap-1.5 font-medium ${active ? 'px-2.5 xl:px-3 py-2 text-[15px]' : 'px-1.5 xl:px-2 py-1.5 text-[13px]'}`}
                      style={{ borderLeft: '1px solid transparent', borderRight: '1px solid transparent' }}
                    >
                      <span>{item.icon}</span>
                      <span className="hidden lg:inline-block min-[2120px]:hidden">{item.shortLabel || item.label}</span>
                      <span className="hidden min-[2120px]:inline-block">{item.label}</span>
                    </span>
                  );
                })}
              </div>
              {shownNavItems.map((item) => {
                const active = isActive(item.to);
                const iconOnly = (item as any).iconOnly;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`
                      group relative font-medium transition-all duration-200
                      flex items-center gap-1.5
                      ${active
                        ? 'z-20 px-2.5 xl:px-3 py-2 text-[15px]'
                        : 'z-10 px-1.5 xl:px-2 py-1.5 text-[13px] hover:z-30'
                      }
                    `}
                    style={{
                      color: active ? item.color : 'var(--text-secondary)',
                      backgroundColor: active ? 'var(--iris-bg-surface)' : 'var(--iris-bg-app)',
                      borderTopLeftRadius: '10px',
                      borderTopRightRadius: '10px',
                      borderBottom: active ? '1px solid var(--iris-bg-surface)' : '1px solid var(--iris-border-subtle)',
                      borderTop: active ? `3px solid ${item.color}` : `2px solid ${item.color}44`,
                      borderLeft: '1px solid var(--iris-border-subtle)',
                      borderRight: '1px solid var(--iris-border-subtle)',
                      transform: active ? 'translateY(0)' : 'translateY(2px)',
                      boxShadow: active
                        ? `0 -2px 6px ${item.color}18, 0 0 0 1px var(--iris-border-subtle)`
                        : 'none',
                      zIndex: active ? 20 : 10,
                      paddingBottom: active ? '10px' : '8px',
                    }}
                    onMouseEnter={(e) => {
                      if (!active) {
                        e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)';
                        e.currentTarget.style.color = 'var(--text-primary)';
                        e.currentTarget.style.transform = 'translateY(0)';
                        e.currentTarget.style.zIndex = '25';
                      }
                    }}
                    onMouseLeave={(e) => {
                      if (!active) {
                        e.currentTarget.style.backgroundColor = 'var(--iris-bg-app)';
                        e.currentTarget.style.color = 'var(--text-secondary)';
                        e.currentTarget.style.transform = 'translateY(2px)';
                        e.currentTarget.style.zIndex = '10';
                      }
                    }}
                    aria-current={active ? 'page' : undefined}
                    title={item.label}
                  >
                    <span style={{ color: item.color, opacity: active ? 1 : 0.7 }}>{item.icon}</span>
                    {!iconOnly && (
                      <>
                        {/* Ноутбук и средние экраны: короткие названия (полные не помещаются) */}
                        <span className="hidden lg:inline-block min-[2120px]:hidden whitespace-nowrap">{item.shortLabel || item.label}</span>
                        {/* Широкий десктоп: полные названия */}
                        <span className="hidden min-[2120px]:inline-block whitespace-nowrap">{item.label}</span>
                      </>
                    )}
                    {iconOnly && (
                      <span className="hidden min-[2120px]:inline-block whitespace-nowrap">{item.label}</span>
                    )}
                  </Link>
                );
              })}
              {overflowNavItems.length > 0 && (
                <div className="relative shrink-0" ref={navMoreRef}>
                  <button
                    type="button"
                    onClick={() => setNavMoreOpen((v) => !v)}
                    className="group relative z-10 flex items-center gap-1.5 px-1.5 xl:px-2 py-1.5 text-[13px] font-medium transition-all duration-200"
                    style={{
                      color: 'var(--text-secondary)',
                      backgroundColor: 'var(--iris-bg-app)',
                      borderTopLeftRadius: '10px',
                      borderTopRightRadius: '10px',
                      borderBottom: '1px solid var(--iris-border-subtle)',
                      borderTop: '2px solid var(--iris-border-subtle)',
                      borderLeft: '1px solid var(--iris-border-subtle)',
                      borderRight: '1px solid var(--iris-border-subtle)',
                      transform: 'translateY(2px)',
                    }}
                    title="Остальные разделы"
                    aria-haspopup="menu"
                    aria-expanded={navMoreOpen}
                  >
                    <MoreHorizontal size={16} />
                    <span className="hidden lg:inline-block whitespace-nowrap">Ещё</span>
                    <ChevronDown size={12} className={navMoreOpen ? 'rotate-180 transition-transform' : 'transition-transform'} />
                  </button>
                  {navMoreOpen && (
                    <div
                      className="absolute right-0 top-full mt-1 w-56 rounded-xl border shadow-lg py-1 z-[70]"
                      style={{ background: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)', boxShadow: 'var(--iris-shadow-lg)' }}
                      role="menu"
                    >
                      {overflowNavItems.map((item) => (
                        <Link
                          key={`more-${item.to}`}
                          to={item.to}
                          onClick={() => setNavMoreOpen(false)}
                          className="flex items-center gap-2 px-3 py-2 text-sm transition-colors"
                          style={{ color: isActive(item.to) ? item.color : 'var(--text-primary)' }}
                          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
                          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                          role="menuitem"
                        >
                          <span style={{ color: item.color }}>{item.icon}</span>
                          <span className="truncate">{item.label}</span>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </nav>

            {/* Глобальный поиск */}
            <div className="relative w-full min-w-0 mb-1">
              <GlobalSearch />
            </div>
          </div>
          {/* Bottom border line */}
          <div className="h-px w-full" style={{ backgroundColor: 'var(--iris-border-subtle)' }} />
        </div>

        {/* ===== BREADCRUMBS ===== */}
        {location.pathname !== '/dashboard' && <Breadcrumbs />}
      </div>

      {/* ===== КОНТЕНТ ===== */}
      {meta?.features.demo_banner && (
        <div
          className="shrink-0 px-4 py-1.5 text-center text-xs font-medium"
          style={{ background: 'rgba(245, 158, 11, 0.12)', color: '#B45309', borderBottom: '1px solid rgba(245, 158, 11, 0.3)' }}
        >
          Демо-режим: все данные вымышленные, экспорт и внешние интеграции отключены
        </div>
      )}
      <main className="flex-auto overflow-y-auto overflow-x-hidden min-h-0">
        <Outlet />
      </main>

      {/* ===== МОДАЛКА ФИДБЕКА (prod-режим) ===== */}
      {showFeedback && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4"
          style={{ background: 'rgba(0,0,0,0.4)' }}
          onClick={() => setShowFeedback(false)}
        >
          <div
            className="w-full max-w-md rounded-xl border p-4"
            style={{ background: 'var(--iris-bg-surface)', borderColor: 'var(--iris-border-subtle)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-sm font-bold mb-2" style={{ color: 'var(--text-primary)' }}>
              Сообщить о проблеме
            </h3>
            <textarea
              value={feedbackText}
              onChange={(e) => setFeedbackText(e.target.value)}
              placeholder="Опишите проблему или предложение…"
              rows={4}
              className="w-full rounded-lg border px-3 py-2 text-sm outline-none resize-y"
              style={{
                background: 'var(--iris-bg-app)',
                borderColor: 'var(--iris-border-subtle)',
                color: 'var(--text-primary)',
              }}
            />

            {/* Скриншот */}
            {feedbackImage ? (
              <div className="mt-2 flex items-center gap-2 rounded-lg border px-3 py-2" style={{ borderColor: 'var(--iris-border-subtle)', background: 'var(--iris-bg-app)' }}>
                <img
                  src={URL.createObjectURL(feedbackImage)}
                  alt="Скриншот"
                  className="h-10 w-10 rounded object-cover"
                />
                <span className="flex-1 text-xs truncate" style={{ color: 'var(--text-secondary)' }}>
                  {feedbackImage.name}
                </span>
                <button
                  type="button"
                  onClick={() => setFeedbackImage(null)}
                  className="p-1 rounded"
                  style={{ color: 'var(--text-muted)' }}
                  title="Убрать изображение"
                >
                  <X size={14} />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => feedbackFileInputRef.current?.click()}
                className="mt-2 flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg font-medium"
                style={{
                  background: 'var(--iris-bg-hover)',
                  color: 'var(--text-secondary)',
                  border: '1px dashed var(--iris-border-subtle)',
                }}
              >
                <ImagePlus size={14} />
                Прикрепить скриншот
              </button>
            )}
            <input
              ref={feedbackFileInputRef}
              type="file"
              accept="image/*"
              onChange={onFeedbackImageSelect}
              className="hidden"
            />

            <div className="flex justify-end gap-2 mt-3">
              <button
                type="button"
                onClick={() => setShowFeedback(false)}
                className="px-3 py-1.5 rounded-lg text-sm"
                style={{ color: 'var(--text-secondary)' }}
              >
                Отмена
              </button>
              <button
                type="button"
                onClick={submitFeedback}
                disabled={feedbackSending || !feedbackText.trim()}
                className="px-3 py-1.5 rounded-lg text-sm font-medium disabled:opacity-50"
                style={{ background: '#3B82F6', color: '#fff' }}
              >
                {feedbackSending ? 'Отправка…' : 'Отправить'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
