import {
  Component, OnInit, OnDestroy, ViewChild, ElementRef,
  AfterViewChecked, signal, computed
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterModule } from '@angular/router';
import { HttpClient } from '@angular/common/http';
import { AuthService } from '../../../core/services/auth.service';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  tool_calls?: ToolCall[];
  created_at: string;
}

interface ToolCall {
  id: string;
  name: string;
  args: any;
  result?: string;
  status: 'pending' | 'running' | 'done' | 'error' | 'waiting_approval';
}

interface Session {
  id: string;
  title: string;
  working_directory?: string;
  status: string;
  message_count: number;
  total_tokens: number;
}

@Component({
  selector: 'app-chat-view',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  template: `
    <div class="chat-root">
      <!-- Session Header -->
      <div class="chat-header">
        <button class="back-btn" (click)="goBack()">
          <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path d="M19 12H5M12 5l-7 7 7 7"/>
          </svg>
          Sessions
        </button>
        <div class="session-info" *ngIf="session()">
          <div class="session-name">{{ session()!.title }}</div>
          <div class="session-meta">
            <span class="meta-badge" [class]="'status-' + session()!.status">{{ session()!.status }}</span>
            <span class="meta-item">{{ session()!.message_count }} messages</span>
            <span class="meta-item">{{ formatTokens(session()!.total_tokens) }} tokens</span>
            <span class="meta-item dir" *ngIf="session()!.working_directory">
              <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V7z"/>
              </svg>
              {{ shortPath(session()!.working_directory) }}
            </span>
          </div>
        </div>
        <div class="header-actions">
          <button class="back-btn" (click)="exportSession('markdown')" title="Export transcript as Markdown">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/>
            </svg>
            Export
          </button>
          <div class="ws-indicator" [class.connected]="wsConnected()">
            <span class="ws-dot"></span>
            {{ wsConnected() ? 'Live' : 'Offline' }}
          </div>
        </div>
      </div>

      <!-- Messages Area -->
      <div class="messages-area" #messagesArea>
        <div class="messages-inner">
          <!-- Empty state -->
          <div class="empty-state" *ngIf="messages().length === 0 && !loading()">
            <div class="empty-icon">
              <svg width="40" height="40" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                <path d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/>
              </svg>
            </div>
            <div class="empty-title">Start a conversation</div>
            <div class="empty-sub">Send a message to begin working with the AI agent.</div>
            <div class="starter-pills">
              <button class="starter-pill" *ngFor="let s of starters" (click)="useStarter(s)">{{ s }}</button>
            </div>
          </div>

          <!-- Message list -->
          <div class="message-wrap" *ngFor="let msg of messages(); trackBy: trackByMsg" [class]="'msg-' + msg.role">
            <!-- User message -->
            <div class="message user-msg" *ngIf="msg.role === 'user'">
              <div class="msg-body">{{ msg.content }}</div>
              <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
            </div>

            <!-- Assistant message -->
            <div class="message assistant-msg" *ngIf="msg.role === 'assistant'">
              <div class="msg-avatar">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 2a2 2 0 012 2v1a7 7 0 010 14v1a2 2 0 01-4 0v-1a7 7 0 010-14V4a2 2 0 012-2z"/>
                </svg>
              </div>
              <div class="msg-content-wrap">
                <div class="msg-body" [innerHTML]="renderMarkdown(msg.content)"></div>

                <!-- Tool calls timeline -->
                <div class="tool-timeline" *ngIf="msg.tool_calls && msg.tool_calls.length">
                  <div class="tool-item" *ngFor="let tc of msg.tool_calls" [class]="'tool-' + tc.status">
                    <div class="tool-header" (click)="toggleTool(tc.id)">
                      <div class="tool-status-icon">
                        <span *ngIf="tc.status === 'running'" class="spin-icon">⟳</span>
                        <span *ngIf="tc.status === 'done'">✓</span>
                        <span *ngIf="tc.status === 'error'">✗</span>
                        <span *ngIf="tc.status === 'waiting_approval'">?</span>
                        <span *ngIf="tc.status === 'pending'">○</span>
                      </div>
                      <div class="tool-name">{{ formatToolName(tc.name) }}</div>
                      <div class="tool-chevron" [class.open]="expandedTools.has(tc.id)">▾</div>
                    </div>

                    <!-- Approval prompt -->
                    <div class="tool-approval" *ngIf="tc.status === 'waiting_approval'">
                      <div class="approval-msg">This tool requires your approval to run:</div>
                      <pre class="tool-args">{{ formatJson(tc.args) }}</pre>
                      <div class="approval-btns">
                        <button class="nf-btn approve" (click)="approveTool(tc.id)">Allow</button>
                        <button class="nf-btn deny" (click)="denyTool(tc.id)">Deny</button>
                      </div>
                    </div>

                    <!-- Expanded details -->
                    <div class="tool-details" *ngIf="expandedTools.has(tc.id) && tc.status !== 'waiting_approval'">
                      <div class="tool-section">
                        <div class="tool-section-label">Input</div>
                        <pre class="tool-args">{{ formatJson(tc.args) }}</pre>
                      </div>
                      <div class="tool-section" *ngIf="tc.result">
                        <div class="tool-section-label">Output</div>
                        <pre class="tool-result">{{ tc.result }}</pre>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
              </div>
            </div>
          </div>

          <!-- Streaming indicator -->
          <div class="message assistant-msg streaming" *ngIf="streaming()">
            <div class="msg-avatar">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 2a2 2 0 012 2v1a7 7 0 010 14v1a2 2 0 01-4 0v-1a7 7 0 010-14V4a2 2 0 012-2z"/>
              </svg>
            </div>
            <div class="msg-content-wrap">
              <div class="msg-body" *ngIf="streamBuffer()" [innerHTML]="renderMarkdown(streamBuffer())"></div>
              <div class="typing-dots" *ngIf="!streamBuffer()">
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Input Area -->
      <div class="input-area">
        <div class="input-wrap">
          <textarea
            class="chat-input"
            [(ngModel)]="inputText"
            placeholder="Message the agent… (Enter to send, Shift+Enter for newline)"
            [disabled]="streaming()"
            (keydown)="onKeydown($event)"
            rows="1"
            #inputEl
          ></textarea>
          <div class="input-actions">
            <button class="send-btn" (click)="sendMessage()" [disabled]="!inputText.trim() || streaming()" *ngIf="!streaming()">
              <svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <path d="M22 2L11 13M22 2L15 22l-4-9-9-4 20-7z"/>
              </svg>
            </button>
            <button class="stop-btn" (click)="stopGeneration()" *ngIf="streaming()">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                <rect x="6" y="6" width="12" height="12" rx="2"/>
              </svg>
            </button>
          </div>
        </div>
        <div class="input-hint">
          <span *ngIf="!streaming()">Enter ↵ to send &nbsp;·&nbsp; Shift+Enter for newline</span>
          <span *ngIf="streaming()" class="generating-label">Agent is thinking…</span>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .chat-root {
      display: flex;
      flex-direction: column;
      height: 100%;
      background: var(--bg-base);
      overflow: hidden;
    }

    /* Header */
    .chat-header {
      display: flex;
      align-items: center;
      gap: 16px;
      padding: 12px 24px;
      background: var(--bg-panel);
      border-bottom: 1px solid var(--border);
      flex-shrink: 0;
    }
    .back-btn {
      display: flex;
      align-items: center;
      gap: 6px;
      background: none;
      border: 1px solid var(--border);
      color: var(--text-muted);
      padding: 6px 12px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 13px;
      transition: all 0.15s;
      white-space: nowrap;
    }
    .back-btn:hover { color: var(--text); background: var(--bg-hover); }
    .session-info { flex: 1; min-width: 0; }
    .session-name {
      font-size: 15px;
      font-weight: 600;
      color: var(--text);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .session-meta {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-top: 2px;
      flex-wrap: wrap;
    }
    .meta-badge {
      font-size: 11px;
      padding: 1px 7px;
      border-radius: 9px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .status-active { background: rgba(34,211,110,0.15); color: #22d36e; }
    .status-archived { background: rgba(148,163,184,0.15); color: #94a3b8; }
    .meta-item { font-size: 12px; color: var(--text-muted); }
    .meta-item.dir { display: flex; align-items: center; gap: 4px; }
    .header-actions { display: flex; align-items: center; gap: 10px; }
    .ws-indicator {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: var(--text-muted);
    }
    .ws-dot {
      width: 7px; height: 7px;
      border-radius: 50%;
      background: var(--text-muted);
      transition: background 0.3s;
    }
    .ws-indicator.connected .ws-dot { background: #22d36e; box-shadow: 0 0 6px #22d36e; }
    .ws-indicator.connected { color: var(--text); }

    /* Messages */
    .messages-area {
      flex: 1;
      overflow-y: auto;
      padding: 24px;
      scroll-behavior: smooth;
    }
    .messages-inner { max-width: 800px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }

    .empty-state {
      text-align: center;
      padding: 60px 20px;
      color: var(--text-muted);
    }
    .empty-icon {
      width: 64px; height: 64px;
      border-radius: 16px;
      background: var(--bg-panel);
      border: 1px solid var(--border);
      display: flex;align-items: center; justify-content: center;
      margin: 0 auto 16px;
      color: var(--primary);
    }
    .empty-title { font-size: 17px; font-weight: 600; color: var(--text); margin-bottom: 6px; }
    .empty-sub { font-size: 14px; margin-bottom: 20px; }
    .starter-pills { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
    .starter-pill {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 8px 16px;
      border-radius: 20px;
      font-size: 13px;
      cursor: pointer;
      transition: all 0.15s;
    }
    .starter-pill:hover { border-color: var(--primary); color: var(--primary); background: rgba(91,108,246,0.08); }

    .message-wrap { display: flex; }
    .msg-user { justify-content: flex-end; }
    .msg-assistant { justify-content: flex-start; }

    .user-msg {
      background: var(--primary);
      color: #fff;
      padding: 12px 16px;
      border-radius: 18px 18px 4px 18px;
      max-width: 70%;
      font-size: 14px;
      line-height: 1.6;
    }
    .user-msg .msg-time {
      text-align: right;
      font-size: 11px;
      margin-top: 4px;
      opacity: 0.7;
    }

    .assistant-msg {
      display: flex;
      gap: 12px;
      max-width: 85%;
    }
    .msg-avatar {
      width: 32px; height: 32px;
      border-radius: 50%;
      background: linear-gradient(135deg, var(--primary) 0%, var(--accent) 100%);
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
      color: #fff;
    }
    .msg-content-wrap { flex: 1; min-width: 0; }
    .msg-body {
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 4px 18px 18px 18px;
      padding: 12px 16px;
      font-size: 14px;
      line-height: 1.7;
      color: var(--text);
    }
    .msg-body :global(code) {
      background: var(--bg-base);
      padding: 2px 6px;
      border-radius: 4px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 13px;
    }
    .msg-body :global(pre) {
      background: var(--bg-base);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      margin: 8px 0;
    }
    .msg-body :global(pre code) { background: none; padding: 0; }
    .msg-time { font-size: 11px; color: var(--text-muted); margin-top: 4px; padding-left: 4px; }

    /* Tool timeline */
    .tool-timeline { margin-top: 10px; display: flex; flex-direction: column; gap: 4px; }
    .tool-item {
      border-radius: 8px;
      border: 1px solid var(--border);
      overflow: hidden;
      font-size: 13px;
    }
    .tool-done { border-color: rgba(34,211,110,0.3); }
    .tool-error { border-color: rgba(248,113,113,0.4); }
    .tool-waiting_approval { border-color: rgba(251,191,36,0.4); }
    .tool-running { border-color: rgba(91,108,246,0.4); }
    .tool-header {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      cursor: pointer;
      background: var(--bg-base);
      user-select: none;
    }
    .tool-header:hover { background: var(--bg-hover); }
    .tool-status-icon { font-size: 14px; }
    .tool-done .tool-status-icon { color: #22d36e; }
    .tool-error .tool-status-icon { color: #f87171; }
    .tool-waiting_approval .tool-status-icon { color: #fbbf24; }
    .tool-running .tool-status-icon { color: var(--primary); }
    .tool-name { flex: 1; font-family: 'JetBrains Mono', monospace; font-weight: 500; }
    .tool-chevron { color: var(--text-muted); transition: transform 0.2s; }
    .tool-chevron.open { transform: rotate(180deg); }
    .spin-icon { display: inline-block; animation: spin 1s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .tool-details, .tool-approval { padding: 12px; background: var(--bg-panel); border-top: 1px solid var(--border); }
    .tool-section { margin-bottom: 8px; }
    .tool-section-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--text-muted); margin-bottom: 4px; }
    .tool-args, .tool-result {
      background: var(--bg-base);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      white-space: pre-wrap;
      word-break: break-all;
      color: var(--text);
      max-height: 200px;
      overflow-y: auto;
      margin: 0;
    }
    .approval-msg { color: var(--text-muted); margin-bottom: 8px; font-size: 13px; }
    .approval-btns { display: flex; gap: 8px; margin-top: 10px; }
    .nf-btn.approve { background: rgba(34,211,110,0.15); color: #22d36e; border: 1px solid rgba(34,211,110,0.3); padding: 6px 16px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 500; }
    .nf-btn.approve:hover { background: rgba(34,211,110,0.25); }
    .nf-btn.deny { background: rgba(248,113,113,0.1); color: #f87171; border: 1px solid rgba(248,113,113,0.3); padding: 6px 16px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 500; }
    .nf-btn.deny:hover { background: rgba(248,113,113,0.2); }

    /* Streaming */
    .streaming .msg-body { min-height: 20px; }
    .typing-dots { display: flex; gap: 4px; padding: 2px 0; }
    .typing-dots span {
      width: 7px; height: 7px;
      border-radius: 50%;
      background: var(--text-muted);
      animation: dot-bounce 1.2s infinite;
    }
    .typing-dots span:nth-child(2) { animation-delay: 0.2s; }
    .typing-dots span:nth-child(3) { animation-delay: 0.4s; }
    @keyframes dot-bounce { 0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; } 40% { transform: scale(1); opacity: 1; } }

    /* Input */
    .input-area {
      padding: 16px 24px 20px;
      background: var(--bg-base);
      border-top: 1px solid var(--border);
      flex-shrink: 0;
    }
    .input-wrap {
      display: flex;
      align-items: flex-end;
      gap: 10px;
      background: var(--bg-panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 10px 10px 16px;
      max-width: 800px;
      margin: 0 auto;
      transition: border-color 0.2s;
    }
    .input-wrap:focus-within { border-color: var(--primary); }
    .chat-input {
      flex: 1;
      background: none;
      border: none;
      outline: none;
      color: var(--text);
      font-size: 14px;
      font-family: inherit;
      line-height: 1.5;
      resize: none;
      max-height: 150px;
      overflow-y: auto;
    }
    .chat-input::placeholder { color: var(--text-muted); }
    .chat-input:disabled { opacity: 0.5; }
    .send-btn, .stop-btn {
      width: 36px; height: 36px;
      border-radius: 8px;
      border: none;
      cursor: pointer;
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
      transition: all 0.15s;
    }
    .send-btn {
      background: var(--primary);
      color: #fff;
    }
    .send-btn:hover:not(:disabled) { background: #6b7cf7; }
    .send-btn:disabled { opacity: 0.4; cursor: not-allowed; }
    .stop-btn {
      background: rgba(248,113,113,0.15);
      color: #f87171;
      border: 1px solid rgba(248,113,113,0.3);
    }
    .stop-btn:hover { background: rgba(248,113,113,0.25); }
    .input-hint {
      text-align: center;
      margin-top: 8px;
      font-size: 11px;
      color: var(--text-muted);
      max-width: 800px;
      margin-left: auto;
      margin-right: auto;
    }
    .generating-label { color: var(--primary); animation: pulse-text 1.5s ease-in-out infinite; }
    @keyframes pulse-text { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
  `]
})
export class ChatViewComponent implements OnInit, OnDestroy, AfterViewChecked {
  @ViewChild('messagesArea') messagesArea!: ElementRef;
  @ViewChild('inputEl') inputEl!: ElementRef;

