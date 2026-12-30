import '@testing-library/jest-dom';
import { configure } from '@testing-library/react';
import { beforeEach } from 'vitest';

configure({ asyncUtilTimeout: 10000 });

// The chosen period is remembered in the browser; every test starts without one.
beforeEach(() => localStorage.clear());
