/** A shield over three linked channels, one of them standing out. Same drawing as favicon.svg. */
export function Logo({ className = 'h-10 w-10' }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" fill="none" aria-hidden="true" className={className}>
      <path
        d="M24 3 42 9.5V23c0 10.6-7.2 18.3-18 22C13.2 41.3 6 33.6 6 23V9.5L24 3Z"
        fill="#474B9E"
      />
      <path
        d="M16 19 24 31 32 19M16 19H32"
        stroke="#CFD5EE"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="19" r="4.2" fill="#fff" />
      <circle cx="32" cy="19" r="4.2" fill="#fff" />
      <circle cx="24" cy="31" r="5" fill="#FF6B6B" />
    </svg>
  );
}
