import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { ToastsComponent } from './core/components/toasts/toasts.component';
import { ThemeService } from './core/services/theme.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, ToastsComponent],
  template: '<router-outlet /><app-toasts />'
})
export class AppComponent {
  constructor(_theme: ThemeService) {}
}
