import type { ReactNode } from 'react';

export interface PageTab<T extends string> {
  key: T;
  label: string;
  shortLabel?: string;
  icon?: ReactNode;
  count?: number;
  color?: string;
}

interface PageTabsProps<T extends string> {
  tabs: PageTab<T>[];
  active: T;
  onChange: (tab: T) => void;
  color?: string;
  className?: string;
  size?: 'sm' | 'md';
}

function hexToRgba(hex: string, alpha: number) {
  const sanitized = hex.replace('#', '');
  const bigint = parseInt(sanitized, 16);
  const r = (bigint >> 16) & 255;
  const g = (bigint >> 8) & 255;
  const b = bigint & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/**
 * Единый компонент таб-навигации для страниц.
 * Округлые вкладки с цветной обводкой в активном состоянии.
 *
 * @example
 * <PageTabs
 *   tabs={[
 *     { key: 'registry', label: 'Реестр', icon: <FileText size={16} />, color: '#4F7A4C' },
 *     { key: 'workflow', label: 'Документооборот', icon: <GitBranch size={16} />, color: '#D4AF37' },
 *   ]}
 *   active={tab}
 *   onChange={setTab}
 * />
 */
export function PageTabs<T extends string>({
  tabs,
  active,
  onChange,
  color = '#4F7A4C',
  className = '',
  size = 'md',
}: PageTabsProps<T>) {
  const sizeClasses = size === 'sm' ? 'px-2.5 py-1 text-xs' : 'px-3 py-1.5 text-xs';

  return (
    <div className={`flex items-center gap-1 flex-wrap ${className}`}>
      {tabs.map((tab) => {
        const isActive = active === tab.key;
        const label = tab.count !== undefined ? `${tab.label} (${tab.count})` : tab.label;
        const shortLabel = tab.count !== undefined && tab.shortLabel
          ? `${tab.shortLabel} (${tab.count})`
          : tab.shortLabel;
        const tabColor = tab.color ?? color;
        const softBg = hexToRgba(tabColor, 0.15);
        const softGlow = hexToRgba(tabColor, 0.25);
        return (
          <button
            key={tab.key}
            onClick={() => onChange(tab.key)}
            className={`${sizeClasses} font-medium rounded-lg transition-all flex items-center gap-1.5`}
            style={{
              color: isActive ? tabColor : 'var(--text-secondary)',
              backgroundColor: isActive ? softBg : 'var(--bg-surface-2)',
              border: isActive ? `2px solid ${tabColor}` : '2px solid transparent',
              boxShadow: isActive ? `0 0 8px ${softGlow}` : 'none',
            }}
          >
            {tab.icon}
            {shortLabel ? (
              <>
                <span className="hidden lg:inline-block 2xl:hidden">{shortLabel}</span>
                <span className="hidden 2xl:inline-block">{label}</span>
              </>
            ) : (
              <span className="hidden sm:inline-block">{label}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}
