import { Component, signal, OnInit } from "@angular/core";
import { CommonModule } from "@angular/common";
import { Router } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { HttpClient } from "@angular/common/http";
import { ShortPathPipe } from "../../../core/pipes/short-path.pipe";
import { TimeAgoPipe } from "../../../core/pipes/time-ago.pipe";

interface Session {
  id: string; title: string; status: string; tags: string[];
  total_tokens_out: number; working_directory: string;
  created_at: string; updated_at: string;
}

@Component({
  selector: "app-session-list",
  standalone: true,
  imports: [CommonModule, FormsModule, ShortPathPipe, TimeAgoPipe],
  template: `
<div class="session-list-page">
  <div class="page-header">
    <div class="header-left">
      <h1 class="page-title">Sessions</h1>
      <span class="session-count">{{ sessions().length }} sessions</span>
    </div>
    <button class="nf-btn primary" (click)="showCreate = true">
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M12 5v14M5 12h14"/></svg>
      New Session
    </button>
  </div>

  <div class="search-bar">
    <svg class="search-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/>
    </svg>
    <input class="search-input" type="text" [(ngModel)]="searchQuery" (ngModelChange)="onSearch()" placeholder="Search sessions..." />
  </div>

  <!-- Create modal -->
  <div class="modal-overlay" *ngIf="showCreate" (click)="showCreate = false">
    <div class="modal" (click)="$event.stopPropagation()">
      <div class="modal-header">
        <h2>New Session</h2>
        <button class="modal-close" (click)="showCreate = false">×</button>
      </div>
      <div class="modal-body">
        <div class="form-group">
          <label>Session Title</label>
          <input class="nf-input" type="text" [(ngModel)]="newTitle" placeholder="e.g., Refactor auth module" (keydown.enter)="createSession()" />
        </div>
        <div class="form-group">
          <label>Working Directory <span class="optional">(optional)</span></label>
          <input class="nf-input" type="text" [(ngModel)]="newDir" placeholder="/path/to/project" />
        </div>
      </div>
      <div class="modal-footer">
        <button class="nf-btn ghost" (click)="showCreate = false">Cancel</button>
        <button class="nf-btn primary" (click)="createSession()" [disabled]="!newTitle">Create Session</button>
      </div>
    </div>
  </div>

  <!-- Session grid -->
  <div class="sessions-grid" *ngIf="!loading()">
    <div class="session-card" *ngFor="let s of filteredSessions()" (click)="openSession(s.id)">
      <div class="session-card-header">
        <div class="session-status" [ngClass]="s.status"></div>
        <div class="session-title">{{ s.title }}</div>
        <div class="session-menu" (click)="$event.stopPropagation()">
          <button class="menu-btn" (click)="archiveSession(s.id)">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 8v13H3V8M1 3h22v5H1zM10 12h4"/>
            </svg>
          </button>
          <button class="menu-btn danger" (click)="deleteSession(s.id)">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M3 6h18M19 6l-1 14H6L5 6M10 11v6M14 11v6M9 6V4h6v2"/>
            </svg>
          </button>
        </div>
      </div>
      <div class="session-dir" *ngIf="s.working_directory">
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z"/></svg>
        {{ s.working_directory | shortPath }}
      </div>
      <div class="session-tags" *ngIf="s.tags?.length">
        <span class="tag" *ngFor="let t of s.tags">{{ t }}</span>
      </div>
      <div class="session-footer">
        <span class="token-count">{{ s.total_tokens_out | number }} tokens</span>
        <span class="session-date">{{ s.updated_at | timeAgo }}</span>
      </div>
    </div>

    <div class="empty-state" *ngIf="filteredSessions().length === 0 && !loading()">
      <div class="empty-icon">
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
          <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
        </svg>
      </div>
      <div class="empty-title">No sessions yet</div>
      <div class="empty-sub">Create your first session to start working with AI</div>
      <button class="nf-btn primary" (click)="showCreate = true">Create Session</button>
    </div>
  </div>

  <div class="loading-state" *ngIf="loading()">
    <span class="nf-spinner"></span>
    <span>Loading sessions...</span>
  </div>
</div>
  `,
  styles: [`
    .session-list-page { padding: 28px 32px; max-width: 1200px; }
    .page-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px; }
    .header-left { display: flex; align-items: center; gap: 12px; }
    .page-title { font-size: 22px; font-weight: 700; color: var(--nf-text-primary); margin: 0; }
    .session-count { font-size: 13px; color: var(--nf-text-muted); background: var(--nf-bg-elevated); padding: 3px 10px; border-radius: 20px; }

    .search-bar {
      position: relative; margin-bottom: 24px;
      .search-icon { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--nf-text-muted); }
      .search-input {
        width: 100%; max-width: 400px; padding: 9px 12px 9px 36px;
        background: var(--nf-bg-surface); color: var(--nf-text-primary);
        border: 1px solid var(--nf-border-strong); border-radius: var(--nf-radius-md);
        font-size: 13px; outline: none;
        &::placeholder { color: var(--nf-text-muted); }
        &:focus { border-color: var(--nf-primary); }
      }
    }

    .sessions-grid {
      display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px;
    }
    .session-card {
      background: var(--nf-bg-surface); border: 1px solid var(--nf-border);
      border-radius: var(--nf-radius-lg); padding: 18px;
      cursor: pointer; transition: all 0.2s ease; display: flex; flex-direction: column; gap: 10px;
      &:hover { border-color: var(--nf-border-strong); background: var(--nf-bg-elevated); transform: translateY(-1px); box-shadow: var(--nf-shadow-md); }
    }
    .session-card-header { display: flex; align-items: flex-start; gap: 10px; }
    .session-status {
      width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; margin-top: 5px;
      &.active { background: var(--nf-success); box-shadow: 0 0 6px var(--nf-success); }
      &.archived { background: var(--nf-text-muted); }
    }
    .session-title { flex: 1; font-size: 14px; font-weight: 600; color: var(--nf-text-primary); line-height: 1.4; }
    .session-menu { display: flex; gap: 4px; opacity: 0; transition: opacity 0.15s; }
    .session-card:hover .session-menu { opacity: 1; }
    .menu-btn {
      background: var(--nf-bg-hover); border: none; cursor: pointer; padding: 5px;
      color: var(--nf-text-muted); border-radius: 5px;
      &:hover { color: var(--nf-text-primary); background: var(--nf-bg-active); }
      &.danger:hover { color: var(--nf-error); background: var(--nf-error-dim); }
    }
    .session-dir { display: flex; align-items: center; gap: 5px; font-size: 11px; color: var(--nf-text-muted); font-family: var(--nf-font-mono); }
    .session-tags { display: flex; flex-wrap: wrap; gap: 4px; }
    .tag { font-size: 10px; padding: 2px 8px; border-radius: 20px; background: var(--nf-primary-dim); color: var(--nf-primary); font-weight: 600; }
    .session-footer { display: flex; justify-content: space-between; align-items: center; margin-top: 4px; }
    .token-count { font-size: 11px; color: var(--nf-text-muted); }
    .session-date { font-size: 11px; color: var(--nf-text-muted); }

    .empty-state {
      grid-column: 1/-1; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 12px;
      padding: 80px 20px; text-align: center;
      color: var(--nf-text-muted);
    }
    .empty-icon { opacity: 0.3; margin-bottom: 8px; }
    .empty-title { font-size: 18px; font-weight: 600; color: var(--nf-text-secondary); }
    .empty-sub { font-size: 13px; color: var(--nf-text-muted); margin-bottom: 8px; }

    .loading-state {
      display: flex; align-items: center; gap: 10px; justify-content: center;
      padding: 60px; color: var(--nf-text-muted);
    }

    /* Modal */
    .modal-overlay {
      position: fixed; inset: 0; background: var(--nf-overlay);
      display: flex; align-items: center; justify-content: center; z-index: 1000;
      backdrop-filter: blur(4px);
    }
    .modal {
      background: var(--nf-bg-surface); border: 1px solid var(--nf-border-strong);
      border-radius: var(--nf-radius-xl); width: 440px; box-shadow: var(--nf-shadow-lg);
    }
    .modal-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 20px 24px; border-bottom: 1px solid var(--nf-border);
      h2 { margin: 0; font-size: 16px; font-weight: 700; }
    }
    .modal-close {
      background: none; border: none; font-size: 20px; cursor: pointer;
      color: var(--nf-text-muted); width: 28px; height: 28px;
      display: flex; align-items: center; justify-content: center;
      border-radius: 6px;
      &:hover { background: var(--nf-bg-hover); color: var(--nf-text-primary); }
    }
    .modal-body { padding: 20px 24px; display: flex; flex-direction: column; gap: 16px; }
    .form-group { display: flex; flex-direction: column; gap: 6px; }
    label { font-size: 12px; font-weight: 600; color: var(--nf-text-secondary); }
    .optional { font-weight: 400; color: var(--nf-text-muted); }
    .modal-footer {
      padding: 16px 24px; border-top: 1px solid var(--nf-border);
      display: flex; justify-content: flex-end; gap: 10px;
    }
  `]
})
export class SessionListComponent implements OnInit {
  sessions = signal<Session[]>([]);
  filteredSessions = signal<Session[]>([]);
  loading = signal(true);
  showCreate = false;
  searchQuery = "";
  newTitle = "";
  newDir = "";

