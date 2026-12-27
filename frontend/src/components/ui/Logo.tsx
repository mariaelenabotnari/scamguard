/** A shield around a broadcasting channel. Also the icon of the browser tab. */
export function Logo({ className = 'h-10 w-10' }: { className?: string }) {
  return <img src="/favicon.svg" alt="" className={className} />;
}
