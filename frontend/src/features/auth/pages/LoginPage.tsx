import React, { useState } from 'react';
import { Button, Input } from '../../../components/ui';
import type { CodeChallengeDto } from '../../../dtos/auth.dto';
import { authService, type IAuthService } from '../../../services/auth.service';
import { AuthLayout } from '../components/AuthLayout';
import { CodeStep } from '../components/CodeStep';
import { PasswordInput } from '../components/PasswordInput';

export interface LoginPageProps {
  service?: IAuthService;
}

export function LoginPage({ service = authService }: LoginPageProps) {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [challenge, setChallenge] = useState<CodeChallengeDto | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!identifier.trim() || !password) {
      setError('Enter your email or username and your password.');
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      setChallenge(await service.login({ identifier: identifier.trim(), password }));
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not log in.');
    }
    setIsSubmitting(false);
  };

  if (challenge) {
    return (
      <CodeStep challenge={challenge} service={service} onStartAgain={() => setChallenge(null)} />
    );
  }

  return (
    <AuthLayout
      title="Log in"
      error={error}
      footer={{ text: 'New here?', linkLabel: 'Create an account', to: '/register' }}
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        <Input
          label="Email or username"
          autoComplete="username"
          autoFocus
          value={identifier}
          onChange={(e) => setIdentifier(e.target.value)}
        />
        <PasswordInput
          label="Password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Log in
        </Button>
      </form>
    </AuthLayout>
  );
}
