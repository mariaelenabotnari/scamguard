export interface AuthUserDto {
  id: string;
  email: string;
  username: string;
  createdAt: string;
}

export interface LoginInputDto {
  /** Email or username. */
  identifier: string;
  password: string;
}

export interface RegisterInputDto {
  email: string;
  username: string;
  password: string;
}

export interface AuthSessionDto {
  accessToken: string;
  refreshToken: string;
  user: AuthUserDto;
}
