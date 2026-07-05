import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { Observable, catchError, of, shareReplay, tap } from 'rxjs';

export interface User { id: string; username: string; email: string; role: string; }
export interface TokenPair { access_token: string; refresh_token: string; expires_in: number; }

const ACCESS_KEY = 'nf_access_token';
const REFRESH_KEY = 'nf_refresh_token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  readonly currentUser = signal<User | null>(null);
  readonly isLoggedIn = signal(false);

  /** Shared in-flight refresh — prevents parallel 401s each firing a refresh. */
  private refreshInFlight: Observable<TokenPair> | null = null;

  constructor(private http: HttpClient, private router: Router) {
    if (this.getToken()) { this.isLoggedIn.set(true); this.loadMe(); }
  }

  login(username: string, password: string) {
    return this.http.post<TokenPair>('/api/auth/login', { username, password }).pipe(
      tap(res => { this.storeTokens(res); this.isLoggedIn.set(true); this.loadMe(); })
    );
  }

  /** Rotating refresh: server invalidates the old refresh token on each use. */
  refresh(): Observable<TokenPair> {
    if (!this.refreshInFlight) {
      const refreshToken = localStorage.getItem(REFRESH_KEY) ?? '';
      this.refreshInFlight = this.http
        .post<TokenPair>('/api/auth/refresh', { refresh_token: refreshToken })
        .pipe(
          tap(res => this.storeTokens(res)),
          shareReplay(1),
          tap({ finalize: () => (this.refreshInFlight = null) } as any)
        );
      // clear in-flight after completion/error
      this.refreshInFlight.subscribe({
        complete: () => (this.refreshInFlight = null),
        error: () => (this.refreshInFlight = null),
      });
    }
    return this.refreshInFlight;
  }

  loadMe() {
    this.http.get<User>('/api/auth/me').pipe(catchError(() => of(null)))
      .subscribe(u => this.currentUser.set(u));
  }

  logout(serverSide = true) {
    if (serverSide && this.getToken()) {
      this.http.post('/api/auth/logout', {}).pipe(catchError(() => of(null))).subscribe();
    }
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    this.isLoggedIn.set(false);
    this.currentUser.set(null);
    this.router.navigate(['/login']);
  }

  getToken(): string | null { return localStorage.getItem(ACCESS_KEY); }

  private storeTokens(pair: TokenPair) {
    localStorage.setItem(ACCESS_KEY, pair.access_token);
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  }
}
