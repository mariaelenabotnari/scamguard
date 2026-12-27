import { useState } from 'react';
import { Input, type InputProps } from '../../../components/ui';

export function PasswordInput(props: Omit<InputProps, 'type' | 'rightElement'>) {
  const [isVisible, setIsVisible] = useState(false);
  return (
    <Input
      {...props}
      type={isVisible ? 'text' : 'password'}
      rightElement={
        <button
          type="button"
          onClick={() => setIsVisible((prev) => !prev)}
          aria-label={isVisible ? 'Hide password' : 'Show password'}
          className="text-xs font-semibold text-ink-muted hover:text-brand-700"
        >
          {isVisible ? 'Hide' : 'Show'}
        </button>
      }
    />
  );
}