  sessionId = '';
  session = signal<Session | null>(null);
  messages = signal<ChatMessage[]>([]);
  loading = signal(true);
  streaming = signal(false);
  streamBuffer = signal('');
  wsConnected = signal(false);
  expandedTools = new Set<string>();

  inputText = '';
  private ws: WebSocket | null = null;
  private shouldScrollBottom = false;
  private currentAssistantId: string | null = null;

  starters = [
    'List files in the working directory',
    'Show me the project structure',
    'Help me debug this code',
    'Run the test suite',
  ];

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private http: HttpClient,
    private auth: AuthService
  ) {}

  ngOnInit() {
    this.sessionId = this.route.snapshot.paramMap.get('id') || '';
    this.loadSession();
    this.loadMessages();
    this.connectWebSocket();
  }

  ngOnDestroy() {
    this.ws?.close();
  }

  ngAfterViewChecked() {
    if (this.shouldScrollBottom) {
      this.scrollToBottom();
      this.shouldScrollBottom = false;
    }
  }

  loadSession() {
    this.http.get<Session>(`/api/sessions/${this.sessionId}`).subscribe({
      next: s => this.session.set(s),
      error: () => this.router.navigate(['/sessions'])
    });
  }

  loadMessages() {
    this.loading.set(true);
    this.http.get<any>(`/api/sessions/${this.sessionId}/messages`).subscribe({
      next: res => {
        this.messages.set((res.items || []).map((m: any) => ({
          ...m,
          tool_calls: m.tool_calls || []
        })));
        this.loading.set(false);
        this.shouldScrollBottom = true;
      },
      error: () => this.loading.set(false)
    });
  }

  connectWebSocket() {
    const token = this.auth.getToken();
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${proto}://${location.host}/ws/sessions/${this.sessionId}?token=${token}`;
    this.ws = new WebSocket(url);

    this.ws.onopen = () => this.wsConnected.set(true);
    this.ws.onclose = () => {
      this.wsConnected.set(false);
      setTimeout(() => this.connectWebSocket(), 3000);
    };
    this.ws.onerror = () => this.wsConnected.set(false);

    this.ws.onmessage = (ev) => {
      try {
        const evt = JSON.parse(ev.data);
        this.handleWsEvent(evt);
      } catch {}
    };
  }

  handleWsEvent(evt: any) {
    switch (evt.type) {
      case 'text_delta':
        this.streaming.set(true);
        this.streamBuffer.update(b => b + (evt.delta || ''));
        this.shouldScrollBottom = true;
        break;

      case 'message_complete':
        this.streaming.set(false);
        if (this.streamBuffer()) {
          const msg: ChatMessage = {
            id: evt.message_id || Date.now().toString(),
            role: 'assistant',
            content: this.streamBuffer(),
            tool_calls: [],
            created_at: new Date().toISOString()
          };
          this.messages.update(ms => [...ms, msg]);
          this.currentAssistantId = msg.id;
        }
        this.streamBuffer.set('');
        this.shouldScrollBottom = true;
        break;

      case 'tool_call_start': {
        const tc: ToolCall = {
          id: evt.tool_call_id,
          name: evt.tool_name,
          args: evt.args || {},
          status: 'running'
        };
        this.addOrUpdateToolCall(tc);
        break;
      }

      case 'tool_call_result': {
        this.updateToolCallStatus(evt.tool_call_id, 'done', evt.result);
        break;
      }

      case 'tool_approval_required': {
        const tc: ToolCall = {
          id: evt.tool_call_id,
          name: evt.tool_name,
          args: evt.args || {},
          status: 'waiting_approval'
        };
        this.addOrUpdateToolCall(tc);
        break;
      }

      case 'error':
        this.streaming.set(false);
        this.streamBuffer.set('');
        console.error('WS error:', evt.message);
        break;
    }
  }

  addOrUpdateToolCall(tc: ToolCall) {
    this.messages.update(msgs => {
      const lastAssistant = [...msgs].reverse().find(m => m.role === 'assistant');
      if (!lastAssistant) {
        // Create a placeholder
        const placeholder: ChatMessage = {
          id: 'stream-' + Date.now(),
          role: 'assistant',
          content: '',
          tool_calls: [tc],
          created_at: new Date().toISOString()
        };
        return [...msgs, placeholder];
      }
      return msgs.map(m => {
        if (m.id !== lastAssistant.id) return m;
        const existingIdx = (m.tool_calls || []).findIndex(t => t.id === tc.id);
        const newTcs = existingIdx >= 0
          ? m.tool_calls!.map((t, i) => i === existingIdx ? tc : t)
          : [...(m.tool_calls || []), tc];
        return { ...m, tool_calls: newTcs };
      });
    });
    this.shouldScrollBottom = true;
  }

  updateToolCallStatus(id: string, status: ToolCall['status'], result?: string) {
    this.messages.update(msgs => msgs.map(m => ({
      ...m,
      tool_calls: (m.tool_calls || []).map(tc =>
        tc.id === id ? { ...tc, status, result: result || tc.result } : tc
      )
    })));
  }

  sendMessage() {
    const content = this.inputText.trim();
    if (!content || this.streaming()) return;

    const userMsg: ChatMessage = {
      id: 'user-' + Date.now(),
      role: 'user',
      content,
      created_at: new Date().toISOString()
    };
    this.messages.update(ms => [...ms, userMsg]);
    this.inputText = '';
    this.streaming.set(true);
    this.shouldScrollBottom = true;

    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'user_message', content }));
    }
  }

  stopGeneration() {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'stop' }));
    }
    this.streaming.set(false);
    this.streamBuffer.set('');
  }

  approveTool(toolCallId: string) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'tool_approval', tool_call_id: toolCallId, approved: true }));
    }
    this.updateToolCallStatus(toolCallId, 'running');
  }

  denyTool(toolCallId: string) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'tool_approval', tool_call_id: toolCallId, approved: false }));
    }
    this.updateToolCallStatus(toolCallId, 'error');
  }

  toggleTool(id: string) {
    if (this.expandedTools.has(id)) this.expandedTools.delete(id);
    else this.expandedTools.add(id);
  }

  useStarter(text: string) {
    this.inputText = text;
    this.sendMessage();
  }

  onKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.sendMessage();
    }
  }

  scrollToBottom() {
    try {
      const el = this.messagesArea.nativeElement;
      el.scrollTop = el.scrollHeight;
    } catch {}
  }

  renderMarkdown(text: string): string {
    // Simple markdown: bold, italic, code, pre, links
    return text
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*]+)\*/g, '<em>$1</em>')
      .replace(/\n/g, '<br>');
  }

  formatToolName(name: string): string {
    return name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }

  formatJson(obj: any): string {
    try { return JSON.stringify(obj, null, 2); }
    catch { return String(obj); }
  }

  formatTime(iso: string): string {
    try {
      return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch { return ''; }
  }

  formatTokens(n: number): string {
    if (!n) return '0';
    if (n >= 1000) return (n / 1000).toFixed(1) + 'k';
    return String(n);
  }

  shortPath(p?: string): string {
    if (!p) return '';
    const parts = p.replace(/\\/g, '/').split('/').filter(Boolean);
    if (parts.length <= 2) return p;
    return '…/' + parts.slice(-2).join('/');
  }

  trackByMsg(_: number, m: ChatMessage) { return m.id; }

  goBack() { this.router.navigate(['/sessions']); }

  exportSession(format: 'markdown' | 'json') {
    const token = this.auth.getToken();
    fetch(`/api/sessions/${this.sessionId}/export?format=${format}`, {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(r => { if (!r.ok) throw new Error(); return r.blob(); })
      .then(blob => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${(this.session()?.title || 'session').replace(/[^a-z0-9-_ ]/gi, '')}.${format === 'json' ? 'json' : 'md'}`;
        a.click();
        URL.revokeObjectURL(url);
      })
      .catch(() => {});
  }
}
