import { Injectable, signal } from '@angular/core';

export interface Toast {
  id: number;
  kind: 'success' | 'error' | 'info' | 'warning';
  message: string;
}

@Injectable({ providedIn: 'root' })
export class ToastService {
  toasts = signal<Toast[]>([]);
  private counter = 0;

  show(kind: Toast['kind'], message: string, ttlMs = 4000) {
    const toast: Toast = { id: ++this.counter, kind, message };
    this.toasts.update(t => [...t, toast]);
    setTimeout(() => this.dismiss(toast.id), ttlMs);
  }

  success(msg: string) { this.show('success', msg); }
  error(msg: string) { this.show('error', msg, 6000); }
  info(msg: string) { this.show('info', msg); }
  warning(msg: string) { this.show('warning', msg, 5000); }

  dismiss(id: number) {
    this.toasts.update(t => t.filter(x => x.id !== id));
  }
}
