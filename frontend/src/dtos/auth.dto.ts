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

/** The password was right; the code sent by email is still needed. */
export interface CodeChallengeDto {
  challengeId: string;
  /** Partly hidden, e.g. `m***@example.com`. */
  email: string;
  expiresInSeconds: number;
  resendInSeconds: number;
}

/** The refresh token is not here: the browser keeps it in a cookie that scripts can't read. */
export interface AuthSessionDto {
  accessToken: string;
  user: AuthUserDto;
}
