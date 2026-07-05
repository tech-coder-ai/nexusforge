import { Component, signal } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import { Router } from "@angular/router";
import { AuthService } from "../../../core/services/auth.service";

@Component({
  selector: "app-login",
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
<div class="login-page">
  <div class="login-bg">
    <div class="grid-pattern"></div>
    <div class="glow-1"></div>
    <div class="glow-2"></div>
  </div>
  
  <div class="login-card">
    <div class="login-logo">
      <div class="logo-mark">N</div>
      <div class="logo-info">
        <div class="logo-name">NexusForge</div>
        <div class="logo-sub">Enterprise AI Agent Platform</div>
      </div>
    </div>

    <div class="login-form">
      <div class="form-group">
        <label>Username</label>
        <input class="nf-input" type="text" [(ngModel)]="username" placeholder="Enter username" (keydown.enter)="doLogin()" />
      </div>
      <div class="form-group">
        <label>Password</label>
        <input class="nf-input" type="password" [(ngModel)]="password" placeholder="Enter password" (keydown.enter)="doLogin()" />
      </div>

      <div class="error-msg" *ngIf="error()">{{ error() }}</div>

      <button class="nf-btn primary login-btn" (click)="doLogin()" [disabled]="loading()">
        <span class="nf-spinner" *ngIf="loading()"></span>
        <span *ngIf="!loading()">Sign In</span>
        <span *ngIf="loading()">Authenticating...</span>
      </button>
    </div>

    <div class="login-footer">
      <div class="version-badge">v1.0.0</div>
      <div class="footer-links">
        <span class="footer-link">Self-hosted</span>
        <span class="separator">·</span>
        <span class="footer-link">Enterprise</span>
      </div>
    </div>
  </div>
</div>
  `,
  styles: [`
    .login-page {
      min-height: 100vh; display: flex; align-items: center; justify-content: center;
      position: relative; overflow: hidden; background: var(--nf-bg-base);
    }
    .login-bg { position: absolute; inset: 0; z-index: 0; }
    .grid-pattern {
      position: absolute; inset: 0;
      background-image: linear-gradient(var(--nf-border) 1px, transparent 1px),
        linear-gradient(90deg, var(--nf-border) 1px, transparent 1px);
      background-size: 40px 40px;
      mask-image: radial-gradient(ellipse 80% 80% at 50% 50%, black 0%, transparent 100%);
    }
    .glow-1 {
      position: absolute; top: -20%; left: 20%;
      width: 600px; height: 600px; border-radius: 50%;
      background: radial-gradient(circle, rgba(91,108,246,0.12) 0%, transparent 70%);
    }
    .glow-2 {
      position: absolute; bottom: -20%; right: 15%;
      width: 500px; height: 500px; border-radius: 50%;
      background: radial-gradient(circle, rgba(34,211,238,0.08) 0%, transparent 70%);
    }

    .login-card {
      position: relative; z-index: 1;
      width: 380px; padding: 40px;
      background: var(--nf-bg-surface);
      border: 1px solid var(--nf-border-strong);
      border-radius: var(--nf-radius-xl);
      box-shadow: var(--nf-shadow-lg), 0 0 80px rgba(91,108,246,0.1);
    }

    .login-logo {
      display: flex; align-items: center; gap: 14px; margin-bottom: 36px;
    }
    .logo-mark {
      width: 48px; height: 48px; border-radius: 14px;
      background: linear-gradient(135deg, var(--nf-primary) 0%, #8b5cf6 100%);
      display: flex; align-items: center; justify-content: center;
      font-weight: 800; font-size: 22px; color: white;
      box-shadow: 0 0 30px rgba(91,108,246,0.5);
    }
    .logo-name { font-size: 20px; font-weight: 700; color: var(--nf-text-primary); }
    .logo-sub { font-size: 11px; color: var(--nf-text-muted); }

    .login-form { display: flex; flex-direction: column; gap: 16px; }

    .form-group { display: flex; flex-direction: column; gap: 6px; }
    label { font-size: 12px; font-weight: 600; color: var(--nf-text-secondary); }

    .error-msg {
      background: var(--nf-error-dim); color: var(--nf-error);
      border: 1px solid rgba(239,68,68,0.2);
      padding: 10px 14px; border-radius: var(--nf-radius-sm);
      font-size: 13px;
    }

    .login-btn {
      width: 100%; justify-content: center; padding: 11px;
      font-size: 14px; margin-top: 4px;
      box-shadow: 0 4px 16px rgba(91,108,246,0.35);
    }

    .login-footer {
      margin-top: 24px; padding-top: 20px; border-top: 1px solid var(--nf-border);
      display: flex; align-items: center; justify-content: space-between;
    }
    .version-badge {
      font-size: 11px; color: var(--nf-text-muted);
      background: var(--nf-bg-elevated); padding: 3px 8px; border-radius: 20px;
    }
    .footer-links { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--nf-text-muted); }
    .separator { color: var(--nf-border-strong); }
  `]
})
export class LoginComponent {
  username = "";
  password = "";
  error = signal<string | null>(null);
  loading = signal(false);

  constructor(private auth: AuthService, private router: Router) {}

  doLogin() {
    if (!this.username || !this.password) return;
    this.loading.set(true);
    this.error.set(null);
    this.auth.login(this.username, this.password).subscribe({
      next: () => this.router.navigate(["/"]),
      error: (e) => {
        this.error.set(e?.error?.detail || "Login failed. Check your credentials.");
        this.loading.set(false);
      }
    });
  }
}
