import { Injectable, computed, effect, signal } from '@angular/core';

export type ThemeMode = 'dark' | 'light' | 'system';
export type ResolvedTheme = 'dark' | 'light';

const STORAGE_KEY = 'nf-theme';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  /** User preference: dark, light, or follow OS. */
  mode = signal<ThemeMode>(this.readStoredMode());

  /** Resolved theme applied to the document. */
  resolved = computed<ResolvedTheme>(() => {
    const mode = this.mode();
    if (mode === 'system') {
      return this.systemPrefersDark() ? 'dark' : 'light';
    }
    return mode;
  });

  private mediaQuery = typeof window !== 'undefined'
    ? window.matchMedia('(prefers-color-scheme: dark)')
    : null;

  constructor() {
    effect(() => this.apply(this.resolved()));
    this.mediaQuery?.addEventListener('change', () => {
      if (this.mode() === 'system') {
        this.apply(this.resolved());
      }
    });
  }

  setMode(mode: ThemeMode): void {
    this.mode.set(mode);
    localStorage.setItem(STORAGE_KEY, mode);
  }

  toggle(): void {
    this.setMode(this.resolved() === 'dark' ? 'light' : 'dark');
  }

  private apply(theme: ResolvedTheme): void {
    document.documentElement.setAttribute('data-theme', theme);
  }

  private readStoredMode(): ThemeMode {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === 'light' || stored === 'dark' || stored === 'system') {
      return stored;
    }
    return 'dark';
  }

  private systemPrefersDark(): boolean {
    return this.mediaQuery?.matches ?? false;
  }
}
