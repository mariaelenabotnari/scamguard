import type { AuthSessionDto, LoginInputDto, RegisterInputDto } from '../dtos/auth.dto';
import { httpClient, type IHttpClient } from '../lib/api/http-client';
import { sessionStore } from '../lib/api/session';

export interface IAuthService {
  login(input: LoginInputDto): Promise<void>;
  register(input: RegisterInputDto): Promise<void>;
  logout(): Promise<void>;
}

export class AuthService implements IAuthService {
  constructor(private readonly client: IHttpClient = httpClient) {}

  async login(input: LoginInputDto): Promise<void> {
    sessionStore.set(
      await this.client.post<LoginInputDto, AuthSessionDto>('/auth/login', input),
    );
  }

  async register(input: RegisterInputDto): Promise<void> {
    sessionStore.set(
      await this.client.post<RegisterInputDto, AuthSessionDto>('/auth/register', input),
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
