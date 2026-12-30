import { create } from 'zustand';

export interface GlobalSearchState {
  activeTab: string | null;
  query: string;
  setActiveTab: (activeTab: string | null) => void;
  setQuery: (query: string) => void;
  reset: () => void;
}

export const useGlobalSearchStore = create<GlobalSearchState>((set) => ({
  activeTab: null,
  query: '',
  setActiveTab: (activeTab) => set({ activeTab }),
  setQuery: (query) => set({ query }),
  reset: () => set({ activeTab: null, query: '' }),
}));