  constructor(private http: HttpClient, private router: Router) {}

  ngOnInit() { this.loadSessions(); }

  loadSessions() {
    this.loading.set(true);
    this.http.get<any>("/api/sessions?limit=100").subscribe({
      next: (res) => {
        this.sessions.set(res.items || []);
        this.filteredSessions.set(res.items || []);
        this.loading.set(false);
      },
      error: () => this.loading.set(false)
    });
  }

  onSearch() {
    const q = this.searchQuery.toLowerCase();
    this.filteredSessions.set(
      q ? this.sessions().filter(s => s.title.toLowerCase().includes(q)) : this.sessions()
    );
  }

  createSession() {
    if (!this.newTitle) return;
    this.http.post<Session>("/api/sessions", {
      title: this.newTitle,
      working_directory: this.newDir || null
    }).subscribe(s => {
      this.showCreate = false;
      this.newTitle = "";
      this.newDir = "";
      this.router.navigate(["/sessions", s.id]);
    });
  }

  openSession(id: string) { this.router.navigate(["/sessions", id]); }

  archiveSession(id: string) {
    this.http.put(`/api/sessions/${id}`, { status: "archived" }).subscribe(() => this.loadSessions());
  }

  deleteSession(id: string) {
    if (!confirm("Delete this session?")) return;
    this.http.delete(`/api/sessions/${id}`).subscribe(() => this.loadSessions());
  }
}
