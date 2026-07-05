import { Pipe, PipeTransform } from '@angular/core';

@Pipe({ name: 'shortPath', standalone: true })
export class ShortPathPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (!value) return '~/';
    const parts = value.replace(/\\/g, '/').split('/').filter(Boolean);
    if (parts.length <= 2) return value;
    return '…/' + parts.slice(-2).join('/');
  }
}
