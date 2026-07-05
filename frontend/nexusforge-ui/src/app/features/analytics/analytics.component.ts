import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';

interface OverviewStats {
  total_sessions: number;
  active_sessions: number;
  total_messages: number;
  total_tokens: number;
  total_cost_usd: number;
  sessions_today: number;
  messages_today: number;
}

interface ActivityPoint {
  date: string;
  sessions: number;
  messages: number;
  tokens: number;
}

interface AuditEntry {
  id: string;
  user?: { username: string };
  action: string;
  resource_type: string;
  resource_id?: string;
  details?: any;
  ip_address?: string;
  created_at: string;
}

@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="analytics-root">
      <div class="analytics-header">
        <h1 class="page-title">Analytics</h1>
        <div class="range-pills">
          <button *ngFor="let r of ranges" class="range-pill" [class.active]="range === r.value" (click)="setRange(r.value)">
            {{ r.label }}
          </button>
        </div>
      </div>

      <!-- Stat cards -->
      <div class="stats-grid">
        <div class="stat-card" *ngFor="let s of statCards()">
          <div class="stat-icon" [style.color]="s.color">{{ s.icon }}</div>
          <div class="stat-body">
            <div class="stat-value">{{ s.value }}</div>
            <div class="stat-label">{{ s.label }}</div>
            <div class="stat-sub" *ngIf="s.sub">{{ s.sub }}</div>
          </div>
        </div>
      </div>

      <!-- Activity chart (SVG bar chart) -->
      <div class="chart-card" *ngIf="activity().length">
        <div class="chart-title">Daily Activity</div>
        <div class="chart-legend">
          <span class="legend-item messages">Messages</span>
          <span class="legend-item tokens">Tokens (÷100)</span>
        </div>
        <div class="chart-wrap">
          <svg [attr.viewBox]="'0 0 ' + chartW + ' ' + chartH" class="chart-svg">
            <!-- Grid lines -->
            <line *ngFor="let y of gridLines" [attr.x1]="paddingL" [attr.x2]="chartW - paddingR"
              [attr.y1]="y" [attr.y2]="y" stroke="var(--border)" stroke-width="1"/>
            <!-- Bars -->
            <g *ngFor="let pt of activity(); let i = index">
              <!-- Messages bar -->
              <rect
                [attr.x]="barX(i)" [attr.y]="barY(pt.messages, maxMessages)"
                [attr.width]="barW * 0.45" [attr.height]="barHeight(pt.messages, maxMessages)"
                fill="var(--primary)" rx="2" opacity="0.85"/>
              <!-- Tokens bar (÷100) -->
              <rect
                [attr.x]="barX(i) + barW * 0.5" [attr.y]="barY(pt.tokens / 100, maxTokensScaled)"
                [attr.width]="barW * 0.45" [attr.height]="barHeight(pt.tokens / 100, maxTokensScaled)"
                fill="var(--accent)" rx="2" opacity="0.75"/>
              <!-- X label -->
              <text [attr.x]="barX(i) + barW / 2" [attr.y]="chartH - paddingB + 14"
                text-anchor="middle" font-size="10" fill="var(--text-muted)">
                {{ shortDate(pt.date) }}
              </text>
            </g>
          </svg>
        </div>
      </div>

      <!-- Audit log -->
      <div class="audit-card">
        <div class="audit-head">
          <div class="chart-title">Audit Log</div>
          <div class="audit-count">{{ auditEntries().length }} entries</div>
        </div>
        <div class="audit-table-wrap">
          <table class="audit-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>User</th>
                <th>Action</th>
                <th>Resource</th>
                <th>IP</th>
              </tr>
            </thead>
            <tbody>
              <tr *ngFor="let e of auditEntries()">
                <td class="td-time">{{ formatTime(e.created_at) }}</td>
                <td class="td-user">{{ e.user?.username || 'system' }}</td>
                <td><span class="action-badge" [class]="actionClass(e.action)">{{ e.action }}</span></td>
                <td class="td-resource">{{ e.resource_type }}<span class="res-id" *ngIf="e.resource_id"> #{{ e.resource_id.slice(0,8) }}</span></td>
                <td class="td-ip">{{ e.ip_address || '—' }}</td>
              </tr>
              <tr *ngIf="auditEntries().length === 0">
                <td colspan="5" class="empty-row">No audit entries found</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="audit-footer">
          <button class="page-btn" [disabled]="auditPage === 0" (click)="prevPage()">← Prev</button>
          <span class="page-info">Page {{ auditPage + 1 }}</span>
          <button class="page-btn" [disabled]="auditEntries().length < auditPageSize" (click)="nextPage()">Next →</button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .analytics-root { padding: 28px; }
    .analytics-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px; flex-wrap: wrap; gap: 12px; }
    .page-title { font-size: 22px; font-weight: 700; color: var(--text); margin: 0; }
    .range-pills { display: flex; gap: 4px; }
    .range-pill {
      padding: 5px 14px;
      border-radius: 20px;
      border: 1px solid var(--border);
      background: none;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s;
    }
    .range-pill:hover { color: var(--text); }
    .range-pill.active { background: var(--primary); color: #fff; border-color: transparent; }

    /* Stats grid */
    .stats-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 14px; margin-bottom: 24px; }
    .stat-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      display: flex;
      gap: 12px;
      align-items: flex-start;
    }
    .stat-icon { font-size: 22px; flex-shrink: 0; }
    .stat-value { font-size: 22px; font-weight: 700; color: var(--text); line-height: 1; }
    .stat-label { font-size: 12px; color: var(--text-muted); margin-top: 3px; }
    .stat-sub { font-size: 11px; color: var(--accent); margin-top: 2px; }

    /* Chart */
    .chart-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px;
      margin-bottom: 20px;
    }
    .chart-title { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 8px; }
    .chart-legend { display: flex; gap: 16px; margin-bottom: 12px; }
    .legend-item { font-size: 12px; color: var(--text-muted); display: flex; align-items: center; gap: 5px; }
    .legend-item::before { content: ''; width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
    .legend-item.messages::before { background: var(--primary); }
    .legend-item.tokens::before { background: var(--accent); }
    .chart-wrap { overflow-x: auto; }
    .chart-svg { width: 100%; min-width: 400px; }

    /* Audit */
    .audit-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
    }
    .audit-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--border); }
    .audit-count { font-size: 12px; color: var(--text-muted); }
    .audit-table-wrap { overflow-x: auto; }
    .audit-table { width: 100%; border-collapse: collapse; font-size: 13px; }
    .audit-table th {
      padding: 10px 16px;
      text-align: left;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--text-muted);
      border-bottom: 1px solid var(--border);
    }
    .audit-table td { padding: 10px 16px; border-bottom: 1px solid rgba(255,255,255,0.04); }
    .audit-table tr:last-child td { border-bottom: none; }
    .audit-table tr:hover td { background: var(--bg-hover); }
    .td-time { font-family: monospace; font-size: 12px; color: var(--text-muted); white-space: nowrap; }
    .td-user { font-weight: 500; color: var(--text); }
    .action-badge {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 4px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.3px;
    }
    .action-create { background: rgba(34,211,110,0.12); color: #22d36e; }
    .action-delete { background: rgba(248,113,113,0.12); color: #f87171; }
    .action-update { background: rgba(251,191,36,0.12); color: #fbbf24; }
    .action-login { background: rgba(91,108,246,0.12); color: #5b6cf6; }
    .action-default { background: var(--bg-base); color: var(--text-muted); }
    .td-resource { color: var(--text-muted); }
    .res-id { opacity: 0.6; font-family: monospace; font-size: 11px; }
    .td-ip { font-family: monospace; font-size: 12px; color: var(--text-muted); }
    .empty-row { text-align: center; color: var(--text-muted); padding: 32px; }
    .audit-footer {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      padding: 12px;
      border-top: 1px solid var(--border);
    }
    .page-btn { background: none; border: 1px solid var(--border); color: var(--text); padding: 5px 12px; border-radius: 5px; cursor: pointer; font-size: 12px; }
    .page-btn:disabled { opacity: 0.4; cursor: not-allowed; }
    .page-info { font-size: 12px; color: var(--text-muted); }
  `]
})
export class AnalyticsComponent implements OnInit {
  stats = signal<OverviewStats | null>(null);
  activity = signal<ActivityPoint[]>([]);
  auditEntries = signal<AuditEntry[]>([]);

  range = 7;
  ranges = [
    { label: '7d', value: 7 },
    { label: '14d', value: 14 },
    { label: '30d', value: 30 },
  ];

  auditPage = 0;
  auditPageSize = 20;

  // Chart dims
  chartW = 700;
  chartH = 200;
  paddingL = 40;
  paddingR = 20;
  paddingT = 20;
  paddingB = 28;
  gridLines: number[] = [];

  get barW(): number {
    const n = this.activity().length || 1;
    return (this.chartW - this.paddingL - this.paddingR) / n;
  }

  get maxMessages(): number {
    return Math.max(...this.activity().map(p => p.messages), 1);
  }

  get maxTokensScaled(): number {
    return Math.max(...this.activity().map(p => p.tokens / 100), 1);
  }

  constructor(private http: HttpClient) {}

  ngOnInit() {
    this.loadAll();
  }

  loadAll() {
    this.loadStats();
    this.loadActivity();
    this.loadAudit();
  }

  loadStats() {
    this.http.get<OverviewStats>('/api/analytics/overview').subscribe({
      next: s => this.stats.set(s),
      error: () => {}
    });
  }

  loadActivity() {
    this.http.get<any>(`/api/analytics/activity?days=${this.range}`).subscribe({
      next: res => {
        const pts: ActivityPoint[] = res.items || res || [];
        this.activity.set(pts);
        this.computeGridLines();
      },
      error: () => {}
    });
  }

  loadAudit() {
    const skip = this.auditPage * this.auditPageSize;
    this.http.get<any>(`/api/analytics/audit?skip=${skip}&limit=${this.auditPageSize}`).subscribe({
      next: res => this.auditEntries.set(res.items || res || []),
      error: () => {}
    });
  }

  setRange(r: number) {
    this.range = r;
    this.loadActivity();
  }

  prevPage() { if (this.auditPage > 0) { this.auditPage--; this.loadAudit(); } }
  nextPage() { this.auditPage++; this.loadAudit(); }

  computeGridLines() {
    const inner = this.chartH - this.paddingT - this.paddingB;
    this.gridLines = [0, 0.25, 0.5, 0.75, 1].map(f => this.paddingT + inner * (1 - f));
  }

  barX(i: number): number {
    return this.paddingL + i * this.barW + this.barW * 0.05;
  }

  barHeight(value: number, max: number): number {
    if (!max) return 0;
    const inner = this.chartH - this.paddingT - this.paddingB;
    return (value / max) * inner;
  }

  barY(value: number, max: number): number {
    return this.chartH - this.paddingB - this.barHeight(value, max);
  }

  statCards() {
    const s = this.stats();
    if (!s) return [];
    return [
      { icon: '💬', label: 'Total Sessions', value: s.total_sessions.toLocaleString(), sub: `${s.sessions_today} today`, color: '#5b6cf6' },
      { icon: '🟢', label: 'Active Sessions', value: s.active_sessions.toLocaleString(), sub: '', color: '#22d36e' },
      { icon: '✉️', label: 'Total Messages', value: this.fmtNum(s.total_messages), sub: `${s.messages_today} today`, color: '#22d3ee' },
      { icon: '🔢', label: 'Total Tokens', value: this.fmtNum(s.total_tokens), sub: '', color: '#fbbf24' },
      { icon: '💵', label: 'Est. Cost', value: '$' + (s.total_cost_usd || 0).toFixed(2), sub: 'All time', color: '#f87171' },
    ];
  }

  fmtNum(n: number): string {
    if (!n) return '0';
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000) return (n / 1_000).toFixed(1) + 'k';
    return String(n);
  }

  shortDate(iso: string): string {
    try {
      const d = new Date(iso);
      return `${d.getMonth() + 1}/${d.getDate()}`;
    } catch { return iso; }
  }

  formatTime(iso: string): string {
    try {
      return new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch { return iso; }
  }

  actionClass(action: string): string {
    if (action.includes('create')) return 'action-badge action-create';
    if (action.includes('delete')) return 'action-badge action-delete';
    if (action.includes('update') || action.includes('edit')) return 'action-badge action-update';
    if (action.includes('login')) return 'action-badge action-login';
    return 'action-badge action-default';
  }
}
