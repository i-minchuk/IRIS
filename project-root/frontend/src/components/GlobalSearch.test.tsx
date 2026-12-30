import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import GlobalSearch from './GlobalSearch';
import { useGlobalSearchStore } from '@/stores/globalSearchStore';

vi.mock('@/shared/api/client', () => ({
  default: { get: vi.fn().mockResolvedValue({ data: { query: '', items: [] } }) },
}));

function renderSearch() {
  return render(
    <MemoryRouter>
      <GlobalSearch />
    </MemoryRouter>,
  );
}

describe('GlobalSearch (поиск по всей программе)', () => {
  beforeEach(() => {
    localStorage.clear();
    useGlobalSearchStore.getState().reset();
  });

  it('рендерит поле-кнопку глобального поиска', () => {
    renderSearch();
    expect(screen.getByTitle('Глобальный поиск по всей программе (Ctrl+K)')).toBeInTheDocument();
    expect(screen.getByText('Поиск по всей программе…')).toBeInTheDocument();
  });

  it('не показывает выбор области поиска', () => {
    renderSearch();
    expect(screen.queryByText('Текущая вкладка')).not.toBeInTheDocument();
    expect(screen.queryByText('Вкладка')).not.toBeInTheDocument();
  });

  it('открывает окно поиска по клику', () => {
    renderSearch();
    fireEvent.click(screen.getByTitle('Глобальный поиск по всей программе (Ctrl+K)'));
    expect(screen.getByRole('dialog', { name: 'Поиск по всей программе' })).toBeInTheDocument();
    expect(screen.getByLabelText('Строка глобального поиска')).toBeInTheDocument();
  });

  it('открывает окно поиска по Ctrl+K', () => {
    renderSearch();
    fireEvent.keyDown(document, { key: 'k', ctrlKey: true });
    expect(screen.getByRole('dialog', { name: 'Поиск по всей программе' })).toBeInTheDocument();
  });

  it('обновляет запрос при вводе', () => {
    renderSearch();
    fireEvent.click(screen.getByTitle('Глобальный поиск по всей программе (Ctrl+K)'));
    const input = screen.getByLabelText('Строка глобального поиска');
    fireEvent.change(input, { target: { value: 'документ' } });
    expect(useGlobalSearchStore.getState().query).toBe('документ');
  });

  it('закрывает окно и очищает запрос по Escape', () => {
    renderSearch();
    fireEvent.click(screen.getByTitle('Глобальный поиск по всей программе (Ctrl+K)'));
    fireEvent.change(screen.getByLabelText('Строка глобального поиска'), { target: { value: 'тест' } });
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(useGlobalSearchStore.getState().query).toBe('');
  });

  it('показывает подсказку при пустом запросе', () => {
    renderSearch();
    fireEvent.click(screen.getByTitle('Глобальный поиск по всей программе (Ctrl+K)'));
    expect(screen.getByText(/Единый поиск по всем разделам/)).toBeInTheDocument();
  });
});
