import type { RegisterInputDto } from '../../dtos/auth.dto';

export type RegisterErrors = Partial<Record<keyof RegisterInputDto, string>>;

/** The same rules the server enforces, checked early so the form can answer right away. */
export function validateRegistration(input: RegisterInputDto): RegisterErrors {
  const errors: RegisterErrors = {};
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(input.email.trim())) {
    errors.email = 'Enter a valid email address.';
  }
  if (!/^[A-Za-z0-9_]{3,30}$/.test(input.username.trim())) {
    errors.username = 'Use 3–30 letters, numbers or underscores.';
  }
  if (input.password.length < 8) {
    errors.password = 'Use at least 8 characters.';
  } else if (!/\p{L}/u.test(input.password) || !/\d/.test(input.password)) {
    errors.password = 'Use at least one letter and one number.';
  }
  return errors;
}
