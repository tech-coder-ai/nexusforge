import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ToastService } from '../../services/toast.service';

@Component({
  selector: 'app-toasts',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="toast-stack">
      <div class="toast" *ngFor="let t of toastSvc.toasts()" [class]="'toast toast-' + t.kind"
           (click)="toastSvc.dismiss(t.id)">
        <span class="toast-icon">{{ icon(t.kind) }}</span>
        <span class="toast-msg">{{ t.message }}</span>
        <span class="toast-close">✕</span>
      </div>
    </div>
  `,
  styles: [`
    .toast-stack {
      position: fixed; bottom: 20px; right: 20px;
      display: flex; flex-direction: column; gap: 8px;
      z-index: 9999; max-width: 380px;
    }
    .toast {
      display: flex; align-items: center; gap: 10px;
      padding: 12px 14px; border-radius: 10px;
      background: var(--nf-bg-surface, #0e1420);
      border: 1px solid var(--nf-border, rgba(255,255,255,0.08));
      color: var(--nf-text-primary, #e2e8f0); font-size: 13px;
      cursor: pointer; animation: toast-in 0.25s ease;
      box-shadow: var(--nf-shadow-md);
    }
    .toast-success { border-left: 3px solid #22d36e; }
    .toast-error { border-left: 3px solid #f87171; }
    .toast-warning { border-left: 3px solid #fbbf24; }
    .toast-info { border-left: 3px solid #5b6cf6; }
    .toast-icon { font-size: 14px; }
    .toast-msg { flex: 1; line-height: 1.4; }
    .toast-close { color: var(--text-muted, #64748b); font-size: 11px; }
    @keyframes toast-in { from { transform: translateX(30px); opacity: 0; } to { transform: none; opacity: 1; } }
  `]
})
export class ToastsComponent {
  constructor(public toastSvc: ToastService) {}
  icon(kind: string): string {
    const map: Record<string, string> = { success: '✓', error: '✗', warning: '⚠', info: 'ℹ' };
    return map[kind] || 'ℹ';
  }
}
