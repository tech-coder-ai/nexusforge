import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { AuthService } from '../services/auth.service';
import { ToastService } from '../services/toast.service';

/**
 * Attaches Bearer token; on 401 attempts one silent token refresh and
 * retries the original request. Surfaces API error envelopes as toasts.
 */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const toast = inject(ToastService);

  const attach = (r: typeof req) => {
    const token = auth.getToken();
    return token && !r.url.includes('/auth/login') && !r.url.includes('/auth/refresh')
      ? r.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
      : r;
  };

  return next(attach(req)).pipe(
    catchError((err: HttpErrorResponse) => {
      const isAuthCall = req.url.includes('/auth/login') || req.url.includes('/auth/refresh');

      // Silent refresh + retry once
      if (err.status === 401 && !isAuthCall && localStorage.getItem('nf_refresh_token')) {
        return auth.refresh().pipe(
          switchMap(() => next(attach(req))),
          catchError(refreshErr => {
            auth.logout(false);
            return throwError(() => refreshErr);
          })
        );
      }

      // Toast API error envelope (skip login form errors — handled inline)
      const apiMessage = err.error?.error?.message;
      if (apiMessage && !isAuthCall && err.status !== 404) {
        if (err.status === 429) toast.warning(apiMessage);
        else if (err.status >= 500) toast.error(apiMessage);
        else if (err.status === 403) toast.warning(apiMessage);
      }
      return throwError(() => err);
    })
  );
};
