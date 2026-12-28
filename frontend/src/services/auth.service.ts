import type {
  AuthSessionDto,
  CodeChallengeDto,
  LoginInputDto,
  RegisterInputDto,
} from '../dtos/auth.dto';
import { httpClient, type IHttpClient } from '../lib/api/http-client';
import { sessionStore } from '../lib/api/session';

export interface IAuthService {
  /** Both send a code by email; the session starts with `verifyCode`. */
  login(input: LoginInputDto): Promise<CodeChallengeDto>;
  register(input: RegisterInputDto): Promise<CodeChallengeDto>;
  resendCode(challengeId: string): Promise<CodeChallengeDto>;
  verifyCode(challengeId: string, code: string): Promise<void>;
  logout(): Promise<void>;
}

export class AuthService implements IAuthService {
  constructor(private readonly client: IHttpClient = httpClient) {}

  login(input: LoginInputDto): Promise<CodeChallengeDto> {
    return this.client.post('/auth/login', input);
  }

  register(input: RegisterInputDto): Promise<CodeChallengeDto> {
    return this.client.post('/auth/register', input);
  }

  resendCode(challengeId: string): Promise<CodeChallengeDto> {
    return this.client.post('/auth/code/resend', { challengeId });
  }

  async verifyCode(challengeId: string, code: string): Promise<void> {
    sessionStore.set(
      await this.client.post<unknown, AuthSessionDto>('/auth/code/verify', { challengeId, code }),
    );
  }

  async logout(): Promise<void> {
    try {
      await this.client.post<Record<string, never>, unknown>('/auth/logout', {});
    } catch {
      // Log out on this device even when the server can't be reached.
    }
    sessionStore.set(null);
  }
}

export const authService: IAuthService = new AuthService();
