import { Component, OnInit, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { ThemeService, ThemeMode } from '../../core/services/theme.service';

interface Provider {
  id: string;
  name: string;
  provider_type: string;
  base_url?: string;
  is_active: boolean;
  models?: string[];
}

interface CapabilityTool {
  name: string;
  description?: string;
}

interface Capability {
  id: string;
  name: string;
  description: string;
  version: string;
  author: string;
  is_active: boolean;
  category?: string;
  icon?: string;
  tools?: CapabilityTool[];
}

interface Pipeline {
  id: string;
  name: string;
  aux_model?: string;
  main_model?: string;
  expert_model?: string;
  aux_provider_id?: string;
  main_provider_id?: string;
  expert_provider_id?: string;
  is_default: boolean;
}

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="settings-root">
      <div class="settings-header">
        <h1 class="page-title">Settings</h1>
        <p class="page-sub">Configure providers, model pipeline, and capabilities</p>
      </div>

      <!-- Tab bar -->
      <div class="tab-bar">
        <button *ngFor="let tab of tabs" class="tab-btn" [class.active]="activeTab === tab.id" (click)="activeTab = tab.id">
          <span class="tab-icon" [innerHTML]="tab.icon"></span>
          {{ tab.label }}
        </button>
      </div>

      <div class="tab-content">

        <!-- ── PROVIDERS TAB ── -->
        <div *ngIf="activeTab === 'providers'">
          <div class="section-head">
            <div>
              <div class="section-title">LLM Providers</div>
              <div class="section-sub">Connect to AI model providers. API keys are encrypted at rest.</div>
            </div>
            <button class="nf-btn primary" (click)="openAddProvider()">+ Add Provider</button>
          </div>

          <div class="provider-grid">
            <div class="provider-card" *ngFor="let p of providers()" [class.inactive]="!p.is_active">
              <div class="provider-card-head">
                <div class="provider-icon" [style.background]="providerColor(p.provider_type)">
                  {{ providerInitial(p.provider_type) }}
                </div>
                <div class="provider-info">
                  <div class="provider-name">{{ p.name }}</div>
                  <div class="provider-type">{{ formatType(p.provider_type) }}</div>
                </div>
                <div class="provider-status" [class.active]="p.is_active">
                  {{ p.is_active ? 'Active' : 'Inactive' }}
                </div>
              </div>
              <div class="provider-url" *ngIf="p.base_url">{{ p.base_url }}</div>
              <div class="provider-actions">
                <button class="action-btn" (click)="testProvider(p.id)">Test</button>
                <button class="action-btn" (click)="editProvider(p)">Edit</button>
                <button class="action-btn danger" (click)="deleteProvider(p.id)">Delete</button>
              </div>
            </div>
            <div class="empty-card" *ngIf="providers().length === 0">
              No providers configured. Add one to start using AI models.
            </div>
          </div>

          <!-- Add/Edit Provider Modal -->
          <div class="modal-overlay" *ngIf="showProviderModal" (click)="closeProviderModal()">
            <div class="modal" (click)="$event.stopPropagation()">
              <div class="modal-head">
                <div class="modal-title">{{ editingProvider ? 'Edit' : 'Add' }} Provider</div>
                <button class="modal-close" (click)="closeProviderModal()">✕</button>
              </div>
              <div class="modal-body">
                <div class="field">
                  <label>Display Name</label>
                  <input class="nf-input" type="text" [(ngModel)]="providerForm.name" placeholder="e.g. My OpenAI">
                </div>
                <div class="field">
                  <label>Provider Type</label>
                  <select class="nf-input" [(ngModel)]="providerForm.provider_type">
                    <option value="openai">OpenAI</option>
                    <option value="anthropic">Anthropic</option>
                    <option value="gemini">Google Gemini</option>
                    <option value="ollama">Ollama (local)</option>
                    <option value="openai_compatible">OpenAI-Compatible</option>
                  </select>
                </div>
                <div class="field" *ngIf="providerForm.provider_type === 'ollama' || providerForm.provider_type === 'openai_compatible'">
                  <label>Base URL</label>
                  <input class="nf-input" type="text" [(ngModel)]="providerForm.base_url" placeholder="http://localhost:11434">
                </div>
                <div class="field" *ngIf="providerForm.provider_type !== 'ollama'">
                  <label>API Key</label>
                  <input class="nf-input" type="password" [(ngModel)]="providerForm.api_key" placeholder="sk-… (leave blank to keep existing)">
                </div>
                <div class="field">
                  <label>Available Models (comma-separated)</label>
                  <input class="nf-input" type="text" [(ngModel)]="providerForm.models_csv" placeholder="gpt-4o, gpt-4o-mini, gpt-3.5-turbo">
                </div>
                <div class="test-result" *ngIf="testResult()" [class.ok]="testResult()!.ok" [class.fail]="!testResult()!.ok">
                  {{ testResult()!.ok ? '✓' : '✗' }} {{ testResult()!.message }}
                </div>
              </div>
              <div class="modal-footer">
                <button class="nf-btn ghost" (click)="closeProviderModal()">Cancel</button>
                <button class="nf-btn" (click)="testProviderForm()">Test Connection</button>
                <button class="nf-btn primary" (click)="saveProvider()">{{ editingProvider ? 'Update' : 'Add' }}</button>
              </div>
            </div>
          </div>
        </div>

        <!-- ── PIPELINE TAB ── -->
        <div *ngIf="activeTab === 'pipeline'">
          <div class="section-head">
            <div>
              <div class="section-title">Model Pipeline</div>
              <div class="section-sub">Configure the Aux / Main / Expert three-slot model pipeline.</div>
            </div>
          </div>

          <div class="pipeline-card" *ngIf="pipeline()">
            <div class="pipeline-slots">
              <div class="slot" *ngFor="let slot of pipelineSlots">
                <div class="slot-label">
                  <span class="slot-badge" [class]="'slot-' + slot.key">{{ slot.label }}</span>
                  <span class="slot-desc">{{ slot.desc }}</span>
                </div>
                <div class="slot-selects">
                  <select class="nf-input" [(ngModel)]="pipelineForm[slot.providerKey]" (ngModelChange)="pipelineProviderChanged(slot.key)">
                    <option value="">— Select provider —</option>
                    <option *ngFor="let p of providers()" [value]="p.id">{{ p.name }}</option>
                  </select>
                  <select class="nf-input" [(ngModel)]="pipelineForm[slot.modelKey]" [disabled]="!pipelineForm[slot.providerKey]">
                    <option value="">— Select model —</option>
                    <option *ngFor="let m of getProviderModels(pipelineForm[slot.providerKey])" [value]="m">{{ m }}</option>
                  </select>
                </div>
              </div>
            </div>
            <div class="pipeline-footer">
              <button class="nf-btn primary" (click)="savePipeline()">Save Pipeline</button>
              <span class="save-msg" *ngIf="pipelineSaved()">✓ Saved</span>
            </div>
          </div>

          <div class="pipeline-info">
            <div class="info-card" *ngFor="let slot of pipelineSlots">
              <div class="info-badge" [class]="'slot-' + slot.key">{{ slot.label }}</div>
              <div class="info-text">{{ slot.fullDesc }}</div>
            </div>
          </div>
        </div>

        <!-- ── CAPABILITIES TAB ── -->
        <div *ngIf="activeTab === 'capabilities'">
          <div class="section-head">
            <div>
              <div class="section-title">Capabilities</div>
              <div class="section-sub">Enable or disable agent capabilities. Changes take effect immediately.</div>
            </div>
            <button class="nf-btn ghost" (click)="hotReload()">↺ Hot Reload</button>
          </div>

          <div class="cap-grid">
            <div class="cap-card" *ngFor="let cap of capabilities()" [class.enabled]="cap.is_active">
              <div class="cap-head">
                <div class="cap-icon">{{ cap.icon || capIcon(cap.id) }}</div>
                <div class="cap-info">
                  <div class="cap-name">{{ cap.name }}</div>
                  <div class="cap-version">v{{ cap.version }} · {{ cap.author }}</div>
                </div>
                <label class="toggle">
                  <input type="checkbox" [checked]="cap.is_active" (change)="toggleCapability(cap)">
                  <span class="toggle-track">
                    <span class="toggle-thumb"></span>
                  </span>
                </label>
              </div>
              <div class="cap-desc">{{ cap.description }}</div>
              <div class="cap-tools" *ngIf="cap.tools && cap.tools.length">
                <span class="tool-tag" *ngFor="let t of cap.tools.slice(0,5)" [title]="toolDescription(t)">{{ toolLabel(t) }}</span>
                <span class="tool-tag more" *ngIf="cap.tools.length > 5">+{{ cap.tools.length - 5 }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- ── TEMPLATES TAB ── -->
        <div *ngIf="activeTab === 'templates'">
          <div class="section-head">
            <div>
              <div class="section-title">Prompt Templates</div>
              <div class="section-sub">Reusable system prompts for sessions. Shared templates are visible to all users.</div>
            </div>
            <button class="nf-btn primary" (click)="openTemplateModal()">+ New Template</button>
          </div>
          <div class="provider-grid">
            <div class="provider-card" *ngFor="let t of templates()">
              <div class="provider-card-head">
                <div class="provider-icon" style="background:#8b5cf6;">📄</div>
                <div class="provider-info">
                  <div class="provider-name">{{ t.name }}</div>
                  <div class="provider-type">{{ t.is_shared ? 'Shared' : 'Private' }} · updated {{ t.updated_at | date:'mediumDate' }}</div>
                </div>
              </div>
              <div class="provider-url" style="white-space:normal;">{{ t.description || (t.content | slice:0:80) }}</div>
              <div class="provider-actions">
                <button class="action-btn" (click)="openTemplateModal(t)">Edit</button>
                <button class="action-btn danger" (click)="deleteTemplate(t.id)">Delete</button>
              </div>
            </div>
            <div class="empty-card" *ngIf="templates().length === 0">
              No templates yet. Create one to reuse system prompts across sessions.
            </div>
          </div>

          <div class="modal-overlay" *ngIf="showTemplateModal" (click)="showTemplateModal = false">
            <div class="modal" (click)="$event.stopPropagation()" style="width:560px;">
              <div class="modal-head">
                <div class="modal-title">{{ editingTemplate ? 'Edit' : 'New' }} Template</div>
                <button class="modal-close" (click)="showTemplateModal = false">✕</button>
              </div>
              <div class="modal-body">
                <div class="field">
                  <label>Name</label>
                  <input class="nf-input" [(ngModel)]="templateForm.name" placeholder="e.g. Strict TypeScript reviewer">
                </div>
                <div class="field">
                  <label>Description</label>
                  <input class="nf-input" [(ngModel)]="templateForm.description" placeholder="Optional one-liner">
                </div>
                <div class="field">
                  <label>Prompt Content</label>
                  <textarea class="nf-input" rows="7" [(ngModel)]="templateForm.content"
                    placeholder="You are an expert reviewer. Focus on…" style="resize:vertical;font-family:monospace;font-size:12px;"></textarea>
                </div>
                <label style="display:flex;align-items:center;gap:8px;font-size:13px;color:var(--text-muted);cursor:pointer;">
                  <input type="checkbox" [(ngModel)]="templateForm.is_shared"> Share with all users
                </label>
              </div>
              <div class="modal-footer">
                <button class="nf-btn ghost" (click)="showTemplateModal = false">Cancel</button>
                <button class="nf-btn primary" (click)="saveTemplate()">{{ editingTemplate ? 'Update' : 'Create' }}</button>
              </div>
            </div>
          </div>
        </div>

        <!-- ── USERS TAB (admin) ── -->
        <div *ngIf="activeTab === 'users'">
          <div class="section-head">
            <div>
              <div class="section-title">Users</div>
              <div class="section-sub">Manage platform users and roles. Requires the admin role.</div>
            </div>
            <button class="nf-btn primary" (click)="showUserModal = true">+ New User</button>
          </div>
          <div class="empty-card" *ngIf="usersDenied()">
            Your role doesn't include user management. Ask an administrator.
          </div>
          <div *ngIf="!usersDenied()" style="background:var(--bg-panel);border:1px solid var(--border);border-radius:10px;overflow:hidden;">
            <table style="width:100%;border-collapse:collapse;font-size:13px;">
              <thead>
                <tr>
                  <th style="text-align:left;padding:10px 16px;font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted);border-bottom:1px solid var(--border);">User</th>
                  <th style="text-align:left;padding:10px 16px;font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted);border-bottom:1px solid var(--border);">Email</th>
                  <th style="text-align:left;padding:10px 16px;font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted);border-bottom:1px solid var(--border);">Role</th>
                  <th style="text-align:left;padding:10px 16px;font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--text-muted);border-bottom:1px solid var(--border);">Status</th>
                </tr>
              </thead>
              <tbody>
                <tr *ngFor="let u of users()">
                  <td style="padding:10px 16px;border-bottom:1px solid var(--border-subtle);font-weight:500;">{{ u.username }}</td>
                  <td style="padding:10px 16px;border-bottom:1px solid var(--border-subtle);color:var(--text-muted);">{{ u.email }}</td>
                  <td style="padding:10px 16px;border-bottom:1px solid var(--border-subtle);">
                    <select class="nf-input" style="width:auto;padding:4px 8px;font-size:12px;"
                      [ngModel]="u.role" (ngModelChange)="changeUserRole(u, $event)">
                      <option value="admin">admin</option>
                      <option value="developer">developer</option>
                      <option value="viewer">viewer</option>
                    </select>
                  </td>
                  <td style="padding:10px 16px;border-bottom:1px solid var(--border-subtle);">
                    <button class="action-btn" (click)="toggleUserActive(u)">
                      {{ u.is_active ? 'Active — deactivate' : 'Inactive — activate' }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="modal-overlay" *ngIf="showUserModal" (click)="showUserModal = false">
            <div class="modal" (click)="$event.stopPropagation()">
              <div class="modal-head">
                <div class="modal-title">New User</div>
                <button class="modal-close" (click)="showUserModal = false">✕</button>
              </div>
              <div class="modal-body">
                <div class="field"><label>Username</label><input class="nf-input" [(ngModel)]="userForm.username"></div>
                <div class="field"><label>Email</label><input class="nf-input" type="email" [(ngModel)]="userForm.email"></div>
                <div class="field"><label>Password</label><input class="nf-input" type="password" [(ngModel)]="userForm.password" placeholder="10+ chars, mixed case + digit"></div>
                <div class="field"><label>Role</label>
                  <select class="nf-input" [(ngModel)]="userForm.role">
                    <option value="developer">developer</option>
                    <option value="admin">admin</option>
                    <option value="viewer">viewer</option>
                  </select>
                </div>
                <div class="test-result fail" *ngIf="userError()">{{ userError() }}</div>
              </div>
              <div class="modal-footer">
                <button class="nf-btn ghost" (click)="showUserModal = false">Cancel</button>
                <button class="nf-btn primary" (click)="createUser()">Create</button>
              </div>
            </div>
          </div>
        </div>

        <!-- ── API TOKENS TAB ── -->
        <div *ngIf="activeTab === 'tokens'">
          <div class="section-head">
            <div>
              <div class="section-title">API Tokens</div>
              <div class="section-sub">Programmatic access for CI/CD and scripts. Tokens are shown once — copy immediately.</div>
            </div>
            <button class="nf-btn primary" (click)="showTokenModal = true">+ New Token</button>
          </div>

          <div class="new-token-banner" *ngIf="freshToken()">
            <div class="banner-label">✓ Token created — copy it now, it won't be shown again:</div>
            <code class="token-value">{{ freshToken() }}</code>
            <button class="nf-btn" (click)="copyToken()">Copy</button>
          </div>

          <div class="provider-grid">
            <div class="provider-card" *ngFor="let t of apiTokens()">
              <div class="provider-card-head">
                <div class="provider-icon" style="background:#5b6cf6;">🔑</div>
                <div class="provider-info">
                  <div class="provider-name">{{ t.name }}</div>
                  <div class="provider-type">{{ t.token_prefix }}…</div>
                </div>
              </div>
              <div class="provider-url">
                Created {{ t.created_at | date:'mediumDate' }}
                <span *ngIf="t.expires_at"> · expires {{ t.expires_at | date:'mediumDate' }}</span>
                <span *ngIf="t.last_used_at"> · last used {{ t.last_used_at | date:'short' }}</span>
              </div>
              <div class="provider-actions">
                <button class="action-btn danger" (click)="revokeToken(t.id)">Revoke</button>
              </div>
            </div>
            <div class="empty-card" *ngIf="apiTokens().length === 0">
              No API tokens. Create one to call the API from scripts:<br>
              <code style="font-size:11px;">curl -H "Authorization: Bearer nxf_…" /api/sessions</code>
            </div>
          </div>

          <div class="modal-overlay" *ngIf="showTokenModal" (click)="showTokenModal = false">
            <div class="modal" (click)="$event.stopPropagation()">
              <div class="modal-head">
                <div class="modal-title">New API Token</div>
                <button class="modal-close" (click)="showTokenModal = false">✕</button>
              </div>
              <div class="modal-body">
                <div class="field">
                  <label>Token Name</label>
                  <input class="nf-input" [(ngModel)]="tokenForm.name" placeholder="e.g. ci-pipeline">
                </div>
                <div class="field">
                  <label>Expires In (days, blank = never)</label>
                  <input class="nf-input" type="number" [(ngModel)]="tokenForm.days" placeholder="30">
                </div>
              </div>
              <div class="modal-footer">
                <button class="nf-btn ghost" (click)="showTokenModal = false">Cancel</button>
                <button class="nf-btn primary" (click)="createToken()">Create</button>
              </div>
            </div>
          </div>
        </div>

        <!-- ── ACCOUNT TAB ── -->
        <div *ngIf="activeTab === 'account'">
          <div class="section-head">
            <div>
              <div class="section-title">Account</div>
              <div class="section-sub">Password and appearance preferences.</div>
            </div>
          </div>

          <div class="account-card appearance-card">
            <div class="appearance-title">Appearance</div>
            <div class="theme-options">
              <button *ngFor="let opt of themeOptions" type="button" class="theme-option"
                [class.active]="theme.mode() === opt.id" (click)="setTheme(opt.id)">
                <span class="theme-option-icon">{{ opt.icon }}</span>
                <span class="theme-option-label">{{ opt.label }}</span>
                <span class="theme-option-desc">{{ opt.desc }}</span>
              </button>
            </div>
          </div>

          <div class="account-card">
            <div class="field">
              <label>Current Password</label>
              <input class="nf-input" type="password" [(ngModel)]="pwForm.current">
            </div>
            <div class="field">
              <label>New Password</label>
              <input class="nf-input" type="password" [(ngModel)]="pwForm.next">
            </div>
            <div class="field">
              <label>Confirm New Password</label>
              <input class="nf-input" type="password" [(ngModel)]="pwForm.confirm">
            </div>
            <button class="nf-btn primary" (click)="changePassword()">Update Password</button>
            <div class="save-msg" *ngIf="pwMsg()">{{ pwMsg() }}</div>
          </div>
        </div>

      </div>
    </div>
  `,
  styles: [`
    .settings-root { padding: 28px; max-width: 960px; }
    .settings-header { margin-bottom: 24px; }
    .page-title { font-size: 22px; font-weight: 700; color: var(--text); margin: 0 0 4px; }
    .page-sub { color: var(--text-muted); font-size: 13px; margin: 0; }

    .tab-bar {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 28px;
    }
    .tab-btn {
      display: flex;
      align-items: center;
      gap: 6px;
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      padding: 10px 16px;
      color: var(--text-muted);
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s;
      margin-bottom: -1px;
    }
    .tab-btn:hover { color: var(--text); }
    .tab-btn.active { color: var(--primary); border-bottom-color: var(--primary); }
    .tab-icon { font-size: 15px; }

    .section-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      margin-bottom: 20px;
    }
    .section-title { font-size: 16px; font-weight: 600; color: var(--text); }
    .section-sub { font-size: 13px; color: var(--text-muted); margin-top: 2px; }

    /* Providers */
    .provider-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
    .provider-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      transition: border-color 0.15s;
    }
    .provider-card:hover { border-color: var(--primary); }
    .provider-card.inactive { opacity: 0.6; }
    .provider-card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
    .provider-icon {
      width: 36px; height: 36px;
      border-radius: 8px;
      display: flex; align-items: center; justify-content: center;
      font-weight: 700; font-size: 14px; color: #fff;
      flex-shrink: 0;
    }
    .provider-info { flex: 1; min-width: 0; }
    .provider-name { font-weight: 600; font-size: 14px; color: var(--text); }
    .provider-type { font-size: 12px; color: var(--text-muted); }
    .provider-status {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 9px;
      background: rgba(148,163,184,0.1);
      color: var(--text-muted);
    }
    .provider-status.active { background: rgba(34,211,110,0.12); color: #22d36e; }
    .provider-url { font-size: 12px; color: var(--text-muted); margin-bottom: 10px; font-family: monospace; }
    .provider-actions { display: flex; gap: 6px; }
    .action-btn {
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 5px;
      border: 1px solid var(--border);
      background: none;
      color: var(--text-muted);
      cursor: pointer;
    }
    .action-btn:hover { background: var(--bg-hover); color: var(--text); }
    .action-btn.danger:hover { background: rgba(248,113,113,0.1); color: #f87171; border-color: rgba(248,113,113,0.3); }
    .empty-card { grid-column: 1/-1; text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px; background: var(--bg-panel); border: 1px dashed var(--border); border-radius: 10px; }

    /* Modal */
    .modal-overlay {
      position: fixed; inset: 0;
      background: var(--nf-overlay);
      display: flex; align-items: center; justify-content: center;
      z-index: 1000;
    }
    .modal {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      width: 480px;
      max-width: 95vw;
    }
    .modal-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 16px 20px;
      border-bottom: 1px solid var(--border);
    }
    .modal-title { font-size: 15px; font-weight: 600; color: var(--text); }
    .modal-close { background: none; border: none; color: var(--text-muted); cursor: pointer; font-size: 16px; }
    .modal-body { padding: 20px; display: flex; flex-direction: column; gap: 14px; }
    .modal-footer {
      padding: 14px 20px;
      border-top: 1px solid var(--border);
      display: flex;
      gap: 8px;
      justify-content: flex-end;
    }
    .field label { display: block; font-size: 12px; font-weight: 500; color: var(--text-muted); margin-bottom: 5px; }
    .nf-input { width: 100%; box-sizing: border-box; }
    .test-result { padding: 10px; border-radius: 6px; font-size: 13px; }
    .test-result.ok { background: rgba(34,211,110,0.1); color: #22d36e; border: 1px solid rgba(34,211,110,0.25); }
    .test-result.fail { background: rgba(248,113,113,0.1); color: #f87171; border: 1px solid rgba(248,113,113,0.25); }

    /* Pipeline */
    .pipeline-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 24px;
      margin-bottom: 20px;
    }
    .pipeline-slots { display: flex; flex-direction: column; gap: 20px; }
    .slot { display: flex; flex-direction: column; gap: 8px; }
    .slot-label { display: flex; align-items: center; gap: 10px; }
    .slot-badge {
      font-size: 11px;
      font-weight: 700;
      padding: 2px 10px;
      border-radius: 9px;
      letter-spacing: 0.5px;
    }
    .slot-aux { background: rgba(251,191,36,0.15); color: #fbbf24; }
    .slot-main { background: rgba(91,108,246,0.15); color: #5b6cf6; }
    .slot-expert { background: rgba(34,211,238,0.15); color: #22d3ee; }
    .slot-desc { font-size: 12px; color: var(--text-muted); }
    .slot-selects { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .pipeline-footer { margin-top: 24px; display: flex; align-items: center; gap: 12px; }
    .save-msg { font-size: 13px; color: #22d36e; }
    .pipeline-info { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
    .info-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 14px;
    }
    .info-badge { display: inline-flex; margin-bottom: 8px; font-size: 11px; font-weight: 700; padding: 2px 10px; border-radius: 9px; }
    .info-text { font-size: 12px; color: var(--text-muted); line-height: 1.5; }

    /* Capabilities */
    .cap-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; }
    .cap-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      opacity: 0.6;
      transition: all 0.15s;
    }
    .cap-card.enabled { opacity: 1; border-color: rgba(91,108,246,0.3); }
    .cap-head { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 8px; }
    .cap-icon { font-size: 22px; flex-shrink: 0; }
    .cap-info { flex: 1; min-width: 0; }
    .cap-name { font-size: 14px; font-weight: 600; color: var(--text); }
    .cap-version { font-size: 11px; color: var(--text-muted); margin-top: 1px; }
    .cap-desc { font-size: 13px; color: var(--text-muted); line-height: 1.5; margin-bottom: 10px; }
    .cap-tools { display: flex; flex-wrap: wrap; gap: 5px; }
    .tool-tag {
      font-size: 11px;
      padding: 2px 7px;
      border-radius: 4px;
      background: var(--bg-base);
      border: 1px solid var(--border);
      color: var(--text-muted);
      font-family: monospace;
    }
    .tool-tag.more { color: var(--primary); border-color: rgba(91,108,246,0.3); }

    /* Toggle */
    .toggle { position: relative; display: inline-block; cursor: pointer; }
    .toggle input { opacity: 0; width: 0; height: 0; position: absolute; }
    .toggle-track {
      display: block;
      width: 36px; height: 20px;
      background: var(--border);
      border-radius: 10px;
      transition: background 0.2s;
    }
    .toggle input:checked + .toggle-track { background: var(--primary); }
    .toggle-thumb {
      position: absolute;
      top: 3px; left: 3px;
      width: 14px; height: 14px;
      background: #fff;
      border-radius: 50%;
      transition: left 0.2s;
    }
    .toggle input:checked ~ .toggle-track .toggle-thumb { left: 19px; }

    /* Token banner */
    .new-token-banner {
      display: flex; align-items: center; gap: 12px;
      background: rgba(34,211,110,0.08);
      border: 1px solid rgba(34,211,110,0.3);
      border-radius: 8px; padding: 12px 16px; margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .banner-label { font-size: 13px; color: #22d36e; }
    .token-value {
      font-family: monospace; font-size: 12px;
      background: var(--bg-base); padding: 6px 10px;
      border-radius: 6px; border: 1px solid var(--border);
      color: var(--text); word-break: break-all; flex: 1; min-width: 200px;
    }

    /* Account */
    .account-card {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 24px;
      max-width: 480px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      margin-bottom: 16px;
    }
    .appearance-title { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 4px; }
    .theme-options { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
    .theme-option {
      display: flex; flex-direction: column; align-items: flex-start; gap: 4px;
      padding: 14px; border-radius: 10px; cursor: pointer; text-align: left;
      background: var(--bg-base); border: 1px solid var(--border);
      transition: all 0.15s;
    }
    .theme-option:hover { border-color: var(--border-strong); background: var(--bg-hover); }
    .theme-option.active { border-color: var(--primary); background: var(--nf-primary-dim, rgba(91,108,246,0.12)); }
    .theme-option-icon { font-size: 20px; line-height: 1; }
    .theme-option-label { font-size: 13px; font-weight: 600; color: var(--text); }
    .theme-option-desc { font-size: 11px; color: var(--text-muted); line-height: 1.3; }

    /* Buttons */
    .nf-btn { padding: 8px 16px; border-radius: 7px; font-size: 13px; font-weight: 500; cursor: pointer; border: 1px solid var(--border); background: var(--bg-hover); color: var(--text); transition: all 0.15s; }
    .nf-btn:hover { background: var(--bg-panel); }
    .nf-btn.primary { background: var(--primary); color: #fff; border-color: transparent; }
    .nf-btn.primary:hover { background: #6b7cf7; }
    .nf-btn.ghost { background: none; }
  `]
})
export class SettingsComponent implements OnInit {
  activeTab = 'providers';
  tabs = [
    { id: 'providers', label: 'Providers', icon: '🔌' },
    { id: 'pipeline', label: 'Pipeline', icon: '⚙️' },
    { id: 'capabilities', label: 'Capabilities', icon: '🧩' },
    { id: 'templates', label: 'Templates', icon: '📄' },
    { id: 'tokens', label: 'API Tokens', icon: '🔑' },
    { id: 'users', label: 'Users', icon: '👥' },
    { id: 'account', label: 'Account', icon: '👤' },
  ];

  providers = signal<Provider[]>([]);
  capabilities = signal<Capability[]>([]);
  pipeline = signal<Pipeline | null>(null);
  testResult = signal<{ ok: boolean; message: string } | null>(null);
  pipelineSaved = signal(false);
  pwMsg = signal('');

  showProviderModal = false;
  editingProvider: Provider | null = null;
  providerForm: any = this.emptyProviderForm();
  pipelineForm: any = {};

  pipelineSlots = [
    {
      key: 'aux', label: 'AUX', desc: 'Quick tasks & routing',
      providerKey: 'aux_provider_id', modelKey: 'aux_model',
      fullDesc: 'Fast, cheap model for short tasks like intent classification, summarization, and quick Q&A. Keeps costs low.'
    },
    {
      key: 'main', label: 'MAIN', desc: 'Primary agent model',
      providerKey: 'main_provider_id', modelKey: 'main_model',
      fullDesc: 'The primary model used for most coding and reasoning tasks. Should balance capability and cost.'
    },
    {
      key: 'expert', label: 'EXPERT', desc: 'Hard problems & review',
      providerKey: 'expert_provider_id', modelKey: 'expert_model',
      fullDesc: 'Most capable model for complex architectural decisions, critical code review, and difficult debugging.'
    },
  ];

  pwForm = { current: '', next: '', confirm: '' };

  themeOptions: { id: ThemeMode; label: string; desc: string; icon: string }[] = [
    { id: 'dark', label: 'Dark', desc: 'Deep blue-gray', icon: '🌙' },
    { id: 'light', label: 'Light', desc: 'Clean & bright', icon: '☀️' },
    { id: 'system', label: 'System', desc: 'Match OS setting', icon: '💻' },
  ];

  constructor(private http: HttpClient, public theme: ThemeService) {}

  ngOnInit() {
    this.loadProviders();
    this.loadCapabilities();
    this.loadPipeline();
    this.loadTokens();
    this.loadTemplates();
    this.loadUsers();
  }

  setTheme(mode: ThemeMode) {
    this.theme.setMode(mode);
  }

  // ── Prompt templates ────────────────────────────────────────
  templates = signal<any[]>([]);
  showTemplateModal = false;
  editingTemplate: any = null;
  templateForm = { name: '', description: '', content: '', is_shared: false };

  loadTemplates() {
    this.http.get<any[]>('/api/templates').subscribe({
      next: t => this.templates.set(t || []), error: () => {}
    });
  }
  openTemplateModal(t?: any) {
    this.editingTemplate = t || null;
    this.templateForm = t
      ? { name: t.name, description: t.description, content: t.content, is_shared: t.is_shared }
      : { name: '', description: '', content: '', is_shared: false };
    this.showTemplateModal = true;
  }
  saveTemplate() {
    if (!this.templateForm.name || !this.templateForm.content) return;
    const req = this.editingTemplate
      ? this.http.put(`/api/templates/${this.editingTemplate.id}`, this.templateForm)
      : this.http.post('/api/templates', this.templateForm);
    req.subscribe({ next: () => { this.showTemplateModal = false; this.loadTemplates(); }, error: () => {} });
  }
  deleteTemplate(id: string) {
    if (!confirm('Delete this template?')) return;
    this.http.delete(`/api/templates/${id}`).subscribe(() => this.loadTemplates());
  }

  // ── User admin ──────────────────────────────────────────────
  users = signal<any[]>([]);
  usersDenied = signal(false);
  showUserModal = false;
  userError = signal('');
  userForm = { username: '', email: '', password: '', role: 'developer' };

  loadUsers() {
    this.http.get<any>('/api/users').subscribe({
      next: res => { this.users.set(res.items || []); this.usersDenied.set(false); },
      error: err => this.usersDenied.set(err?.status === 403)
    });
  }
  createUser() {
    this.userError.set('');
    this.http.post('/api/users', this.userForm).subscribe({
      next: () => {
        this.showUserModal = false;
        this.userForm = { username: '', email: '', password: '', role: 'developer' };
        this.loadUsers();
      },
      error: err => this.userError.set(err?.error?.error?.message || 'Failed to create user')
    });
  }
  changeUserRole(u: any, role: string) {
    this.http.put(`/api/users/${u.id}`, { role }).subscribe({
      next: () => this.loadUsers(), error: () => this.loadUsers()
    });
  }
  toggleUserActive(u: any) {
    this.http.put(`/api/users/${u.id}`, { is_active: !u.is_active }).subscribe({
      next: () => this.loadUsers(), error: () => this.loadUsers()
    });
  }

  // ── API tokens ──────────────────────────────────────────────
  apiTokens = signal<any[]>([]);
  freshToken = signal<string>('');
  showTokenModal = false;
  tokenForm = { name: '', days: null as number | null };

  loadTokens() {
    this.http.get<any[]>('/api/tokens').subscribe({
      next: t => this.apiTokens.set(t || []),
      error: () => {}
    });
  }

  createToken() {
    if (!this.tokenForm.name) return;
    const payload: any = { name: this.tokenForm.name };
    if (this.tokenForm.days) payload.expires_in_days = this.tokenForm.days;
    this.http.post<any>('/api/tokens', payload).subscribe({
      next: res => {
        this.freshToken.set(res.token);
        this.showTokenModal = false;
        this.tokenForm = { name: '', days: null };
        this.loadTokens();
      },
      error: () => {}
    });
  }

  copyToken() {
    navigator.clipboard?.writeText(this.freshToken());
  }

  revokeToken(id: string) {
    if (!confirm('Revoke this token? Scripts using it will stop working.')) return;
    this.http.delete(`/api/tokens/${id}`).subscribe(() => {
      this.freshToken.set('');
      this.loadTokens();
    });
  }

  loadProviders() {
    this.http.get<any>('/api/providers').subscribe({
      next: res => this.providers.set(res.items || res || []),
      error: () => {}
    });
  }

  loadCapabilities() {
    this.http.get<any>('/api/capabilities').subscribe({
      next: res => {
        const caps = (res.items || res || []).map((cap: any) => ({
          ...cap,
          tools: this.normalizeTools(cap.tools),
        }));
        this.capabilities.set(caps);
      },
      error: () => {}
    });
  }

  /** API returns tool objects; normalize so templates always get {name, description}. */
  normalizeTools(tools: unknown): CapabilityTool[] {
    if (!Array.isArray(tools)) return [];
    return tools.map(t => {
      if (typeof t === 'string') return { name: t };
      const o = t as Record<string, unknown>;
      return {
        name: String(o['name'] ?? o['id'] ?? ''),
        description: o['description'] ? String(o['description']) : undefined,
      };
    }).filter(t => t.name);
  }

  toolLabel(t: CapabilityTool | string): string {
    return typeof t === 'string' ? t : (t.name || '');
  }

  toolDescription(t: CapabilityTool | string): string {
    return typeof t === 'string' ? '' : (t.description || '');
  }

  loadPipeline() {
    this.http.get<any>('/api/providers/pipeline/default').subscribe({
      next: p => {
        this.pipeline.set(p);
        this.pipelineForm = {
          aux_provider_id: p.aux_provider_id || '',
          aux_model: p.aux_model || '',
          main_provider_id: p.main_provider_id || '',
          main_model: p.main_model || '',
          expert_provider_id: p.expert_provider_id || '',
          expert_model: p.expert_model || '',
        };
      },
      error: () => this.pipeline.set({ id: 'default', name: 'Default', is_default: true })
    });
  }

  openAddProvider() {
    this.editingProvider = null;
    this.providerForm = this.emptyProviderForm();
    this.testResult.set(null);
    this.showProviderModal = true;
  }

  editProvider(p: Provider) {
    this.editingProvider = p;
    this.providerForm = {
      name: p.name,
      provider_type: p.provider_type,
      base_url: p.base_url || '',
      api_key: '',
      models_csv: (p.models || []).join(', '),
    };
    this.testResult.set(null);
    this.showProviderModal = true;
  }

  closeProviderModal() {
    this.showProviderModal = false;
    this.testResult.set(null);
  }

  saveProvider() {
    const models = this.providerForm.models_csv
      ? this.providerForm.models_csv.split(',').map((m: string) => m.trim()).filter(Boolean)
      : [];
    const payload: any = {
      name: this.providerForm.name,
      provider_type: this.providerForm.provider_type,
      base_url: this.providerForm.base_url || null,
      models,
    };
    if (this.providerForm.api_key) payload.api_key = this.providerForm.api_key;

    if (this.editingProvider) {
      this.http.put(`/api/providers/${this.editingProvider.id}`, payload).subscribe({
        next: () => { this.closeProviderModal(); this.loadProviders(); },
        error: () => {}
      });
    } else {
      this.http.post('/api/providers', payload).subscribe({
        next: () => { this.closeProviderModal(); this.loadProviders(); },
        error: () => {}
      });
    }
  }

  testProviderForm() {
    this.testResult.set(null);
    const payload: any = {
      provider_type: this.providerForm.provider_type,
      base_url: this.providerForm.base_url || null,
    };
    if (this.providerForm.api_key) payload.api_key = this.providerForm.api_key;
    this.http.post<any>('/api/providers/test', payload).subscribe({
      next: r => this.testResult.set({ ok: r.success, message: r.message }),
      error: () => this.testResult.set({ ok: false, message: 'Connection failed' })
    });
  }

  testProvider(id: string) {
    this.http.post<any>(`/api/providers/${id}/test`, {}).subscribe({
      next: r => alert(r.success ? '✓ Connected' : '✗ ' + r.message),
      error: () => alert('✗ Connection failed')
    });
  }

  deleteProvider(id: string) {
    if (!confirm('Delete this provider?')) return;
    this.http.delete(`/api/providers/${id}`).subscribe(() => this.loadProviders());
  }

  savePipeline() {
    this.http.put('/api/providers/pipeline/default', this.pipelineForm).subscribe({
      next: () => {
        this.pipelineSaved.set(true);
        setTimeout(() => this.pipelineSaved.set(false), 2000);
      },
      error: () => {}
    });
  }

  pipelineProviderChanged(slot: string) {
    // Clear model selection when provider changes
    const modelKey = slot + '_model';
    this.pipelineForm[modelKey] = '';
  }

  getProviderModels(providerId: string): string[] {
    if (!providerId) return [];
    const p = this.providers().find(p => p.id === providerId);
    return p?.models || [];
  }

  toggleCapability(cap: Capability) {
    this.http.put(`/api/capabilities/${cap.id}`, { is_active: !cap.is_active }).subscribe({
      next: () => this.loadCapabilities(),
      error: () => {}
    });
  }

  hotReload() {
    this.http.post('/api/capabilities/reload', {}).subscribe({
      next: () => this.loadCapabilities(),
      error: () => {}
    });
  }

  changePassword() {
    if (this.pwForm.next !== this.pwForm.confirm) {
      this.pwMsg.set('Passwords do not match');
      return;
    }
    this.http.put('/api/auth/password', {
      current_password: this.pwForm.current,
      new_password: this.pwForm.next
    }).subscribe({
      next: () => {
        this.pwMsg.set('✓ Password updated');
        this.pwForm = { current: '', next: '', confirm: '' };
        setTimeout(() => this.pwMsg.set(''), 3000);
      },
      error: () => this.pwMsg.set('Failed — check your current password')
    });
  }

  emptyProviderForm() {
    return { name: '', provider_type: 'openai', base_url: '', api_key: '', models_csv: '' };
  }

  providerColor(type: string): string {
    const colors: Record<string, string> = {
      openai: '#10a37f', anthropic: '#c6692a', gemini: '#4285f4',
      ollama: '#5b6cf6', openai_compatible: '#8b5cf6',
    };
    return colors[type] || '#64748b';
  }

  providerInitial(type: string): string {
    return type.charAt(0).toUpperCase();
  }

  formatType(type: string): string {
    const labels: Record<string, string> = {
      openai: 'OpenAI', anthropic: 'Anthropic', gemini: 'Google Gemini',
      ollama: 'Ollama', openai_compatible: 'OpenAI-Compatible',
    };
    return labels[type] || type;
  }

  capIcon(id: string): string {
    const icons: Record<string, string> = {
      'code-agent': '💻', 'web-research': '🌐', 'git-agent': '🔀',
      'test-generator': '🧪', 'doc-writer': '📝', 'code-reviewer': '👁️',
      'diagram-generator': '📊', 'sql-agent': '🗄️', 'data-analyst': '📈', 'api-explorer': '🔌',
    };
    return icons[id] || '🧩';
  }
}
