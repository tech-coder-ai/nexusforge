import { Component, signal, computed } from '@angular/core';
import { RouterOutlet, RouterLink, RouterLinkActive, Router } from '@angular/router';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { AuthService } from '../../core/services/auth.service';
import { ThemeService } from '../../core/services/theme.service';

interface NavItem {
  icon: string; label: string; route: string; badge?: number;
}

@Component({
  selector: 'app-main-layout',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive, CommonModule],
  template: `
<div class="layout">
  <!-- Sidebar -->
  <aside class="sidebar" [class.collapsed]="sidebarCollapsed()">
    <div class="sidebar-header">
      <div class="logo">
        <div class="logo-icon">N</div>
        <span class="logo-text" *ngIf="!sidebarCollapsed()">NexusForge</span>
      </div>
      <button class="collapse-btn" (click)="toggleSidebar()" title="Toggle sidebar">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 12h18M3 6h18M3 18h18"/>
        </svg>
      </button>
    </div>

    <nav class="sidebar-nav">
      <button class="new-session-btn" routerLink="/sessions" (click)="newSession()" title="New Session">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M12 5v14M5 12h14"/></svg>
        <span *ngIf="!sidebarCollapsed()">New Session</span>
      </button>

      <div class="nav-section" *ngIf="!sidebarCollapsed()">
        <div class="nav-section-label">Navigation</div>
      </div>

      <a *ngFor="let item of navItems" [routerLink]="item.route" routerLinkActive="active" class="nav-item" [title]="item.label">
        <span class="nav-icon" [innerHTML]="item.icon"></span>
        <span class="nav-label" *ngIf="!sidebarCollapsed()">{{item.label}}</span>
        <span class="nav-badge" *ngIf="item.badge && !sidebarCollapsed()">{{item.badge}}</span>
      </a>

      <div class="sidebar-spacer"></div>

      <div class="nav-section" *ngIf="!sidebarCollapsed()">
        <div class="nav-section-label">System</div>
      </div>
      <a routerLink="/settings" routerLinkActive="active" class="nav-item" title="Settings">
        <span class="nav-icon">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M12 15a3 3 0 100-6 3 3 0 000 6z"/>
            <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z"/>
          </svg>
        </span>
        <span class="nav-label" *ngIf="!sidebarCollapsed()">Settings</span>
      </a>
    </nav>

    <!-- User profile -->
    <div class="sidebar-user" *ngIf="!sidebarCollapsed()">
      <div class="user-avatar">{{userInitials()}}</div>
      <div class="user-info">
        <div class="user-name">{{auth.currentUser()?.username || 'User'}}</div>
        <div class="user-role">{{auth.currentUser()?.role || 'developer'}}</div>
      </div>
      <button class="logout-btn" (click)="auth.logout()" title="Logout">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9"/>
        </svg>
      </button>
    </div>
  </aside>

  <!-- Main content -->
  <div class="main-wrapper">
    <header class="topbar">
      <div class="topbar-left">
        <div class="breadcrumb">
          <span class="breadcrumb-text">{{currentPageTitle()}}</span>
        </div>
      </div>
      <div class="topbar-right">
        <button class="theme-btn" (click)="theme.toggle()" [title]="theme.resolved() === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'">
          <svg *ngIf="theme.resolved() === 'dark'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>
          </svg>
          <svg *ngIf="theme.resolved() === 'light'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/>
          </svg>
        </button>
        <div class="status-dot" title="Connected"></div>
        <div class="system-badge">
          <span class="badge-dot"></span> System Online
        </div>
      </div>
    </header>
    <main class="content">
      <router-outlet />
    </main>
  </div>
</div>
  `,
  styles: [`
    .layout { display: flex; height: 100vh; overflow: hidden; }

    .sidebar {
      width: var(--nf-sidebar-width); min-width: var(--nf-sidebar-width);
      background: var(--nf-bg-surface);
      border-right: 1px solid var(--nf-border);
      display: flex; flex-direction: column;
      transition: width 0.2s ease, min-width 0.2s ease;
      overflow: hidden;
    }
    .sidebar.collapsed { width: 60px; min-width: 60px; }

    .sidebar-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 16px 14px; border-bottom: 1px solid var(--nf-border);
      height: var(--nf-header-height);
    }
    .logo { display: flex; align-items: center; gap: 10px; }
    .logo-icon {
      width: 30px; height: 30px; border-radius: 8px;
      background: linear-gradient(135deg, var(--nf-primary) 0%, #8b5cf6 100%);
      display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 14px; color: white; flex-shrink: 0;
      box-shadow: 0 0 16px rgba(91,108,246,0.4);
    }
    .logo-text { font-weight: 700; font-size: 15px; color: var(--nf-text-primary); white-space: nowrap; }
    .collapse-btn {
      background: none; border: none; cursor: pointer; padding: 6px;
      color: var(--nf-text-muted); border-radius: 6px;
      transition: all 0.15s;
      &:hover { color: var(--nf-text-primary); background: var(--nf-bg-hover); }
    }

    .sidebar-nav { flex: 1; padding: 12px 10px; display: flex; flex-direction: column; gap: 2px; overflow-y: auto; }

    .new-session-btn {
      display: flex; align-items: center; gap: 8px;
      width: 100%; padding: 9px 12px; margin-bottom: 8px;
      background: var(--nf-primary); color: white; border: none;
      border-radius: var(--nf-radius-md); cursor: pointer; font-size: 13px; font-weight: 600;
      transition: all 0.15s; white-space: nowrap; justify-content: center;
      &:hover { background: var(--nf-primary-hover); box-shadow: 0 4px 12px rgba(91,108,246,0.35); }
    }

    .nav-section { padding: 8px 8px 4px; }
    .nav-section-label { font-size: 10px; font-weight: 600; color: var(--nf-text-muted); text-transform: uppercase; letter-spacing: 0.08em; }

    .nav-item {
      display: flex; align-items: center; gap: 10px;
      padding: 9px 12px; border-radius: var(--nf-radius-sm);
      color: var(--nf-text-secondary); text-decoration: none; font-size: 13px; font-weight: 500;
      transition: all 0.15s; white-space: nowrap; position: relative;
      &:hover { color: var(--nf-text-primary); background: var(--nf-bg-hover); }
      &.active { color: var(--nf-primary); background: var(--nf-primary-dim); }
    }
    .nav-icon { display: flex; align-items: center; flex-shrink: 0; }
    .nav-badge {
      margin-left: auto; background: var(--nf-primary-dim); color: var(--nf-primary);
      padding: 1px 6px; border-radius: 10px; font-size: 10px; font-weight: 700;
    }
    .sidebar-spacer { flex: 1; }

    .sidebar-user {
      padding: 12px 14px; border-top: 1px solid var(--nf-border);
      display: flex; align-items: center; gap: 10px;
    }
    .user-avatar {
      width: 32px; height: 32px; border-radius: 8px; flex-shrink: 0;
      background: linear-gradient(135deg, #7c3aed, #2563eb);
      display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 12px; color: white;
    }
    .user-info { flex: 1; min-width: 0; }
    .user-name { font-size: 13px; font-weight: 600; color: var(--nf-text-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .user-role { font-size: 11px; color: var(--nf-text-muted); text-transform: capitalize; }
    .logout-btn {
      background: none; border: none; cursor: pointer; padding: 6px;
      color: var(--nf-text-muted); border-radius: 6px; flex-shrink: 0;
      &:hover { color: var(--nf-error); background: var(--nf-error-dim); }
    }

    .main-wrapper { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    .topbar {
      height: var(--nf-header-height); background: var(--nf-bg-surface);
      border-bottom: 1px solid var(--nf-border);
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 24px; flex-shrink: 0;
    }
    .breadcrumb-text { font-size: 15px; font-weight: 600; color: var(--nf-text-primary); }
    .topbar-right { display: flex; align-items: center; gap: 12px; }
    .theme-btn {
      display: flex; align-items: center; justify-content: center;
      width: 32px; height: 32px; border-radius: 8px;
      background: var(--nf-bg-hover); border: 1px solid var(--nf-border);
      color: var(--nf-text-secondary); cursor: pointer;
      transition: all 0.15s;
      &:hover { color: var(--nf-text-primary); border-color: var(--nf-border-strong); }
    }
    .system-badge {
      display: flex; align-items: center; gap: 6px;
      font-size: 11px; color: var(--nf-success);
      background: var(--nf-success-dim);
      padding: 4px 10px; border-radius: 20px;
    }
    .badge-dot {
      width: 6px; height: 6px; border-radius: 50%; background: var(--nf-success);
      animation: pulse 2s ease-in-out infinite;
    }
    .status-dot {
      width: 8px; height: 8px; border-radius: 50%;
      background: var(--nf-success);
      box-shadow: 0 0 8px var(--nf-success);
    }
    .content { flex: 1; overflow-y: auto; background: var(--nf-bg-base); }

    @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
  `]
})
export class MainLayoutComponent {
  sidebarCollapsed = signal(false);

  navItems: NavItem[] = [
    {
      icon: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>`,
      label: 'Sessions', route: '/sessions'
    },
    {
      icon: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M18 20V10M12 20V4M6 20v-6"/></svg>`,
      label: 'Analytics', route: '/analytics'
    },
  ];

  constructor(public auth: AuthService, public theme: ThemeService, private router: Router) {}

  userInitials = computed(() => {
    const u = this.auth.currentUser();
    return u ? u.username.slice(0, 2).toUpperCase() : 'NF';
  });

  currentPageTitle = computed(() => {
    const url = this.router.url;
    if (url.includes('/sessions')) return 'Sessions';
    if (url.includes('/analytics')) return 'Analytics';
    if (url.includes('/settings')) return 'Settings';
    return 'NexusForge';
  });

  toggleSidebar() { this.sidebarCollapsed.update(v => !v); }

  newSession() {
    // Navigate to sessions and trigger new session modal
    this.router.navigate(['/sessions']);
  }
}
