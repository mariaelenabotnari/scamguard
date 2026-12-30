import React, { useEffect, useState } from 'react';
import { Button, Input } from '../../../components/ui';
import type { CodeChallengeDto } from '../../../dtos/auth.dto';
import type { IAuthService } from '../../../services/auth.service';
import { AuthLayout } from './AuthLayout';

const CODE_LENGTH = 6;

export interface CodeStepProps {
  challenge: CodeChallengeDto;
  service: IAuthService;
  onStartAgain: () => void;
}

/** The second step of logging in and registering: the code from the email. */
export function CodeStep({ challenge, service, onStartAgain }: CodeStepProps) {
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(challenge.resendInSeconds);

  const isWaiting = secondsLeft > 0;
  useEffect(() => {
    if (!isWaiting) return;
    const timer = setInterval(() => setSecondsLeft((seconds) => seconds - 1), 1000);
    return () => clearInterval(timer);
  }, [isWaiting]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setNotice(null);
    if (code.length !== CODE_LENGTH) {
      setError(`Enter the ${CODE_LENGTH} digits from the email.`);
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      // The route guard moves on to the app as soon as the session exists.
      await service.verifyCode(challenge.challengeId, code);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not check the code.');
      setCode('');
      setIsSubmitting(false);
    }
  };

  const handleResend = async () => {
    setError(null);
    setNotice(null);
    setIsResending(true);
    try {
      const { resendInSeconds } = await service.resendCode(challenge.challengeId);
      setSecondsLeft(resendInSeconds);
      setCode('');
      setNotice('A new code is on its way. The old one no longer works.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send a new code.');
    }
    setIsResending(false);
  };

  return (
    <AuthLayout title="Check your email" error={error}>
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        <p className="text-sm text-ink-secondary">
          We sent a {CODE_LENGTH}-digit code to <strong>{challenge.email}</strong>. It works for{' '}
          {Math.round(challenge.expiresInSeconds / 60)} minutes.
        </p>
        <Input
          label="Code"
          inputMode="numeric"
          autoComplete="one-time-code"
          autoFocus
          className="text-center text-lg font-semibold tracking-[0.4em]"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, CODE_LENGTH))}
        />
        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Continue
        </Button>
        {notice ? (
          <p role="status" className="text-xs font-semibold text-brand-700">
            {notice}
          </p>
        ) : null}
        <div className="flex items-center justify-between text-xs font-semibold">
          <button
            type="button"
            disabled={isWaiting || isResending}
            onClick={() => void handleResend()}
            className="text-brand-700 hover:underline disabled:text-ink-muted disabled:no-underline"
          >
            {isWaiting ? `Send a new code in ${secondsLeft} s` : 'Send a new code'}
          </button>
          <button
            type="button"
            onClick={onStartAgain}
            className="text-ink-secondary hover:underline"
          >
            Start again
          </button>
        </div>
      </form>
    </AuthLayout>
  );
}
