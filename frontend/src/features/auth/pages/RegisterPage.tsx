import React, { useState } from 'react';
import { Button, Input } from '../../../components/ui';
import type { CodeChallengeDto, RegisterInputDto } from '../../../dtos/auth.dto';
import { ApiError } from '../../../lib/api/http-client';
import { authService, type IAuthService } from '../../../services/auth.service';
import { AuthLayout } from '../components/AuthLayout';
import { CodeStep } from '../components/CodeStep';
import { PasswordInput } from '../components/PasswordInput';
import { validateRegistration, type RegisterErrors } from '../validation';

export interface RegisterPageProps {
  service?: IAuthService;
}

export function RegisterPage({ service = authService }: RegisterPageProps) {
  const [form, setForm] = useState<RegisterInputDto>({ email: '', username: '', password: '' });
  const [fieldErrors, setFieldErrors] = useState<RegisterErrors>({});
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [challenge, setChallenge] = useState<CodeChallengeDto | null>(null);

  const fieldProps = (name: keyof RegisterInputDto) => ({
    value: form[name],
    error: fieldErrors[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
      setForm((prev) => ({ ...prev, [name]: event.target.value }));
      setFieldErrors((prev) => ({ ...prev, [name]: undefined }));
    },
    onBlur: () => {
      if (form[name]) {
        setFieldErrors((prev) => ({ ...prev, [name]: validateRegistration(form)[name] }));
      }
    },
  });

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    const problems = validateRegistration(form);
    setFieldErrors(problems);
    if (Object.keys(problems).length > 0) return;

    setIsSubmitting(true);
    try {
      setChallenge(
        await service.register({
          email: form.email.trim(),
          username: form.username.trim(),
          password: form.password,
        }),
      );
    } catch (err) {
      const fields = err instanceof ApiError ? err.fields : {};
      setFieldErrors(fields);
      if (Object.keys(fields).length === 0) {
        setError(err instanceof Error ? err.message : 'Could not create the account.');
      }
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
      title="Create your account"
      error={error}
      footer={{ text: 'Already have an account?', linkLabel: 'Log in', to: '/login' }}
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        <Input label="Email" type="email" autoComplete="email" autoFocus {...fieldProps('email')} />
        <Input label="Username" autoComplete="username" {...fieldProps('username')} />
        <PasswordInput
          label="Password"
          autoComplete="new-password"
          hint="At least 8 characters, with a letter and a number."
          {...fieldProps('password')}
        />
        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
